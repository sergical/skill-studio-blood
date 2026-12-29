"""Counts uses a second way and compares them with the program's own record.

Usage: count_uses.py HOME INDEX.json [--why]

HOME is a home folder with agents' logs, best a copy made by copy_logs.py. INDEX.json is what `skill-studio uses` wrote below it, in
.agents/skill-studio-blood/uses. This script was written from the logs' formats, not from the program: it decodes every line, lists the skill folders on
the disk to know what an agent can load, and splits a shell command as a shell does. It prints totals only, and exits with 1 when any number differs.
Neither counter knows a skill read through a variable set before (`d=~/.agents/skills; cat $d/pdf/SKILL.md`).
With --why it also prints each difference, which names private skills and folders.

One use is one session in which a skill was typed by the person, called by the agent, or read as a file.
"""
import collections, datetime, glob, json, multiprocessing, os, re, sqlite3, sys, urllib.parse

home = os.path.realpath(sys.argv[1])
index = json.load(open(sys.argv[2]))
why = "--why" in sys.argv

# What each agent loads: its global folders, those of a project, which of these it also looks for in the folders above, and how deep.
S = lambda *names: [f"{n}/skills" for n in names]
AGENTS = {
    "Claude Code": dict(reads=S(".claude"), project=S(".claude"), up=S(".claude"), deep="no"),
    "Codex": dict(reads=S(".codex", ".agents"), project=S(".codex", ".agents"), up=S(".codex", ".agents"), deep="all"),
    "OpenCode": dict(reads=[".config/opencode/skills", ".config/opencode/skill", *S(".agents", ".claude")], project=[".opencode/skills", ".opencode/skill", *S(".agents", ".claude")],
                     up=[".opencode/skills", ".opencode/skill", *S(".agents", ".claude")], deep="group", top=True),
    "pi": dict(reads=S(".pi/agent", ".agents"), project=S(".pi", ".agents"), up=S(".agents"), deep="group"),
    "Cursor": dict(reads=S(".cursor", ".agents", ".claude", ".codex"), project=S(".cursor", ".agents", ".claude", ".codex"), up=[], deep="no"),
}
EVERY = sorted({p for a in AGENTS.values() for p in a["project"]})

def skills_below(root, deep, depth=1, seen=()):
    """Each skill an agent finds below `root`: the path it goes by, and its name."""
    try: names = sorted(os.listdir(root))
    except OSError: return
    for name in names:
        path = os.path.join(root, name)
        if name.startswith(".") or name == "node_modules" or not os.path.isdir(path) or os.path.realpath(path) in seen: continue
        skill = os.path.isfile(os.path.join(path, "SKILL.md"))
        if skill: yield path, name
        if depth < 6 and (deep == "all" or deep == "group" and not skill): yield from skills_below(path, deep, depth + 1, (*seen, os.path.realpath(path)))

def folders(agent, cwd):
    """The skill folders an agent started in `cwd` reads."""
    a = AGENTS[agent]
    out = [os.path.join(home, r) for r in a["reads"]]
    at, first = cwd, True
    while at.startswith("/") and at != "/":
        out += [os.path.join(at, p) for p in a["project"] if first or p in a["up"]]
        if os.path.lexists(os.path.join(at, ".git")) and not a.get("top"): break
        at, first = os.path.dirname(at), False
    return out

loads = {}
def catalogue(agent, cwd):
    if (agent, cwd) not in loads:
        roots = folders(agent, cwd)
        real = {}
        for root in roots:
            for path, name in skills_below(root, AGENTS[agent]["deep"]): real.setdefault(os.path.realpath(path), name)
        loads[agent, cwd] = (roots, real)
    return loads[agent, cwd]

