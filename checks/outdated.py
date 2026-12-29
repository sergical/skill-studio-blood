"""Asks the built program which skills have a newer version, and holds the answer against git repos made here.

Usage: outdated.py PROGRAM [--real]. It works in temporary homes, without a network and without the logins of whoever runs it. One case waits the 30 seconds after which a source
that does not answer is given up. With --real it does another part instead: it reads the records of this Mac, which it does not change, asks the real sources without a login, and
holds each answer against `git ls-remote` and `git diff`. It prints counts, and no name. Beside each check stands what to change in the program when it fails.
"""
import collections, concurrent.futures, http.server, json, os, re, socket, subprocess, sys, tempfile, threading, time, tomllib
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
CLEAN = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
PATH = os.environ["PATH"]
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:1500])


def git(at, *args):
    done = subprocess.run(["git", "-C", str(at), "-c", "user.name=a", "-c", "user.email=a@example.org", *args], env={"PATH": PATH, "HOME": str(BASE), **CLEAN}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode: raise SystemExit(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def run(home, *args, more={}):
    room = Path(BASE) / "room"; room.mkdir(exist_ok=True)
    return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(room), **CLEAN, **more}, capture_output=True, text=True, timeout=300)


def ask(home, *args, **more): return json.loads(run(home, "outdated", *args, "--json", **more).stdout)
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def new_home(): return Path(tempfile.mkdtemp(dir=BASE)).resolve()
def text_of(name, more=""): return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n{more}"


def commit(repo, files, tag=None):
    """Writes `files`, None for one that goes away, and gives the new commit."""
    if not (repo / ".git").exists(): repo.mkdir(parents=True, exist_ok=True); git(repo, "init", "-q", "-b", "main"); git(repo, "config", "uploadpack.allowFilter", "true")
    for path, text in files.items():
        if text is None: (repo / path).unlink()
        else: write(repo / path, text)
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "x")
    if tag: git(repo, "tag", "-a", tag, "-m", tag)
    return git(repo, "rev-parse", "HEAD")


def install(home, name, repo, inside, at):
    """Puts the files of a skill as they were at commit `at` in the shared folder, as an installer does."""
    for path in git(repo, "ls-tree", "-r", "--name-only", f"{at}:{inside}").split("\n"): write(home / ".agents/skills" / name / path, git(repo, "show", f"{at}:{inside}/{path}") + "\n")


def dotagents(home, rows):
    """The two records of dotagents. A row is source, address, pin, commit, and its skills by name and folder."""
    lists, locks = "version = 1\n", "version = 1\n"
    for source, address, pin, at, skills in rows:
        for name, inside in skills.items():
            lists += f'\n[[skills]]\nname = "{name}"\nsource = "{source}"\n' + (f'ref = "{pin}"\n' if pin else "")
            locks += f'\n[skills.{name}]\nsource = "{source}"\nresolved_url = "{address}"\nresolved_path = "{inside}"\nresolved_commit = "{at}"\n'
    write(home / ".agents/agents.toml", lists); write(home / ".agents/agents.lock", locks)


def source(answer, name, pin=None): return next(s for s in answer["data"]["sources"] if s["name"] == name and pin in (None, s["pin"]))
def stands(source): return {k["name"]: (k["state"], k["edited"]) for k in source["skills"]}


