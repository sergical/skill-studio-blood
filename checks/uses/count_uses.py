"""Counts uses a second way and compares them with the program's own record, and with what it answers for a period, an agent and a repo.

Usage: count_uses.py HOME PROGRAM [--why]

HOME is a copy of a home folder with agents' logs, made by copy_logs.py: the program runs there and writes its record. This script was written from the logs' formats,
not from the program: it decodes every line, lists the skill folders on the disk to know what an agent can load, and runs a shell command's loops, variables
and `cd` as a shell does. It prints totals only, and exits with 1 when any number differs.
With --why it also prints each difference, which names private skills and folders.

One use is one session in which a skill was typed by the person, called by the agent, or read as a file.
"""
import collections, datetime, glob, io, json, multiprocessing, os, re, shlex, sqlite3, subprocess, sys, time, urllib.parse

home = os.path.realpath(sys.argv[1])
program = os.path.abspath(sys.argv[2])
why = "--why" in sys.argv
if home == os.path.realpath(os.path.expanduser("~")): sys.exit("give a copy of the home, not the home itself: the program writes its record there")
def answer(*args, at=home):
    """What the program answers in the folder `at`."""
    return json.loads(subprocess.run([program, "uses", *args, "--json"], cwd=at, env={"HOME": home, "PATH": "/usr/bin:/bin"}, capture_output=True, check=True).stdout)["data"]
answer()
index = json.load(open(max(glob.glob(home + "/.agents/skill-studio-blood/uses/*.json"), key=os.path.getmtime)))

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
# While a command is read, a quoted byte that would mean something without its quotes is kept as a character no command holds.
MEANT = "\\$~{},"
HIDE = {ord(c): 0xE000 + n for n, c in enumerate(MEANT)}
SHOW = {0xE000 + n: c for n, c in enumerate(MEANT)}
def quoted(text): return text.translate(HIDE)
def in_double(text):
    """What stands between double quotes: a `$` still names a variable there."""
    out = "".join(quoted(m.group(1) or m.group(3)) if not m.group(2) else m.group(2) for m in re.finditer(r'\\(["\\$`])|(\$\{\w+\}|\$\w+)|(.)', text.replace("\\\n", ""), re.S))
    return re.sub(r"\$(\w+)", r"${\1}", out)

TOKEN = re.compile(r"""(?P<join>\\\n)|\\(?P<esc>.)|'(?P<one>[^']*)'|"(?P<two>(?:[^"\\]|\\.)*)"|(?P<dup>[0-9]*[<>]&[0-9-]+)|(?P<text><<<)|(?P<here><<-?)
    |(?P<both>&>>?)|(?P<out>[01]?>[>|]?)|(?P<other>[2-9]>[>|]?)|(?P<read><)|(?P<var>\$\{?\w+\}?)|(?P<end>[;&|\n()`])|(?P<gap>[ \t\r]+)|(?P<char>.)""", re.S | re.X)
def commands(text):
    """Each simple command: its words, whether its output goes to a file, and what ended it."""
    words, word, at, into, hidden, ends = [], None, 0, None, False, []
    while at <= len(text):
        if at < len(text) and word is None and text[at] == "#":
            at = text.find("\n", at)
            if at < 0: at = len(text)
        m = TOKEN.match(text if at < len(text) else text + "\n", at)
        kind, value = m.lastgroup, m.group(m.lastgroup)
        # A digit that ends a word is no stream: `v1>x`.
        if word is not None and kind in ("out", "other", "dup") and value[0].isdigit():
            word += value[0]; at += 1
            continue
        at = m.end()
        if kind == "join": continue
        if kind in ("esc", "one"): word = (word or "") + quoted(value); continue
        if kind == "two": word = (word or "") + in_double(value); continue
        if kind == "var": word = (word or "") + "${" + value.strip("${}") + "}"; continue
        if kind == "char": word = (word or "") + value; continue
        if word is not None:
            if into == "here": ends.append(word)
            elif into in ("out", "both"): hidden = True
            elif into in (None, "read"): words.append(word)
            word = into = None
        if kind in ("out", "other", "both", "read", "here", "text"): into = kind
        if kind != "end": continue
        if words or value in "()": yield words, hidden, value
        words, hidden, into = [], False, None
        if value == "\n":
            for end in ends:
                if m := re.compile(r"^[ \t]*" + re.escape(end) + r"[ \t]*$\n?", re.M).search(text, at): at = m.end()
            ends = []