def skill_of(agent, path, cwd, at=None):
    """The skill whose SKILL.md is at `path`, if this agent, started in `cwd`, can load it. `at` is the folder a relative path starts from."""
    path = re.sub(r"^(~|\$HOME|\$\{HOME\})(?=/)", lambda _: home, path)
    if not path.endswith("/SKILL.md") and path != "SKILL.md": return None
    if not path.startswith("/"):
        if not (at or cwd): return None
        path = os.path.join(at or cwd, path)
    folder = os.path.dirname(os.path.normpath(path))
    # A pattern in the folders above stands for what is on the disk. A name that is a pattern or a variable names no skill.
    if re.search(r"[$*?{}\[]", os.path.basename(folder)): return None
    if "*" in folder: folder = next(iter(sorted(glob.glob(folder))), folder)
    plugin = re.search(r"/\.(?:claude|codex)/plugins/cache/[^/]+/([^/]+)/[^/]+/skills/([^/]+)$", folder)
    if plugin: return plugin.group(1) + ":" + plugin.group(2) if agent in ("Claude Code", "Codex") else None
    roots, real = catalogue(agent, cwd)
    if os.path.exists(folder + "/SKILL.md"):
        # Named as the path names it: a link to a skill can have a name of its own.
        return os.path.basename(folder) if os.path.realpath(folder) in real else None
    # The skill is gone from the disk. It was one if it lay in a folder the agent reads.
    deep = AGENTS[agent]["deep"]
    for root in {*roots, *map(os.path.realpath, roots)}:
        below = os.path.relpath(folder, root).split("/")
        if below[0] in ("..", ".") or any(p.startswith(".") or p == "node_modules" for p in below) or len(below) > 6: continue
        if len(below) == 1 or deep != "no": return below[-1]
    # A project that is gone: whether its own folder was a link to the shared one is no longer known, so it counts.
    for place in EVERY:
        above, found, name = folder.rpartition(f"/{place}/")
        if found and "/" not in name and not os.path.exists(above) and (above == cwd or cwd.startswith(above + "/")): return name
    return None

# ---- shell commands
TOKEN = re.compile(r"""(?P<join>\\\n)|\\(?P<esc>.)|'(?P<one>[^']*)'|"(?P<two>(?:[^"\\]|\\.)*)"|(?P<end>[;&|\n]+)|(?P<gap>[ \t\r()`]+)|(?P<redirect>[0-9]*>+)|(?P<char>.)""", re.S)
HEREDOC = re.compile(r"""<<-?[ \t]*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*\n)(.*?)^[ \t]*\2[ \t]*$""", re.S | re.M)
def commands(text):
    """Each simple command as its words. A redirection is a word of its own, `>`."""
    text = HEREDOC.sub(lambda m: m.group(3), text)
    words, word, at = [], None, 0
    while at < len(text):
        if word is None and text[at] == "#":
            at = text.find("\n", at)
            if at < 0: break
        m = TOKEN.match(text, at)
        at, kind, value = m.end(), m.lastgroup, m.group(m.lastgroup)
        if kind == "join": continue
        if kind in ("end", "gap", "redirect"):
            if word is not None: words.append(word)
            word = None
            if kind == "redirect": words.append(">" if not m.group(0).startswith("2") else "2>")
            if kind == "end":
                if words: yield words
                words = []
        else: word = (word or "") + (re.sub(r'\\([\\"$`\n])', r"\1", value) if kind == "two" else value)
    if word is not None: words.append(word)
    if words: yield words

def spelled(word):
    """`word` as the shell spells it out: `{a,b}/x` is `a/x` and `b/x`."""
    m = re.search(r"(?<!\$)\{([^{}]*,[^{}]*)\}", word)
    return [w for part in m.group(1).split(",") for w in spelled(word[:m.start()] + part + word[m.end():])] if m else [word]

def looped(word, values):
    """`word` for each turn of the loops around it: `$p` of `for p in a b` is `a`, then `b`."""
    names = [n for n in re.findall(r"\$\{?(\w+)", word) if n in values]
    if not names: return [word]
    return [w for v in values[names[0]] for w in looped(re.sub(r"\$(?:\{%s\}|%s(?!\w))" % (names[0], names[0]), lambda _: v, word), {n: x for n, x in values.items() if n != names[0]})]