def what_changed():
    home = new_home(); kit, tools, still = (Path(BASE) / n for n in ("kit", "tools", "still"))
    names = ("hammer", "saw", "drill", "file", "old", "plane", "asks", "level")
    first = commit(kit, {f"skills/{n}/SKILL.md": text_of(n) for n in names} | {"skills/saw/teeth.txt": "20\n", "skills/asks/SKILL.md": text_of("asks").replace("---\nUse", "disable-model-invocation: true\n---\nUse")}, "v1.2.0")
    git(kit, "branch", "stable")
    last = commit(kit, {"skills/saw/teeth.txt": "24\n", "skills/drill/SKILL.md": text_of("drill", "Slowly.\n"), "skills/old/SKILL.md": None, "skills/plane/SKILL.md": None, "tools/plane/SKILL.md": text_of("plane")})
    one = commit(tools, {"skills/glue/SKILL.md": text_of("glue")}, "v1.2.0"); commit(tools, {"skills/glue/SKILL.md": text_of("glue", "Wait.\n")}, "v1.9.0")
    ten = commit(tools, {"README.md": "Tools\n"}, "v1.10.0"); commit(tools, {"README.md": "More\n"})
    same = commit(still, {"skills/nail/SKILL.md": text_of("nail")})
    rows = [("acme/kit", f"file://{kit}", first, first, {n: f"skills/{n}" for n in names if n != "level"}), ("acme/kit", f"file://{kit}", "stable", first, {"level": "skills/level"}),
            ("acme/tools", f"file://{tools}", "v1.2.0", one, {"glue": "skills/glue"}), ("acme/still", f"file://{still}", "main", same, {"nail": "skills/nail"})]
    dotagents(home, rows)
    for _, address, _, at, skills in rows:
        for n, inside in skills.items(): install(home, n, Path(address[7:]), inside, at)
    shared = home / ".agents/skills"
    write(shared / "notes/SKILL.md", text_of("notes"))
    write(shared / "drill/SKILL.md", text_of("drill", "My own line.\n")); write(shared / "file/mine.txt", "mine\n")
    for name, to in (("hammer", "ask"), ("saw", "off"), ("asks", "auto")): assert run(home, "set", name, to).returncode == 0
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    # Counts how often git is started for the network.
    log, git_at = home / "git.log", subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
    write(home / "bin/git", f'#!/bin/sh\necho "$@" >> "{log}"\nexec {git_at} "$@"\n'); (home / "bin/git").chmod(0o755)
    a = ask(home, more={"PATH": f"{home}/bin:{PATH}"}); s = source(a, "acme/kit", first); had = stands(s)
    # When this fails: `compared` in fetch/compare.blood, and `Repo.look` for where a pin leads.
    case("a source pinned to a commit moved on, with the newest one", (s["moved"], s["pin"], s["newest"]) == (True, first, {"commit": last, "tag": None}), s)
    case("only a skill whose own folder changed is newer", {n: had[n][0] for n in ("hammer", "saw", "drill", "file", "asks")} == {"hammer": "same", "saw": "newer", "drill": "newer", "file": "same", "asks": "same"}, had)
    # When this fails: `changes` for a real edit, `plain` for a setting.
    case("an edit is told, also a new file, and what `set` wrote for ask, off and auto is none", {n: had[n][1] for n in ("hammer", "saw", "drill", "file", "asks")} == {"hammer": False, "saw": False, "drill": True, "file": True, "asks": False}, had)
    # When this fails: `place`.
    case("a skill that is gone from its place says so, and where it is now", [(k["state"], k["inside_now"]) for k in s["skills"] if k["name"] in ("old", "plane")] == [("gone", None), ("gone", "tools/plane")], s)
    # When this fails: `Repo.look` and `highest`.
    case("a branch that stands still is up to date though the repo moved", source(a, "acme/kit", "stable")["moved"] is False and source(a, "acme/still")["moved"] is False, a)
    case("a version tag leads to the highest version, not to the last by letters or to the branch", (source(a, "acme/tools")["newest"], stands(source(a, "acme/tools"))) == ({"commit": ten, "tag": "v1.10.0"}, {"glue": ("newer", False)}), a)
    case("the counts are those of the entries", (a["end"], a["data"]["newer"], a["data"]["moved"], a["data"]["unread"]) == ("Done", 3, 2, []), a["said"])
    # When this fails: `asked_all`, or the second request in `compared`.
    calls = [l for l in log.read_text().splitlines() if " fetch " in l and l.endswith(tuple("0123456789abcdef"))]
    case("a source is asked once however many skills it has, and once more only for the text of files a setting may be in", sum(f"file://{kit} " in c for c in calls) == 2 and sum(f"file://{still} " in c for c in calls) == 1, log.read_text())
    # When this fails: `drop_scratch` and where it is called.
    log.unlink(); (home / "bin/git").unlink()
    case("nothing is left of what was fetched, and no file of the home changed", not any((Path(BASE) / "room").iterdir()) and before == {p: p.read_bytes() for p in home.rglob("*") if p.is_file()})
    # When this fails: `entries` or `aged` in app/outdated.blood.
    one, whole = ask(home, "saw")["data"], ask(home, "acme/tools")["data"]
    case("a name asks for that skill or that source alone", ([stands(x) for x in one["sources"]], [x["name"] for x in whole["sources"]]) == ([{"saw": ("newer", False)}], ["acme/tools"]), [one, whole])
    hand, no = run(home, "outdated", "notes"), run(home, "outdated", "nothere")
    case("a skill made by hand has no source to ask, and an unknown name is refused", (hand.returncode, no.returncode) == (1, 1) and "made by hand" in hand.stderr and "no skill called nothere" in no.stderr, [hand, no])
    text = run(home, "outdated").stdout
    case("the text says the same", all(x in text for x in (f"acme/kit, by dotagents, held at {first[:7]}: moved on, the newest is {last[:7]}", "Newer: saw", "Newer, and you edited it here: drill", "plane (now in tools/plane)", "held at v1.2.0", "the newest is v1.10.0")), text)
    show_text(text)