def words_of(word, known):
    """What the shell makes of one word: `{a,b}/x` is `a/x` and `b/x`, `${p}` is what `p` holds, and `~` is the home folder."""
    depth = 0
    for at, c in enumerate(word):
        if c != "{" or word[at - 1:at] == "$": continue
        depth, commas = 0, [at]
        for to in range(at, len(word)):
            depth += (word[to] == "{") - (word[to] == "}")
            if word[to] == "," and depth == 1: commas.append(to)
            if not depth: break
        if depth or len(commas) == 1: continue
        commas.append(to)
        return [w for a, b in zip(commas, commas[1:]) for w in words_of(word[:at] + word[a + 1:b] + word[to + 1:], known)]
    word = re.sub(r"^~(?=/|$)", lambda _: quoted(home), word)
    return [re.sub(r"\$\{(\w+)\}", lambda m: quoted(known.get(m.group(1), m.group(0))), word).translate(SHOW)]

PRINTERS = {"cat", "head", "tail", "nl", "less", "more", "bat"}
OPENS = {"for", "while", "until", "select"}
stats = collections.Counter()
def printed(agent, command, cwd, at=None):
    """The skills whose SKILL.md a shell command prints."""
    out = set()
    if "SKILL.md" not in command: return out
    all, known, state = list(commands(command)), {"HOME": home}, {"at": os.path.join(cwd or "", at or ""), "above": []}
    def lead(words):
        """The words before the command itself, such as `do`."""
        n = 0
        while n < len(words) and (words[n] in ("do", "then", "else", "elif", "if", "{", "!", "time", "while", "until") or re.match(r"[A-Za-z_]\w*=", words[n])): n += 1
        return n
    def opens(words): return sum(w in ("while", "until") for w in words[:lead(words)]) + (words[lead(words):][:1] in (["for"], ["select"]))
    def run(begin, end):
        n = begin
        while n < end:
            words, hidden, closed = all[n]
            first = lead(words)
            for w in words[:first]:
                if "=" in w: known[w.partition("=")[0]] = words_of(w.partition("=")[2], known)[0]
            rest = words[first:]
            if rest[:1] == ["for"]:
                depth, last = 1, n + 1
                while last < end:
                    depth += opens(all[last][0]) - (all[last][0][:1] == ["done"])
                    if not depth: break
                    last += 1
                for value in [v for w in rest[3:] for v in words_of(w, known)]:
                    known[rest[1]] = value
                    run(n + 1, last)
                n = last + 1
                continue
            simple([v for w in rest for v in words_of(w, known)], hidden)
            if closed == "(": state["above"].append(state["at"])
            if closed == ")" and state["above"]: state["at"] = state["above"].pop()
            n += 1
    def simple(words, hidden):
        if not words: return
        tool = os.path.basename(words[0])
        if tool == "cd" and len(words) > 1: state["at"] = os.path.normpath(os.path.join(state["at"], words[1]))
        elif tool in ("bash", "sh", "zsh") and len(words) > 2 and re.fullmatch(r"-[a-z]*c", words[1]): out.update(printed(agent, words[2], cwd, state["at"]))
        quiet = any(w in ("-n", "--quiet", "--silent") or re.fullmatch(r"-[nEr]*n[nEr]*", w) for w in words[1:])
        edits = any(w.startswith(("-i", "--in-place")) for w in words[1:])
        if hidden or not (tool in PRINTERS or tool == "sed" and quiet and not edits): return
        for word in words[1:]:
            if not word.endswith("SKILL.md"): continue
            if re.search(r"[$*?{\[]", word): stats["file paths with a variable or a pattern that nothing explains"] += 1
            name = skill_of(agent, os.path.join(state["at"], word), cwd)
            if name: out.add(name)
    run(0, len(all))
    return out