PRINTERS = {"cat", "head", "tail", "nl", "less", "more", "bat"}
stats = collections.Counter()
def printed(agent, command, cwd, at=None):
    """The skills whose SKILL.md a shell command prints."""
    out = set()
    if "SKILL.md" not in command: return out
    at, values = at or cwd, {}
    for words in commands(command):
        while words and (words[0] in ("do", "then", "else", "{", "!", "time") or re.match(r"[A-Za-z_]\w*=", words[0])): words = words[1:]
        if not words: continue
        tool = os.path.basename(words[0])
        if tool == "for" and len(words) > 3 and words[2] == "in":
            values[words[1]] = [v for w in words[3:] for v in spelled(w)]
            continue
        if tool == "cd" and len(words) > 1:
            at = os.path.normpath(os.path.join(at or "/", re.sub(r"^(~|\$HOME)(?=/|$)", lambda _: home, words[1])))
            continue
        if tool in ("bash", "sh", "zsh") and len(words) > 2 and re.fullmatch(r"-[a-z]*c", words[1]):
            out |= printed(agent, words[2], cwd, at)
            continue
        quiet = any(w in ("-n", "--quiet", "--silent") or re.fullmatch(r"-[nEr]*n[nEr]*", w) for w in words[1:])
        edits = any(w.startswith(("-i", "--in-place")) for w in words[1:])
        if not (tool in PRINTERS or tool == "sed" and quiet and not edits): continue
        if ">" in words: continue  # it writes to a file, and prints nothing
        for word in (w for word in words[1:] for one in spelled(word) for w in looped(one, values)):
            if word.endswith("SKILL.md"):
                if re.search(r"[$*?{\[]", word) and not re.match(r"\$HOME|\$\{HOME\}", word): stats["file paths with a variable or a pattern that no loop explains"] += 1
                name = skill_of(agent, word, cwd, at)
                if name: out.add(name)
    return out

LITERAL = re.compile(r"""//[^\n]*|/\*.*?\*/|"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`""", re.S)
def literals(script):
    """Every string a small JavaScript program holds."""
    for m in LITERAL.finditer(script):
        body = next((g for g in m.groups() if g is not None), None)
        if body is not None: yield re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), body, flags=re.S)

# ---- the logs
uses = {}  # (agent, skill, session, folder, kind) -> time of the last one, in milliseconds
def use(agent, skill, session, folder, kind, at):
    key = (agent, skill, session, folder, kind)
    uses[key] = max(uses.get(key, 0), at)

def ms(text): return round(datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)

def lines(path):
    """The records of a log. A last line that is still being written is not one yet."""
    with open(path, "rb") as file:
        for line in file:
            try: record = json.loads(line)
            except ValueError:
                if line.endswith(b"\n") and line.strip(): stats["lines that are not JSON"] += 1
                continue
            if isinstance(record, dict): yield record

def logs(folder):
    for root, _, files in os.walk(os.path.join(home, folder)):
        for name in files:
            if name.endswith(".jsonl"): yield os.path.join(root, name)

def items(content): return [i for i in content if isinstance(i, dict)] if isinstance(content, list) else []

started = {}
def start_of(path):
    if path not in started: started[path] = next((r["cwd"] for r in lines(path) if r.get("cwd")), "") if os.path.exists(path) else ""
    return started[path]

def claude():
    for path in logs(".claude/projects"):
        stats["Claude Code logs"] += 1
        # A helper's log lies in a folder named after its session's log. The session's project is the folder it was started in.
        folder = (start_of(path.partition("/subagents/")[0] + ".jsonl") if "/subagents/" in path else "") or start_of(path)
        typed, local = {}, set()
        for r in lines(path):
            if r.get("forkedFrom"): continue
            content = (r.get("message") or {}).get("content") if isinstance(r.get("message"), dict) else r.get("content")
            text = content.lstrip() if isinstance(content, str) else ""
            if text.startswith("<local-command-stdout>"): local.add(r.get("parentUuid"))
            if r.get("type") == "user" and not r.get("isMeta") and text.startswith(("<command-name>", "<command-message>")):
                name = re.search(r"<command-name>\s*/?(.*?)\s*</command-name>", text)
                if name and name.group(1): typed.setdefault(r.get("uuid") or object(), (name.group(1), r["sessionId"], ms(r["timestamp"])))
            if r.get("type") != "assistant": continue
            for i in items(content):
                if i.get("type") != "tool_use": continue
                given, cwd = i.get("input") or {}, r.get("cwd") or ""
                found = {("Called", given.get("skill"))} if i["name"] == "Skill" else set()
                if i["name"] == "Read": found = {("Read", skill_of("Claude Code", given.get("file_path") or "", cwd))}
                if i["name"] == "Bash": found = {("Read", s) for s in printed("Claude Code", given.get("command") or "", cwd)}
                for kind, skill in found:
                    if skill: use("Claude Code", skill, r["sessionId"], folder, kind, ms(r["timestamp"]))
        for uuid, (name, session, at) in typed.items():
            if uuid in local: stats["typed names that ran as a command of Claude Code"] += 1
            else: use("Claude Code", name, session, folder, "Typed", at)