def other_records():
    """npx skills with its older record and its newer one, and a plugin."""
    home = new_home(); kit = Path(BASE) / "papers"
    first = commit(kit, {"skills/pdf/SKILL.md": text_of("pdf"), "skills/tax/SKILL.md": text_of("tax"), "skills/tax/metadata.json": "{}\n", "plugins/shop/skills/drill/SKILL.md": text_of("drill")})
    last = commit(kit, {"skills/pdf/SKILL.md": text_of("pdf", "New.\n")})
    tree = lambda n: git(kit, "rev-parse", f"{first}:skills/{n}")
    row = lambda n, **more: {"source": "acme/papers", "sourceType": "github", "sourceUrl": f"file://{kit}", "skillPath": f"skills/{n}/SKILL.md", **more}
    write(home / ".agents/.skill-lock.json", json.dumps({"version": 3, "skills": {"pdf": row("pdf", skillFolderHash=tree("pdf")), "tax": row("tax", skillFolderHash=tree("tax"), commit=first)}}))
    for n in ("pdf", "tax"): install(home, n, kit, f"skills/{n}", first)
    (home / ".agents/skills/tax/metadata.json").unlink()
    root = home / ".claude/plugins"; here = root / "cache/market/shop/1.0.0"; write(here / "skills/drill/SKILL.md", text_of("drill"))
    write(root / "marketplaces/market/.claude-plugin/marketplace.json", json.dumps({"name": "market", "plugins": [{"name": "shop", "source": "./plugins/shop"}]}))
    write(root / "known_marketplaces.json", json.dumps({"market": {"source": {"source": "git", "url": f"file://{kit}"}, "installLocation": str(root / "marketplaces/market")}}))
    write(root / "installed_plugins.json", json.dumps({"version": 2, "plugins": {"shop@market": [{"scope": "user", "installPath": str(here), "version": "1.0.0", "gitCommitSha": first}]}}))
    a = ask(home); old, new, plugin = (next(s for s in a["data"]["sources"] if s["installer"] == i and (s["commit"] is None) == none) for i, none in (("npx-skills", True), ("npx-skills", False), ("claude-plugin", False)))
    # When this fails: `tree` in sources/npx_skills.blood, and `left_out`.
    case("npx skills: compared by the folder's hash when its record has no commit, and a file it leaves out is no edit", (old["moved"], stands(old), new["moved"], stands(new)) == (None, {"pdf": ("newer", False)}, True, {"tax": ("same", False)}), a)
    # When this fails: `entries`, or claude_plugins.blood in the package `sources`.
    case("a plugin's source moved without touching its skill", (plugin["moved"], plugin["newest"]["commit"], stands(plugin)) == (True, last, {"drill": ("same", False)}), a)