LITERAL = re.compile(r"""//[^\n]*|/\*.*?\*/|"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`""", re.S)
def script_commands(script):
    """The strings in a small JavaScript program that can be commands, each with the folder named beside it. Text it only prints, and patches, are none."""
    strings = [(m, re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), next(g for g in m.groups() if g is not None), flags=re.S))
               for m in LITERAL.finditer(script) if any(g is not None for g in m.groups())]
    bare = LITERAL.sub(lambda m: " " * len(m.group(0)), script)
    def call(at):
        """Where the innermost brackets around `at` open."""
        depth = 0
        for n in range(at - 1, -1, -1):
            if bare[n] in ")]}": depth += 1
            if bare[n] in "([{":
                if not depth: return n
                depth -= 1
    def given_to(m): return (re.search(r"(\w+)[\"']?\s*[:(]\s*$", script[max(0, m.start() - 80):m.start()]) or [None, ""])[1]
    for m, text in strings:
        if "SKILL.md" not in text or given_to(m) in ("text", "log", "notify", "workdir") or text.startswith("*** "): continue
        yield text, next((folder for w, folder in strings if given_to(w) == "workdir" and call(w.start()) == call(m.start())), "")

# ---- the logs
uses = {}  # (agent, skill, session, folder, kind) -> the times of the session's own calls, and those of copies in a fork, in milliseconds
def note(rows, key, at, copied): rows.setdefault(key, (set(), set()))[copied].add(at)
def times(rows, key):
    """When a use was. A copy in a fork has the time of the fork: only without the session's own calls does it count, the first one."""
    own, copies = rows[key]
    return own or {min(copies)}