def codex():
    for path in [*logs(".codex/sessions"), *logs(".codex/archived_sessions")]:
        stats["Codex logs"] += 1
        meta, number, first = None, -1, 0
        for r in lines(path):
            p = r.get("payload") if isinstance(r.get("payload"), dict) else {}
            if meta is None:
                if r.get("type") != "session_meta": break
                meta = p
                session, cwd = p.get("session_id") or p["id"], p.get("cwd") or ""
                first = (p.get("subagent_history_start_ordinal") or 0) if p.get("forked_from_id") else 0
            number = r["ordinal"] if "ordinal" in r else number + 1
            if number < first: continue
            found, item = set(), p.get("item") if isinstance(p.get("item"), dict) else {}
            if p.get("type") == "item_completed" and item.get("type") == "CommandExecution":
                command, where = item.get("command"), item.get("cwd") or ""
                where = urllib.parse.unquote(where[7:]) if where.startswith("file://") else where
                found = {("Read", s) for s in printed("Codex", command if isinstance(command, str) else command[-1], cwd, where)}
            elif p.get("type") == "custom_tool_call" and p.get("name") == "exec":
                found = {("Read", s) for text in literals(p.get("input") or "") for s in printed("Codex", text, cwd)}
            elif p.get("type") == "function_call":
                try: given = json.loads(p.get("arguments") or "")
                except ValueError: given = {}
                if not isinstance(given, dict): given = {}
                if p.get("namespace") == "skills" and p.get("name") == "read":
                    if not given.get("resource"): found = {("Called", re.sub(r"/SKILL\.md$", "", (given.get("package") or "").rstrip("/")).rpartition("/")[2])}
                elif p.get("name") in ("exec_command", "shell", "shell_command", "local_shell"):
                    command = given.get("cmd") or given.get("command") or ""
                    found = {("Read", s) for s in printed("Codex", command if isinstance(command, str) else command[-1], cwd, given.get("workdir"))}
            elif p.get("type") == "message" and p.get("role") == "user":
                found = {("Typed", m.group(1)) for i in items(p.get("content")) if (m := re.match(r"<skill>\n<name>([^\n]*?)</name>", i.get("text") or ""))}
            for kind, skill in found:
                if skill: use("Codex", skill, session, cwd, kind, ms(r["timestamp"]))

def pi():
    for path in logs(".pi/agent/sessions"):
        stats["pi logs"] += 1
        head = None
        for r in lines(path):
            if head is None: head = r
            if r.get("type") != "message": continue
            message = r.get("message") or {}
            content = message.get("content")
            found = set()
            if message.get("role") == "user":
                for text in [content] if isinstance(content, str) else [i.get("text") or "" for i in items(content)]:
                    if m := re.match(r'<skill name="([^"\n]+)"', text): found.add(("Typed", m.group(1)))
            for i in items(content) if message.get("role") == "assistant" else []:
                if i.get("type") != "toolCall": continue
                given = i.get("arguments") or {}
                if isinstance(given, str): given = json.loads(given)
                if i.get("name") == "read": found.add(("Read", skill_of("pi", given.get("path") or "", head["cwd"])))
                if i.get("name") == "bash": found |= {("Read", s) for s in printed("pi", given.get("command") or "", head["cwd"])}
            for kind, skill in found:
                if skill: use("pi", skill, head["id"], head["cwd"], kind, ms(r["timestamp"]))

def plain(path): return re.sub("[^A-Za-z0-9]+", "-", path).strip("-")
def folder_named(code, at="/"):
    """The folder Cursor wrote as `code`: it joins the words of a path with `-`."""
    try: names = sorted(os.listdir(at))
    except OSError: return ""
    for name in names:
        path = os.path.join(at, name)
        if not code.startswith(plain(path)) or os.path.islink(path) or not os.path.isdir(path): continue
        if code == plain(path): return path
        if code.startswith(plain(path) + "-") and (found := folder_named(code, path)): return found
    return ""