def not_known():
    """Sources that do not answer, beside one that does."""
    class Locked(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="x"'); self.send_header("Content-Length", "0"); self.end_headers()
        def log_message(self, *_): pass
    locked = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Locked); threading.Thread(target=locked.serve_forever, daemon=True).start()
    silent = socket.create_server(("127.0.0.1", 0))
    home = new_home(); good = Path(BASE) / "good"; at = commit(good, {"skills/pdf/SKILL.md": text_of("pdf")}); commit(good, {"README.md": "x\n"})
    for name in ("branch", "forced"): commit(Path(BASE) / name, {"skills/pdf/SKILL.md": text_of("pdf")})
    rows = [("acme/good", f"file://{good}", at, at, {"pdf": "skills/pdf"}), ("acme/locked", f"http://127.0.0.1:{locked.server_port}/locked", None, at, {"a": "a"}), ("acme/silent", f"http://127.0.0.1:{silent.getsockname()[1]}/silent", None, at, {"b": "b"}),
            ("acme/away", "https://nohost.invalid/away", None, at, {"c": "c"}), ("acme/lost", f"file://{BASE}/lost", None, at, {"d": "d"}), ("acme/branch", f"file://{BASE}/branch", "nobranch", at, {"e": "e"}), ("acme/forced", f"file://{BASE}/forced", None, "3f2c9e1" + "0" * 33, {"f": "skills/pdf"})]
    dotagents(home, rows); install(home, "pdf", good, "skills/pdf", at); write(home / ".agents/skills/f/SKILL.md", text_of("pdf"))
    start = time.time(); a = ask(home); took = time.time() - start
    why = {s["name"]: s["why"] for s in a["data"]["sources"]}
    case("a source that answers still gets its answer, and the command is Done", a["end"] == "Done" and source(a, "acme/good")["moved"] is True and why["acme/good"] is None, a)
    # When these fail: `reason` and `Repo.git` in fetch/fetch.blood, or QUIET in tools.blood.
    case("one that wants a password is not known, and nobody is asked", "no login that may read it" in why["acme/locked"], why)
    case(f"one that never answers is given up after its time ({took:.0f} s for all)", "did not answer within 30 seconds" in why["acme/silent"] and 29 < took < 40, [why, took])
    case("no network, no repo and no such branch are told apart", "Is there a network" in why["acme/away"] and "no git repo" in why["acme/lost"] and "no commit, branch or tag nobranch" in why["acme/branch"], why)
    case("nothing that is not known is called the same or newer", all((s["moved"], s["newest"]) == (None, None) and all(k["state"] is None and k["why"] for k in s["skills"]) for s in a["data"]["sources"] if s["name"] in ("acme/locked", "acme/silent", "acme/away", "acme/lost", "acme/branch")), a)
    # When this fails: the end of `compared`.
    case("a source without the installed commit: the files here are the newest ones, so nothing is newer", stands(source(a, "acme/forced")) == {"f": ("same", False)}, source(a, "acme/forced"))
    # When this fails: `Tools.Live`. The second one stands for a Mac without Apple's tools, where starting git opens a window.
    empty = home / "empty"; empty.mkdir(); none = ask(home, more={"PATH": str(empty)})
    write(home / "fake/xcode-select", "#!/bin/sh\nexit 2\n"); (home / "fake/xcode-select").chmod(0o755); stub = ask(home, more={"PATH": f"{home}/fake:/usr/bin:/bin"})
    case("without git every source is not known, with what to do", all(x["end"] == "Done" and all(s["why"] == "There is no git on this Mac." for s in x["data"]["sources"]) and "xcode-select --install" in x["next"][0]["say"] for x in (none, stub)), [none, stub])
    locked.shutdown(); silent.close()


def show_text(text):
    if "--text" in sys.argv: print(text)