def use(agent, skill, session, folder, kind, at, copied=False): note(uses, (agent, skill, session, folder, kind), at, copied)
began = {}  # agent -> when its log that did not change for longest was changed last, and the first time in it
def log_read(agent, path, first=None):
    """Agents delete the logs that did not change for longest: from the start of the oldest one left on, all uses are known."""
    if first: began[agent] = min(began.get(agent, (10**18, 0)), (os.stat(path).st_mtime_ns // 1000000, first))
def first_time(path): return next((ms(m.group(1).decode()) for line in open(path, "rb") if (m := re.search(rb'"timestamp":"([^"]+)"', line))), None) if path.endswith(".jsonl") else next((ms(r["timestamp"]) for r in lines(path) if r.get("timestamp")), None)

def ms(text): return round(datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)

def lines(path):
    """The records of a log. A last line that is still being written is not one yet."""
    with open(path, "rb") if path.endswith(".jsonl") else io.BytesIO(subprocess.run(["zstd", "-dc", path], capture_output=True, check=True).stdout) as file:
        for line in file:
            try: record = json.loads(line)
            except ValueError:
                if line.endswith(b"\n") and line.strip(): stats["lines that are not JSON"] += 1
                continue
            if isinstance(record, dict): yield record

def logs(folder, *endings):
    for root, _, files in os.walk(os.path.join(home, folder)):
        for name in files:
            if name.endswith((".jsonl", *endings)): yield os.path.join(root, name)

def items(content): return [i for i in content if isinstance(i, dict)] if isinstance(content, list) else []

started = {}
def start_of(path):
    if path not in started: started[path] = next((r["cwd"] for r in lines(path) if r.get("cwd")), "") if os.path.exists(path) else ""
    return started[path]

def claude():
    for path in logs(".claude/projects"):
        stats["Claude Code logs"] += 1
        log_read("Claude Code", path, first_time(path))
        # A helper's log lies in a folder named after its session's log. The session's project is the folder it was started in.
        folder = (start_of(path.partition("/subagents/")[0] + ".jsonl") if "/subagents/" in path else "") or start_of(path)
        typed, local, loaded = {}, set(), set()
        for r in lines(path):
            if r.get("forkedFrom"): continue
            content = (r.get("message") or {}).get("content") if isinstance(r.get("message"), dict) else r.get("content")
            text = content.lstrip() if isinstance(content, str) else ""
            ran = r["commandRun"].get("command") if isinstance(r.get("commandRun"), dict) else None
            if text.startswith("<local-command-stdout>") or r.get("subtype") == "local_command" and isinstance(ran, str) and ran: local.add(r.get("parentUuid"))
            if r.get("isMeta") and "".join([text, *(i.get("text") or "" for i in items(content))]).startswith("Base directory for this skill:"): loaded.add(r.get("parentUuid"))
            if r.get("type") == "user" and not r.get("isMeta") and text.startswith(("<command-name>", "<command-message>")):
                name = re.search(r"<command-name>\s*/?(.*?)\s*</command-name>", text)
                if name and name.group(1): typed.setdefault(r.get("uuid") or object(), (name.group(1), r["sessionId"], ms(r["timestamp"]), r.get("cwd") or ""))
            if r.get("type") != "assistant": continue
            for i in items(content):
                if i.get("type") != "tool_use": continue
                given, cwd = i.get("input") or {}, r.get("cwd") or ""
                found = {("Called", given.get("skill"))} if i["name"] == "Skill" else set()
                if i["name"] == "Read": found = {("Read", skill_of("Claude Code", given.get("file_path") or "", cwd))}
                if i["name"] == "Bash": found = {("Read", s) for s in printed("Claude Code", given.get("command") or "", cwd)}
                for kind, skill in found:
                    if skill: use("Claude Code", skill, r["sessionId"], folder, kind, ms(r["timestamp"]))
        for uuid, (name, session, at, cwd) in typed.items():
            if uuid in local: stats["typed names that ran as a command of Claude Code"] += 1
            # A name is a skill when the log says one was loaded, or when one lies where the session ran.
            elif uuid in loaded or any(os.path.isfile(f"{root}/{name}/SKILL.md") for root in folders("Claude Code", cwd)): use("Claude Code", name, session, folder, "Typed", at)

def as_text(command):
    """A command as one text: Codex writes a text, or a list of the program and what it is given."""
    return command if isinstance(command, str) else shlex.join(command)

def codex():
    for path in [*logs(".codex/sessions", ".jsonl.zst"), *logs(".codex/archived_sessions", ".jsonl.zst")]:
        stats["Codex logs"] += 1
        log_read("Codex", path, first_time(path))
        meta, first = None, 0
        for number, r in enumerate(lines(path)):
            p = r.get("payload") if isinstance(r.get("payload"), dict) else {}
            if meta is None:
                if r.get("type") != "session_meta": break
                meta = p
                own = session, cwd = p.get("session_id") or p["id"], p.get("cwd") or ""
                # A fork begins with the lines of the session it came from, up to the line with this number. What they show was done there.
                first = (p.get("subagent_history_start_ordinal") or 0) if p.get("forked_from_id") else 0
                if first: session = p["forked_from_id"]
            elif number == 1 and first and r.get("type") == "session_meta":
                session, cwd = p.get("session_id") or p["id"], p.get("cwd") or ""
            if first and r.get("ordinal", number) >= first: (session, cwd), first = own, 0
            found, item = set(), p.get("item") if isinstance(p.get("item"), dict) else {}
            if p.get("type") == "item_completed" and item.get("type") == "CommandExecution":
                command, where = item.get("command"), item.get("cwd") or ""
                where = urllib.parse.unquote(where[7:]) if where.startswith("file://") else where
                found = {("Read", s) for s in printed("Codex", as_text(command), cwd, where)}
            elif p.get("type") == "custom_tool_call" and p.get("name") == "exec":
                found = {("Read", s) for text, where in script_commands(p.get("input") or "") for s in printed("Codex", text, cwd, where)}
            elif p.get("type") == "function_call":
                try: given = json.loads(p.get("arguments") or "")
                except ValueError: given = {}
                if not isinstance(given, dict): given = {}
                if p.get("namespace") == "skills" and p.get("name") == "read":
                    if not given.get("resource"): found = {("Called", re.sub(r"/SKILL\.md$", "", (given.get("package") or "").rstrip("/")).rpartition("/")[2])}
                elif p.get("name") in ("exec_command", "shell", "shell_command", "local_shell"):
                    command = given.get("cmd") or given.get("command") or ""
                    found = {("Read", s) for s in printed("Codex", as_text(command), cwd, given.get("workdir"))}
            elif p.get("type") == "message" and p.get("role") == "user":
                found = {("Typed", m.group(1)) for i in items(p.get("content")) if (m := re.match(r"<skill>\n<name>([^\n]*?)</name>", i.get("text") or ""))}
            for kind, skill in found:
                if skill: use("Codex", skill, session, cwd, kind, ms(r["timestamp"]), copied=first > 0)

def pi():
    for path in logs(".pi/agent/sessions"):
        stats["pi logs"] += 1
        log_read("pi", path, first_time(path))
        head = None
        for r in lines(path):
            if head is None:
                if r.get("type") != "session": break
                head = r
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

def cursor_projects():
    """The folders that Cursor wrote down as opened, by the name it gives a project's logs."""
    out = collections.defaultdict(set)
    for app in ("Library/Application Support/Cursor", ".config/Cursor"):
        for file in glob.glob(f"{home}/{app}/User/workspaceStorage/*/workspace.json"):
            address = urllib.parse.urlparse(json.load(open(file)).get("folder") or "")
            if address.scheme == "file": out[plain(urllib.parse.unquote(address.path))].add(urllib.parse.unquote(address.path))
    return out

def cursor_terminal(project):
    """The project's folder as the terminals in it say. A terminal can be in a folder below it."""
    for file in sorted(glob.glob(f"{home}/.cursor/projects/{project}/terminals/*")):
        for at in re.findall(r'^cwd: "(/[^"\n]*)"', open(file, errors="replace").read(), re.M)[:1]:
            for n in range(at.count("/"), 0, -1):
                above = "/".join(at.split("/")[:n + 1])
                if plain(above) == plain(project): return above

def cursor():
    opened = cursor_projects()
    for path in logs(".cursor/projects"):
        if "/agent-transcripts/" not in path: continue
        stats["Cursor logs"] += 1
        project, _, session = path.partition("/.cursor/projects/")[2].partition("/agent-transcripts/")
        project, session = project.split("/")[0], session.split("/")[0].removesuffix(".jsonl")
        folder = [*opened[plain(project)]][0] if len(opened[plain(project)]) == 1 else cursor_terminal(project) or folder_named(plain(project))
        at = os.stat(path).st_mtime_ns // 1000000
        # It writes no times.
        if os.path.getsize(path): log_read("Cursor", path, at)
        for r in lines(path):
            for i in items((r.get("message") or {}).get("content")) if r.get("role") == "assistant" else []:
                if i.get("type") != "tool_use": continue
                given = i.get("input") or {}
                found = {skill_of("Cursor", given.get("path") or "", folder)} if i["name"] in ("Read", "ReadFile") else set()
                if i["name"] == "Shell": found = printed("Cursor", given.get("command") or "", folder, given.get("working_directory"))
                for skill in found - {None}: use("Cursor", skill, session, folder, "Read", at)

def opencode():
    base = os.path.join(home, ".local/share/opencode/opencode.db")
    if not os.path.exists(base): return
    # Without the two files its writer keeps beside it, SQLite would make them to read it, unless told that nobody writes.
    live = os.path.exists(base + "-wal") and os.path.exists(base + "-shm")
    db = sqlite3.connect(f"file:{urllib.parse.quote(base)}?" + ("mode=ro" if live else "immutable=1"), uri=True)
    above = {row[0]: (row[1], row[2]) for row in db.execute("select id, parent_id, directory from session_v2")}
    start = db.execute("select min(time_created) from session_v2 where time_created > 0").fetchone()[0]
    if start: began["OpenCode"] = (0, start)
    rows = "select session_id, type, time_created, data from session_message where type in ('assistant', 'skill')"
    # Since 2.6.7 each part of a message is a row of its own.
    if db.execute("select 1 from sqlite_master where name = 'session_part'").fetchone(): rows += " union all select session_id, type, time_created, data from session_part where type = 'tool'"
    for id, kind, created, data in db.execute(rows):
        if kind != "skill" and '"skill"' not in data and "SKILL.md" not in data: continue
        folder, session, data = above[id][1], id, json.loads(data)
        while above.get(session, ("",))[0]: session = above[session][0]
        if kind == "skill": use("OpenCode", data.get("skill") or data.get("name"), session, folder, "Typed", created)
        for i in [{**data, "type": "tool"}] if kind == "tool" else items(data.get("content")):
            state = i.get("state") or {}
            if i.get("type") != "tool" or state.get("status") != "completed": continue
            given = state.get("input") or {}
            if not isinstance(given, dict): continue
            found = {("Called", given.get("name") or given.get("id"))} if i["name"] == "skill" else set()
            if i["name"] == "read": found = {("Read", skill_of("OpenCode", given.get("filePath") or given.get("path") or "", folder))}
            if i["name"] in ("bash", "shell"): found = {("Read", s) for s in printed("OpenCode", given.get("command") or "", folder, given.get("workdir"))}
            for what, skill in found:
                if skill: use("OpenCode", skill, session, folder, what, (i.get("time") or {}).get("created") or created)

def one(count):
    count()
    return uses, stats, began
with multiprocessing.get_context("fork").Pool(3, maxtasksperchild=1) as pool:
    for found, numbers, starts in pool.map(one, (claude, codex, pi, cursor, opencode), chunksize=1):
        uses.update(found); stats.update(numbers); began.update(starts)

theirs = {}
for seen in index["seen"]:
    # A log that is gone keeps its uses in the record, and cannot be counted a second time.
    if not os.path.exists(seen["path"]): stats["uses kept from logs that are gone"] += len(seen["hits"]); continue
    for h in seen["hits"]:
        key = (seen["agent"], h["skill"], h["session"], h.get("folder", ""), h["kind"])
        note(theirs, key, h["at"] // 1000000, h["copied"])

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
# A time can be off by a millisecond, because one side rounds and the other cuts.
late = [k for k in theirs if k in uses and abs(max(times(theirs, k)) - max(times(uses, k))) > 1]
print(f"{'uses with another last time':38} {'':8} {'':8} {len(late):8}")
wrong += len(late)

# ---- a period, an agent, a repo
def main_folder(folder):
    """The main folder of a folder's repo. In a worktree `.git` is a file that names the folder `worktrees/<name>` inside the main repo's `.git`."""
    while folder not in ("/", ""):
        git = folder + "/.git"
        if os.path.isdir(git): return folder
        if os.path.isfile(git):
            main = re.match(r"gitdir:\s*(.+?)(?:/\.git)?/worktrees/[^/\n]+\s*$", open(git).read())
            return os.path.normpath(os.path.join(folder, main.group(1))) if main else folder
        folder = os.path.dirname(folder)
    return ""

def header_name(folder):
    head = re.match(r"---\n(.*?)\n---", open(folder + "/SKILL.md", errors="replace").read(), re.S)
    m = head and re.search(r"^name:[ \t]*(.+?)[ \t]*$", head.group(1), re.M)
    return m.group(1).strip("\"'") if m else os.path.basename(os.path.realpath(folder))

def names_from(at):
    """The names skills go by for each agent in the folder `at`, with the one in the skill's header."""
    out, all_names = {}, {}
    for agent in AGENTS:
        for root in folders(agent, at):
            for path, name in skills_below(root, AGENTS[agent]["deep"]):
                try: header = header_name(path)
                except OSError: continue
                for own in (header, name, os.path.basename(os.path.realpath(path))): out.setdefault((agent, own), header)
                all_names.setdefault(header, header)
    return out, all_names

TEMPORARY = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")
def rows_for(at, first=None, last=None, agent=None, repo=None):
    """Sessions by skill, and one row for each skill, session and local day."""
    called, known = names_from(at)
    found = {}
    for (who, skill, session, folder, kind) in uses:
        if agent and who != agent or folder.startswith(TEMPORARY) and not folder.startswith(home + "/"): continue
        if repo and main_folder(folder) != repo and not (not main_folder(folder) and folder.startswith(repo + "/")): continue
        name = called.get((who, skill)) or known.get(skill) or skill
        note_all = found.setdefault((who, name, session), (collections.defaultdict(set), collections.defaultdict(set)))
        own, copies = uses[who, skill, session, folder, kind]
        for n, some in enumerate((own, copies)):
            for t in some: note_all[n][t].add(kind)
    days = collections.defaultdict(set)
    for (who, name, session), (own, copies) in found.items():
        if not own: own = {min(copies): set().union(*copies.values())}
        for t, kinds in own.items():
            day = datetime.datetime.fromtimestamp(t / 1000).date()
            if (first is None or day >= first) and day <= (last or today): days[who, name, session, day.isoformat()] |= {k.lower() for k in kinds}
    totals = collections.defaultdict(lambda: collections.defaultdict(set))
    for (who, name, session, _), kinds in days.items():
        for k in {"sessions"} | kinds: totals[name][k].add((who, session))
    return {n: tuple(len(t[k]) for k in ("sessions", "typed", "called", "read")) for n, t in totals.items()}, dict(days)

names = {"claude": "Claude Code", "codex": "Codex", "opencode": "OpenCode", "pi": "pi", "cursor": "Cursor"}
today = datetime.date.today()
def ago(days): return today - datetime.timedelta(days=days)
places = collections.Counter(main_folder(k[3]) for k in uses if max(times(uses, k)) >= (time.time() - 30 * 86400) * 1000 and (k[3].startswith(home + "/") or not k[3].startswith(TEMPORARY)))
repo = next(r for r, _ in places.most_common() if r and os.path.isdir(r))
print(f"{'':38} {'program':>8} {'Python':>8} {'differ':>8}")
for title, args, given, at in [
    ("7 days", ["--days", "7"], dict(first=ago(6)), home), ("30 days", [], dict(first=ago(29)), home), ("all known time", ["--days", "all"], {}, home),
    ("30 days, Codex", ["--agent", "codex"], dict(first=ago(29), agent="Codex"), home), ("30 days, Claude Code", ["--agent", "claude"], dict(first=ago(29), agent="Claude Code"), home),
    ("30 days, one repo", ["--here"], dict(first=ago(29), repo=repo), repo), ("7 days, one repo, Codex", ["--here", "--days", "7", "--agent", "codex"], dict(first=ago(6), repo=repo, agent="Codex"), repo),
    ("a week in between", ["--since", str(ago(20)), "--until", str(ago(14))], dict(first=ago(20), last=ago(14)), home), ("one day", ["--since", str(ago(10)), "--until", str(ago(10))], dict(first=ago(10), last=ago(10)), home)]:
    said = answer(*args, at=at)
    a = {s["name"]: tuple(s["used"][k] for k in ("sessions", "typed", "called", "read")) for s in said["skills"] if s["used"] and s["used"]["sessions"]}
    a_days = {(names[u["agent"]], u["skill"], u["session"], u["at"][:10]): set(u["kinds"]) for u in said["uses"]}
    b, b_days = rows_for(at, **given)
    for what, x, y in (("skills", a, b), ("sessions x skills x days", a_days, b_days)):
        differ = [k for k in {*x, *y} if x.get(k) != y.get(k)]
        wrong += len(differ)
        print(f"{title + ': ' + what:38} {len(x):8} {len(y):8} {len(differ):8}")
        if why:
            for k in differ: print("   ", k, "program", x.get(k), "Python", y.get(k))
for g in answer()["agents"]:
    since = datetime.datetime.fromtimestamp(began[names[g["id"]]][1] / 1000).date().isoformat() if g["id"] in names and names[g["id"]] in began else None
    wrong += g["since"] != since
    print(f"known since, {g['name']:25} {g['since'] or 'no':>10} {since or 'no':>10}")
if why:
    for key in sorted({*theirs} ^ {*uses}, key=str): print("program only" if key in theirs else "Python only ", key)
sys.exit(1 if wrong else 0)