def cursor():
    for path in logs(".cursor/projects"):
        if "/agent-transcripts/" not in path: continue
        stats["Cursor logs"] += 1
        folder = folder_named(path.partition("/.cursor/projects/")[2].split("/")[0])
        at = os.stat(path).st_mtime_ns // 1000000
        for r in lines(path):
            for i in items((r.get("message") or {}).get("content")) if r.get("role") == "assistant" else []:
                if i.get("type") != "tool_use": continue
                given = i.get("input") or {}
                found = {skill_of("Cursor", given.get("path") or "", folder)} if i["name"] in ("Read", "ReadFile") else set()
                if i["name"] == "Shell": found = printed("Cursor", given.get("command") or "", folder)
                for skill in found - {None}: use("Cursor", skill, os.path.basename(os.path.dirname(path)), folder, "Read", at)

def opencode():
    base = os.path.join(home, ".local/share/opencode/opencode.db")
    if not os.path.exists(base): return
    db = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    above = {row[0]: (row[1], row[2]) for row in db.execute("select id, parent_id, directory from session_v2")}
    for id, kind, created, data in db.execute("select session_id, type, time_created, data from session_message where type in ('assistant', 'skill')"):
        if kind == "assistant" and '"skill"' not in data and "SKILL.md" not in data: continue
        folder, session, data = above[id][1], id, json.loads(data)
        while above.get(session, ("",))[0]: session = above[session][0]
        if kind == "skill": use("OpenCode", data.get("skill") or data.get("name"), session, folder, "Typed", created)
        for i in items(data.get("content")):
            state = i.get("state") or {}
            if i.get("type") != "tool" or state.get("status") != "completed": continue
            given = state.get("input") or {}
            if not isinstance(given, dict): continue
            found = {("Called", given.get("name") or given.get("id"))} if i["name"] == "skill" else set()
            if i["name"] == "read": found = {("Read", skill_of("OpenCode", given.get("filePath") or given.get("path") or "", folder))}
            if i["name"] in ("bash", "shell"): found = {("Read", s) for s in printed("OpenCode", given.get("command") or "", folder, given.get("workdir"))}
            for what, skill in found:
                if skill: use("OpenCode", skill, session, folder, what, created)

def one(count):
    count()
    return uses, stats
with multiprocessing.get_context("fork").Pool(3, maxtasksperchild=1) as pool:
    for found, numbers in pool.map(one, (claude, codex, pi, cursor, opencode), chunksize=1):
        uses.update(found); stats.update(numbers)

theirs = {}
for seen in index["seen"]:
    # A log that is gone keeps its uses in the record, and cannot be counted a second time.
    if not os.path.exists(seen["path"]): stats["uses kept from logs that are gone"] += len(seen["hits"]); continue
    for h in seen["hits"]:
        key = (seen["agent"], h["skill"], h["session"], h.get("folder", ""), h["kind"])
        theirs[key] = max(theirs.get(key, 0), h["at"] // 1000000)

def sessions(rows, *by):
    """Sessions with a use, for each value of the fields named."""
    at = {"agent": 0, "skill": 1, "folder": 3, "kind": 4}
    out = collections.defaultdict(set)
    for key in rows: out[tuple(key[at[b]] for b in by)].add((key[0], key[2]))
    return {k: len(v) for k, v in out.items()}

for name, n in sorted(stats.items()): print(f"{name}: {n}")
wrong = 0
print(f"{'':38} {'program':>8} {'Python':>8} {'differ':>8}")
for title, by in [("skills", ("agent", "skill")), ("skills by kind", ("agent", "skill", "kind")), ("projects", ("agent", "folder")), ("skills in each project", ("agent", "skill", "folder"))]:
    a, b = sessions(theirs, *by), sessions(uses, *by)
    differ = sum(a.get(k) != b.get(k) for k in {*a, *b})
    wrong += differ
    print(f"{title:38} {len(a):8} {len(b):8} {differ:8}")
for agent in AGENTS:
    a, b = ({k for k in rows if k[0] == agent} for rows in (theirs, uses))
    print(f"{agent + ': sessions x skills x kinds':38} {len(a):8} {len(b):8} {len(a ^ b):8}")
    wrong += len(a ^ b)
late = [k for k in theirs if k in uses and abs(theirs[k] - uses[k]) > 1]
print(f"{'uses with another time':38} {'':8} {'':8} {len(late):8}")
wrong += len(late)
if why:
    for key in sorted({*theirs} ^ {*uses}, key=str): print("program only" if key in theirs else "Python only ", key)
sys.exit(1 if wrong else 0)
