"""Finds the repos that sessions were started in a second way, and compares them with those that `repo` lists.

Usage: repos.py PROGRAM [HOME]. Alone it makes a temporary home, with a log of each agent in its own repo, runs `uses` there and wants the same repos with as many skills.
HOME is a home where `uses` just ran. It is only read. Then it prints numbers alone, and names nothing.
This script goes by the logs' formats and by git, not by the program. It exits with 1 when a repo is missing or, without HOME, when anything differs.
"""
import glob, json, os, re, sqlite3, subprocess, sys, tempfile, time, urllib.parse

program = os.path.abspath(sys.argv[1])
READS = [f"{d}/skills" for d in (".claude", ".codex", ".agents", ".opencode", ".pi", ".cursor", ".grok")] + [".opencode/skill"]
def coded(path): return re.sub("[^A-Za-z0-9]+", "-", path).strip("-")
def git(at, *args): return subprocess.run(["/usr/bin/git", "-C", at, *args], capture_output=True, text=True).stdout.strip()

def folders(home):
    """Every folder a log names as the one its session was started in."""
    for path in glob.glob(home + "/.claude/projects/**/*.jsonl", recursive=True):
        with open(path, errors="replace") as file: yield next((r["cwd"] for r in map(record, file) if r.get("cwd")), "")
    for path in glob.glob(home + "/.codex/*sessions/**/*.jsonl", recursive=True):
        with open(path, errors="replace") as file: yield record(file.readline()).get("payload", {}).get("cwd", "")
    for path in glob.glob(home + "/.pi/agent/sessions/**/*.jsonl", recursive=True):
        with open(path, errors="replace") as file: yield record(file.readline()).get("cwd", "")
    for path in glob.glob(home + "/.grok/sessions/*/*/summary.json"):
        with open(path) as file: yield json.load(file).get("info", {}).get("cwd", "")
    opened = [urllib.parse.unquote(json.load(open(f)).get("folder", "")).removeprefix("file://") for f in glob.glob(home + "/Library/Application Support/Cursor/User/workspaceStorage/*/workspace.json")]
    used = {path.split("/.cursor/projects/")[1].split("/")[0] for path in glob.glob(home + "/.cursor/projects/*/agent-transcripts/**/*.jsonl", recursive=True)}
    yield from (f for f in opened if coded(f) in used)
    if os.path.exists(base := home + "/.local/share/opencode/opencode.db"): yield from (row[0] for row in sqlite3.connect(f"file:{base}?mode=ro", uri=True).execute("select distinct directory from session_v2"))
def record(line):
    try: found = json.loads(line)
    except ValueError: return {}
    return found if isinstance(found, dict) else {}

def skills(top):
    """The real folders of the skills that lie in the repo and that some agent finds from its top."""
    found = {os.path.realpath(at) for d in READS for at, _, names in os.walk(f"{top}/{d}", followlinks=True) if "SKILL.md" in names and at != f"{top}/{d}"}
    return {f for f in found if f.startswith(top + "/")}

def second_way(home):
    tops = set()
    for folder in set(folders(home)):
        if not os.path.isdir(folder) or (re.match("(/private)?/(tmp|var/folders)/", folder) and not folder.startswith(home + "/")): continue
        common = git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
        tops.add(os.path.realpath(os.path.dirname(common) if common.endswith("/.git") else git(folder, "rev-parse", "--show-toplevel") or folder))
    return {top: len(skills(top)) for top in tops - {home} if skills(top)}

def ask(home, *args): return json.loads(subprocess.run([program, *args, "--json"], cwd=home, env={"HOME": home, "PATH": "/usr/bin:/bin"}, capture_output=True, check=True).stdout)["data"]

def write(path, *records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file: file.write("".join((r if isinstance(r, str) else json.dumps(r, separators=(",", ":"))) + "\n" for r in records))
def made_up(home):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    for n, name in enumerate(("claude", "codex", "pi", "desktop app", "grok", "opencode", "tree", "none", "gone", "plain")):
        os.makedirs(f"{home}/src/{name}/web")
        if name != "plain": git(f"{home}/src/{name}", "init", "-q")
        for k in range(n % 3 + 1 if name != "none" else 0): write(f"{home}/src/{name}/{READS[n % len(READS)]}/s{k}/SKILL.md", f"---\nname: s{k}\ndescription: A sample.\n---")
    git(home + "/src/tree", "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "--allow-empty", "-m", "a"); git(home + "/src/tree", "worktree", "add", "-q", home + "/trees/t")
    def claude(id, cwd): write(f"{home}/.claude/projects/-p/{id}.jsonl", {"type": "summary"}, {"type": "user", "cwd": cwd, "sessionId": id, "timestamp": stamp, "message": {"content": "hello"}}, {"type": "user", "cwd": home + "/src/codex", "sessionId": id, "timestamp": stamp, "message": {"content": "more"}})
    for n, at in enumerate(("src/claude/web", "trees/t", "src/none", "src/gone", "src/plain", "")): claude(f"c{n}", f"{home}/{at}".rstrip("/"))
    write(home + "/.codex/archived_sessions/x1.jsonl", {"type": "session_meta", "timestamp": stamp, "payload": {"id": "x1", "cwd": home + "/src/codex"}})
    write(home + "/.pi/agent/sessions/p/p1.jsonl", {"type": "session", "id": "p1", "cwd": home + "/src/pi/web", "timestamp": stamp})
    write(home + "/Library/Application Support/Cursor/User/workspaceStorage/w/workspace.json", {"folder": "file://" + urllib.parse.quote(home + "/src/desktop app")})
    write(f"{home}/.cursor/projects/{coded(home + '/src/desktop app')}/agent-transcripts/s/s.jsonl", {"role": "user", "message": {"content": "hello"}})
    write(home + "/.grok/sessions/a/g1/summary.json", {"info": {"id": "g1", "cwd": home + "/src/grok"}}); write(home + "/.grok/sessions/a/g1/updates.jsonl", {"method": "session/update", "params": {"update": {"sessionUpdate": "plan"}}})
    os.makedirs(home + "/.local/share/opencode"); db = sqlite3.connect(home + "/.local/share/opencode/opencode.db", isolation_level=None)
    db.executescript("create table session_v2 (id text, parent_id text, directory text, time_created integer); create table session_message (id text, session_id text, type text, time_created integer, time_updated integer, data text);")
    db.execute("insert into session_v2 values ('o1', null, ?, ?)", [home + "/src/opencode/web", int(time.time() * 1000)]); db.close()
    subprocess.run(["/bin/rm", "-rf", home + "/src/gone"], check=True)

def compare(home):
    listed, found = {r["repo"]: r["skills"] for r in ask(home, "repo")["repos"] if r["last"]}, second_way(home)
    print(f"repo lists {len(listed)} by their sessions, the logs name {len(found)}. Missing: {len(found.keys() - listed.keys())}. Only on record, as their logs are gone: {len(listed.keys() - found.keys())}. With another number of skills: {sum(listed.get(t, n) != n for t, n in found.items())}.")
    return listed, found
if len(sys.argv) > 2: listed, found = compare(os.path.realpath(sys.argv[2])); sys.exit(1 if found.keys() - listed.keys() else 0)
with tempfile.TemporaryDirectory() as place:
    home = os.path.realpath(place); made_up(home); ask(home, "uses"); listed, found = compare(home)
    # When this fails: `met_in` or the reader of that agent in core/uses/uses.blood, or `known_repos` in core/app/repo.blood.
    if listed != found or len(found) != 8: sys.exit(f"WRONG  {listed}\n       {found}")