def one_address(url, rows, ours, count):
    """Holds every answer about the source at `url` against a repo fetched here, with its files."""
    repo = Path(tempfile.mkdtemp(dir=BASE)); git(repo, "init", "-q")
    head = subprocess.run(["git", "ls-remote", url, "HEAD"], env={"PATH": PATH, "HOME": str(BASE), **CLEAN}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    fetched = set()
    def fetch(at): at in fetched or (fetched.add(at), git(repo, "fetch", "-q", "--depth=1", url, at))
    words = re.compile(r"^\s*(disable-model-invocation|user-invocable|opencode/|metadata:$|policy:|allow_implicit_invocation|---)")
    bare = lambda raw: [l.replace('"', "").replace("'", "") for l in raw.decode(errors="replace").splitlines() if l.strip() and not words.match(l)]
    for installer, name, url, inside, at, tree, *given in rows:
        s, k = given or ours[(installer, name)]; count[f"{installer}: skills"] += 1
        if head.returncode: count["not to be read without a login"] += 1; case_quiet(k["state"] is None and s["newest"] is None and s["why"], "a source that cannot be read is not known"); continue
        new = s["pin"] if installer == "claude-plugin" and len(s["pin"] or "") == 40 else head.stdout.split("\t")[0]
        fetch(new); case_quiet(s["newest"]["commit"] == new, "the newest commit is that of git ls-remote")
        if at: fetch(at); case_quiet(s["moved"] == (at != new), "moved on")
        there = subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{new}:{'' if inside == '.' else inside + '/'}SKILL.md"], capture_output=True).returncode == 0
        if not there: want = "gone"
        elif at: want = "newer" if subprocess.run(["git", "-C", str(repo), "diff", "--quiet", at, new, "--", inside], env={"PATH": PATH, **CLEAN}).returncode else "same"
        else: want = "newer" if git(repo, "rev-parse", f"{new}:{inside}") != tree else "same"
        case_quiet(k["state"] == want, "each skill's state is that of git diff of its folder"); count[f"{installer}: {k['state']}"] += 1
        if not at or not k["folders"]: continue
        # Whether it was edited: the installed files from git, without any line a switch writes, beside those here.
        then, now = Path(tempfile.mkdtemp(dir=BASE)), Path(k["folders"][0])
        subprocess.run(f'git -C "{repo}" archive {at} -- "{inside}" | tar -x -C "{then}"', shell=True, env={"PATH": PATH, **CLEAN}, check=True)
        sides = [{str(p.relative_to(d)): bare(p.read_bytes()) for p in d.rglob("*") if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts and p.name not in (".DS_Store", "metadata.json")} for d in (then / inside, now)]
        case_quiet(k["edited"] == any(sides[0].get(f, []) != sides[1].get(f, []) for f in {*sides[0], *sides[1]}), "edited or not"); count[f"edited: {k['edited']}"] += 1


def the_real_sources():
    """The records are read here a second time, with Python's own readers. The program runs where it can write nothing in the home, and OpenCode's data and all logins are closed to it."""
    real = Path.home(); rules = Path(BASE) / "rules.sb"
    rules.write_text(f'(version 1)(allow default)(deny file* (subpath "{real}/.local/share/opencode"))(deny file-write* (subpath "{real}"))(deny file-read* (literal "{real}/.netrc") (literal "{real}/.git-credentials") (subpath "{real}/.ssh"))')
    start = time.time()
    done = subprocess.run(["sandbox-exec", "-f", str(rules), PROGRAM, "outdated", "--json"], cwd="/", env={"HOME": str(real), "PATH": PATH, "TMPDIR": str(BASE), **CLEAN}, capture_output=True, text=True)
    a = json.loads(done.stdout); took = time.time() - start
    lock, npx = real / ".agents/agents.lock", real / ".agents/.skill-lock.json"
    rows = [("dotagents", n, k["resolved_url"], k["resolved_path"], k["resolved_commit"], None) for n, k in tomllib.loads(lock.read_text())["skills"].items()] if lock.exists() else []
    if npx.exists(): rows += [("npx-skills", n, k["sourceUrl"], k.get("skillPath", "/").rpartition("/")[0], k.get("commit"), k["skillFolderHash"]) for n, k in json.loads(npx.read_text())["skills"].items()]
    ours = {(s["installer"], k["name"]): (s, k) for s in a["data"]["sources"] for k in s["skills"]}
    count = collections.Counter()
    plugins = [(s["installer"], k["name"], s["address"], k["inside"], s["commit"], None, s, k) for s in a["data"]["sources"] if s["installer"] == "claude-plugin" and s["address"] for k in s["skills"]]
    by = collections.defaultdict(list)
    for row in rows + plugins: by[row[2]].append(row)
    with concurrent.futures.ThreadPoolExecutor(6) as pool: list(pool.map(lambda url: one_address(url, by[url], ours, count), by))
    case(f"{sum(checked.values())} answers about {len(by)} addresses are those of git", not missed, dict(missed))
    print(f"the program took {took:.1f} s; {dict(count)}; checked: {dict(checked)}")


checked, missed = collections.Counter(), collections.Counter()
def case_quiet(ok, what): checked[what] += 1; missed.update([] if ok else [what])


with tempfile.TemporaryDirectory() as BASE:
    BASE = os.path.realpath(BASE)
    if "--real" in sys.argv: the_real_sources()
    else: what_changed(); other_records(); not_known()

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
