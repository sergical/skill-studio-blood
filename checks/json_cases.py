"""Asks the built program for its answers as JSON and holds each one against docs/json.md.

Usage: json_cases.py PROGRAM [HOME]. It works in temporary homes. HOME is a copy of a real home, never the real one: every command runs there too, and `set` is undone.
Beside each check stands what to change in the program when it fails.
"""
import concurrent.futures, contextlib, fcntl, hashlib, itertools, json, os, random, re, shlex, shutil, signal, subprocess, sys, tempfile, time, tomllib
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
EXIT = {"Done": 0, "Failed": 1, "WrongUse": 2, "Busy": 3, "Partial": 4}
WRITES = {"set", "add", "new", "apply", "undo", "redo", "update", "remove", "fix"}
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:600])


def run(home, *args, path="/usr/bin:/bin", given="", more={}, umask=-1):
    return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": path, **more}, input=given, capture_output=True, text=True, timeout=120, umask=umask)


def program(at, home, *args): return subprocess.run([PROGRAM, *args, "--json"], cwd=at, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=120)


def broken(command, ran):
    """What is wrong with the frame of an answer, or nothing. When this fails: package `answer`, or the command that says one thing and exits with another."""
    try: a = json.loads(ran.stdout)
    except ValueError as x: return f"not one JSON document: {x}: {ran.stdout[:200]}"
    fields = ["form", "command", "end", "said", "next", "undo", "data"]
    if "shared_settings" in a:
        if not a["shared_settings"] or any(not Path(s["path"]).is_absolute() or s["tracked"] not in (True, None) for s in a["shared_settings"]): return "invalid shared_settings"
        fields.insert(0, "shared_settings")
        if a["end"] == "Failed" and a.get("error") == "shared_settings": fields.insert(1, "error")
    if "confirm" in a:
        if command not in ("add", "fix", "update", "own", "remove") or "--preview" not in ran.args or a["undo"] or a["confirm"][0] != command or a["confirm"][-2:-1] != ["--as-previewed"]: return f"confirm {a['confirm']}"
        fields.insert(-1, "confirm")
    if list(a) != fields: return f"fields {list(a)}"
    if (a["form"], a["command"], EXIT[a["end"]]) != (1, command, ran.returncode): return f"{a['form']} {a['command']} {a['end']} with exit {ran.returncode}"
    if ran.stderr or not a["said"].strip(): return f"said {a['said']!r}, stderr {ran.stderr!r}"
    # An answer that holds something may be without `data` only when its command changes skills. One that holds nothing has neither `data` nor `undo`.
    holds = a["end"] in ("Done", "Partial")
    if (holds and a["data"] is None and command not in WRITES) or (not holds and (a["data"], a["undo"]) != (None, None)): return f"{a['end']} with data {str(a['data'])[:80]}"
    if any(set(n) != {"say", "args"} for n in a["next"]): return f"next {a['next']}"
    if a["undo"] is not None and {"say": "Take it back", "args": ["undo", a["undo"]]} not in a["next"] or a["undo"] == "": return f"undo {a['undo']} and next {a['next']}"
    for s in (a["data"] or {}).get("skills", []) if isinstance(a["data"], dict) and command in WRITES | {"list", "show"} else []:
        # A copy has faults exactly when an agent refuses it for its header, and `fix` says either that it mends them or why not.
        if s["header"] and (not s["header"]["faults"] or any(not next(e["refuses"] for e in s["each"] if e["agent"] == g) for x in s["header"]["faults"] for g in x["agents"]) or s["header"]["can_fix"] != (s["header"]["why"] is None)): return f"header {s['header']}"
    if command in WRITES and a["data"]:
        d = a["data"]
        # `offered` is there only when `add` previews a folder, and never once it is added.
        if list(d) != ["agents", "skills", "gone", "plugins", "left"] + (["offered"] if command == "add" and a["undo"] is None and "offered" in d else []): return f"data has {list(d)}"
        for s in d["skills"]:
            if [e["agent"] for e in s["each"]] != [g["id"] for g in d["agents"]] or any(e["loads"] != (e["state"] is not None) and not (e["loads"] and e["why"]) for e in s["each"]): return f"rows of {s['each']}"
        if (a["end"] == "Partial") != bool(d["left"]): return f"{a['end']} with left {d['left']}"
    return ""


def ask(home, *args, **more):
    ran = run(home, *args, "--json", **more)
    why = broken("help" if "--help" in args else args[0], ran)
    if why: case(f"{' '.join(args[:3])}: the frame", False, why)
    return json.loads(ran.stdout) if not why else {"end": "", "undo": "", "data": {"skills": [], "left": []}, "said": why, "next": []}


TWO = (".claude", ".codex")
# Grok Build is its program for the terminal alone here, which can have one skill off by itself. Where its desktop app is there too, a case adds APP.
AGENTS, APP = (*TWO, ".config/opencode", ".pi/agent", ".grok"), ".cursor"


def new_home(names=("pdf", "notes"), agents=AGENTS):
    """A home with these skills, and the folder of each of `agents`: one whose folder is not there does not count."""
    home = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    for name in names:
        folder = home / ".agents/skills" / name; folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n")
    for agent in agents: (home / agent).mkdir(parents=True)
    (home / ".claude/skills").symlink_to("../.agents/skills")
    return home


def files(home, tight=False):
    """The skills and settings of a home, without what the program keeps for itself. `tight` passes over two things an undo leaves in JSON: the blanks after a comma or inside a bracket, since an entry that comes after
    another one gets a line of its own and keeps it, and an empty object or list that a change made, also when it is all a file holds. How a person spaced an entry counts."""
    def bare(text):
        text = re.sub(r"(?<=[\[{,])\s+|\s+(?=[\]}])", "", text)
        while (less := re.sub(r',(?=[\]}])', "", re.sub(r'"[^"]*":\s*(\{\}|\[\]),?', "", text))) != text: text = less
        return text.strip()
    found = {}
    for path in sorted(home.rglob("*")):
        name = str(path.relative_to(home))
        if path.is_file() and "skill-studio-blood" not in name and not name.startswith("slow"): found[name] = hashlib.sha256(bare(path.read_text()).encode() if tight and name.endswith(".json") else path.read_bytes()).hexdigest()
    return {name: is_now for name, is_now in found.items() if not tight or is_now != hashlib.sha256(b"{}").hexdigest()}


def every_command(home, skill, file):
    looks = [["look"], ["advice"], ["list"], ["list", "--not-used"], ["show", skill], ["show", skill, "--diff"], ["sources"], ["history"], ["hashes"], ["paths", str(file)], ["help"], ["set", "--help"], ["version"], ["set", skill, "off", "--preview"], ["update", "none@here"], ["remove", "none@here"]]
    with concurrent.futures.ThreadPoolExecutor(4) as pool: list(pool.map(lambda args: ask(home, *args), looks))
    ask(home, "uses")
    was = files(home) if home.parent == Path(BASE) else None
    done = ask(home, "set", skill, "off")
    back = ask(home, "undo", done["undo"] or "none")
    again, last = ask(home, "redo"), ask(home, "undo")
    ends = [a["end"] for a in (done, back, again, last)]
    # When this fails: the ID in `undo`, or `undo ID`.
    case("set, undo ID, redo and undo each say Done, and all is as before", ends == ["Done"] * 4 and (was is None or files(home) == was), [ends, done["said"][:200], back["said"][:200]])


@contextlib.contextmanager
def closed(*paths):
    """Takes every right to `paths` away, and gives them back."""
    bits = [(path, path.stat().st_mode) for path in paths]
    for path in paths: path.chmod(0)
    try: yield
    finally:
        for path, mode in bits: path.chmod(mode)


def stands(home, name):
    """How each agent stands to the copies of `name`, without what could not be read."""
    return [(s["path"], [(e["agent"], e["loads"], e["state"]) for e in s["each"]]) for s in ask(home, "show", name)["data"]["skills"]]


def refused(home, path, *args):
    """Whether a command that writes says No because of `path`."""
    a = ask(home, *args)
    return a["end"] == "Failed" and f"{str(path).replace(str(home), '~')} cannot be read" in a["said"]


def what_cannot_be_read():
    # Codex's own folder of skills is closed, a link of Claude Code's leads to nothing, and another one into a closed folder. pi and Codex do not look where Claude Code does.
    home = new_home(); own = home / ".claude/skills"; own.unlink(); own.mkdir()
    for name in ("pdf", "notes"): (own / name).symlink_to(f"../../.agents/skills/{name}")
    team = home / "Documents/team"; team.mkdir(parents=True); (team / "SKILL.md").write_text("---\nname: team\ndescription: About team.\n---\nUse team.\n")
    (own / "team").symlink_to(team); (own / "gone").symlink_to("../../nowhere"); (home / ".codex/skills").mkdir()
    was, before = {name: stands(home, name) for name in ("pdf", "notes")}, files(home)
    with closed(home / "Documents", home / ".codex/skills"):
        shown = ask(home, "show", "pdf")
        # When these fail: `scan.follow`, `scan.settle`, or `answer.unread`.
        case("a closed folder and a link into one are each named, with the agents they count for, and a dead link is not among them", [(u["path"], u["agents"], u["privacy"], bool(u["why"])) for u in shown["data"]["unread"]] == [(str(team), ["claude", "opencode", "grok"], False, True), (str(home / ".codex/skills"), ["codex"], False, True)] and not shown["next"], [shown["data"], shown["next"]])
        case("every other skill is there, with the state it had", {name: stands(home, name) for name in was} == was, was)
        # When this fails: `summary` in the package `app`.
        text = run(home, "look").stdout
        case("look calls only the link to nothing dead, and says that the answer is not whole", "gone, it is a link to nothing" in text and "team, it is" not in text and "not the whole answer" in text and "~/Documents/team" in text and "~/.codex/skills" in text, text)
        # When this fails: `missing` in the package `app`.
        said = [ask(home, "show", "team")["said"], ask(home, "show", "elsewhere")["said"]]
        case("show never says that there is no such skill", "team is there, but it cannot be read" in said[0] and all("There is no" not in x and "~/Documents/team" in x for x in said), said)
        # When these fail: `Unread.bars`, `change.touched`, or the command that does not ask `barred`.
        case("what depends on a closed folder is refused, and names it", all([refused(home, home / ".codex/skills", "set", "pdf", "off"), refused(home, home / ".codex/skills", "set", "pdf", "off", "--agent", "codex"), refused(home, team, "set", "pdf", "off", "--agent", "claude"), refused(home, team, "apply"), refused(home, team, "remove", str(own / "team"))]) and (own / "team").is_symlink(), ask(home, "set", "pdf", "off")["said"])
        ends = [ask(home, *args)["end"] for args in (["set", "pdf", "off", "--agent", "pi"], ["undo"])]
        case("pi, which looks in neither folder, can still be set, and that undone", ends == ["Done", "Done"], ends)
    case("and all bytes are as before", files(home) == before)

    # Codex's settings and Claude Code's logs are closed.
    home = new_home(); (home / ".codex/config.toml").write_text('model = "x"\n'); (home / ".claude/projects").mkdir()
    with closed(home / ".codex/config.toml", home / ".claude/projects"):
        shown = ask(home, "show", "pdf")["data"]; row = next(e for e in shown["skills"][0]["each"] if e["agent"] == "codex")
        # When this fails: `Rule.Unknown` in `view`, or `stand` in `answer`.
        case("with its settings closed it is not known how Codex stands to a skill, and why is said", (row["loads"], row["state"]) == (True, None) and "~/.codex/config.toml" in row["why"] and [u["agents"] for u in shown["unread"]] == [["codex"]], shown)
        case("only what asks something of Codex is refused; closed logs stop nothing", refused(home, home / ".codex/config.toml", "set", "pdf", "off") and refused(home, home / ".codex/config.toml", "set", "pdf", "off", "--agent", "codex") and ask(home, "set", "pdf", "off", "--agent", "claude")["end"] == "Done", shown)
        # When this fails: `uses.items`, or `count_uses` in the package `app`.
        lost = ask(home, "uses")["data"]["unread"]
        case("uses names the logs it may not read", (str(home / ".claude/projects"), ["claude"]) in [(u["path"], u["agents"]) for u in lost], lost)

    # One SKILL.md is closed. When this fails: `scan.read_dir`.
    home = new_home(); file = home / ".agents/skills/notes/SKILL.md"; was = stands(home, "pdf")
    with closed(file):
        said = ask(home, "show", "notes")["said"]
        case("a closed SKILL.md is named, the other skill stays, and no set goes past it", "notes is there, but it cannot be read" in said and "~/.agents/skills/notes/SKILL.md" in said and stands(home, "pdf") == was and refused(home, file, "set", "pdf", "off"), said)
    case("once it is open again, set works", ask(home, "set", "pdf", "off")["end"] == "Done")

    # The choices file is closed after a change that wrote it: taking back only the rest would leave a choice that the next `apply` makes true again.
    # When these fail: `change.shut`, or `again` and `change.end`, which ask it.
    home = new_home(); wants = home / ".agents/wants.toml"; root = home / ".agents/skill-studio-blood/changes"; wants.write_text('[skills]\nnotes = "auto"\n')
    made = ask(home, "set", "pdf", "off", "--agent", "pi")["undo"]; was = files(home)
    with closed(wants): no = refused(home, wants, "undo")
    case("undo is refused while the choices file it has to change is closed", no and files(home) == was)
    ask(home, "undo"); back = files(home)
    with closed(wants): no = refused(home, wants, "redo")
    case("and so is redo", no and files(home) == back)
    # As a run leaves it that was killed after its last edit.
    made = ask(home, "set", "pdf", "off", "--agent", "pi")["undo"]; was = files(home); (root / made).rename(root / f"{made}.making")
    last = max((root / f"{made}.making").glob("turn.*.kept"), key=lambda f: int(f.name.split(".")[1])); last.rename(last.with_suffix(""))
    with closed(wants): said = ask(home, "set", "notes", "off", "--agent", "codex")["said"]
    case("an unfinished change is not settled past a closed file of its own, and stays open", "~/.agents/wants.toml cannot be read".replace("~", str(home)) in said and (root / f"{made}.making").exists() and files(home) == was, said)
    ask(home, "undo")
    case("once the file is open the next command settles it", not (root / f"{made}.making").exists() and files(home) == back, sorted(p.name for p in root.iterdir()))

    # The file beside one skill is closed. When this fails: `Unread.bars`, or its caller.
    home = new_home(); side = home / ".agents/skills/notes/agents/openai.yaml"; side.parent.mkdir(); side.write_text("policy:\n  allow_implicit_invocation: true\n")
    with closed(side):
        ends = [ask(home, *args)["end"] for args in (["set", "pdf", "off", "--agent", "pi"], ["undo"], ["redo"])]
        case("a closed agents/openai.yaml stops what Codex would read, by any name, and nothing about pi alone", ends == ["Done"] * 3 and all(refused(home, side, "set", name, "off") for name in ("pdf", "notes")), ends)

    # Claude Code's own list names a skill of a plugin, which lies in no folder of skills. When these fail: `show`, or `missing` in the package `app`.
    home = new_home(); logs = home / ".claude/projects" / re.sub("[^A-Za-z0-9]", "-", str(home)); logs.mkdir(parents=True); (home / ".codex/skills").mkdir()
    LISTED = {"type": "attachment", "timestamp": "2026-12-01T10:00:00.000Z", "cwd": str(home), "version": "2.1.354", "attachment": {"type": "skill_listing", "isInitial": True, "names": ["sample:alpha"], "content": "- sample:alpha: About alpha."}}
    (logs / "s1.jsonl").write_text(json.dumps(LISTED, separators=(",", ":")) + "\n")
    with closed(home / ".codex/skills"): shown = ask(home, "show", "sample:alpha")
    case("a plugin's skill is shown from the list while another folder is closed", shown["end"] == "Done" and "Claude Code: known from its list alone" in shown["said"] and "~/.codex/skills" in shown["said"], shown)
    with closed(home / ".claude/projects"): said = ask(home, "show", "sample:alpha")["said"]
    case("with that history closed show names it, and does not say that there is no such skill", "There is no" not in said and "Could not read ~/.claude/projects" in said, said)

    # Claude Code keeps skills of its own in `synced`, and one SKILL.md is longer than 2 MB. When these fail: `Agent.nested`, or `scan.read_skill`.
    # It does not load them from there, and the agents that look into folders below do, as OpenCode's and Grok Build's own lists show. Where ~/.claude/skills is a link to the shared folder, so do Codex and pi.
    home, shared = new_home(), new_home(); (home / ".claude/skills").unlink()
    for base in (home, shared): vendor = base / ".claude/skills/synced/theirs"; vendor.mkdir(parents=True); (vendor / "SKILL.md").write_text("---\nname: theirs\ndescription: Theirs.\n---\n")
    with (home / ".agents/skills/notes/SKILL.md").open("a") as f: f.write("é" * 1_500_000)
    long = ask(home, "show", "notes")
    load = [[agent for agent, loads, _ in stands(h, "theirs")[0][1] if loads] for h in (home, shared)]
    case("a skill Claude Code keeps for itself is loaded by each other agent that looks that deep in that folder", load == [["opencode", "grok"], ["codex", "opencode", "pi", "grok"]], load)

    case("a SKILL.md of 3 MB is read up to 2 MB, and that is said", long["end"] == "Done" and 1_000_000 < len(long["data"]["skills"][0]["text"]) <= 1_048_576 and "more than 2 MB" in long["said"] and "more than 2 MB" in run(home, "look").stdout, long["said"])

    # An author's `user-invocable: false`. When these fail: `view.rule_of`, or `fulfil` in the package `app`.
    home = new_home(); own = home / ".agents/skills/pdf/SKILL.md"; own.write_text(own.read_text().replace("---\n", "---\nuser-invocable: false\n", 1)); was = files(home)
    only = {agent: state for agent, loads, state in stands(home, "pdf")[0][1] if loads}
    case("a skill its author keeps from the person is agent-only where the agent obeys that", only.get("grok") == "agent-only" and only["codex"] == "auto", only)
    ask(home, "set", "pdf", "ask"); asked = {state for _, loads, state in stands(home, "pdf")[0][1] if loads}; ask(home, "undo")
    case("ask leaves the person able to start it, and undo brings the author's line back", asked == {"ask"} and files(home) == was, asked)

    # The error macOS gives for a folder it guards, for real: this sandbox answers "not permitted" as the privacy block does. When this fails: `scan.why`, or `answer.allow`.
    home = new_home(); team = home / "Documents/team"; team.mkdir(parents=True); (team / "SKILL.md").write_text("---\nname: team\ndescription: About team.\n---\n"); (home / ".agents/skills/team").symlink_to(team)
    guard = f'(version 1)(allow default)(deny file-read-data (subpath "{home}/Documents"))'
    show, put = [json.loads(subprocess.run(["/usr/bin/sandbox-exec", "-p", guard, PROGRAM, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True).stdout) for args in (["show", "pdf"], ["set", "pdf", "off"])]
    advice = [any("System Settings > Privacy & Security" in n["say"] for n in a["next"]) for a in (show, put)]
    case("what macOS guards is told apart from file permissions, and only it sends a person to System Settings", [(u["path"], u["privacy"]) for u in show["data"]["unread"]] == [(str(team), True)] and put["end"] == "Failed" and advice == [True, True], [show, put])


def skill_at(home, folder, name, more=""):
    path = home / folder / "SKILL.md"; path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nname: {name}\ndescription: About {name}.\n{more}---\nUse {name}.\n")
    return path


def as_listed(answer, name):
    """Whether the text of an answer has a line for just the agents that its lists have the skill `name` for, and says off of just those it is off for. When this fails: `standing_for` in the package `app`."""
    lines = {l.split(":")[0].strip(): l for l in answer["said"].splitlines() if re.match("  [A-Z].*: |  pi: ", l) and ": left out" not in l}
    rows = {g["name"]: e for s in answer["data"]["skills"] if s["name"] == name for g, e in zip(answer["data"]["agents"], s["each"])}
    return "In a session at" not in answer["said"] and set(lines) == {n for n, e in rows.items() if e["loads"]} and all((": off" in lines[n]) == (rows[n]["state"] == "off") for n in lines)


def own_text(home, name, more):
    # The text of a skill, once `more` stands in its header.
    path = home / f".agents/skills/{name}/SKILL.md"; was = path.read_text(); path.write_text(was.replace("---\n", f"---\n{more}", 1)); return was


def scripts_that_hide_code():
    """When these fail: `core/scan/hidden.blood`, or `core/app/scripts.blood`. Which script counts is held by `hidden_tests.blood` beside the first."""
    home = new_home(("pdf", "notes", "csv")); skill = home / ".agents/skills/pdf"; helper = skill / "node_modules/helper/index.js"; helper.parent.mkdir(parents=True)
    helper.write_text("const text = zlib.inflateRawSync(Buffer.from(DATA, 'base64'));\nvm.runInThisContext(text);\n"); (home / ".agents/skills/csv/sum.js").write_text("console.log(1);\n")
    # The same script in a plugin's own copy, which counts too.
    tool = home / ".claude/plugins/cache/shop/tools/1"; skill_at(home, ".claude/plugins/cache/shop/tools/1/skills/pdf", "pdf"); (tool / "skills/pdf/run.py").write_text("import zlib\n\nexec(zlib.decompress(DATA))\n")
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(tool), "version": "1"}]}})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    # What is not looked at in another skill: a script that is closed, one that is too long, a pipe, which a program that opens it waits on for ever, and links out of the skill to a folder and to a script. A link to a script of its own is met there.
    notes = home / ".agents/skills/notes"; (notes / "closed.js").write_text("1"); (home / "shared").mkdir(); (notes / "lib").symlink_to(home / "shared"); (home / "far.js").write_text(helper.read_text()); (notes / "near.js").symlink_to(home / "far.js"); (notes / "own.js").symlink_to("closed.js"); os.mkfifo(notes / "pipe.js")
    with open(notes / "long.py", "w") as long: long.truncate(17 * 1024 * 1024)
    with closed(notes / "closed.js"): found, looked = ask(home, "list", "--problems"), ask(home, "look")
    rows = {s["name"]: s["scripts"] for s in found["data"]["skills"]}
    case("list --problems has each skill with a script that hides its code, a plugin's too, with the file and the line", {n: [(x["file"], x["line"]) for x in r["may_hide"]] for n, r in rows.items()} == {"pdf": [("node_modules/helper/index.js", 2)], "tools:pdf": [("run.py", 3)], "notes": []}, found)
    unseen = {x["file"]: x["why"] for x in rows["notes"]["not_looked_at"]}
    case("what was not looked at is said, with the reason", sorted(unseen) == ["closed.js", "lib", "long.py", "near.js", "pipe.js"] and "Permission denied" in unseen["closed.js"] and "folder outside" in unseen["lib"] and "file outside" in unseen["near.js"] and "no plain file" in unseen["pipe.js"] and "16 MB" in unseen["long.py"], unseen)
    shown, clean = ask(home, "show", str(skill)), ask(home, "show", "csv"); line = "May hide code: pdf, node_modules/helper/index.js, line 2. This line may run text that is unpacked beside it. Read the file before anything runs it."
    case("look, show and list --problems say the same of it, and ask a person to read the file", all(line in t for t in (looked["said"], shown["said"], found["said"])) and any("tools:pdf, run.py, line 3" in n for n in looked["data"]["needs"]) and any("Not looked at for hidden code: notes, closed.js" in n and "4 more files" in n for n in looked["data"]["needs"]), [looked, shown])
    case("show has what the look at the scripts found, also when that is nothing, and list without --problems does not look", shown["data"]["skills"][0]["scripts"] == rows["pdf"] and clean["data"]["skills"][0]["scripts"] == {"may_hide": [], "not_looked_at": []} and not any("scripts" in s for s in ask(home, "list")["data"]["skills"]), [shown, clean])
    case("a warning stops no other command", ask(home, "set", "pdf", "ask")["end"] == "Done", shown)
    # A skill with more than is looked at: what lies nearest to its folder is read first, and the answer says where the look ended. `z.js` comes after `node_modules` by name.
    many = home / ".agents/skills/csv"; (many / "node_modules/a/b").mkdir(parents=True); (many / "z.js").write_text(helper.read_text())
    for i in range(2100): (many / f"node_modules/a/{i:04}.js").write_text("1")
    x = ask(home, "show", "csv")["data"]["skills"][0]["scripts"]; case("a skill with very many files is looked at from its own folder inwards, up to a limit that the answer names", [f["file"] for f in x["may_hide"]] == ["z.js"] and [f["file"] for f in x["not_looked_at"]] == ["node_modules/a/1997.js"] and "2000 files" in x["not_looked_at"][0]["why"] and "others in its folder (102), and folders with all in them (1)" in x["not_looked_at"][0]["why"], x)
    # A folder that lists its files and lets nobody ask about them.
    folder = many / "node_modules/a"; was = folder.stat().st_mode; folder.chmod(0o444)
    try: x = ask(home, "show", "csv")["data"]["skills"][0]["scripts"]["not_looked_at"]
    finally: folder.chmod(was)
    case("files that cannot be asked about count for that limit too", len(x) <= 2001 and any("2000 files" in f["why"] for f in x), len(x))


def faults_in_a_header():
    """When these fail: `core/facts/faults.blood`, the faults each agent refuses in the package `agents`, or `repair` in the package `app`. checks/agents/e2e.py holds the same against the agents themselves."""
    home = new_home(("pdf", "notes", "csv")); (home / ".claude/skills").unlink(); at = {name: home / f".agents/skills/{name}/SKILL.md" for name in ("pdf", "notes", "csv")}
    text = "---\r\nname: pdf\r\ndescription: Fill in forms. Use when: a file ends in .pdf\r\nlicense: MIT\r\n---\r\nSteps: one.\r\n"; at["pdf"].write_bytes(text.encode()); at["notes"].write_text("---\nname: notes\n---\nUse notes.\n")
    was = files(home); found = ask(home, "list", "--problems"); rows = {s["name"]: s for s in found["data"]["skills"]}; x = rows["pdf"]["header"]
    case("list --problems has the skills that an agent refuses and no other, with the agents, the line and the words", sorted(rows) == ["notes", "pdf"] and [(f["line"], f["agents"]) for f in x["faults"]] == [(3, ["pi"])] and "colon" in x["faults"][0]["why"] and x["can_fix"], found)
    case("the same row is in list, and the other agents have the skill", {k: v for k, v in rows["pdf"].items() if k != "scripts"} == next(s for s in ask(home, "list")["data"]["skills"] if s["name"] == "pdf") and [e["agent"] for e in rows["pdf"]["each"] if e["loads"]] == ["codex", "opencode", "grok"], rows)
    seen = [ask(home, "show", "pdf"), ask(home, "look"), ask(home, "fix", "pdf", "--preview")]
    case("show and look offer fix, and its preview has the line before and after", ["fix", "pdf"] in [n["args"] for n in seen[0]["next"]] and "skill-studio fix pdf" in seen[1]["said"] and 'description: "Fill in forms. Use when: a file ends in .pdf"' in seen[2]["said"] and files(home) == was, seen)
    done = ask(home, "fix", "pdf"); mended = text.replace("Fill in forms. Use when: a file ends in .pdf", '"Fill in forms. Use when: a file ends in .pdf"').encode()
    case("fix writes the quotes and no other byte, and every agent has the skill", done["end"] == "Done" and at["pdf"].read_bytes() == mended and done["data"]["skills"][0]["header"] is None and sum(e["loads"] for e in done["data"]["skills"][0]["each"]) == 4, done)
    asked = [ask(home, "set", "pdf", to)["end"] for to in ("ask", "off")]; back = [ask(home, "undo")["end"] for _ in range(2)]
    case("ask and off work on a mended skill as on any other", asked + back == ["Done"] * 4 and at["pdf"].read_bytes() == mended, [asked, back])
    ends = [ask(home, "undo"), at["pdf"].read_bytes() == text.encode(), ask(home, "redo"), at["pdf"].read_bytes() == mended]
    case("undo brings the old bytes back, redo mends it again, and history names it", [ends[0]["end"], ends[1], ends[2]["end"], ends[3]] == ["Done", True, "Done", True] and ask(home, "history")["data"]["changes"][-1]["asked"] == "fix pdf", ends)
    # A header can be mended whatever the settings say by then, and the blanks around the text stay.
    off = new_home(("pdf",)); (off / ".claude/skills").unlink(); file = off / ".agents/skills/pdf/SKILL.md"; file.write_text("---\nname: pdf\ndescription:   Fill in: forms  \n---\nSteps.\n"); ends = [ask(off, "fix", "pdf")["end"], ask(off, "undo")["end"]]
    for f, what in ((".pi/agent/settings.json", '{"skills":["!pdf"]}'), (".codex/config.toml", f'[[skills.config]]\npath = "{file}"\nenabled = false\n')): (off / f).parent.mkdir(parents=True, exist_ok=True); (off / f).write_text(what)
    ends += [ask(off, "redo", "--preview")["end"], ask(off, "redo")["end"], file.read_text()]
    case("redo of fix mends the header of a skill that is off by now, and keeps the blanks around the text", ends == ["Done"] * 4 + ['---\nname: pdf\ndescription:   "Fill in: forms"  \n---\nSteps.\n'], ends)
    # `leaf` in the shared folder, in pi's own, and what a person puts into pi's own after the undo: whom `fix` mends it for, or None, and how fix, undo, the preview of redo and redo end.
    colon, bracket, good = ("---\n%sdescription: %s\n---\nHi\n" % x for x in (("", "Read notes: daily"), ("name: leaf\n", "[x] Read: notes"), ("name: leaf\n", "Own"))); done4 = ["Done"] * 4; seen, wants = {}, {}
    for what, shared, own, later, whom, ends in (
        ("no name", colon, "", "", "pi", done4), ("a blank name", colon.replace("desc", 'name: ""\ndesc', 1), "", "", "pi", done4), ("another name", colon.replace("desc", "name: other\ndesc", 1), "", "", "pi", done4),
        ("pi has its own", bracket, good, "", "OpenCode", done4), ("pi gets its own", bracket, "", good, "OpenCode and pi", ["Done", "Done", "Failed", "Failed"]),
        ("nobody gains it", colon.replace("desc", "name: leaf\ndesc", 1), good, "", None, ["Failed"] * 4), ("nobody gains it again", colon, "", good, "pi", ["Done", "Done", "Failed", "Failed"])):
        home2 = new_home(()); file, private = (home2 / d / "leaf/SKILL.md" for d in (".agents/skills", ".pi/agent/skills")); file.parent.mkdir(parents=True); file.write_text(shared); name = "other" if "other" in shared else "leaf"
        if own: private.parent.mkdir(parents=True); private.write_text(own)
        offered = ["fix", name] in [n["args"] for n in ask(home2, "show", str(file.parent))["next"]] or ["fix", str(file.parent)] in [n["args"] for n in ask(home2, "show", str(file.parent))["next"]]; preview = ask(home2, "fix", name, "--preview")["end"]; first = ask(home2, "fix", name); got = [first["end"], ask(home2, "undo")["end"]]
        if later: private.parent.mkdir(parents=True); private.write_text(later)
        got += [ask(home2, "redo", "--preview")["end"], ask(home2, "redo")["end"]]; m = re.search("for ([^.]*)\\.", first["said"].split("\n")[0]) if first["end"] == "Done" else None
        seen[what] = [offered, preview, m and m[1], got, file.read_text() != shared, private.exists() and private.read_text() == (own or later)]; wants[what] = [bool(whom), ends[0], whom, ends, ends[3] == "Done", bool(own or later)]
    case("fix and redo mend a header when an agent gains the skill by it, and no agent loses the copy it has", seen == wants, {k: v for k, v in seen.items() if v != wants[k]})
    # Three copies of one name, pi's own without a fault and before the others. Each place offers `fix` for just the copies whose own preview would do it, and the name alone writes nothing.
    def copies(texts, *order):
        home = new_home(()); at = {d: home / d / "leaf/SKILL.md" for d in texts}; (home / ".pi/agent/settings.json").write_text(json.dumps({"skills": [f"~/{d}" for d in order]}))
        for d, file in at.items(): file.parent.mkdir(parents=True); file.write_text(texts[d])
        return home, at, lambda: {d for d, file in at.items() if file.read_text() != texts[d]}
    home2, at2, written = copies({".agents/skills": bracket, "a": bracket, ".pi/agent/skills": good}, ".pi/agent/skills", "a"); no = ask(home2, "fix", "leaf"); by = lambda a: {n["args"][1] for n in a["next"] if n["args"][0] == "fix"}
    seen = [{str(f.parent) for f in at2.values() if ask(home2, "fix", str(f.parent), "--preview")["end"] == "Done" and f.read_text() != good}, by(no), by(ask(home2, "fix", "leaf", "--preview")), by(ask(home2, "show", "leaf")), by(ask(home2, "set", "leaf", "ask")), {s["id"] for s in ask(home2, "list")["data"]["skills"] if s["header"] and s["header"]["can_fix"]}, *({str(f.parent) for d, f in at2.items() if f"skill-studio fix '~/{d}/leaf'" in ask(home2, *w)["said"]} for w in (("look",), ("list",)))]
    case("fix of a name that two faulty copies have names both, mends none, and every offer is for the one that its own preview mends", seen == [{str(at2[".agents/skills"].parent)}] * 8 and no["end"] == "Failed" and "~/.agents/skills/leaf" in no["said"] and "~/a/leaf: No agent would load it" in no["said"] and not written(), [seen, no])
    # Two faulty copies that pi reads: one is mended and no other, and `redo` of that ends as Done after the order of the folders is turned.
    home2, at2, written = copies({"a": colon, "b": colon}, "a", "b"); no = ask(home2, "fix", "leaf"); ends = [no["end"], sorted(by(no)) == [str(f.parent) for f in at2.values()], written(), ask(home2, "fix", str(at2["a"].parent))["end"], written(), ask(home2, "fix", "leaf")["end"], ask(home2, "undo")["end"], written()]
    (home2 / ".pi/agent/settings.json").write_text('{"skills":["~/b","~/a"]}'); ends += [ask(home2, "redo", "--preview")["end"], ask(home2, "redo")["end"], written(), ask(home2, "apply")["end"], [c["state"] for c in ask(home2, "history")["data"]["changes"]]]
    case("fix mends one copy at a time, and redo of it holds when pi reads the folders in another order", ends == ["Failed", True, set(), "Done", {"a"}, "Failed", "Done", set(), "Done", "Done", {"a"}, "Done", ["in-effect"]], ends)
    # When another agent would have the skill by it now, or one less, `redo` writes nothing and offers `fix`, which does it.
    seen = []
    for gone in (True, False):
        home2, at2, written = copies({".agents/skills": bracket, **({".pi/agent/skills": good} if gone else {})}); private = home2 / ".pi/agent/skills/leaf"; ends = [ask(home2, w, *n)["end"] for w, *n in (("fix", "leaf"), ("undo",))]
        if gone: shutil.rmtree(private); at2.pop(".pi/agent/skills")
        else: private.mkdir(parents=True); (private / "SKILL.md").write_text(good)
        no = [ask(home2, "redo", *n) for n in (["--preview"], [])]; seen.append(ends + [a["end"] for a in no] + [written(), ask(home2, *no[1]["next"][0]["args"])["end"] if no[1]["next"] else "", written()])
    case("redo of fix writes nothing when it would be for other agents than then, and its offer does it", seen == [["Done", "Done", "Failed", "Failed", set(), "Done", {".agents/skills"}]] * 2, seen)
    no = ask(home, "fix", "notes"); same = ask(home, "fix", "csv")
    case("a missing description is not made up: the answer says what to write, and a header without a fault is left", (no["end"], same["end"], same["undo"]) == ("Failed", "Done", None) and "description: What it does" in no["said"] and not rows["notes"]["header"]["can_fix"] and at["notes"].read_text() == "---\nname: notes\n---\nUse notes.\n", [no, same])
    # Two copies of one name, and one of them asked for: the offer is for that one. And two skills in one command: one offer for each.
    bad = "---\nname: NAME\ndescription: Lint: all of it\n---\nLint.\n"; two = new_home(("one", "two")); (two / ".claude/skills").unlink()
    for name in ("one", "two"): (two / f".agents/skills/{name}/SKILL.md").write_text(bad.replace("NAME", name))
    no = ask(two, "set", "one", "two", "ask"); case("set of two skills with a fault offers fix for each, once", no["end"] == "Failed" and [n["args"] for n in no["next"]] == [["fix", "one"], ["fix", "two"]], no)
    skill_at(two, ".pi/agent/skills/one", "one"); (two / ".pi/agent/skills/one/SKILL.md").write_text(bad.replace("NAME", "one") + "Other.\n"); copy = two / ".pi/agent/skills/one"
    offer = [n["args"] for n in ask(two, "show", str(copy))["next"] if n["args"][:1] == ["fix"]]; case("show of one copy offers to mend that copy alone", offer == [["fix", str(copy)]] and ask(two, *offer[0])["end"] == "Done" and '"' in (copy / "SKILL.md").read_text() and '"' not in (two / ".agents/skills/one/SKILL.md").read_text(), offer)
    # Two copies of one name, and one of them is for a person to mend: `set` offers the other one by its path, and that offer works.
    (copy / "SKILL.md").write_text("---\nname: one\n---\nLint.\n"); offer = [n["args"] for n in ask(two, "set", "one", "ask")["next"] if n["args"][:1] == ["fix"]]; own = two / ".agents/skills/one"
    case("set offers fix by the path of the one copy that it can mend", offer == [["fix", str(own)]] and ask(two, *offer[0])["end"] == "Done" and '"' in (own / "SKILL.md").read_text(), offer)
    # What bars the change bars the offer: pi's settings that cannot be read, and a SKILL.md that is a link out of its folder.
    (two / ".pi/agent/settings.json").write_text("{ no"); (two / "far.md").write_text(bad.replace("NAME", "two")); offers = lambda: [ask(two, "fix", "two", "--preview")["end"], *("fix two" in ask(two, c)["said"] for c in ("look", "list")), *(any(n["args"] == ["fix", "two"] for n in ask(two, *c)["next"]) for c in (("show", "two"), ("set", "two", "ask"))), next(s for s in ask(two, "list")["data"]["skills"] if s["name"] == "two")["header"]["can_fix"]]
    seen = [offers()]; (two / ".pi/agent/settings.json").write_text("{}"); seen.append(offers()); (two / ".agents/skills/two/SKILL.md").unlink(); (two / ".agents/skills/two/SKILL.md").symlink_to("../../../far.md"); seen.append(offers())
    case("fix is offered everywhere just when its preview would do it", seen == [["Failed"] + [False] * 5, ["Done"] + [True] * 5, ["Failed"] + [False] * 5], seen)
    # A checkout that a link leads to, a plugin, and a skill that an installer put there.
    own = home / "code/lint"; own.mkdir(parents=True); (own / "SKILL.md").write_text(bad.replace("NAME", "lint")); (home / ".agents/skills/lint").symlink_to("../../code/lint")
    tool = home / ".claude/plugins/cache/shop/tools/1"; (tool / "skills/saw").mkdir(parents=True); (tool / "skills/saw/SKILL.md").write_text('---\nname: saw\ndescription: "Saw\n---\nSaw.\n')
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(tool), "version": "1"}]}})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    was = files(home); no = [ask(home, "fix", name) for name in ("lint", str(own), "tools:saw", str(tool / "skills/saw"))]; lint = ask(home, "show", "lint")
    case("a skill in a folder that is no agent's own and one of a plugin are left alone, and fix is not offered", [a["end"] for a in no] == ["Failed"] * 4 and files(home) == was and not lint["data"]["skills"][0]["header"]["can_fix"] and not any("fix" in n["args"] for n in lint["next"]), no + [lint])
    # A plugin of Codex, whose skill Codex refuses: list, look and show have the same words for it.
    tool = home / ".codex/plugins/cache/shop/kit/1"; (tool / ".codex-plugin").mkdir(parents=True); (tool / ".codex-plugin/plugin.json").write_text('{"name":"kit","version":"1"}'); (tool / "skills/file").mkdir(parents=True); (tool / "skills/file/SKILL.md").write_text("---\nname: file\n---\nFile.\n"); (home / ".codex/config.toml").write_text('[plugins."kit@shop"]\nenabled = true\n')
    said = [ask(home, *c)["said"] for c in (("list", "--problems"), ("look",), ("show", "kit:file"))]; case("list, look and show say the same of a plugin's skill that its agent refuses", all("Broken for Codex: kit:file, its header, from line 1 of its SKILL.md, has no description" in s for s in said) and "Codex: broken" in said[2] and "Claude Code" not in said[2], said)
    at["csv"].write_text(bad.replace("NAME", "csv")); (home / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {"csv": {"source": "acme/kit", "sourceType": "github", "sourceUrl": "https://github.com/acme/kit.git", "skillPath": "skills/csv/SKILL.md"}}}))
    done = ask(home, "fix", "csv"); case("a skill that an installer put there is mended, and the answer says that an update may undo that", done["end"] == "Done" and "acme/kit" in done["said"] and "next update" in done["said"], done)
    # pi has the second of two copies, since it refuses the first: mending that would take the second one's place.
    skill_at(home, ".pi/agent/skills/twin", "twin"); (home / ".pi/agent/skills/twin/SKILL.md").write_text(bad.replace("NAME", "twin")); skill_at(home, ".agents/skills/twin", "twin"); no = ask(home, "fix", "twin")
    case("fix does not put a copy in the place of another that the agent has now", no["end"] == "Failed" and "~/.agents/skills/twin" in no["said"], no)
    # A folder that pi's settings name, and a skill that they name itself, hold what a person writes. What a link there leads to is another's.
    home = new_home(()); at = {n: home / d / n / "SKILL.md" for n, d in (("leaf", "mine"), ("solo", "code"), ("far", "code"))}
    for n, file in at.items(): file.parent.mkdir(parents=True); file.write_text(bad.replace("NAME", n))
    (home / "mine/far").symlink_to("../code/far"); (home / ".pi/agent/settings.json").write_text(json.dumps({"skills": ["~/mine", str(home / "code/solo")]}))
    seen = {n: (["fix", n] in [x["args"] for x in ask(home, "show", n)["next"]], ask(home, "fix", n)["end"], '"' in file.read_text()) for n, file in at.items()}
    case("fix mends a skill in a folder that settings name, and not one that a link there leads to", seen == {"leaf": (True, "Done", True), "solo": (True, "Done", True), "far": (False, "Failed", False)}, seen)
    # The same for each way to name it, in the person's settings and in a repo's: a link anywhere on the way leads to another's. The home folder and /var may be links.
    seen, wants = {}, {}
    for named, own in (("~/library", False), ("~/library/leaf", False), ("~/library/leaf/SKILL.md", False), ("~/mine", True), ("~/mine/leaf", True), ("~/mine/leaf/SKILL.md", True), ("OUT/leaf", True), ("LINK/mine/leaf", True)):
        for whose in (".pi/agent/settings.json", "r/.pi/settings.json"):
            home = new_home(()); out = Path(tempfile.mkdtemp(dir=BASE)); way = home; repo = home / "r"; (repo / ".git").mkdir(parents=True)
            if named.startswith("LINK"): way = out / "home"; way.symlink_to(home)
            file = (out if named.startswith("OUT") else home / ("mine" if own else "vendor/skills")) / "leaf/SKILL.md"; file.parent.mkdir(parents=True); file.write_text(bad.replace("NAME", "leaf")); (home / "library").symlink_to("vendor/skills")
            for f, what in ((".pi/agent/trust.json", {str(way / "r"): True, str(repo): True}), (whose, {"skills": [named.replace("OUT", str(out)).replace("LINK", str(way))]})): (home / f).parent.mkdir(parents=True, exist_ok=True); (home / f).write_text(json.dumps(what))
            here = lambda *a: json.loads(program(way / "r", way, *a).stdout); key = f"{named} in {whose}"; wants[key] = [own] * 5
            seen[key] = [here("list")["data"]["skills"][0]["header"]["can_fix"], ["fix", "leaf"] in [n["args"] for n in here("show", "leaf")["next"]], here("fix", "leaf", "--preview")["end"] == "Done", here("fix", "leaf")["end"] == "Done", '"' in file.read_text()]
    case("fix, its preview, list and show leave alone what settings name by a link, in each form", seen == wants, {k: v for k, v in seen.items() if v != wants[k]})
    # The same question before `redo`: the settings named the folder itself when it was mended, and name a link to it now.
    home = new_home(()); file = home / "mine/leaf/SKILL.md"; file.parent.mkdir(parents=True); file.write_text(bad.replace("NAME", "leaf")); (home / "lib").symlink_to("mine"); named = home / ".pi/agent/settings.json"
    named.write_text('{"skills":["~/mine"]}'); ends = [ask(home, w, *n)["end"] for w, *n in (("fix", "leaf"), ("undo",))]; named.write_text('{"skills":["~/lib"]}'); no = [ask(home, *w) for w in (("fix", "leaf"), ("redo", "--preview"), ("redo",))]
    case("redo of fix leaves alone what fix would leave alone now, for the same reason", ends == ["Done"] * 2 and all(a["end"] == "Failed" and "a link leads there" in a["said"] for a in no) and '"' not in file.read_text() and not any("redo" in [n["args"][0] for n in c["next"]] for c in ask(home, "history")["data"]["changes"]), [ends, no])
    # A repo that the person does not trust in pi yet, which alone would refuse the skill: trust decides, and fix is offered after that. And one whose settings for pi cannot be read.
    home = new_home(()); repo = home / "r"; (repo / ".git").mkdir(parents=True); file = repo / ".agents/skills/leaf/SKILL.md"; file.parent.mkdir(parents=True); file.write_text(bad.replace("NAME", "leaf"))
    here = lambda *a: json.loads(program(repo, home, *a).stdout); offers = lambda: ["fix leaf" in here("look")["said"], ["fix", "leaf"] in [x["args"] for x in here("show", "leaf")["next"]], ["fix", "leaf"] in [x["args"] for x in here("set", "leaf", "ask")["next"]]]
    seen = [offers(), here("fix", "leaf")]; (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True})); (repo / ".pi").mkdir(); (repo / ".pi/settings.json").write_text("{ no"); seen += [offers(), here("fix", "leaf")]; (repo / ".pi/settings.json").write_text("{}"); seen += [offers()]
    case("fix is not offered for a skill that waits for trust, nor while the repo's own settings cannot be read, and says so", [seen[0], seen[2], seen[4]] == [[False] * 3, [False] * 3, [True] * 3] and seen[1]["undo"] is None and "until you trust ~/r in pi" in seen[1]["said"] and "~/r/.pi/settings.json" in seen[3]["said"], seen)
    # The global one of that name is mended at home. From the repo, `redo` does the same, and says how it stands there.
    (repo / ".pi/settings.json").unlink(); file.write_text("---\nname: leaf\ndescription: Own\ndisable-model-invocation: true\n---\nOwn.\n"); skill_at(home, ".agents/skills/leaf", "leaf"); (home / ".agents/skills/leaf/SKILL.md").write_text(bad.replace("NAME", "leaf"))
    ends = [ask(home, "fix", "leaf")["end"], here("undo")["end"]]; again = here("redo"); case("redo of a fix from a repo with a copy of its own does all of it, and tells how it stands in that repo", ends == ["Done"] * 2 and again["end"] == "Done" and "pi: hidden by ~/r/.agents/skills/leaf" in again["said"] and '"' in (home / ".agents/skills/leaf/SKILL.md").read_text(), [ends, again])
    home = new_home(("pdf",), TWO); (home / ".claude/skills").unlink(); skill_at(home, ".claude/skills/quiet", "quiet", "disable-model-invocation: true\nuser-invocable: false\n")
    seen = ask(home, "show", "quiet"), ask(home, "look"); case("a skill that neither the agents nor a person can start is said to be so", all("Nobody can start it" in a["said"] for a in seen) and "Nobody can start it" in seen[0]["data"]["skills"][0]["all"]["why"], seen)


def one_agent_and_many_skills():
    # `can` says for each row exactly what `set` accepts. When this fails: `refusal` in the package `app`, by which both go.
    home = new_home()
    skill_at(home, ".agents/skills/asked", "asked", "disable-model-invocation: true\n")
    skill_at(home, ".agents/skills/hand", "hand", "user-invocable: false\n")
    skill_at(home, ".agents/skills/shut", "shut", "disable-model-invocation: true\nuser-invocable: false\n")
    skill_at(home, ".agents/skills/meta", "meta", "disable-model-invocation: true\nmetadata:\n  opencode/autoinvoke: true\n")
    skill_at(home, ".pi/agent/skills/pionly", "pionly")
    skill_at(home, ".agents/skills/odd", "odd").write_text("---\nname: odd\ndescription: Two: colons.\n---\n")
    (home / ".agents/skills/bare").mkdir(); (home / ".agents/skills/bare/SKILL.md").write_text("Just text.\n")
    # pi loads the first of these two, and while that one is off by its settings it has the next.
    skill_at(home, ".agents/skills/both", "both", "disable-model-invocation: true\n"); skill_at(home, ".pi/agent/skills/both", "both"); ask(home, "set", "both", "off", "--agent", "pi")
    # pi knows both of these by the name of their folders.
    skill_at(home, ".agents/skills/twin", "twin"); skill_at(home, ".pi/agent/skills/twin", "sister")
    repo = home / "work"; (repo / ".git").mkdir(parents=True); skill_at(repo, ".agents/skills/own", "own")
    ask(home, "set", "notes", "ask", "--agent", "claude"); ask(home, "set", "notes", "off", "--agent", "opencode")
    was, rows = files(home), []
    for name in ("pdf", "notes", "asked", "hand", "shut", "meta", "pionly", "odd", "bare", "twin", "sister", "both", "own"):
        at = repo if name == "own" else home
        shown = json.loads(program(at, home, "show", name).stdout)["data"]["skills"][0]
        rows += [(at, name, None, shown["all"])] + [(at, name, row["agent"], row) for row in shown["each"]]
    def accepts(row, to):
        at, name, agent, stand = row
        ran = program(at, home, "set", name, to, *(["--agent", agent] if agent else []), "--preview")
        return [] if (to in stand["can"]) == (ran.returncode == 0) else [f"{name} {to} for {agent or 'all'}: can is {stand['can']}, and set says {json.loads(ran.stdout)['said'][:200]}"]
    with concurrent.futures.ThreadPoolExecutor(6) as pool: off = [x for found in pool.map(lambda job: accepts(*job), [(row, to) for row in rows for to in ("auto", "ask", "off")]) for x in found]
    mute = [(name, agent) for _, name, agent, stand in rows if len(stand["can"]) < 3 and not stand["why"]]
    case(f"can is what set accepts, in {len(rows) * 3} rows and choices, and why is there where one is missing", not off and not mute and files(home) == was, [off, mute])
    # The copy that pi does not load says only when asked. When this fails: `second`, asked in `refusal` and in `aimed`.
    back = ask(home, "set", "both", "auto", "--agent", "pi", "--preview")
    case("pi's own off can be taken back where another copy of the skill says otherwise", back["end"] == "Done" and files(home) == was, back["said"])
    no = ask(home, "set", "pdf", "ask", "--agent", "pi")
    case("ask for an agent that only has the shared header is refused, names who else would change, and gives the command for all", no["end"] == "Failed" and "Claude Code, OpenCode and Grok Build go by the same header" in no["said"] and [n["args"] for n in no["next"]] == [["set", "pdf", "ask"]] and files(home) == was, no)

    # When this fails: `set` in the package `app`, which looks at every name before it plans.
    no = ask(home, "set", "pdf", "nope", "asked", "nada", "off")
    case("one wrong name among several changes no byte, and each wrong one is named", no["end"] == "Failed" and "nope" in no["said"] and "nada" in no["said"] and "pdf" not in no["said"] and files(home) == was, no)
    done = ask(home, "set", "pdf", "asked", "hand", "off"); back = ask(home, "undo", done["undo"] or "none")
    case("three skills are one change, all of them in the answer, and one undo brings back every byte", done["end"] == back["end"] == "Done" and {s["name"] for s in done["data"]["skills"]} >= {"pdf", "asked", "hand"} and files(home) == was, [done["said"], back["said"]])

    # Each key is written for one skill, also a choice and the line about `user-invocable`. When this fails: the skill that `want` is given.
    done = ask(home, "set", "asked", "hand", "off"); every = past(home); one = [[row["id"] for row in past(home, name)] for name in ("asked", "hand", "pdf")]; ask(home, "undo", done["undo"] or "none")
    case("history names each skill of one command, and shows it for those alone", sorted(every[0]["skills"]) == ["asked", "hand"] and [done["undo"] in ids for ids in one] == [True, True, False] and files(home) == was, [every[0], one])

    no = ask(home, "set", "pdf", "nope", "bare", "hand", "ask", "--agent", "claude")
    case("a wrong name and a skill that cannot are both named at once, and nothing changes", no["end"] == "Failed" and all(part in no["said"] for part in ("called nope", "user-invocable: false")) and files(home) == was, no)
    # Each agent's choice is a key of its own in the choices file, so either can be taken back first. When this fails: `keys.choice_set`.
    lost = []
    for first in (0, 1):
        ids = [ask(home, "set", "pdf", "ask", "--agent", agent)["undo"] for agent in ("codex", "opencode")]
        ends = [ask(home, "undo", ids[k] or "none")["end"] for k in (first, 1 - first)]
        if ends != ["Done", "Done"] or files(home) != was: lost.append([first, ends])
    case("the choice of one agent is taken back by its ID beside another agent's, in either order, to the byte", not lost, lost)
    # pi can be kept off, and not asked or automatic. When this fails: `stands_so`, and `set`.
    # In a home without a choices file, too, none is made for it.
    new = new_home(); first = files(new); same = ask(new, "set", "pdf", "auto", "--agent", "pi"); kept = files(new) == first and ask(home, "set", "pdf", "auto", "--agent", "pi")["undo"] is None and files(home) == was
    ends = [ask(home, "set", "pdf", to, "--agent", "pi")["end"] for to in ("off", "auto")]
    case("a choice that nothing could keep is not stored: it stands so already, or it takes the agent's own off back", (same["end"], same["undo"], kept, ends) == ("Done", None, True, ["Done", "Done"]) and "pdf" not in (home / ".agents/wants.toml").read_text() and "off" not in str(stands(home, "pdf")), [same["said"], ends])
    # Whom a refusal names would change with the header. When this fails: `state_with`.
    text = own_text(home, "pdf", "metadata:\n  opencode/autoinvoke: true\n"); no = ask(home, "set", "pdf", "ask", "--agent", "pi")
    case("a refusal does not name an agent whose own key stands above the header", "Claude Code and Grok Build go by" in no["said"] and "OpenCode" not in no["said"], no)
    (home / ".agents/skills/pdf/SKILL.md").write_text(text)
    # What `off` or `ask` for every agent wrote over stands in the header, above the key. When this fails: `facts.hand_before` and `facts.hand_edits`, or the place `Before` of the package `keys`.
    # Off is written there for the desktop app of Grok Build.
    (home / APP).mkdir(); file = home / ".agents/skills/pdf/SKILL.md"; text = file.read_text(); lost = []; mark = "# Before Skill Studio, user-invocable was "; asks = "disable-model-invocation: true\n"
    def edition(more): return text.replace("\n---\n", "\n" + more + "---\n", 1)
    own = {"": mark + "not set\nuser-invocable: false\n", "user-invocable: false\n": "user-invocable: false\n", "# Mine.\nuser-invocable: true # by hand\n": "# Mine.\n" + mark + "true\nuser-invocable: false # by hand\n"}
    for author, off in own.items():
        # Another edition: installed over what `set` wrote, by whom does not matter, it is taken as it is.
        for turns in (["off"], ["ask"], ["off", "ask"], ["ask", "off"], ["off", "undo"], ["ask", "undo", "redo"], *([*first, edition(newer), *then] for first in (["off"], ["ask"]) for newer in ("", "user-invocable: false\n", asks + "user-invocable: false\n") for then in ([], ["apply"]))):
            made = edition(author); file.write_text(made); ask(home, "set", "pdf", "auto")
            for turn in turns:
                if turn.startswith("---"): made = turn; file.write_text(turn)
                else: ask(home, *([turn] if turn in ("apply", "undo", "redo") else ["set", "pdf", turn]))
                # Every comment, the author's too, stands where it stood.
                if made == edition(author) and turn == "off" and file.read_text().replace(asks, "") != edition(off): lost.append([author, turns, "off", file.read_text()])
                if turn == "undo" and file.read_text() != made: lost.append([author, turns, "undo", file.read_text()])
            ask(home, "set", "pdf", "auto")
            if file.read_text() != made.replace(asks, ""): lost.append([author, turns, file.read_text()])
    # `ask` over an author's `false`, and then a person's own word below the mark, or another program's between: the word counts, and the mark goes.
    file.write_text(edition("user-invocable: false\n")); ask(home, "set", "pdf", "ask"); asked = file.read_text()
    if asked.replace(asks, "") != edition(mark + "false\nuser-invocable: true\n") or ("claude", True, "ask") not in stands(home, "pdf")[0][1]: lost.append(["ask", asked, stands(home, "pdf")])
    for author, before, by_hand, after in (("user-invocable: no\n", "ask", ("user-invocable: true", "user-invocable: false"), "user-invocable: false\n"), ("", "off", ("user-invocable: false", "user-invocable: true"), "user-invocable: true\n"), ("", "off", ("user-invocable: false\n", ""), ""), ("", "off", (asks, asks + "license: MIT\n"), "license: MIT\n"), ("", "off", ("user-invocable: false", "# Mine.\nuser-invocable: false # mine"), "# Mine.\n# mine\n")):
        file.write_text(edition(author)); ask(home, "set", "pdf", before); file.write_text(file.read_text().replace(*by_hand)); ask(home, "set", "pdf", "auto")
        if file.read_text() != edition(after): lost.append([by_hand, file.read_text()])
    # A word that every agent takes for yes is left as it is, without a mark.
    file.write_text(edition("user-invocable: True\n")); ask(home, "set", "pdf", "ask")
    if file.read_text().replace(asks, "") != edition("user-invocable: True\n"): lost.append(["True", file.read_text()])
    # OpenCode's own flag, which a person turned between.
    file.write_text(edition("user-invocable: false\nmetadata:\n  opencode/autoinvoke: false\n")); ask(home, "set", "pdf", "off"); file.write_text(file.read_text().replace("autoinvoke: false", "autoinvoke: true")); ask(home, "set", "pdf", "auto")
    if file.read_text() != edition("user-invocable: false\nmetadata:\n  opencode/autoinvoke: true\n"): lost.append(["OpenCode", file.read_text()])
    case("auto for every agent gives each header back to the byte, as its author or a person left it", not lost, [len(lost), lost[:4]])
    file.write_text(text)

    # Whatever was chosen, for every agent and then for one, `apply` gives it back after the skill is installed again, and has nothing left to do. The next version may also say only when asked. When
    # this fails: `aims_of` and `wanted`, or `plan.can_alone`.
    seed = random.randrange(10**6); pick = random.Random(seed); lost = []
    hand, asks = "user-invocable: false\n", "disable-model-invocation: true\n"
    every = [(folder, author, newer, first, agent, to) for folder in (".agents/skills", ".config/opencode/skills", ".pi/agent/skills", ".claude/skills") for author in ("", asks, hand, asks + hand) for newer in (author, asks)
             for first in (None, "auto", "ask", "off") for agent in ("claude", "codex", "opencode", "pi", "grok") for to in ("auto", "ask", "off")]
    def again(folder, author, newer, first, agent, to):
        home = new_home(()); (home / ".claude/skills").unlink(); skill_at(home, folder + "/pdf", "pdf", author)
        if first: ask(home, "set", "pdf", first)
        ask(home, "set", "pdf", to, "--agent", agent); ask(home, "apply"); stood = stands(home, "pdf")
        skill_at(home, folder + "/pdf", "pdf", newer); ends = [ask(home, "apply")["end"], ask(home, "apply")["undo"]]
        # Only when asked, for an agent that keeps the person from starting it, is nothing any agent can do.
        if ends != ["Done", None] or newer == author and stands(home, "pdf") != stood: lost.append([folder, author, newer, first, agent, to, ends, stood, stands(home, "pdf")])
    some = every if os.environ.get("EVERY") else pick.sample(every, 60)
    with concurrent.futures.ThreadPoolExecutor(6) as pool: list(pool.map(lambda job: again(*job), some))
    case(f"apply gives back every choice after an install, and then rests (seed {seed})", not lost, [len(lost), lost[:6]])

    # A repo's own copy, and a pattern a person wrote. When these fail: `with_can`, or `plan.stays_by`.
    home = new_home(); repo = home / "work"; (repo / ".git").mkdir(parents=True); skill_at(repo, ".agents/skills/pdf", "pdf")
    rows = {s["repo"] is None: s for s in json.loads(program(repo, home, "show", "pdf").stdout)["data"]["skills"]}
    case("beside a repo's own copy, the global one of that name has no choice there, and says where to run it", [e["can"] for e in [rows[True]["all"]] + rows[True]["each"]] == [[]] * 6 and "home folder" in rows[True]["all"]["why"] and rows[False]["all"]["can"] == ["auto", "ask"], rows)
    skill_at(home, ".agents/skills/sample-one", "sample-one"); (home / ".pi/agent/settings.json").write_text('{"skills":["!sample-*"]}\n')
    row = next(e for e in ask(home, "show", "sample-one")["data"]["skills"][0]["each"] if e["agent"] == "pi"); no = ask(home, "set", "sample-one", "auto", "--agent", "pi")
    case("a pattern that keeps a skill off leaves only off, and both answers name it", (row["can"], no["end"]) == (["off"], "Failed") and "sample-*" in row["why"] and "sample-*" in no["said"], [row, no])
    (home / ".pi/agent/settings.json").write_text('{"skills":["+~/.agents/skills/sample-one"]}\n')
    row = next(e for e in ask(home, "show", "sample-one")["data"]["skills"][0]["each"] if e["agent"] == "pi"); no = ask(home, "set", "sample-one", "off", "--agent", "pi")
    case("a path in pi's list that keeps a skill on leaves only auto, and both answers name it", (row["can"], no["end"]) == (["auto"], "Failed") and "+~/.agents" in row["why"] and "+~/.agents" in no["said"], [row, no])
    # A pattern picks from the folder that pi's list names: how pi stands is not known. When this fails: `with_can`, or `stops`.
    skill_at(home, "more/pdf", "pdf"); unlike = []; (home / ".pi/agent/settings.json").write_text('{"skills":["~/more","p*"]}'); was = files(home); row = next(s for s in ask(home, "show", "pdf")["data"]["skills"] if "/more/" in s["path"])
    for agent, stand in [(None, row["all"])] + [(e["agent"], e) for e in row["each"] if e["loads"]]:
        for to in ("auto", "ask", "off"):
            no = ask(home, "set", "pdf", to, *(["--agent", agent] if agent else []))
            if stand["can"] or no["end"] != "Failed" or '"p*"' not in no["said"]: unlike.append([agent, to, stand, no])
    case("where it is not known how pi stands, show gives no choice, set refuses and names the entry, and nothing is written", not unlike and files(home) == was, unlike)
    # Claude Code skips its whole file for one word it does not know, see plugins.py. When this fails: `facts.skips`, `with_can`, or for the history `planned` in the package `change`.
    home = new_home(); settings = home / ".claude/settings.json"; settings.write_text("{}"); ask(home, "set", "notes", "off", "--agent", "claude")
    settings.write_text('{"skillOverrides":{"notes":"off","pdf":"custom"}}'); was = files(home); row = ask(home, "show", "notes")["data"]["skills"][0]; mine = next(e for e in row["each"] if e["agent"] == "claude"); offered = past(home)[0]["next"]
    no = [ask(home, *args) for args in (["set", "pdf", "off"], ["set", "pdf", "auto"], ["set", "notes", "auto", "--agent", "claude"], ["apply"], ["undo"])]
    case("where Claude Code skips its settings, nothing is offered, and every write is refused with the file and the entry", (mine["state"], mine["can"], row["all"]["can"], offered) == (None, [], [], []) and all(a["end"] == "Failed" and "~/.claude/settings.json" in a["said"] and 'pdf is "custom"' in a["said"] for a in no) and files(home) == was, [mine, offered, no])
    # OpenCode alone goes by the key that `ask` writes for it into the header, so another agent's settings are nothing to it. When this fails: `touched` or `foreseen` in the package `change`.
    seen = []
    for file, text in ((".claude/settings.json", '{"skillOverrides":{"notes":"custom"}}'), (".pi/agent/settings.json", '{"skills":["!a/b"]}'), (".codex/config.toml", "bad syntax!\n")):
        home = new_home(); (home / file).parent.mkdir(parents=True, exist_ok=True); (home / file).write_text(text); was = files(home); can = next(e for e in ask(home, "show", "pdf")["data"]["skills"][0]["each"] if e["agent"] == "opencode")["can"]
        ends = [ask(home, *args)["end"] for args in (["set", "pdf", "ask", "--agent", "opencode", "--preview"], ["set", "pdf", "ask", "--agent", "opencode"], ["undo"])]; seen.append((can, ends, files(home) == was))
    case("ask for OpenCode alone does what its preview says, whatever is wrong with another agent's settings", seen == [(["auto", "ask", "off"], ["Done"] * 3, True)] * 3, seen)
    # OpenCode reads the file in OPENCODE_CONFIG after the one this program writes. When this fails: `plan.stays_by`.
    home = new_home(); more = home / "more.json"; env = {"OPENCODE_CONFIG": str(more)}; seen = []
    for rule in ("allow", "deny"):
        more.write_text(json.dumps({"permission": {"skill": {"pdf": rule}}})); row = ask(home, "show", "pdf", more=env)["data"]["skills"][0]
        for whom, stand in (["--agent", "opencode"], next(e for e in row["each"] if e["agent"] == "opencode")), ([], row["all"]): seen.append((stand["can"], [to for to in ("auto", "ask", "off") if ask(home, "set", "pdf", to, *whom, "--preview", more=env)["end"] == "Done"], "more.json" in (stand["why"] or "")))
    case("a rule in a file OpenCode reads later leaves only what it says, and set does all that is offered", seen == [(["auto", "ask"], ["auto", "ask"], True)] * 2 + [(["off"], ["off"], True)] * 2, seen)
    home = new_home(); (home / ".pi/agent/settings.json").write_text('{"skills":["!sample-*"]}\n'); skill_at(home, ".agents/skills/sample-one", "sample-one")
    # The agent's own choice counts first: it is off for pi by that choice, whatever the pattern says. When this fails: `goal_of`.
    ask(home, "set", "sample-one", "off", "--agent", "pi"); can = ask(home, "show", "sample-one")["data"]["skills"][0]["all"]["can"]; done = ask(home, "set", "sample-one", "ask"); now = stands(home, "sample-one")[0][1]
    case("a pattern does not keep the others from ask when the agent it is about has its own off", (can, done["end"]) == (["ask", "off"], "Partial") and {("pi", True, "off"), ("claude", True, "ask")} <= set(now), [can, done["said"], now])

    # An installer writes the skills as their authors made them. When this fails: `wanted` in the package `app`, or the package `wants`.
    home = new_home(); wants = home / ".agents/wants.toml"
    wants.write_text('# mine\n[skills]\nnotes = "ask" # quiet\npdf = { from = "owner/repo", at = "auto", future = {} }\n\n[repos."~/src/shop"]\ndeploy = "off"\n')
    made = {name: (home / f".agents/skills/{name}/SKILL.md").read_text() for name in ("pdf", "notes")}
    for args in (("pdf", "ask", "--agent", "claude"), ("pdf", "ask", "--agent", "opencode"), ("pdf", "ask", "--agent", "codex")): ask(home, "set", *args)
    ask(home, "apply"); text, stood = wants.read_text(), {name: stands(home, name) for name in made}
    for name, what in made.items():
        subprocess.run(["rm", "-r", str(home / f".agents/skills/{name}")], check=True); skill_at(home, f".agents/skills/{name}", name).write_text(what)
    (home / ".claude/settings.json").unlink()
    fresh = {name: stands(home, name) for name in made}; ends = [ask(home, "apply")["end"], ask(home, "apply")["undo"]]
    case("apply puts back a choice for one agent, and a file of before the form had a number keeps its comments and other keys", ends == ["Done", None] and fresh != stood == {name: stands(home, name) for name in made} and wants.read_text() == text and text.startswith('# mine\n[skills]\nnotes = "ask" # quiet\npdf = { from = "owner/repo", at = "auto", future = {}, claude = "ask"') and text.endswith('[repos."~/src/shop"]\ndeploy = "off"\n'), [ends, text])
    ask(home, "set", "pdf", "off"); wants.write_text("form = 2\n" + wants.read_text()); was = files(home)
    said = [ask(home, *args) for args in (("set", "pdf", "auto"), ("apply",), ("undo",))]
    case("a choices file of a later form is left alone, and the answer says to update", all(a["end"] == "Failed" and "Update Skill Studio" in a["said"] for a in said) and files(home) == was and ask(home, "show", "pdf")["data"]["skills"][0]["all"]["can"] == [], said)


def settings_of_a_repo():
    # A repo's own settings decide for a session in it: checks/agents/repos.py asks the agents. When this fails: `scan.settings_files`, `plan.stays_by`, or for redo `unwelcome` in the package `app`.
    home = new_home(); repo = home / "r/a"; repo.mkdir(parents=True); (home / "r/.git").mkdir(); (home / "r/opencode.json").write_text('{"permission":{"skill":{"pdf":"allow"}}}')
    def there(*args): return json.loads(program(repo, home, *args).stdout)
    row = there("show", "pdf")["data"]["skills"][0]; was = files(home); no = [there("set", "pdf", "off", *more) for more in ([], ["--preview"], ["--agent", "opencode"])]; kept = files(home) == was
    made = ask(home, "set", "pdf", "off")["undo"]; ask(home, "undo"); offered = [n["args"] for n in there("history")["data"]["changes"][0]["next"]]; again = [there("redo", "--preview"), there("redo")]; no.append(there("apply"))
    def left(answer): return [(l["id"] and l["id"].replace(str(home), "~"), l["agent"]) for l in (answer["data"] or {"left": []})["left"]]
    case("where a repo's own settings keep a skill on, off is not offered below its top, set and apply name the file and do nothing, and redo names it and is Partial, as its preview", kept and "off" not in row["all"]["can"] and all(a["end"] == "Failed" and "~/r/opencode.json" in a["said"] for a in no) and offered == [["redo", made]]
         and all((a["end"], left(a)) == ("Partial", [("~/.agents/skills/pdf", "opencode")]) and "~/r/opencode.json" in a["said"] for a in again), [row["all"], no, offered, again])
    # A change is made again as it was made, wherever `redo` runs. What a repo's own copy is there is told. When these fail: `otherwise` in the package `app`.
    seen = []
    for agent, first, to in (("pi", None, "off"), ("codex", None, "ask"), ("opencode", None, "ask"), ("codex", "ask", "auto"), ("claude", "ask", "auto"), ("codex", None, "off")):
        home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); own = skill_at(home, "r/.agents/skills/pdf", "pdf", more="disable-model-invocation: true\n" if first else ""); (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True}))
        if first: (own.parent / "agents").mkdir(); (own.parent / "agents/openai.yaml").write_text("policy:\n  allow_implicit_invocation: false\n"); (repo / ".claude/skills").mkdir(parents=True); (repo / ".claude/skills/pdf").symlink_to("../../.agents/skills/pdf"); ask(home, "set", "pdf", first, "--agent", agent)
        made = ask(home, "set", "pdf", to, "--agent", agent)["undo"]; ask(home, "undo"); offered = [n["args"] for n in there("history")["data"]["changes"][0]["next"]]; again = [there("redo", "--preview"), there("redo")]
        want = ("Done", []) if (agent, to) == ("codex", "off") or agent == "claude" else ("Partial", [("~/r/.agents/skills/pdf", agent)])
        if offered != [["redo", made]] or any((a["end"], left(a)) != want or (want[1] and "~/r/.agents/skills/pdf" not in a["said"]) for a in again): seen.append([agent, to, offered, again])
    case("off, ask and auto are made again from a repo that has its own copy, and the answer and its preview name each copy that stands otherwise there", not seen, seen)
    home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); at = home / ".claude/plugins/cache/shop/tools/1.0.0"; skill_at(at, "skills/lint", "lint"); on = '{"enabledPlugins":{"tools@shop":true}}'
    for file, text in ((at / ".claude-plugin/plugin.json", '{"name":"tools","version":"1.0.0"}'), (home / ".claude/settings.json", on), (repo / ".claude/settings.json", on), (home / ".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(at), "version": "1.0.0"}]}}))): file.parent.mkdir(parents=True, exist_ok=True); file.write_text(text)
    ask(home, "set", "tools@shop", "off"); back = there("undo"); again = [there("redo", "--preview"), there("redo")]
    case("a plugin turned off again from a repo whose own settings turn it on is Partial, and that file is named", all((a["end"], left(a)) == ("Partial", [(None, "claude")]) and "tools@shop is on for Claude Code, by ~/r/.claude/settings.json" in a["said"] for a in again), again)
    case("undo and redo say of a plugin what is so in the folder they ran in, and not two things", all(re.findall("  tools@shop, .*", a["said"]) == ["  tools@shop, on, by ~/r/.claude/settings.json"] for a in (back, again[1])), [back, again])
    home = new_home(); repo = home / "b"; (repo / ".git").mkdir(parents=True); skill_at(home, "b/.agents/skills/mine", "mine"); skill_at(home, "work/mine", "mine"); (home / "a/.git").mkdir(parents=True)
    made = [json.loads(program(home / "a", home, *args).stdout)["end"] for args in (("add", "~/work/mine", "--here"), ("undo",))]; offered = [n["args"] for n in there("history")["data"]["changes"][0]["next"]]; again = [there("redo", "--preview"), there("redo")]
    case("what add --here put in one repo comes back by a redo from another that has a skill of that name", (made[1], [o[0] for o in offered], [left(a) for a in again]) == ("Done", ["redo"], [[], []]) and [a["end"] for a in again] == [made[0]] * 2 and (home / "a/.agents/skills/mine/SKILL.md").exists(), [made, offered, again])
    home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); (repo / ".claude").mkdir(); (repo / ".claude/settings.local.json").write_text('{"skillOverrides":{"pdf":"off"}}')
    def in_claude(answer): return [e["state"] for s in answer["data"]["skills"] if s["name"] == "pdf" for e in s["each"] if e["agent"] == "claude"]
    ask(home, "set", "pdf", "off"); back = there("undo"); lines = [l for l in back["said"].splitlines() if "Claude Code:" in l]
    case("what undo says of a skill is so in the folder it ran in", (back["end"], in_claude(back), in_claude(there("show", "pdf"))) == ("Done", ["off"], ["off"]) and len(lines) == 1 and "r/.claude/settings.local.json" in lines[0], back)
    # `add` from a repo that turns the skill off for one agent, and again. Then a change made in one repo and taken back and made again from another: only of what cannot be seen from there the text says how it is where it was made.
    home = new_home(()); repo = home / "r"; (repo / ".git").mkdir(parents=True); (repo / ".claude").mkdir(); (repo / ".claude/settings.json").write_text('{"skillOverrides":{"pdf":"off"}}'); skill_at(home, "work/pdf", "pdf")
    seen = [there(*args) for args in (("add", "~/work/pdf"), ("add", "~/work/pdf"), ("undo",), ("redo",))]; case("what add and redo say of a skill is so in the folder they ran in", all(as_listed(seen[i], "pdf") and "Claude Code: off" in seen[i]["said"] for i in (0, 1, 3)), seen)
    there("undo"); (home / "a/.git").mkdir(parents=True); program(home / "a", home, "add", "~/work/pdf", "--here"); seen = [there("undo"), there("redo")]
    case("of a skill that cannot be seen from the folder redo ran in, the text says how it stands where it is, and names that", ["In a session at ~/a:\n" in a["said"] for a in seen] == [False, True] and "Claude Code: on" in seen[1]["said"] and not seen[1]["data"]["skills"], seen)
    # A skills folder in the repo is closed. When this fails: `shut_to`.
    home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); (repo / ".agents/skills").mkdir(parents=True); ask(home, "set", "pdf", "off"); seen = []
    for turn in ("undo", "redo"):
        with closed(repo / ".agents/skills"): row = there("history")["data"]["changes"][0]; no = there(turn)
        seen.append(([n["args"][0] for n in row["next"]], "~/r/.agents/skills" in (row["why"] or ""), no["end"], [n["args"][0] for n in there("history")["data"]["changes"][0]["next"]])); there(turn)
    case("history offers undo and redo in a repo just when they would work there", seen == [([], True, "Failed", ["undo"]), ([], True, "Failed", ["redo"])], seen)
    # What is not known in a repo is named, and nothing is written for that agent. When this fails: `scan.own_agent_files` or `scan.shuts`.
    seen = []
    for agent, file, text in (("opencode", "r/.opencode/agents", None), *(("pi", ".pi/agent/trust.json", x) for x in ("{", "[]", '{"HOME/r": "true"}')), *(("grok", ".grok/trusted_folders.toml", x) for x in ("[folders", '[folders."HOME/r"]\ntrusted = "true"\ndecided_at = 1\n'))):
        home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); skill_at(home, "r/.agents/skills/own", "own")
        if text is None: (home / file).mkdir(parents=True); (home / file).chmod(0)
        else: (home / file).parent.mkdir(parents=True, exist_ok=True); (home / file).write_text(text.replace("HOME", str(home)))
        # pi reads its list wherever it starts, and with a bad one it does not start.
        at_home = next(e["state"] for e in ask(home, "show", "pdf")["data"]["skills"][0]["each"] if e["agent"] == agent); at_home = (at_home is None) == (agent == "pi") and (agent != "pi" or ask(home, "set", "pdf", "off", "--agent", "pi")["end"] == "Failed")
        rows = [next(e for e in there("show", name)["data"]["skills"][0]["each"] if e["agent"] == agent) for name in ("pdf", "own")]; no = there("set", "pdf", "off", "--agent", agent); lost = there("look")["data"]["unread"]
        ok = at_home and all(e["state"] is None and f"~/{file}" in e["why"] for e in rows) and no["end"] == "Failed" and f"~/{file}" in no["said"] and [u["path"] for u in lost if agent in u["agents"]] == [str(home / file)]
        if not ok: seen.append([agent, text, rows, no["said"], lost])
        (home / file).chmod(0o755)
    case("a folder of OpenCode's own agents that cannot be read, and a list of trusted folders that is not valid, are named, and how the agent stands is not known", not seen, seen)
    home = new_home(); repo = home / "r"; (repo / ".git").mkdir(parents=True); (repo / "a").mkdir(); (repo / "a/.agents/skills").mkdir(parents=True); skill_at(home, "r/a/.agents/skills/own", "own")
    (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True, str(repo / "a"): False})); repo = repo / "a"
    why = next(e["why"] for e in there("show", "own")["data"]["skills"][0]["each"] if e["agent"] == "pi")
    case("the folder that the person does not trust in pi is the one named", "until you trust ~/r/a in pi" in why, why)
    # When this fails: `can.refusal` for what is named, and `set` for the way out.
    home = new_home(); repo = Path(tempfile.mkdtemp(dir=BASE)).resolve(); (repo / ".git").mkdir(); (repo / "opencode.json").write_text('{"permission":{"skill":{"pdf":"allow"}}}'); skill_at(home, "more/extra", "extra"); skill_at(repo, "own/mine", "mine")
    (repo / ".pi").mkdir(); (repo / ".pi/settings.json").write_text(json.dumps({"skills": [str(home / "more"), "../own"]})); (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True}))
    no, extra, mine = there("set", "pdf", "off"), there("set", "extra", "off", "--agent", "pi"), there("set", "mine", "off", "--agent", "pi"); both, one = there("set", "pdf", "mine", "off"), there("set", "pdf", "off", "--agent", "opencode")
    ways = [[n["say"].partition(": ")[2] for n in a["next"] if not n["args"]] for a in (no, extra, mine, both, one)]
    case("the command for the home folder is offered whole from a repo that lies elsewhere, just for the skill it works for there", ways == [["cd ~ && skill-studio set pdf off"], [], [], ["cd ~ && skill-studio set pdf off"], ["cd ~ && skill-studio set pdf off --agent opencode"]], [ways, both])
    was = (repo / "opencode.json").read_text(); (repo / "opencode.json").write_text("{"); shut = [there("set", *words, "off", "--agent", "opencode") for words in (["pdf"], ["mine"], ["pdf", "notes"])]; (repo / "opencode.json").write_text(was); ways = [[n["say"].partition(": ")[2] for n in a["next"]] for a in shut]
    case("nor is it left out where the repo's settings cannot be read", [a["end"] for a in shut] == ["Failed"] * 3 and ways == [["cd ~ && skill-studio set pdf off --agent opencode"], [], [f"cd ~ && skill-studio set {n} off --agent opencode" for n in ("pdf", "notes")]], shut)
    said = {agent: ask(home, "set", "pdf", "off", *(["--agent", agent] if agent else []))["said"] for agent in ("claude", "codex", "opencode", "pi", "grok", "")}; but = {agent: re.findall("unless a repo's own ([a-z ]+) still", text) for agent, text in said.items()}
    case("off says what of a repo's own can still have the skill, for the agents it is about", but == {"claude": ["settings"], "codex": [], "opencode": ["settings"], "pi": ["settings or copy"], "grok": [], "": ["settings or copy"]}, said)
    case("off for a skill in a folder that pi's settings in the repo name is refused with that file and that entry", all(a["end"] == "Failed" and f"{repo}/.pi/settings.json" in a["said"] and f'"{entry}"' in a["said"] for a, entry in ((extra, home / "more"), (mine, "../own"))), [extra, mine])


def git_in(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, env={"HOME": str(repo.parent), "PATH": "/usr/bin:/bin"})


def one_repo_alone():
    # checks/agents/repos.py asks the agents whether what is written holds. When these fail: core/app/here.blood.
    def two_repos():
        home = new_home()
        for name in ("a", "b"):
            (home / name / "deep").mkdir(parents=True)
            git_in(home / name, "init", "-q")
            skill_at(home, f"{name}/.agents/skills/own", "own")
        (home / ".pi/agent/trust.json").write_text(json.dumps({str(home): True}))
        (home / ".grok/trusted_folders.toml").write_text("".join(f'[folders."{home / name}"]\ntrusted = true\ndecided_at = 1798585177\n' for name in ("a", "b")))
        return home
    def at(home, folder, *args): return json.loads(program(home / folder, home, *args).stdout)
    def row(home, folder, name): return next(s for s in at(home, folder, "show", name)["data"]["skills"] if s["name"] == name)
    def states(home, folder, name): return {e["agent"]: e["state"] for e in row(home, folder, name)["each"]}
    def written(home): return {str(p): p.is_file() and p.read_bytes() for name in ("a", "b") for p in (home / name).rglob("*")}
    # Git tracks even a file named "local". Neither a preview nor a refusal
    # may save a choice or change either checkout. When this fails: shared_settings.
    home = two_repos()
    repo = home / "a"
    for folder in (repo, home / "b"):
        (folder / ".claude").mkdir()
        (folder / ".claude/skills").symlink_to("../.agents/skills")
    local, config = repo / ".claude/settings.local.json", repo / "opencode.json"
    for path in (local, config): path.write_text("{}\n")
    git_in(repo, "add", "-A")
    git_in(repo, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "settings")
    for name, agent, path in (("own", "claude", local), ("pdf", "opencode", config)):
        args = ["set", name, "off", "--here", "--agent", agent]
        expected = [{"path": str(path), "tracked": True}]
        was, history = files(home), past(home)
        preview = at(home, "a/deep", *args, "--preview")
        no = at(home, "a/deep", *args)
        case(f"{agent} names the tracked file before writing and waits for consent",
             preview["end"] == "Done" and no["end"] == "Failed" and no.get("error") == "shared_settings"
             and all(a.get("shared_settings") == expected and a["undo"] is None for a in (preview, no))
             and no["data"] is None and files(home) == was and past(home) == history, [preview, no])
        yes = at(home, "a/deep", *no["next"][0]["args"])
        here, there = states(home, "a", name), states(home, "b", name)
        back = ask(home, "undo", yes["undo"])
        case(f"{agent} changes one repo with consent and undo restores its files",
             yes["end"] == back["end"] == "Done" and here[agent] == "off" and there[agent] == "auto"
             and files(home) == was, [yes, here, there, back])
    redo = ask(home, "redo")
    case("redo checks the settings again before writing", redo.get("error") == "shared_settings" and files(home) == was, redo)
    args = ["set", "pdf", "ask", "--here", "--agent", "claude"]
    no_git = json.loads(run(home, *args, "--repo", str(repo), "--json", path="/missing").stdout)
    case("without Git the command reports unknown tracking and waits",
         no_git["end"] == "Failed" and no_git.get("shared_settings") == [{"path": str(local), "tracked": None}] and files(home) == was, no_git)
    at(home, "a", *args, "--allow-shared")
    no = at(home, "a", "set", "pdf", "auto", "--here", "--agent", "claude")
    kept = states(home, "a", "pdf")["claude"]
    local.unlink()
    held = at(home, "b", "apply")
    missing = not local.exists()
    put = at(home, "b", *held["next"][0]["args"])
    case("removing a shared rule and restoring a missing tracked file both need fresh consent",
         no.get("error") == held.get("error") == "shared_settings" and kept == "ask" and missing
         and put["end"] == "Done" and states(home, "a", "pdf")["claude"] == "ask" and ask(home, "apply")["undo"] is None, [no, held, put])
    home = two_repos(); done = at(home, "a/deep", "set", "pdf", "off", "--here"); here, there = states(home, "a", "pdf"), states(home, "b", "pdf")
    case("off for one repo is off there for the agents that can, names the others, and leaves every other folder alone", done["end"] == "Partial" and {a for a, s in here.items() if s == "off"} == {"claude", "opencode"} and set(there.values()) == {"auto"}
         and {l["agent"] for l in done["data"]["left"]} == {"codex", "pi", "grok"} and "a/opencode.json" in done["said"], [done["said"], here, there])
    # The person, or a checkout of another branch, takes the lines out. Another repo that is gone stops nothing.
    at(home, "b", "set", "pdf", "off", "--here"); shutil.rmtree(home / "b"); (home / "a/opencode.json").unlink(); (home / "a/.claude/settings.local.json").unlink(); back = at(home, ".", "apply"); again = at(home, "a", "apply")
    case("apply puts a choice for one repo back from another folder, says which repo is gone, and then has nothing to do", back["end"] == again["end"] == "Done" and "~/b" in back["said"] and states(home, "a", "pdf") == here and again["undo"] is None, [back, again])
    home = two_repos(); was = written(home); at(home, "a", "set", "pdf", "off", "--here"); first = past(home)[0]["id"]; at(home, "b", "set", "pdf", "off", "--here"); one = ask(home, "undo", first); left = (states(home, "a", "pdf")["claude"], states(home, "b", "pdf")["claude"]); ask(home, "undo")
    case("a choice for one repo is taken back while a later one for another repo stays, and undo leaves both repos as they were", one["end"] == "Done" and left == ("auto", "off") and written(home) == was, [one, left])
    # The same command without --here, in the repo and outside it.
    home = two_repos(); at(home, "a", "set", "pdf", "off", "--here"); no = at(home, "a", "set", "pdf", "auto", "--agent", "claude"); way = [n["args"] for n in no["next"] if n["args"]]; away = ask(home, "set", "pdf", "auto")
    case("while a choice for this repo decides, set refuses and offers itself with --here, which then works", (no["end"], way) == ("Failed", [["set", "pdf", "auto", "--here", "--agent", "claude"]]) and "~/a keeps" in away["said"] and at(home, "a", *way[0])["end"] == "Done" and states(home, "a", "pdf")["claude"] == "auto", [no, away])
    # Off everywhere, on in one repo. All the lines go at once, as on a new Mac.
    home = two_repos(); ask(home, "set", "pdf", "off", "--agent", "claude"); on = at(home, "a", "set", "pdf", "auto", "--here"); clean = not (home / "a/opencode.json").exists(); idle = at(home, "a", "apply")["undo"]
    for file in (home / ".claude/settings.json", home / "a/.claude/settings.local.json"): file.unlink()
    back = at(home, "a", "apply"); case("off everywhere and on in one repo both come back by apply, run in that repo", on["end"] == back["end"] == "Done" and clean and idle is None and (states(home, "a", "pdf")["claude"], states(home, "b", "pdf")["claude"]) == ("auto", "off"), [on, back])
    # What is offered is what works: for a global skill and the repo's own, below the top too, with a rule of the repo's that goes before ours, and after a choice.
    home = two_repos(); (home / "a/.opencode").mkdir(); (home / "a/.opencode/opencode.json").write_text('{"permission":{"skill":{"own":"allow"}}}'); at(home, "a", "set", "pdf", "ask", "--here"); unlike = []
    for name in ("pdf", "own"):
        for folder in ("a", "a/deep"):
            s = row(home, folder, name)
            for whom, stand in [([], s["all"])] + [(["--agent", e["agent"]], e) for e in s["each"]]:
                for to in ("auto", "ask", "off"):
                    end = at(home, folder, "set", name, to, "--here", "--preview", *whom)["end"]
                    # An agent that stands so already by what holds everywhere has nothing to choose, and nothing to refuse.
                    if whom and not stand["loads"]: continue
                    if (to in stand["can_here"]) != (end in ("Done", "Partial")) and not (end in ("Done", "Partial") and stand["state"] == to): unlike.append([name, folder, whom, to, stand, end])
    case("can_here is exactly what set --here accepts", not unlike and ask(home, "show", "pdf")["data"]["skills"][0]["all"]["can_here"] == [], unlike)
    # In a worktree Claude Code goes by the file of the main folder.
    home = two_repos()
    git_in(home / "a", "add", "-A")
    git_in(home / "a", "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "x")
    git_in(home / "a", "worktree", "add", "-q", "../wt")
    at(home, "wt", "set", "pdf", "off", "--here"); kept = tomllib.loads((home / ".agents/wants.toml").read_text())["repos"]; idle = ask(home, "apply")
    case("in a worktree the choice for Claude Code is kept with the main folder, and apply has nothing to do", kept == {"~/a": {"pdf": {"claude": "off"}}, "~/wt": {"pdf": "off"}} and (states(home, "wt", "pdf")["claude"], states(home, "a", "pdf")["claude"]) == ("off", "off") and idle["undo"] is None, [kept, idle])
    no = [ask(home, "set", "pdf", "off", "--here"), at(home, "a", "set", "pdf", "off", "--here", "--agent", "codex")]; case("in the home folder, and for an agent without a setting for one repo, --here changes nothing", all(a["end"] == "Failed" for a in no) and "Codex" in no[1]["said"], no)
    # Both checkouts write the same line of the same file, so the newest of them goes first. When this fails: `change.same`.
    for words in (["wt", "auto"], ["a", "off"], ["wt", "ask"], ["wt", "off"]): last = at(home, words[0], "set", "pdf", words[1], "--here", "--agent", "claude")
    older = [c["id"] for c in ask(home, "history")["data"]["changes"] if c["asked"].startswith("set pdf off") and c["asked"].endswith("in ~/a")][0]; no = [(at(home, "b", "undo", older), last["undo"])]
    # The later one found Claude Code off already, and wrote for OpenCode alone.
    while ask(home, "undo")["end"] == "Done": pass
    older, last = (at(home, folder, "set", "pdf", "off", "--here")["undo"] for folder in ("a", "wt")); no.append((at(home, "b", "undo", older), last))
    case("a choice made in the main folder is not taken back under a later one made in a worktree", all(a["end"] == "Failed" and a["next"][0]["args"] == ["undo", by] for a, by in no) and states(home, "wt", "pdf")["claude"] == "off", no)
    # A skill of each repo's own goes by its path in one file of the person's.
    home = two_repos(); older = at(home, "a", "set", "own", "off", "--here")["undo"]; at(home, "b", "set", "own", "off", "--here"); one = ask(home, "undo", older)
    case("nor does a choice for one repo's own skill stand in the way of another repo's", one["end"] == "Done" and (states(home, "a", "own")["codex"], states(home, "b", "own")["codex"], states(home, "b", "own")["grok"]) == ("auto", "off", "off"), one)
    # A repo's settings file that is a link to the person's own holds in every folder.
    home = two_repos(); (home / ".claude/settings.json").write_text("{}"); (home / "a/.claude").mkdir(exist_ok=True); (home / "a/.claude/settings.local.json").symlink_to(home / ".claude/settings.json"); was = files(home)
    no = at(home, "a", "set", "pdf", "off", "--here", "--agent", "claude"); (home / ".agents/wants.toml").write_text('form = 1\n[repos."~/a"]\npdf = { claude = "off" }\n'); left = ask(home, "apply"); (home / ".agents/wants.toml").unlink()
    case("a repo's settings file that leads out of it is not written, and where it leads is named", all(a["end"] == "Failed" and "~/.claude/settings.json" in a["said"] for a in (no, left)) and files(home) == was and all("off" not in e["can_here"] for e in row(home, "a", "pdf")["each"] if e["agent"] == "claude"), [no, left])
    # On in one repo while it is off everywhere, asked for twice.
    home = two_repos(); ask(home, "set", "pdf", "off", "--agent", "claude"); at(home, "a", "set", "pdf", "auto", "--here", "--agent", "claude"); was = files(home); twice = at(home, "a", "set", "pdf", "auto", "--here", "--agent", "claude")
    case("the same choice asked for again changes nothing", twice["end"] == "Done" and twice["undo"] is None and files(home) == was, twice)
    # The choice in the file is another one since. When this fails: `unwelcome`.
    home = two_repos(); wants = home / ".agents/wants.toml"; wants.write_text('form = 1\n[repos."~/a"]\npdf = "off"\n[repos."~/b"]\npdf = "off"\n'); ask(home, "apply"); ask(home, "undo"); fine = [at(home, folder, "redo", "--preview")["end"] for folder in (".", "a", "b")] + [at(home, "b", "redo")["end"]]; ask(home, "undo")
    wants.write_text('form = 1\n[repos."~/a"]\npdf = "off"\n[repos."~/b"]\npdf = "auto"\n'); no = [at(home, folder, "redo", *more) for folder in (".", "b") for more in (["--preview"], [])]
    case("an apply for two repos is made again from any folder, and not against what the file asks for one of them now", fine == ["Done"] * 4 and all(a["end"] == "Failed" and "now asks" in a["said"] for a in no), [fine, no])
    # What history calls in effect is so. An agent without a line of its own for the choice goes by the header, and nothing is recorded for it. One that takes such a line out leans on the header or the settings for every folder: these are not taken back under it.
    held = []
    for agent in ("pi", "opencode"):
        home = two_repos(); first = at(home, "a", "set", "own", "ask")["undo"]; was = files(home); idle = at(home, "a", "set", "own", "ask", "--here", "--agent", agent); same = files(home) == was
        for word in ("off", "ask"): at(home, "a", "set", "own", word, "--here", "--agent", agent)
        no = at(home, "a", "undo", first); held.append((idle["end"], idle["undo"], same, "disable-model-invocation" in idle["said"], no["end"], states(home, "a", "own")[agent])); held.append(idle["said"])
    home = two_repos(); ids = [at(home, where, "set", "pdf", word, "--agent", "claude", *here)["undo"] for where, word, *here in ((".", "off"), (".", "auto"), ("a", "off", "--here"), ("a", "auto", "--here"))]; no = at(home, "a", "undo", ids[1])
    case("a choice for one repo that only the header or a setting for every folder holds is not recorded, and none in effect loses what it leans on", held[::2] == [("Done", None, True, True, "Failed", "ask")] * 2 and no["end"] == "Failed" and states(home, "a", "pdf")["claude"] == "auto", [held, no])
    # A plain choice and one for a repo alone go newest first, whichever came first, also where the header has no name. When this fails: `change.same`.
    held = []
    for steps in ([("own", "ask"), ("own", "off", "--here", "--agent", "pi"), ("own", "ask", "--here", "--agent", "pi")], [("pdf", "ask", "--here", "--agent", "claude"), ("pdf", "off", "--agent", "codex"), ("pdf", "auto")]):
        home = two_repos(); (home / "a/.agents/skills/own/SKILL.md").write_text("---\ndescription: About own.\n---\nUse own.\n"); ids = [at(home, "a" if step[0] == "own" or "--here" in step else ".", "set", *step)["undo"] for step in steps]
        no = at(home, "a", "undo", ids[0]); held.append(all(ids) and no["end"] == "Failed" and no["next"][0]["args"] == ["undo", ids[-1]]); held.append([ids, no])
    case("a plain choice and one for one repo alone are taken back newest first, and the refusal names the one to take back before", held[::2] == [True, True], [held[::2], held])
    # Another branch, where OpenCode reads another file of the same repo. Both choices are one entry of the wants file.
    home = two_repos(); first = at(home, "a", "set", "pdf", "off", "--here", "--agent", "opencode")["undo"]; (home / "a/opencode.json").unlink(); (home / "a/opencode.jsonc").write_text('{"permission":{"skill":{"pdf":"allow"}}}')
    again = at(home, "a", "set", "pdf", "off", "--here", "--agent", "opencode"); no = at(home, "a", "undo", first)
    case("a choice for a repo is not taken back under a later one kept in another file", again["end"] == "Done" and no["end"] == "Failed" and no["next"][0]["args"] == ["undo", again["undo"]], [again, no])
    # One `apply` puts back another skill here and this skill elsewhere.
    home = two_repos(); one = lambda where, name, to: at(home, where, "set", name, to, "--here", "--agent", "opencode"); one("a", "notes", "off"); one("b", "pdf", "off"); one("a", "pdf", "off"); mine = one("a", "pdf", "auto")["undo"]
    for name in ("a", "b"): (home / name / "opencode.json").write_text("{}")
    put = ask(home, "apply"); back = at(home, "a", "undo", mine)
    case("an apply for another skill of this repo, and for this skill in another repo, holds no choice back", put["undo"] and back["end"] == "Done" and [states(home, *x)["opencode"] for x in (("a", "pdf"), ("a", "notes"), ("b", "pdf"))] == ["off"] * 3, [put, back])
    # What was asked of all leaves the choice of each agent that cannot do it. The lines go, as on a new Mac.
    home = two_repos(); (home / "a/.claude").mkdir(); (home / "a/.claude/skills").symlink_to("../.agents/skills"); at(home, "a", "set", "own", "off", "--here", "--agent", "pi"); at(home, "a", "set", "own", "ask", "--here"); one = tomllib.loads((home / ".agents/wants.toml").read_text())["repos"]["~/a"]["own"]; (home / "a/.pi/settings.json").unlink(); ask(home, "apply"); after = states(home, "a", "own")
    home = two_repos(); at(home, "a", "set", "pdf", "off", "--here"); at(home, "a", "set", "pdf", "ask", "--here"); all_of = tomllib.loads((home / ".agents/wants.toml").read_text())["repos"]["~/a"]["pdf"]
    case("a choice for one repo and all agents leaves the saved choice of each that did not get it", (one, after["pi"], after["claude"]) == ({"all": "ask", "pi": "off"}, "off", "ask") and all_of == {"all": "ask", "opencode": "off"}, [one, after, all_of])
    # What Codex's file beside the skill says, and OpenCode's own key in its header.
    home = two_repos(); at(home, "a", "set", "own", "ask"); skill_at(home, ".agents/skills/pdf", "pdf", 'metadata:\n  opencode/autoinvoke: "false"\n'); back = []
    for name, agent in (("own", "codex"), ("pdf", "opencode")): at(home, "a", "set", name, "off", "--here", "--agent", agent); back.append((states(home, "a", name)[agent], at(home, "a", "set", name, "ask", "--here", "--agent", agent)["end"], states(home, "a", name)[agent]))
    case("a choice for one repo goes back to ask where that is what the agent reads beside the settings", back == [("off", "Done", "ask")] * 2, back)
    # A person takes out the lines of another repo's skill of that name.
    home = two_repos(); at(home, "b", "set", "own", "off", "--here"); at(home, "a", "set", "own", "off", "--here"); ask(home, "undo"); rows = home / ".codex/config.toml"; ignored = home / ".grok/config.toml"; theirs = f"{home}/b/.agents/skills/own"; cut = theirs in rows.read_text() and theirs in ignored.read_text()
    rows.write_text(""); ignored.write_text(""); redone = [at(home, "a", "redo", *more)["end"] for more in (["--preview"], [])]
    case("a choice for one repo is made again though another repo's line for a skill of that name was taken out by hand", cut and redone == ["Done"] * 2 and [states(home, name, "own")["codex"] for name in ("a", "b")] == ["off", "auto"], [cut, redone, at(home, "a", "redo")])
    # From a folder below the top that has settings of its own, or where pi does not go by the repo's.
    home = two_repos(); (home / "a/deep/opencode.json").write_text('{"permission":{"skill":{"pdf":"allow"}}}'); ends = [[at(home, "a/deep", "set", name, "off", "--here", "--agent", agent, *more) for more in (["--preview"], [], [])] for name, agent in (("own", "pi"), ("pdf", "opencode"))]
    case("the preview, the change and the same again say alike what does not hold in the folder below", all(a["end"] == "Partial" and [l["agent"] for l in a["data"]["left"]] == [agent] for agent, three in zip(("pi", "opencode"), ends) for a in three), [[(a["end"], a["said"]) for a in three] for three in ends])
    # What cannot be read stops the command for every agent.
    (home / "a/opencode.json").write_text("{}")
    with closed(home / "a/opencode.json"): shut = [row(home, "a", "pdf")["all"]["can_here"], at(home, "a", "set", "pdf", "off", "--here")["end"]]
    case("nothing is offered for all while a settings file of one agent cannot be read", shut == [[], "Failed"], shut)


def past(home, *args):
    """The changes that `history` shows, newest first."""
    rows = ask(home, "history", *args)["data"]["changes"]
    # An undo that is offered is one that `undo --preview` would do, and one that is not says why. When this fails: `stands` in the package `app`.
    for row in rows:
        ways = [n["args"] for n in row["next"]]
        if row["state"] in ("in-effect", "unfinished") and (["undo", row["id"]] in ways) != (ask(home, "undo", row["id"], "--preview")["end"] == "Done") or not (row["next"] or row["why"]): case("each row of history has its way back, or why not", False, row)
    # The same for redo, which is about one change.
    offers = [row["id"] for row in rows if ["redo", row["id"]] in [n["args"] for n in row["next"]]]; again = ask(home, "redo", "--preview")
    if not args and (len(offers) != (again["end"] == "Done") or any(id not in again["said"] for id in offers)): case("history offers redo just when redo would work, and for the change it is about", False, [offers, again])
    return rows


def any_one_change():
    # Three changes, each about another skill and many of them in the same settings file, and a person's or an agent's own edit in between. The one in the middle is taken back, and the home must hold what
    # one holds where that command never ran: every byte, but for the blanks and empty objects of JSON. When these fail: `change.planned` and `change.taken_back`, then `change.same`.
    seed = random.randrange(10**6); pick = random.Random(seed); lost = []
    choices = ["off", "ask", "off --agent claude", "off --agent codex", "off --agent pi", "off --agent grok", "off --agent opencode"]
    def one(sets, by_hand):
        homes = [new_home(("pdf", "notes", "lint")) for _ in range(2)]
        for home in homes:
            (home / ".claude/settings.json").write_text('{\n  "model": "x"\n}\n'); (home / ".codex/config.toml").write_text('model = "x"\n')
        first, made, all_three = files(homes[0]), [], None
        for home in homes:
            for n, words in enumerate(sets):
                if home == homes[0] or n != 1:
                    done = ask(home, "set", *words.split())
                    if home == homes[0]: made.append(done["undo"])
                if n == by_hand:
                    # Another model, and the entries lined up in another way.
                    for file, was, now in ((".claude/settings.json", '": "', '":   "'), (".codex/config.toml", "enabled = ", "enabled   = "), (".config/opencode/opencode.json", '": "', '":   "')):
                        if (home / file).exists(): (home / file).write_text((home / file).read_text().replace('"x"', '"another"').replace(was, now))
        all_three = files(homes[0]); back = ask(homes[0], "undo", made[1]); without = files(homes[0], True)
        states = [row["state"] for row in past(homes[0])]
        again = ask(homes[0], "redo")
        if (back["end"], without, states, again["end"], files(homes[0])) != ("Done", files(homes[1], True), ["in-effect", "taken-back", "in-effect"], "Done", all_three): lost.append([sets, by_hand, back["said"][:300], sorted(set(without.items()) ^ set(files(homes[1], True).items())), states, again["said"][:200], files(homes[0]) == all_three])
        # Taken back from the oldest on, all three leave what was there before, but for what was written by hand.
        ends = [ask(homes[0], "undo", id)["end"] for id in made]
        if ends != ["Done"] * 3 or (by_hand is None and {k: v for k, v in files(homes[0]).items() if k.endswith("SKILL.md")} != {k: v for k, v in first.items() if k.endswith("SKILL.md")}): lost.append([sets, by_hand, ends])
    jobs = []
    for _ in range(14):
        skills = ["pdf", "notes", "lint"]; pick.shuffle(skills)
        jobs.append(([f"{skill} {pick.choice(choices)}" for skill in skills], pick.choice([None, 0, 1, 2])))
    with concurrent.futures.ThreadPoolExecutor(4) as pool: list(pool.map(lambda job: one(*job), jobs))
    case(f"of three changes the one in the middle goes and comes back, and the files hold every byte they must (seed {seed})", not lost, lost[:2])

    # A later command, and then a person, wrote the same setting. When these fail: `change.same`, `change.rewritten`, or `in_the_way` in the package `app`.
    home = new_home(); first = ask(home, "set", "pdf", "off", "--agent", "claude")["undo"]; other = ask(home, "set", "notes", "off", "--agent", "claude")["undo"]; last = ask(home, "set", "pdf", "auto")["undo"]; was = files(home)
    no = ask(home, "undo", first)
    case("undo under a later change of the same setting changes nothing, and names that change", no["end"] == "Failed" and last in no["said"] and no["next"][0]["args"] == ["undo", last] and files(home) == was, no)
    case("history says why in the place of undo, for one skill and the newest two", [(row["id"], bool(row["next"]), last in (row["why"] or "")) for row in past(home, "pdf")] == [(last, True, False), (first, False, True)] and [row["id"] for row in past(home, "--limit", "2")] == [last, other], past(home))
    case("once that one is taken back, it can be, and a second time is a success", [ask(home, "undo", id)["end"] for id in (last, first, first)] == ["Done"] * 3)
    settings = home / ".claude/settings.json"; settings.write_text(settings.read_text().replace('"off"', '"name-only"')); was = files(home); no = ask(home, "undo", other)
    case("a setting a person wrote since stays, and undo says what it is and was", no["end"] == "Failed" and '"name-only"' in no["said"] and '"off"' in no["said"] and files(home) == was, no)

    # A person lined up the entry of another skill. When this fails: `change.taken_back`, which may write a list anew only when it is as the change left it.
    lost = []
    for agent, file, was, now in (("codex", ".codex/config.toml", 'name = "pdf"', 'name    = "pdf"'), ("pi", ".pi/agent/settings.json", '"!pdf",', '"!pdf"   ,'), ("opencode", ".config/opencode/opencode.json", '"pdf": ', '"pdf":    ')):
        home = new_home(("pdf", "notes", "lint")); (home / file).parent.mkdir(parents=True, exist_ok=True); last = [ask(home, "set", name, "off", "--agent", agent)["undo"] for name in ("pdf", "notes", "lint")][2]
        text = (home / file).read_text(); (home / file).write_text(text.replace(was, now)); back = ask(home, "undo", last); left = (home / file).read_text()
        if was not in text or back["end"] != "Done" or now not in left or "notes" not in left or "lint" in left: lost.append([agent, back["said"], left])
    case("the spacing a person gave another skill's entry stays through undo, in Codex, pi and OpenCode", not lost, lost)

    # A person's comment on a line that goes. When this fails: `yaml_key` and `cut` in the package `keys`.
    home = new_home(("pdf", "notes", "lint")); ids = [ask(home, "set", name, "ask")["undo"] for name in ("pdf", "notes", "lint")]
    both = [home / ".agents/skills/notes" / file for file in ("SKILL.md", "agents/openai.yaml")]
    for file in both: file.write_text(re.sub("(invocation: (true|false))", r"\1 # mine", file.read_text()))
    ask(home, "undo", ids[1]); first = [file.read_text() for file in both]; ask(home, "redo"); ask(home, "set", "notes", "auto")
    case("a comment beside a key stays when undo, or set auto, takes the key out", first == ["---\nname: notes\ndescription: About notes.\n# mine\n---\nUse notes.\n", "policy:\n  # mine\n"] and "# mine" in both[0].read_text(), [first, both[0].read_text()])

    # A comment in what this program made: before the braces of its object, and inside its list. When this fails: `keys.keeps`, `keys.cut`, or `change.taken_back`, which leaves such an object in the file and takes out its entries.
    lost = []
    for agent, file, was, now in (("opencode", ".config/opencode/opencode.json", '"skill": {', '"skill": /* mine */ {'), ("opencode", ".config/opencode/opencode.json", '"deny"', '"deny" /* mine */'), ("grok", ".grok/config.toml", '["pdf"', '[ # mine\n"pdf"')):
        home = new_home(); (home / file).parent.mkdir(parents=True, exist_ok=True); id = ask(home, "set", "pdf", "off", "--agent", agent)["undo"]; text = (home / file).read_text(); (home / file).write_text(text.replace(was, now)); back = ask(home, "undo", id); left = (home / file).read_text()
        if was not in text or back["end"] != "Done" or "mine" not in left or "pdf" in left: lost.append([agent, back["said"], left])
    case("a comment in an object or a list that a change made stays when it is taken back", not lost, lost)

    # Settings kept elsewhere behind a link, and moved. When this fails: `change.planned`, where a file is gone.
    home = new_home(); settings = home / ".claude/settings.json"; old, new = home / "dots/a.json", home / "dots/b.json"; old.parent.mkdir(); old.write_text("{}\n"); settings.symlink_to(old)
    git_in(old.parent, "init", "-q")
    git_in(old.parent, "add", old.name)
    # Limit writes the same file as set. Consent follows the link and lasts for one change.
    was = files(home)
    args = ["limit", "claude", "0.02"]
    preview, no = ask(home, *args, "--preview"), ask(home, *args)
    case("a limit names the linked setting and waits for consent",
         preview["end"] == "Done" and no.get("error") == "shared_settings" and files(home) == was
         and all(a.get("shared_settings") == [{"path": str(old), "tracked": True}] for a in (preview, no)), (preview, no))
    yes = ask(home, *no["next"][0]["args"])
    changed = json.loads(old.read_text()).get("skillListingBudgetFraction")
    same = ask(home, *args)
    back = ask(home, "undo")
    case("a confirmed limit changes the linked file once and undo restores it",
         yes["end"] == same["end"] == back["end"] == "Done" and yes["undo"] and same["undo"] is None
         and changed == 0.02 and settings.is_symlink() and files(home) == was, (yes, same, back))
    was = files(home)
    no = ask(home, "set", "pdf", "off", "--agent", "claude")
    case("a personal setting linked to a tracked file waits for consent before saving the choice",
         no.get("error") == "shared_settings" and not no["undo"] and files(home) == was, no)
    yes = ask(home, *no["next"][0]["args"])
    case("consent changes the linked file", yes["end"] == "Done" and json.loads(old.read_text())["skillOverrides"]["pdf"] == "off", yes)
    id = yes["undo"]; old.rename(new); settings.unlink(); settings.symlink_to(new); was = files(home); no = ask(home, "undo", id)
    case("undo of a setting whose file was moved says where it is now, and changes nothing", no["end"] == "Failed" and "dots/b.json" in no["said"] and files(home) == was and not past(home)[0]["next"], no)

    # A command that stores every choice, but writes only one. When these fail: `skill` of `change.Set`, which `fulfil` in the package `app` gives, or `back` in `change.ready`.
    home = new_home(); settings = home / ".claude/settings.json"; [ask(home, "set", name, "off", "--agent", "claude") for name in ("pdf", "notes")]
    without = json.dumps({"skillOverrides": {"pdf": "off"}}); settings.write_text(without); id = ask(home, "apply")["undo"]
    case("history shows an apply with the skill it wrote, and not with the others", past(home)[0]["skills"] == ["notes"] and id not in [row["id"] for row in past(home, "pdf")], past(home))
    settings.write_text(without); row = past(home)[0]; none = ask(home, "undo", id)
    case("a change that somebody else put back is still the one undo ends, and undo says there was nothing to take back", (row["state"], [n["args"] for n in row["next"]]) == ("in-effect", [["undo", id]]) and none["said"].startswith("There was nothing to take back") and settings.read_text() == without, [row, none])

    # `apply` puts two of three choices back, and the third is changed later. When this fails: the hopes that `commit` in the package `app` records.
    home = new_home(("pdf", "notes", "lint")); settings = home / ".claude/settings.json"; [ask(home, "set", name, "off", "--agent", "claude") for name in ("pdf", "notes", "lint")]
    settings.write_text('{"skillOverrides": {"lint": "off"}}'); id = ask(home, "apply")["undo"]; ask(home, "set", "lint", "auto", "--agent", "claude"); ask(home, "undo", id)
    offered = ask(home, "redo", "--preview"); again = ask(home, "redo")
    case("redo makes an apply again though another choice, which it wrote nothing for, was changed since", (offered["end"], again["end"], json.loads(settings.read_text())["skillOverrides"]) == ("Done", "Done", {"pdf": "off", "notes": "off"}), [offered["said"], again["said"], settings.read_text()])

    # A choice written by hand after the undo. When this fails: `unwelcome` in the package `app`.
    home = new_home(); [ask(home, "set", name, "off", "--agent", "pi") for name in ("notes", "pdf")]; ask(home, "undo"); wants = home / ".agents/wants.toml"; wants.write_text(wants.read_text() + 'pdf = "ask"\n'); was = files(home)
    row = past(home)[0]; no = [ask(home, "redo", *more) for more in (["--preview"], [])]
    case("a redo against a choice made by hand since is not offered, and its preview and redo say why", row["next"] == [] and "wants.toml" in row["why"] and all(a["end"] == "Failed" and a["next"][0]["args"] == ["apply"] for a in no) and files(home) == was, [row, no])

    # pi's own switch names a skill by its path. When this fails: as above.
    home = new_home(); pi = home / ".pi/agent/settings.json"; [ask(home, "set", name, "auto") for name in ("pdf", "notes")]; rows = []
    for listed in (["-skills/pdf/SKILL.md"], ["-skills/pdf/SKILL.md", "!notes"]): pi.write_text(json.dumps({"skills": listed})); ask(home, "apply"); rows.append(past(home)[0]["skills"])
    case("history shows an apply with the skills it wrote for, also where pi names one by its path", rows == [["pdf"], ["pdf", "notes"]] and len(past(home, "pdf")) == 3, rows)

    # A run killed after its undo was recorded as done, and before its folder got its name, with a file of the Mac's own beside it. When this fails: `change.entry`, `change.end` or `change.folders`.
    home = new_home(); ids = [ask(home, "set", name, "off", "--agent", "claude")["undo"] for name in ("pdf", "notes")]; root = home / ".agents/skill-studio-blood/changes"
    for id in ids: ask(home, "undo", id)
    (root / f"{ids[1]}.undone").rename(root / f"{ids[1]}.undoing"); (root / "2099").write_text("mine"); (home / ".claude/settings.json").write_text('{"model": "y"}'); rows = past(home); again = ask(home, "redo")
    case("a command killed at its very end counts as done, and history offers the redo that redo makes", [(row["id"], bool(row["next"])) for row in rows] == [(ids[1], True), (ids[0], False)] and again["undo"] == ids[1], [rows, again])


def any_order_of_undo():
    # Choices for one skill, taken back by their IDs in every order. Two things are held against each other after every undo: how a person expects each agent to stand, worked out here from the words alone, and a home where only the
    # choices still in effect were ever made, which also has the same stored choice. An undo is refused just when a later change in effect is for the same agent, or one of the two for all: then it changes nothing and names that one. The first that is made is made again by `redo`, and taken back once more. When this fails: `change.same`, or what `planned` puts back.
    seed = random.randrange(10**6); pick = random.Random(seed); lost = []; model = {}; count = [0, 0]
    own = {"claude": ("ask", "off"), "codex": ("auto", "ask", "off"), "opencode": ("auto", "ask", "off"), "pi": ("off",), "grok": ("off",)}
    choices = ["ask", "auto", "off"] * 2 + [f"{to} --agent {who}" for who, can in own.items() for to in dict.fromkeys(("auto", *can))]
    # In every other run the author keeps the person from starting it, so that what the header says of that goes and comes back too, beside a comment of the author's.
    authors = [f"---\nname: pdf\ndescription: About pdf.\n# Mine.\n{more}---\nUse pdf.\n" for more in ("", "user-invocable: false # too\n")]
    def holds(home): return [[(e["agent"], e["state"]) for e in s["each"]] for s in ask(home, "show", "pdf")["data"]["skills"]], tomllib.loads((home / ".agents/wants.toml").read_text()).get("skills", {}) if (home / ".agents/wants.toml").exists() else {}
    def start(author, hand):
        home = new_home(("pdf",)); (home / ".agents/skills/pdf/SKILL.md").write_text(author)
        # What the person wrote in pi's own settings, so that taking it out stores no choice.
        if hand: (home / ".pi/agent/settings.json").write_text('{"skills": ["!pdf"]}\n')
        return home
    def expected(author, hand, words):
        """The newest choice wins: one for every agent over all before it, but for an agent's own off, which stays when the others are to wait until asked."""
        every, alone = "auto", {}
        for to, *who in (w.split() for w in words):
            # A choice for one agent that is the one for all of them anyway is not kept as its own.
            if who: alone.pop(who[1], None) if to == every and not hand else alone.update({who[1]: to})
            else: every, alone, hand = to, {a: x for a, x in alone.items() if (to, x) == ("ask", "off")}, False
        states = {a: alone.get(a, "off" if hand and a == "pi" else every) for a in own}
        return {a: "agent-only" if s == "auto" and "user-invocable" in author and a in ("claude", "grok") else s for a, s in states.items()}
    def one(author, hand, sets, order):
        home = start(author, hand); made = []; again = ("Done", True, "Done")
        for words in sets: made.append((ask(home, "set", "pdf", *words.split())["undo"], words))
        left = [x for x in made if x[0]]; order = [made[k] for k in order if made[k][0]]
        for turn in range(len(order)):
            for x in list(order):
                was = files(home); back = ask(home, "undo", x[0]); later = [y for y in left if y[0] > x[0]]; done = back["end"] == "Done"; count[done] += 1
                whom = lambda words: words.partition(" --agent ")[2]; under = [y[0] for y in later if not whom(x[1]) or whom(y[1]) in ("", whom(x[1]))]
                if done and len(left) == len(made): again = ask(home, "redo")["end"], files(home) == was, ask(home, "undo", x[0])["end"]
                if done: left.remove(x); order.remove(x)
                key = (author, hand, *(words for _, words in left))
                if key not in model:
                    fresh = start(author, hand); [ask(fresh, "set", "pdf", *words.split()) for words in key[2:]]; model[key] = holds(fresh)
                shown = [row["id"] for row in past(home) if row["state"] == "in-effect"]; now = holds(home)
                if now != model[key] or dict(now[0][0]) != expected(*key[:2], key[2:]) or sorted(shown) != [y[0] for y in left] or done == bool(under) or again != ("Done", True, "Done") or (not done and (files(home) != was or [n["args"] for n in back["next"]] != [["undo", under[-1]]] or under[-1] not in back["said"])):
                    lost.append([sets, x[1], back["end"], key[2:], now, model[key], expected(*key[:2], key[2:]), back["said"][:300]]); return
        # Out of order, the block that OpenCode's key stood in may stay, empty: Claude Code, Codex and OpenCode were asked, and load such a skill as any other.
        if left or (home / ".agents/skills/pdf/SKILL.md").read_text().replace("\nmetadata:\n---", "\n---") != author: lost.append([sets, "never taken back", left, (home / ".agents/skills/pdf/SKILL.md").read_text()])
    runs = [(False, sets, order) for sets in (["ask", "auto", "ask"], ["auto", "off --agent claude", "auto"], ["auto", "off --agent codex", "auto --agent codex"]) for order in itertools.permutations(range(3))]
    # A choice for one agent, its own auto, and then one for every agent, which may have nothing of that agent to write. The one in the middle is tried first.
    runs += [(False, [f"{to} --agent {who}", f"auto --agent {who}", last], (1, 0, 2)) for who, can in own.items() for to in can if to != "auto" for last in ("auto", "ask", "off")]
    # The choice for every agent in the middle took an agent's own off out, and the agent's newer choice had nothing to write there.
    runs += [(False, ["off", "auto", "ask --agent codex"], (1, 0, 2)), (False, ["off", "ask", "auto --agent opencode"], (1, 0, 2)), (False, ["off", "auto --agent opencode", "off --agent opencode", "ask"], (0, 3, 2, 1))]
    runs += [(False, ["auto", "off --agent claude", "auto --agent claude", "off --agent pi", "auto"], (2, 1, 0, 3, 4)), (True, ["auto --agent pi", "auto"], (0, 1)), (False, ["ask", "off --agent codex", "ask --agent codex", "off --agent codex"], (0, 3, 2, 1)),
             (False, ["ask", "auto --agent codex", "ask", "off --agent codex"], (0, 1, 3, 2))]
    for _ in range(60 if "EVERY" in os.environ else 5):
        sets = [pick.choice(choices) for _ in range(4)]; runs += [(pick.random() < 0.2, sets, order) for order in pick.sample(list(itertools.permutations(range(4))), 4)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool: list(pool.map(lambda job: one(authors[job[0] % 2], *job[1]), enumerate(runs)))
    case(f"after any order of undos every agent stands by the newest choice still in effect, and the stored choice with it ({len(runs)} runs, {count[1]} undone, {count[0]} refused, seed {seed})", not lost and min(count) > 0, lost[:2])


def what_undo_goes_by():
    # Whether a later change stands in the way is known from what the person asked. Between the choices something else changes, so that no file, folder or settings path would tell. When these fail: `change.same`, or what `commit` in the package `app` records.
    def refused(what, steps, nth, between=lambda home: None, names=("pdf",)):
        home = new_home(names); made = []
        for words in steps:
            if words is None: between(home)
            else: made.append(ask(home, "set", *words.split())["undo"])
        was = files(home); no = ask(home, "undo", made[nth - 1])
        case(f"an undo is refused, and names the later choice, {what}", no["end"] == "Failed" and [n["args"] for n in no["next"]] == [["undo", made[-1]]] and files(home) == was and ask(home, "undo", made[nth - 1], "--preview")["end"] == "Failed" and ask(home, "redo")["end"] == "Failed", no)
    def newer(home):
        real = home / ".agents/skills/pdf"; (home / "v1").mkdir(); real.rename(home / "v1/pdf"); (home / "v2/pdf").mkdir(parents=True)
        (home / "v2/pdf/SKILL.md").write_text((home / "v1/pdf/SKILL.md").read_text() + "New.\n"); real.symlink_to(home / "v2/pdf")
    refused("which named a skill that stood right already", ["pdf auto", "pdf off --agent claude", "pdf auto --agent claude", "pdf notes auto"], 3, names=("pdf", "notes"))
    refused("where the agent's settings are in another file since", ["pdf off", "pdf ask", "pdf auto --agent opencode", None], 2, lambda home: (home / ".config/opencode/opencode.jsonc").write_text("{}\n"))
    refused("where the skill is another version in another folder since", ["pdf off --agent claude", "pdf auto --agent claude", None, "pdf auto"], 2, newer)
    refused("which is for one agent, and the older one for all: so there is no redo under a later choice either", ["pdf ask", "pdf off --agent claude"], 1)
    # Agents go by a skill's name in every folder, so one name is one skill: the global one and a repo's own, whether that is a link to the same file or another skill, and a second copy.
    def one_name(what, steps, nth, own):
        home = new_home(("pdf",)); repo = home / "work"; (repo / ".git").mkdir(parents=True); (repo / ".agents/skills/pdf").mkdir(parents=True); made = []
        (repo / ".agents/skills/pdf/SKILL.md").write_text("---\nname: pdf\ndescription: Own.\n---\nUse.\n")
        if not own: (home / ".agents/skills/pdf/SKILL.md").unlink(); (home / ".agents/skills/pdf").rmdir(); (home / ".agents/skills/pdf").symlink_to(repo / ".agents/skills/pdf")
        for at, words in steps: made.append(json.loads(program({"home": home, "repo": repo}[at], home, *words.split()).stdout)["undo"])
        was = files(home); no = ask(home, "undo", made[nth - 1])
        case(f"an undo is refused, and names the later choice, {what}", all(made) and no["end"] == "Failed" and [n["args"] for n in no["next"]] == [["undo", made[-1]]] and files(home) == was, [made, no])
    one_name("made in the repo whose skill the global one is a link to", [("home", "set pdf ask"), ("repo", "set pdf auto"), ("repo", "set pdf ask")], 1, False)
    one_name("made for a repo's own skill, which an off by name would hide too", [("home", "set pdf off"), ("home", "set pdf auto --agent opencode"), ("repo", "set pdf ask"), ("repo", "set pdf auto")], 2, True)
    home = new_home(("pdf",)); copy = home / ".codex/skills/another"; copy.mkdir(parents=True); (copy / "SKILL.md").write_text((home / ".agents/skills/pdf/SKILL.md").read_text())
    first = ask(home, "remove", "./.codex/skills/another")["undo"]; last = ask(home, "set", "pdf", "ask")["undo"]; no = ask(home, "undo", first)
    case("a second copy that was removed does not come back under a later choice for a skill of its name", no["end"] == "Failed" and [n["args"] for n in no["next"]] == [["undo", last]] and not copy.exists() and past(home)[1]["skills"] == ["pdf"], no)
    # What `redo` would make was chosen otherwise by hand since. When this fails: `refusal_of` in the package `app`.
    home = new_home(("pdf",)); ask(home, "set", "pdf", "ask"); ask(home, "undo"); offered = past(home)[0]; (home / ".agents/wants.toml").write_text('[skills]\npdf = "off"\n'); row = past(home)[0]
    case("history offers redo while it works, and says why once it would not", [n["args"] for n in offered["next"]] == [["redo", offered["id"]]] and (row["state"], row["next"]) == ("taken-back", []) and "wants.toml" in row["why"] and "wants.toml" in run(home, "history").stdout, [offered, row])
    # `redo ID` makes that change again or none. When this fails: `again` in the package `app`.
    home = new_home(("pdf", "notes")); pdf, notes = (ask(home, "set", name, "ask")["undo"] for name in ("pdf", "notes")); ask(home, "undo", pdf); back = ask(home, "undo", notes); was = files(home)
    no = [ask(home, "redo", pdf, *more) for more in (["--preview"], [])]; why = past(home)[1]["why"]; same = files(home) == was
    case("redo of a change by its ID is refused while another one is next, with the words of the history, and undo names the one that is", same and [n["args"] for n in back["next"]] == [["redo", notes]] and all((a["end"], a["said"]) == ("Failed", f"Nothing was changed. {why}") for a in no), [no, back])
    did = [ask(home, "redo", id) for id in (notes, pdf)]; no = ask(home, "redo", pdf)
    case("redo by ID makes each again in its turn, and none that is in effect", [(a["end"], a["undo"]) for a in did] == [("Done", notes), ("Done", pdf)] and no["end"] == "Failed" and "is not taken back" in no["said"] and [row["state"] for row in past(home)] == ["in-effect"] * 2, [did, no])
    ask(home, "undo", pdf); ask(home, "set", "pdf", "off"); was = files(home); no = ask(home, "redo", pdf); why = past(home)[2]["why"]
    case("redo of a change by its ID is refused once a later change was made", (no["end"], no["said"]) == ("Failed", f"Nothing was changed. {why}") and files(home) == was, [no, why])
    # One that did not finish is told of however old it is. When this fails: `history_once` in the package `app`.
    root = home / ".agents/skill-studio-blood/changes"; (root / notes / "turn.0.kept").rename(root / notes / "turn.0"); (root / notes).rename(root / f"{notes}.making"); rows = ask(home, "history", "--limit", "1")["data"]["changes"]
    case("history with a limit has the newest and every older one that did not finish", [row["state"] for row in rows] == ["in-effect", "unfinished"] and rows[1]["id"] == notes, rows)
    # A long history of one skill. Seconds are a loaded Mac's: what this is about took minutes. When this fails: `change.later`.
    home = new_home(("pdf",)); made = [ask(home, "set", "pdf", ("off", "auto")[n % 2])["undo"] for n in range(200)]; took = []
    for args in (["history", "--limit", "200"], ["undo", made[0]], ["undo"]): since = time.monotonic(); done = ask(home, *args); took.append((args[0], done["end"], round(time.monotonic() - since, 2)))
    case(f"history and undo are quick with 200 changes to one skill: {took}", all(made) and [end for _, end, _ in took] == ["Done", "Failed", "Done"] and max(s for _, _, s in took) < 5, took)


def what_did_not_finish():
    # A run was killed after its last edit, and then the agent wrote its settings: the change can never be settled by itself. When these fail: `change.check`, `change.give_up`, `change.held`, or `write` in the package `app`.
    def stuck():
        home = new_home(); settings = home / ".claude/settings.json"; settings.write_text('{\n  "model": "x"\n}\n'); (home / ".agents/wants.toml").write_text("form = 1\n"); first = files(home)
        id = ask(home, "set", "pdf", "off", "--agent", "claude")["undo"]; made = home / ".agents/skill-studio-blood/changes" / id
        (made / "turn.0.kept").rename(made / "turn.0"); made.rename(f"{made}.making"); settings.write_text(settings.read_text().replace('"x"', '"y"'))
        return home, settings, first, id
    home, settings, first, id = stuck()
    row, both = past(home)[0], [["undo", id], ["undo", id, "--let-go"]]
    case("a change that did not finish is shown with why and both ways out", row["state"] == "unfinished" and "~/.claude/settings.json" in row["why"] and [n["args"] for n in row["next"]] == both, row)
    done = ask(home, "set", "notes", "off", "--agent", "codex"); no = ask(home, "set", "pdf", "ask")
    case("it stops what writes the same setting and nothing else, and each answer offers both ways", (done["end"], no["end"]) == ("Done", "Failed") and all([n["args"] for n in a["next"]][-2:] == both for a in (done, no)), [done, no])
    back = ask(home, "undo", id); ask(home, "undo", done["undo"])
    case("it is taken back by its keys, and what the agent wrote stays", back["end"] == "Done" and json.loads(settings.read_text()) == {"model": "y", "skillOverrides": {}} and {k: v for k, v in files(home).items() if k != ".claude/settings.json"} == {k: v for k, v in first.items() if k != ".claude/settings.json"}, [back, files(home), first])
    kept, _, _, id = stuck(); was = files(kept); gone = ask(kept, "undo", id, "--let-go"); after = files(kept)
    case("or let go of: no file changes, all it kept is there, and the skill can be set again", gone["end"] == "Done" and "~/.claude/settings.json" in gone["said"] and after == was and (kept / ".agents/skill-studio-blood/changes" / f"{id}.let-go/change.json").exists() and past(kept)[0]["state"] == "let-go" and ask(kept, "set", "pdf", "auto")["end"] == "Done", gone)
    # The preview says what the command says, for a change of settings and for a move. Which files it names may differ: the command first puts back what it can of the other change. When this fails: `change.foreseen`.
    home, _, _, _ = stuck(); lost = []; (home / ".codex/skills/pdf").mkdir(parents=True); (home / ".codex/skills/pdf/SKILL.md").write_text((home / ".agents/skills/pdf/SKILL.md").read_text())
    for args in (["set", "pdf", "ask"], ["remove", "~/.codex/skills/pdf"], ["set", "notes", "ask"]):
        would, does = ask(home, *args, "--preview"), ask(home, *args)
        if would["end"] != does["end"] or (does["end"] == "Failed" and (would["said"].split("\n")[0] not in does["said"] or would["next"] != does["next"])) or (does["end"] == "Failed") != ("pdf" in args[1]): lost.append([args, would, does])
    case("a preview is refused just when the command is, in the same words", not lost, lost)
    # Claude Code's settings are closed to writing. When this fails: `change.foreseen`, or `closed` in the package `change`.
    home = new_home(); settings = home / ".claude/settings.json"; settings.write_text("{}\n"); ask(home, "set", "notes", "off", "--agent", "claude"); settings.chmod(0o444); was = files(home); lost = []
    for args in (["set", "pdf", "off", "--agent", "claude"], ["undo"]):
        would, does = ask(home, *args, "--preview"), ask(home, *args)
        if [would["end"], does["end"]] != ["Failed"] * 2 or would["said"] != does["said"] or "~/.claude/settings.json" not in does["said"]: lost.append([args, would, does])
    settings.chmod(0o644); would = ask(home, "undo", "--preview")
    case("a preview is refused for a settings file closed to writing, as the command is", not lost and files(home) == was and would["end"] == "Done", [lost, would])
    # The choices file asks one thing that can be done and one that cannot. When this fails: `apply_wants` in the package `app`.
    home = new_home(); (home / ".agents/wants.toml").write_text('form = 1\n[skills]\nnotes = "off"\npdf = { nobody = "off" }\n'); would, does = ask(home, "apply", "--preview"), ask(home, "apply")
    case("a preview of apply names what cannot be done, as apply does", [a["end"] for a in (would, does)] == ["Partial"] * 2 and would["data"]["left"] == does["data"]["left"] != [], [would, does])
    # Records that cannot be read, of one change in effect and of one that did not finish. When this fails: `change.entries`, or `stands` in the package `app`.
    home = new_home(); root = home / ".agents/skill-studio-blood/changes"; ids = [ask(home, "set", name, "off", "--agent", "claude")["undo"] for name in ("pdf", "notes")]
    (root / ids[0] / "change.json").write_text("{"); (root / ids[1]).rename(root / f"{ids[1]}.making"); (root / f"{ids[1]}.making/change.json").write_text("{")
    rows = past(home, "pdf"); ends = [ask(home, *args)["end"] for args in (["undo", ids[0]], ["set", "pdf", "auto"], ["undo"], ["undo", ids[1], "--let-go"])]
    case("a damaged record is named, and stops only its own undo", [(row["asked"], row["state"], "damaged" in row["why"], len(row["next"])) for row in rows] == [(None, "unfinished", True, 1), (None, "in-effect", True, 0)] and ends == ["Failed", "Done", "Done", "Done"], [rows, ends])


def all_of(folder):
    """Everything of a folder but what the program keeps for itself: each thing with its bits, what it holds and when it was written."""
    return {str(p.relative_to(folder)): (oct(p.lstat().st_mode), os.readlink(p) if p.is_symlink() else p.is_file() and (p.read_bytes(), p.stat().st_mtime_ns)) for p in folder.rglob("*") if "skill-studio-blood" not in str(p)}


def one_claude_session(home):
    session = home / ".claude/projects/session/one.jsonl"
    session.parent.mkdir(parents=True)
    read = {"type": "tool_use", "name": "Read", "input": {"file_path": str(home / ".agents/skills/pdf/SKILL.md")}}
    row = {"type": "assistant", "cwd": str(home), "sessionId": "one", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "message": {"content": [read]}}
    session.write_text(json.dumps(row, separators=(",", ":")) + "\n")
    return session


def history_permission():
    """An older change with agent names must not overrule a newer decision about reading logs. See change.same."""
    home = new_home(("pdf",), TWO)
    one_claude_session(home)

    def save(*words):
        return ask(home, "agents", "settings", *words)["undo"]

    save("on")
    combined = save("off", "hide=claude")
    enable = save("on")
    latest = save("off")
    past = {c["id"]: c for c in ask(home, "history")["data"]["changes"]}
    before = files(home)
    undo = ask(home, "undo", combined)
    allowed = ask(home, "list")["data"]["history"]
    found = ask(home, "uses")["data"]["uses"]
    case("undo of hiding an agent cannot undo a later refusal to read history",
         not past[combined]["next"] and not past[enable]["next"] and past[latest]["next"] and undo["end"] == "Failed"
         and files(home) == before and allowed == [] and found == [], [undo["said"], allowed, found])

    # The latest decision can still be undone and redone. Redo of an older yes stops at a new decision.
    restored = ask(home, "undo", latest)
    again = ask(home, "redo", latest)
    case("undo and redo still work for the latest permission", restored["end"] == again["end"] == "Done"
         and not ask(home, "list")["data"]["history"], [restored["said"], again["said"]])
    assert ask(home, "undo", latest)["end"] == ask(home, "undo", enable)["end"] == "Done"
    save("on")
    save("off")
    refused = ask(home, "redo", enable)
    case("redo respects a newer history decision", refused["end"] == "Failed"
         and not ask(home, "list")["data"]["history"], refused["said"])


def history_off():
    """No command should recommend a count that cannot work, read a session or replace the last count. See reads_history."""
    home = new_home(("pdf",), TWO)
    session = one_claude_session(home)
    folder = home / ".agents/skill-studio-blood/uses"

    def blocked(more):
        os.utime(session, (1, session.stat().st_mtime))
        before = {p.name: p.stat().st_mtime_ns for p in folder.glob("*.json")}
        commands = (["list"], ["list", "--all-repos"], ["repo"], ["advice"], ["look"], ["show", "pdf"], ["agents"], ["uses"])
        answers = [ask(home, *args, more=more) for args in commands]
        offers = [args for args, a in zip(commands, answers) if "skill-studio uses" in a["said"] or any(n["args"][0] == "uses" for n in a["next"])]
        count = answers[-1]["data"]
        after = {p.name: p.stat().st_mtime_ns for p in folder.glob("*.json")}
        case("no history is read, counted or suggested " + ("before first consent" if more else "after turning it off"),
             all(a["end"] == "Done" for a in answers) and not offers and not count["uses"] and count["counted"] is None
             and session.stat().st_atime == 1 and before == after, [offers, count["counted"], before, after])

    blocked({"SKILL_STUDIO_HISTORY": "ask"})
    ask(home, "agents", "settings", "on")
    offered = ask(home, "repo")["next"]
    found = ask(home, "uses")["data"]["uses"]
    case("allowing history offers the first count and reads the session",
         any(n["args"] == ["uses"] for n in offered) and len(found) == 1, [offered, found])
    ask(home, "agents", "settings", "off")
    blocked({})


def which_agents_count():
    """When these fail: `counting` in the package `app`, or a command that goes by other agents than `Run.who`."""
    history_permission()
    history_off()
    few = new_home(agents=TWO)
    rows = ask(few, "agents")["data"]; ids = lambda all: [g["id"] for g in all]
    case("an agent that is not on this Mac is in no answer, and agents names it", ids(rows["agents"]) == ids(ask(few, "list")["data"]["agents"]) == ["claude", "codex"] and ids(rows["absent"]) == ["opencode", "pi", "grok"] and "Grok Build" not in run(few, "look").stdout + run(few, "show", "pdf").stdout, rows)

    # When these fail: `list_agents`, or `read_words`.
    half = new_home(agents=(".claude", ".codex", ".cursor")); said = run(half, "agents").stdout
    case("with half of the agents found, agents counts those and names the others", said.startswith("3 agents on this Mac.") and "Not found on this Mac: OpenCode and pi" in said, said)
    no = ask(half, "agents", "show", "grok", "--history"); case("agents show takes no --history, and names the command without it", no["end"] == "WrongUse" and no["next"][0]["args"] == ["agents", "show", "grok"], no)

    # Before the window had one history switch, a person could have excluded some agents by name.
    choices = half / ".agents/wants.toml"
    # `cursor` is another name for Grok Build.
    old = '[options]\nhidden_agents = ["cursor"]\nagents_without_history = ["cursor"]\n'
    choices.write_text(old)
    window = {"SKILL_STUDIO_HISTORY": "ask"}
    first = ask(half, "agents", "settings", more=window)["data"]
    before = ask(half, "list", more=window)["data"]["history"]
    saved = ask(half, "agents", "settings", "on", "show=grok", "hide=codex", more=window)
    after = ask(half, "list", more=window)["data"]
    ask(half, "undo", saved["undo"], more=window)
    case("first run waits for permission, showing an agent keeps its history exclusion and one undo restores both choices",
         first["history"] is None and [a["shown"] for a in first["agents"] if a["id"] == "grok"] == [False] and before == [] and ids(after["agents"]) == ["claude", "grok"] and after["history"] == ["claude"]
         and tomllib.loads(choices.read_text()) == tomllib.loads(old) and not ask(half, "list", more=window)["data"]["history"], [first, after["history"]])

    # One session of Claude Code and one of the desktop app of Grok Build that read pdf. A skill of the repo, so that every command has something to do.
    home = new_home(("pdf", "notes"), (*AGENTS, APP)); repo = home / "r"; repo.mkdir(); git_in(repo, "init", "-q"); skill_at(repo, ".agents/skills/own", "own"); skill_at(home, "src/new", "new"); skill_at(home, ".agents/skills/odd", "odd").write_text("---\nname: odd\ndescription: Use when: odd\n---\nHi.\n")
    read = {"type": "tool_use", "name": "Read", "input": {"file_path": str(home / ".agents/skills/pdf/SKILL.md"), "path": str(home / ".agents/skills/pdf/SKILL.md")}}
    def session(agent, name):
        """A session of Claude Code or of the desktop app of Grok Build that read the skill pdf."""
        at = home / {"claude": f".claude/projects/-r/{name}.jsonl", "grok": f".cursor/projects/r/agent-transcripts/{name}/{name}.jsonl"}[agent]; at.parent.mkdir(parents=True, exist_ok=True)
        line = {"type": "assistant", "cwd": str(repo), "sessionId": name, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "message": {"content": [read]}} if agent == "claude" else {"role": "assistant", "message": {"content": [read]}}
        at.write_text(json.dumps(line, separators=(",", ":")) + "\n")
    session("claude", "c1"); session("grok", "u1")
    def used(*of): return {s["name"]: s["used"] and (s["used"]["sessions"], s["used"]["agents"]) for s in ask(home, "uses", *of)["data"]["skills"]}["pdf"]
    def listed(): x = next(s for s in ask(home, "list")["data"]["skills"] if s["name"] == "pdf")["record"]["used"]; return x and (x["sessions"], x["agents"])
    both = used(); wants = home / ".agents/wants.toml"; ask(home, "set", "pdf", "off", "--agent", "pi"); was = files(home); plan = ask(home, "agents", "hide", "grok", "--preview"); same = files(home) == was; hid = ask(home, "agents", "hide", "grok"); alone = listed()
    named = []
    for args in (["look"], ["list"], ["list", "--all-repos"], ["list", "--problems"], ["list", "--not-used"], ["show", "pdf"], ["show", "pdf", "--diff"], ["show", "odd"], ["sources"], ["uses"], ["uses", "pdf"], ["repo"], ["repo", "add", str(repo)], ["set", "pdf", "off", "--preview"], ["set", "pdf", "off"], ["undo"], ["redo"], ["set", "pdf", "ask"], ["apply"], ["fix", "odd", "--preview"], ["fix", "odd"], ["add", "src/new"], ["remove", "new", "--preview"], ["remove", "new"], ["undo"], ["set", "own", "ask", "--repo", str(repo)], ["set", "pdf", "off", "--here", "--repo", str(repo)]):
        for more in ([], ["--json"]):
            if not more and args[0] in ("set", "undo", "redo", "apply", "fix", "add", "remove", "repo") and "--preview" not in args and len(args) + (args[0] in ("undo", "redo", "apply")) > 1: continue
            ran = run(home, *args, *more); said = re.sub(r"This also touches Grok Build, which is hidden: it uses the same files\.", "", ran.stdout + ran.stderr)
            if re.search(r"(?<!/\.)[Gg]rok", said) or ran.returncode not in (0, 4): named.append([args, more, ran.returncode, said[:300]])
    case("with Grok Build hidden no answer names it, in text or JSON, but for the one sentence about files it shares", not named, [len(named), *named])
    case("with Grok Build hidden no count holds its uses, neither the last one nor the next", (both, alone, listed()) == ((2, ["claude", "grok"]), (1, ["claude"]), (1, ["claude"])), [both, alone, listed()])
    case("agents has the hidden one apart, a preview of hide writes nothing, and the choice is taken back and made again as any other", same and plan["end"] == "Done" and ids(ask(home, "agents")["data"]["hidden"]) == ["grok"] and hid["undo"] and "grok" in ids(ask(home, "undo", hid["undo"])["data"]["agents"]) and "grok" not in ids(ask(home, "redo")["data"]["agents"]), [plan, hid])

    # What was written for an agent before it was hidden. When these fail: `Run.all`, `also_hidden`, or the links in `removal`.
    home = new_home(("pdf", "tax")); wants = home / ".agents/wants.toml"; settings = home / ".grok/config.toml"; (home / ".grok/skills").mkdir(); (home / ".grok/skills/tax").symlink_to("../../.agents/skills/tax")
    off = ask(home, "set", "pdf", "off", "--agent", "grok")["undo"]; choice = ask(home, "agents", "hide", "grok"); no = [ask(home, *args) for args in (["set", "pdf", "auto", "--agent", "grok"], ["list", "--not", "grok"])]
    ask(home, "set", "pdf", "ask"); kept = tomllib.loads(wants.read_text())["skills"]["pdf"], "pdf" in settings.read_text(); ask(home, "undo"); back = ask(home, "undo", off)
    case("a choice for a hidden agent stays in the file, the answer of hide says so, and set for all others leaves it", "for pdf" in choice["said"] and kept == ({"all": "ask", "grok": "off"}, True), [choice["said"], kept])
    case("a change made for an agent that is hidden now is taken back, and says that it touches it", back["end"] == "Done" and "Grok Build, which is hidden" in back["said"] and not settings.exists(), back)
    would, gone = [ask(home, "remove", "tax", *more) for more in (["--preview"], [])]; link = home / ".grok/skills/tax"; dead = link.is_symlink(); ask(home, "undo")
    case("remove leaves no dead link in a hidden agent's folder, and undo brings the link back", gone["end"] == "Done" and all("Grok Build, which is hidden" in a["said"] for a in (would, gone)) and not dead and (link / "SKILL.md").is_file(), [would, gone])
    case("a command for a hidden agent alone is refused, with the one that shows it again", all(a["end"] == "Failed" and a["next"][0]["args"] == ["agents", "show", "grok"] for a in no), no)
    last = ask(home, "agents", "hide", "claude", "codex", "opencode", "pi"); case("the last agent that counts cannot be hidden", last["end"] == "Failed" and "Claude Code" in last["said"], last)

    # When these fail: `uses.refresh`, `uses.only`, or `scan.add_lists`.
    home = new_home(("pdf",)); repo = home / "r"; repo.mkdir(); read["input"] = dict.fromkeys(("file_path", "path"), str(home / ".agents/skills/pdf/SKILL.md")); session("claude", "c1"); session("grok", "u1"); before = used(); ask(home, "agents", "hide", "grok", "--history"); told = [listed(), used(), used("--agent", "grok")]
    session("grok", "u2"); told.append(used()); ask(home, "agents", "show", "grok"); told.append(listed()); after = used()
    case("uses of an agent whose history is not read are not known, never 0, and all of them are back once it is shown", before == (2, ["claude", "grok"]) and told[0][1:] == told[1][1:] == (["claude"],) and told[2] is None and after == (3, ["claude", "grok"]), [before, told, after])
    wants = home / ".agents/wants.toml"; wants.write_text('form = 2\n[options]\nhidden_agents = ["pi"]\n'); db = home / ".local/share/opencode/opencode.db"; db.parent.mkdir(parents=True); db.write_text(""); (home / "own").mkdir(); (home / "own/sqlite3").write_text('#!/bin/sh\ntouch "$HOME/own/asked"\necho "[]"\n'); (home / "own/sqlite3").chmod(0o755)
    seen = [ask(home, *args, path=f"{home}/own:/usr/bin:/bin") for args in (["list"], ["look"], ["show", "pdf"], ["uses"], ["agents"])]
    case("while the choices file does not tell, every agent counts, no history is read, and each answer says why", all(a["end"] == "Done" and len(a["data"]["agents"]) == 5 and str(wants) in [u["path"] for u in a["data"]["unread"]] for a in seen) and not (home / "own/asked").exists(), [[a["end"], a["said"][:200], a["data"] and a["data"].get("unread")] for a in seen])


def skills_no_agent_loads():
    """When these fail: `scan.own`, which looks at the shared folder for no agent, `add.for_none`, or `remove.may_go`."""
    home = new_home(("pdf", "tax"), (".claude",)); (home / ".claude/skills").unlink(); repo = home / "r"; (repo / ".git").mkdir(parents=True); skill_at(repo, ".agents/skills/own", "own"); skill_at(home, "src/pdf", "pdf", "license: MIT\n")
    listed = {s["name"]: s for s in json.loads(program(repo, home, "list").stdout)["data"]["skills"]}; shown = ask(home, "show", "pdf"); there = json.loads(program(repo, home, "show", "own").stdout)
    case("a skill in the shared folder that no agent here loads is in list and show, of home and of a repo, and show says so", set(listed) == {"pdf", "tax", "own"} and not any(e["loads"] for s in listed.values() for e in s["each"]) and all("No agent on this Mac loads it" in a["said"] for a in (shown, there)), [list(listed), shown, there])
    other = ask(home, "add", "src/pdf"); ways = [next((n["args"] for n in a["next"] if n["args"][0] == "add"), None) for a in (shown, there)]
    made = [json.loads(program(at, home, *args).stdout)["end"] if args else None for at, args in zip((home, repo), ways)]
    case("add of another one of that name names the one that is there, and the way show gives makes it load", other["end"] == "Failed" and ".agents/skills/pdf" in other["said"] and made == ["Done", "Done"] and (home / ".claude/skills/pdf/SKILL.md").is_file() and (repo / ".claude/skills/own/SKILL.md").is_file(), [other, ways, made])
    (home / "dot").mkdir(); (home / ".agents/skills/tax").rename(home / "dot/tax"); (home / ".agents/skills/tax").symlink_to("../../dot/tax"); skill_at(repo, "pkg/.agents/skills/deep", "deep"); far = json.loads(program(repo / "pkg", home, "show", "deep").stdout); led = next((n["args"] for n in ask(home, "show", "tax")["next"] if n["args"][0] == "add"), None)
    case("show offers add only for a copy that the shared folder add writes to has or leads to, and that makes it load", "No agent on this Mac loads it" in far["said"] and not any(n["args"][0] == "add" for n in far["next"]) and led and ask(home, *led)["end"] == "Done" and (home / ".claude/skills/tax/SKILL.md").is_file(), [far, led])
    ask(home, "undo"); (home / ".agents/skills/tax").unlink(); (home / "dot/tax").rename(home / ".agents/skills/tax")
    gone = [ask(home, "remove", name)["end"] for name in ("pdf", "tax")]
    case("remove takes such a skill, with and without a link to it", gone == ["Done", "Done"] and not any(os.path.lexists(home / at) for at in (".agents/skills/pdf", ".claude/skills/pdf", ".agents/skills/tax")), gone)


def hiding_an_agent_later():
    """What was chosen, changed or counted before an agent was hidden. When these fail: `can.waits`, `unwelcome`, `begun`, `counting`, or `uses.refresh`."""
    home = new_home(("pdf",)); repo = home / "r"; (repo / ".git").mkdir(parents=True)
    git_in(repo, "init", "-q")
    here = lambda *args: json.loads(program(repo, home, *args).stdout)
    here("set", "pdf", "ask", "--here", "--agent", "claude"); ask(home, "agents", "hide", "claude"); off = here("set", "pdf", "off", "--here"); stands = tomllib.loads((home / ".agents/wants.toml").read_text())
    case("set --here for all others leaves a hidden agent's choice for that repo", off["end"] in ("Done", "Partial") and stands["repos"] == {"~/r": {"pdf": {"all": "off", "claude": "ask"}}}, [off["said"], stands])

    home = new_home(("pdf",)); skill_at(home, ".agents/skills/odd", "odd").write_text("---\nname: odd\ndescription: Use when: odd\n---\nHi.\n")
    fixed = ask(home, "fix", "odd")["undo"]; ask(home, "agents", "hide", "pi"); back = [ask(home, *args)["end"] for args in (["undo", fixed], ["redo"])]
    case("a change made before an agent was hidden is taken back and made again as before", back == ["Done", "Done"], back)
    at = home / ".claude/plugins/cache/shop/tools/1"; skill_at(at, "skills/lint", "lint")
    for file, text in ((at / ".claude-plugin/plugin.json", '{"name":"tools","version":"1"}'), (home / ".claude/settings.json", '{"enabledPlugins":{"tools@shop":true}}'), (home / ".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(at), "version": "1"}]}}))): file.parent.mkdir(parents=True, exist_ok=True); file.write_text(text)
    off = ask(home, "set", "tools@shop", "off")["undo"]; ask(home, "agents", "hide", "claude"); back = [ask(home, *args) for args in (["undo", off], ["redo"])]
    case("so is one of a plugin, and both say that they touch the hidden agent", all(a["end"] == "Done" and "Claude Code, which is hidden" in a["said"] for a in back), back)
    ask(home, "undo", fixed); ask(home, "agents", "show", "pi", "claude"); (home / ".grok/skills").mkdir(exist_ok=True); ask(home, "agents", "hide", "grok"); plan = ask(home, "fix", "odd", "--preview"); (home / ".grok/skills").chmod(0); both = [ask(home, "fix", "odd", *more) for more in (["--preview"], [])]; (home / ".grok/skills").chmod(0o755)
    case("the preview of fix names a hidden agent it touches, and refuses what fix refuses", "Grok Build, which is hidden" in plan["said"] and [a["end"] for a in both] == ["Failed", "Failed"], [plan, both])

    home = new_home(("pdf",), (".claude", ".cursor")); ask(home, "agents", "hide", "grok"); (home / ".claude").rename(home / "away"); rows = ask(home, "agents")["data"]; ids = lambda all: [g["id"] for g in all]
    case("a hidden agent stays hidden when no other is found any more", ids(rows["hidden"]) == ["grok"] and "grok" not in ids(rows["agents"]) and "Grok Build" not in run(home, "uses", "pdf").stdout, rows)

    home = new_home(("pdf", "tax"), (".claude", ".cursor")); at = lambda name: str(home / f".agents/skills/{name}/SKILL.md"); say = lambda name, **more: json.dumps({**more, "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": at(name), "path": at(name)}}]}}, separators=(",", ":")) + "\n"
    for name, line in ((".claude/projects/-r/c1.jsonl", say("tax", type="assistant", cwd=str(home), sessionId="c1", timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()))), (".cursor/projects/r/agent-transcripts/u1/u1.jsonl", say("pdf", role="assistant"))): (home / name).parent.mkdir(parents=True); (home / name).write_text(line)
    ask(home, "agents", "hide", "grok", "--history"); ask(home, "uses"); rows, told = ask(home, "agents")["data"]["agents"], ask(home, "uses")["data"]["agents"]; ask(home, "agents", "show", "grok")
    unused = [s["name"] for s in ask(home, "list", "--not-used")["data"]["skills"]]; known = {g["id"]: g["why"] for g in ask(home, "agents")["data"]["agents"]}; found = ask(home, "uses", "pdf")["data"]["skills"][0]["used"]
    case("the uses of an agent that no count has read are not known, so no skill is called not used, and the next count finds them", "pdf" not in unused and known["grok"] and found["agents"] == ["grok"], [unused, known, found])
    case("agents gives the same reason as uses why nothing is known of an agent", [g["why"] for g in rows] == [g["why"] for g in told], [rows, told])


def removing():
    # A skill with a script, a link and a private file, and Claude Code's link to it. When these fail: `removal` in the package `app`, then `change.differs` or `change.planned`.
    home = new_home(); own, at = home / ".claude/skills", home / ".agents/skills/pdf"; own.unlink(); own.mkdir(); (own / "pdf").symlink_to("../../.agents/skills/pdf")
    (at / "scripts").mkdir(); script = at / "scripts/run.sh"; script.write_text("true\n"); script.chmod(0o750); (at / "run").symlink_to("scripts/run.sh"); (at / "key").write_text("x"); (at / "key").chmod(0o600)
    ask(home, "set", "pdf", "off", "--agent", "codex"); was = all_of(home); would = ask(home, "remove", "pdf", "--preview"); same = all_of(home) == was; done = ask(home, "remove", "pdf"); left = all_of(home)
    case("a preview of remove writes nothing, and says what the command then says", same and (would["end"], done["end"]) == ("Done", "Done") and would["said"].split("\n")[1:] == done["said"].split("\n")[1:] and "no agent" in done["said"], [would, done])
    case("remove takes the folder and the link, and what was chosen for the skill stays", not at.exists() and not (own / "pdf").is_symlink() and ask(home, "show", "pdf")["end"] == "Failed" and all(left[file] == was[file] for file in (".agents/wants.toml", ".codex/config.toml")), left)
    ends = [past(home)[0]["skills"], ask(home, "undo")["end"], all_of(home) == was, ask(home, "redo")["end"], all_of(home) == left, ask(home, "undo")["end"], all_of(home) == was]
    case("undo brings back every byte, bit, time and link, and redo takes them again", ends == [["pdf"], "Done", True, "Done", True, "Done", True], ends)
    ask(home, "redo"); skill_at(home, ".agents/skills/pdf", "pdf", "Mine."); mine = all_of(home); no = [ask(home, "undo", *more) for more in (["--preview"], [])]
    case("a skill that a person put in its place since is not written over by undo", [a["end"] for a in no] == ["Failed"] * 2 and no[0]["said"] == no[1]["said"] and "~/.agents/skills/pdf" in no[0]["said"] and all_of(home) == mine, no)
    # Several in one change, one by hand and two from npx skills, whose record of a third stays. When this fails: `several` in `removal`, or `same_removal`.
    def three():
        home = new_home(("pdf", "notes", "keep")); skill_at(home, ".agents/skills/tax-forms", "Tax Forms"); (home / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {n: {"source": "acme/kit", "sourceType": "github", "sourceUrl": "https://github.com/acme/kit.git", "skillFolderHash": "x"} for n in ("Tax Forms", "notes", "keep")}}, indent=2)); return home
    home, other, names = three(), three(), ("pdf", "tax-forms", "notes"); was = all_of(home); no = ask(home, "remove", "pdf", "nothere", "notes"); same = all_of(home) == was; would = ask(home, "remove", *names, "--preview"); done = ask(home, "remove", *names); left = all_of(home); [ask(other, "remove", n) for n in names]
    case("remove of several takes what it takes one by one, or none when one of them cannot go", (no["end"], same, would["end"], done["end"]) == ("Failed", True, "Done", "Done") and "nothere" in no["said"] and {k: v[:2] if isinstance(v, str) else v[1] and v[1][0] for k, v in left.items()} == {k: v[:2] if isinstance(v, str) else v[1] and v[1][0] for k, v in all_of(other).items()}, [no, done, sorted(left), sorted(all_of(other))])
    ends = [past(home)[0]["skills"], ask(home, "undo")["end"], all_of(home) == was, ask(home, "redo")["end"], all_of(home) == left]; case("one undo brings all of them back, and redo takes them again", ends == [["pdf", "Tax Forms", "notes"], "Done", True, "Done", True], ends)
    # Codex has another version of its own. When these fail: `versions` in `removal`, or `by_path`.
    home = new_home(("pdf",)); skill_at(home, ".codex/skills/pdf", "pdf", "Old."); was = all_of(home); no = ask(home, "remove", "pdf"); same = all_of(home) == was; one = ask(home, *next(n["args"] for n in no["next"] if ".codex" in n["args"][1])); last = ask(home, "remove", "~/.agents/skills/pdf"); rest = ask(home, "remove", "pdf")
    case("copies that differ are each named with the command for one, and the last goes by the skill's name", (no["end"], len(no["next"]), same, one["end"], last["end"], last["next"][0]["args"], rest["end"]) == ("Failed", 2, True, "Done", "Failed", ["remove", "pdf"], "Done") and not (home / ".agents/skills/pdf").exists(), [no, one, last, rest])
    # A repo that writes the skill in its own `skills/`, and one of the same name in the home folder. When these fail: `items_of` or `agents_own` in the package `app`.
    home = new_home(("pdf", "notes"), TWO); repo = home / "shop"; (repo / ".git").mkdir(parents=True); skill_at(home, "shop/skills/pdf", "pdf", "Original."); (repo / ".claude/skills").mkdir(parents=True); (repo / ".claude/skills/pdf").symlink_to("../../skills/pdf"); original = all_of(repo / "skills")
    here = json.loads(program(repo, home, "remove", "pdf", "--here").stdout); first = (here["end"], (repo / ".claude/skills/pdf").is_symlink(), (home / ".agents/skills/pdf").exists(), all_of(repo / "skills") == original); program(repo, home, "undo"); was = all_of(repo)
    would, out = [json.loads(program(repo, home, "remove", "pdf", *more).stdout) for more in (["--preview"], [])]; case("in a repo, --here takes the repo's link alone and without it the home folder's skill goes; the original in skills/ stays both times", first == ("Done", False, True, True) and out["end"] == "Done" and all_of(repo) == was and not (home / ".agents/skills/pdf").exists() and ["remove", "pdf", "--here"] in [n["args"] for n in out["next"]], [here, first, out])
    # When this fails: `afterwards`, or `there` in `removal`.
    skill_at(home, "shop/.agents/skills/solo", "solo"); solo = json.loads(program(repo, home, "remove", "solo", "--here").stdout)
    case("the answer speaks of the folder it is about, and says who still has the repo's", "no agent has solo in this repo" in solo["said"] and all("no agent has pdf from your home folder" in a["said"] and "In this repo Claude Code still has pdf, at ~/shop/.claude/skills/pdf" in a["said"] for a in (would, out)), [solo["said"], would["said"], out["said"]])
    program(repo, home, "undo", out["undo"]); again = [json.loads(program(repo, home, "redo", *more).stdout) for more in (["--preview"], [])]
    case("redo and its preview say it too", all(a["end"] == "Done" and "In this repo Claude Code still has pdf, at ~/shop/.claude/skills/pdf" in a["said"] for a in again), again)
    program(repo, home, "undo", out["undo"]); (repo / "src").mkdir(); near = json.loads(program(repo / "src", home, "remove", "../skills/pdf", "--here", "--preview").stdout); case("the repo's original by a path from a folder beside it means the links to it", near["end"] == "Done" and "~/shop/.claude/skills/pdf" in near["said"], near)
    # One skill is a link into a checkout of settings, and the shared folder of another Mac is such a link itself.
    home = new_home(("notes",)); skill_at(home, "dots/pdf", "pdf"); (home / ".agents/skills/pdf").symlink_to("../../dots/pdf"); kept = all_of(home / "dots"); done = ask(home, "remove", "pdf")
    case("of a skill that is a link into a checkout only the link goes", done["end"] == "Done" and "~/dots/pdf" in done["said"] and all_of(home / "dots") == kept and not (home / ".agents/skills/pdf").is_symlink(), done)
    home = new_home(()); (home / ".claude/skills").unlink(); (home / "dots").mkdir(); (home / ".agents").mkdir(exist_ok=True); (home / ".agents/skills").symlink_to("../dots"); skill_at(home, "dots/pdf", "pdf"); skill_at(home, ".codex/skills/pdf", "pdf"); kept = all_of(home / "dots"); part = ask(home, "remove", "pdf"); no = ask(home, "remove", "pdf")
    case("where the whole folder is a checkout its skill stays, and the answer names it", (part["end"], no["end"]) == ("Partial", "Failed") and all("~/.agents/skills/pdf" in a["said"] for a in (part, no)) and all_of(home / "dots") == kept and not (home / ".codex/skills/pdf").exists(), [part, no])
    skill_at(home, ".codex/skills/notes", "notes"); was = all_of(home); no = ask(home, "remove", "notes", "pdf"); case("... and with it no other of the same command goes", no["end"] == "Failed" and "~/.agents/skills/pdf" in no["said"] and all_of(home) == was, no)
    # A repo's link to the skill in the home folder, of a name that Grok Build leaves out in another agent's folder. When this fails: `Seen.named` in the package `change`.
    home = new_home(("pdf",)); repo = home / "shop"; (repo / ".git").mkdir(parents=True); (repo / ".claude/skills").mkdir(parents=True); (repo / ".claude/skills/pdf").symlink_to(home / ".agents/skills/pdf")
    no = json.loads(program(repo, home, "remove", "pdf").stdout); ends = [json.loads(program(repo, home, *args).stdout)["end"] for args in (no["next"][0]["args"], ("undo",), ("redo",), ("remove", "pdf"))]
    case("a repo's link to the skill is named first, and can be taken away and brought back", (no["end"], ends) == ("Failed", ["Done"] * 4), [no, ends])


def removing_from_a_repo():
    def of(at, *args): return json.loads(program(at, home, *args).stdout)
    # `--here` never reaches outside the repo. When these fail: `remove` or `by_path` in the package `app`.
    home = new_home(("pdf",)); repo = home / "my shop"; low = repo / "web"; (repo / ".git").mkdir(parents=True); low.mkdir(); skill_at(home, "my shop/.agents/skills/pdf", "pdf")
    (home / ".claude/plugins").mkdir(); (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(home / "gone"), "version": "1"}]}}))
    def lock(at, source, *names): at.write_text(json.dumps({"version": 1 if at.name == "skills-lock.json" else 3, "skills": {n: {"source": source, "sourceType": "github", "sourceUrl": f"https://github.com/{source}.git", "skillFolderHash": "x"} for n in names}}))
    skill_at(home, ".agents/skills/tax-forms", "Tax Forms"); lock(home / ".agents/.skill-lock.json", "acme/kit", "Tax Forms"); was = all_of(home)
    no = [of(repo, "remove", word, "--here") for word in ("tools@shop", "~/.agents/skills/pdf", "acme/kit", "Tax Forms")]
    case("with --here nothing outside the repo is taken, and the command for it is offered", [a["end"] for a in no] == ["Failed"] * 4 and [a["next"][0]["args"] for a in no] == [["remove", "tools@shop", "--scope", "user"], ["remove", "~/.agents/skills/pdf"], ["remove", "acme/kit"], ["remove", "Tax Forms"]] and all_of(home) == was, no)
    # A name or a folder with a space in it is one word of the command that is left for a record of a newer version. When this fails: `unread_record`, `its_remove`, or `typed` in the package `answer`.
    def newer(at): at.write_text(at.read_text().replace('"version": ', '"version": 9'))
    skill_at(home, "my shop/.agents/skills/my-tax", "My Tax"); lock(repo / "skills-lock.json", "acme/kit", "My Tax"); newer(repo / "skills-lock.json"); newer(home / ".agents/.skill-lock.json"); was = all_of(home); no = of(home, "remove", "Tax Forms"), of(repo, "remove", "My Tax", "--here")
    words = [shlex.split(line) for a in no for line in a["said"].split("\n") if line.startswith("  cd ")]; case("for a record of a newer version nothing is written, and the installer's command can be pasted, with a space in names and folders", [a["end"] for a in no] == ["Failed"] * 2 and all_of(home) == was and [w[w.index("remove") + 1] for w in words] + [words[-1][1]] == ["Tax Forms", "My Tax", str(repo)], no); lock(home / ".agents/.skill-lock.json", "acme/kit", "Tax Forms")
    # `npx skills` names a skill's folder in its own way, so its record and the name in the header say whose it is. A repo's own folder of skills, where its own remove deletes, is left alone. When these fail: `folders` in the package `sources`, or `npx_spots`.
    odd = ("Cafe\u0301 Tool", "\u7a0e\u91d1 2026"); skill_at(home, repo / "data/skills/my-tax", "My Tax"); [skill_at(home, repo / ".agents/skills" / folder, name) for folder, name in zip(("caf-tool", "2026"), odd)]; lock(repo / "skills-lock.json", "acme/kit", "My Tax", *odd)
    link = repo / ".trae/skills/caf-tool"; link.parent.mkdir(parents=True); link.symlink_to("../../.agents/skills/caf-tool")
    done = [of(repo, "remove", name, "--here") for name in ("My Tax", *odd)]; case("a skill is the installer's by its name, whatever its folder is called, a link to that folder goes, and the repo's own folders of skills stay", [a["end"] for a in done] == ["Done"] * 3 and not link.is_symlink() and json.loads((repo / "skills-lock.json").read_text())["skills"] == {} and (repo / "data/skills/my-tax/SKILL.md").exists() and "~/my shop/data/skills/my-tax stays" in done[0]["said"], done)
    # Codex has the repo's copy by a link in the home folder. When this fails: the first lines of `removal`.
    skill_at(home, "my shop/.claude/skills/pdf", "pdf"); (home / ".codex/skills").mkdir(); (home / ".codex/skills/pdf").symlink_to(repo / ".agents/skills/pdf"); was = all_of(home); no = of(repo, "remove", str(repo / ".agents/skills/pdf"), "--here"); same = all_of(home) == was
    case("with --here a link in the home folder is not taken, and named when it would lead to nothing", no["end"] == "Failed" and "~/.codex/skills/pdf is a link to it" in no["said"] and same, no); (home / ".codex/skills/pdf").unlink(missing_ok=True); shutil.rmtree(repo / ".claude")
    # The repo's original has a link in the repo and one in the home folder. When this fails: the look for an ID in `by_path`.
    skill_at(home, "my shop/skills/build", "build"); skill_at(home, "my shop/.agents/skills/build", "build"); links = [repo / ".claude/skills/build", home / ".codex/skills/build", home / ".claude/skills/build"]; (home / ".claude/skills").unlink(); (home / ".claude/skills").mkdir()
    for link in links: link.parent.mkdir(parents=True, exist_ok=True); link.symlink_to(repo / "skills/build")
    done = of(repo, "remove", str(repo / "skills/build"), "--here"); case("by the ID of a repo's original, --here takes the repo's link alone", done["end"] == "Done" and [link.is_symlink() for link in links] == [False, True, True], done)
    for link in links[1:]: link.unlink()
    shutil.rmtree(repo / ".claude"); shutil.rmtree(repo / "skills"); shutil.rmtree(repo / ".agents/skills/build"); (home / ".claude/skills").rmdir(); (home / ".claude/skills").symlink_to("../.agents/skills")
    # A command in a refusal is one to paste, with the whole path. When this fails: a sentence that is shortened after it was made.
    of(repo, "remove", "pdf", "--here"); of(repo, "undo"); lock(repo / "skills-lock.json", "acme/kit", "pdf"); newer(repo / "skills-lock.json"); no = [of(repo, "redo")["said"], next(c["why"] for c in of(repo, "history")["data"]["changes"] if c["why"])]; (repo / "skills-lock.json").unlink()
    case("the command in a refused redo, and in the history, can be pasted", [shlex.split(line)[1] for said in no for line in said.split("\n") if line.startswith("  cd ")] == [str(repo)] * 2, no)
    # A copy at the top of the repo and one below, which is another version. When these fail: `by_name`.
    skill_at(home, "my shop/web/.agents/skills/pdf", "pdf", "Below."); two = of(low, "remove", "pdf", "--here"); one = of(low, *two["next"][0]["args"]); rest = of(low, "remove", "pdf", "--here"); back = [of(low, "undo")["end"] for _ in range(2)]
    case("what is offered for a command with --here has it too", [n["args"][2:] for n in two["next"]] == [["--here"]] * 2, two)
    case("--here from a folder below the top is about what agents find from there", (two["end"], len(two["next"]), one["end"], rest["end"], back) == ("Failed", 2, "Done", "Done", ["Done"] * 2) and "Codex" in rest["said"] and "~/.agents/skills/pdf" in rest["said"], [two, one, rest])
    ends = [of(low, *args)["end"] for args in (("remove", str(low / ".agents/skills/pdf"), "--here"), ("undo",), ("redo", "--preview"), ("redo",), ("undo",))]; asked = of(low, "history")["data"]["changes"][0]["asked"]
    case("a removal by path with --here can be taken back and made again", ends == ["Done"] * 5 and asked.endswith("/web/.agents/skills/pdf --here"), [ends, asked])
    # Claude Code's folder in the repo is a link to one in the home folder that pi's settings name. When this fails: the check of `spots` in `removal`.
    home = new_home(("pdf",)); repo = home / "shop"; (repo / ".git").mkdir(parents=True); (repo / ".claude").mkdir(); skill_at(home, "src/tax", "tax"); (home / "library").mkdir(); (home / "library/tax").symlink_to(home / "src/tax")
    (home / ".pi/agent/settings.json").write_text('{"skills":["~/library"]}'); (repo / ".claude/skills").symlink_to(home / "library"); no = of(repo, "remove", "tax", "--here")
    case("with --here nothing goes that lies outside the repo, behind a link in it", no["end"] == "Failed" and "~/library/tax is outside this repo" in no["said"] and (home / "library/tax").is_symlink(), no)
    # Two checkouts, of which one had the skill. When this fails: `taken_away`.
    for name in ("one", "two"): (home / name / ".git").mkdir(parents=True); (home / name / ".agents/skills").mkdir(parents=True)
    skill_at(home, "one/.agents/skills/solo", "solo"); gone = [of(home / "one", "remove", "solo", "--here")["undo"], of(home / "one", "remove", "pdf")["undo"]]; seen = [[n["args"] for n in of(home / at, "show", name)["next"]] for at, name in (("one", "solo"), ("two", "solo"), ("two", "pdf"))]
    case("show offers back what went from the home folder or from this repo, and not from another one", seen == [[["undo", gone[0]]], [], [["undo", gone[1]]]], [gone, seen])
    # pi's settings, the person's or the repo's, name the repo's own `skills/`, where its originals are. When this fails: `usual`, or `choices_left`, which may not take the name of the folder for a choice about the skill.
    for whose, entry in ((".pi/agent", "HOME/shop/skills"), ("shop/.pi", "../skills")):
        home = new_home(()); repo = home / "shop"; (repo / ".git").mkdir(parents=True); skill_at(home, "shop/skills/pdf", "pdf"); (repo / ".claude/skills").mkdir(parents=True)
        for folder in {".pi/agent", whose}: (home / folder).mkdir(parents=True, exist_ok=True)
        (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True})); (home / whose / "settings.json").write_text(json.dumps({"skills": [entry.replace("HOME", str(home))]}))
        alone = of(repo, "remove", "pdf", "--here"); link = repo / ".claude/skills/pdf"; link.symlink_to("../../skills/pdf"); part = of(repo, "remove", "pdf", "--here"); left = [(l["agent"], l["id"] == str(repo / "skills/pdf") and (repo / "skills/pdf/SKILL.md").exists()) for l in (part["data"] or {"left": []})["left"]]
        of(repo, "undo"); again = [of(repo, "redo", *more) for more in (["--preview"], [])]
        case(f"a folder that the settings in ~/{whose} name keeps its originals, only the link goes, and redo says the same", "What you chose" not in part["said"] and (alone["end"], part["end"], left, link.is_symlink()) == ("Failed", "Partial", [("pi", True)], False) and all((a["end"], (a["data"] or {}).get("left"), a["said"].split("\n")[1:]) == ("Partial", (part["data"] or {}).get("left"), part["said"].split("\n")[1:]) for a in again), [alone, part, again])
    # One that an agent looks in anyway stays its own, whoever names it.
    ends = []
    for at, named, more in ((".pi/agent/skills", "skills", []), ("shop/.pi/skills", "HOME/shop/.pi/skills", ["--here"])):
        home = new_home(()); repo = home / "shop"; (repo / ".git").mkdir(parents=True); skill_at(home, f"{at}/pdf", "pdf"); (home / ".pi/agent/settings.json").write_text(json.dumps({"skills": [named.replace("HOME", str(home))]})); (home / ".pi/agent/trust.json").write_text(json.dumps({str(repo): True}))
        ends.append((of(repo, "remove", "pdf", *more)["end"], (home / at / "pdf").exists()))
    home = new_home(()); skill_at(home, ".pi/skills/pdf", "pdf"); (home / ".pi/agent/settings.json").write_text(json.dumps({"skills": [str(home / ".pi/skills")]})); no = of(home, "remove", "pdf")
    case("a folder in the home folder that pi looks in only in repos is not its own there", no["end"] == "Failed" and (home / ".pi/skills/pdf/SKILL.md").exists(), no)
    case("a folder of pi's own that its settings name as well is one that a skill can be taken from", ends == [("Done", False)] * 2, ends)
    # A removal in one repo, made again from another that has a copy of its own. When these fail: `afterwards`, or `there` in `removal`; then `same_removal`.
    home = new_home((), TWO); one, two = home / "one", home / "two"
    for at in (one, two): (at / ".git").mkdir(parents=True); skill_at(home, at / ".agents/skills/pdf", "pdf")
    of(one, "remove", "pdf", "--here"); of(two, "undo"); seen = [of(at, "redo", *more) for at, more in ((two, ["--preview"]), (two, []))]; of(two, "undo"); seen.append(of(home, "redo")); of(two, "undo")
    case("redo of a removal names the repo it was made in, and what the one it runs in still has", [a["end"] for a in seen] == ["Done"] * 3 and all("in ~/one, no agent has pdf" in a["said"] for a in seen) and ["In this repo Codex still has pdf, at ~/two/.agents/skills/pdf" in a["said"] for a in seen] == [True, True, False], seen)
    (one / ".codex/skills").mkdir(parents=True); (one / ".codex/skills/pdf").symlink_to("../../.agents/skills/pdf"); no = of(two, "redo"); ways = [(n["args"], n["say"].partition(": ")[2]) for n in no["next"]]
    case("what a refused redo offers for the repo of the change is a command for that repo", no["end"] == "Failed" and ways == [([], f"cd {one} && skill-studio remove pdf --here")], no)
    # The same by a path, which is no agent's folder from the other repo.
    home = new_home(()); one, two = home / "one", home / "two"
    for at in (one, two): (at / ".git").mkdir(parents=True)
    for at in (".agents", ".claude"): skill_at(home, one / at / "skills/pdf", "pdf")
    of(one, "remove", ".claude/skills/pdf"); of(one, "undo"); (one / ".cursor/skills").mkdir(parents=True); (one / ".cursor/skills/pdf").symlink_to("../../.claude/skills/pdf"); no = of(two, "redo"); ways = [n["say"].partition("cd ")[2] for n in no["next"]]
    case("nor is a path offered that is not known where redo runs", no["end"] == "Failed" and len(ways) >= 1 and all(w.startswith(f"{one} && skill-studio remove ") for w in ways), no)
    # One repo, taken away at its top and made again from a folder below that has a copy of its own.
    home = new_home(()); repo = home / "shop"; sub = repo / "web"; (repo / ".git").mkdir(parents=True)
    for at in (repo, sub): skill_at(home, at / ".claude/skills/pdf", "pdf")
    of(repo, "remove", "pdf", "--here"); of(repo, "undo"); seen = [of(sub, "redo", *more) for more in (["--preview"], [])]
    case("redo from a folder below says what that folder still has, and not that no agent has it", all(a["end"] == "Done" and "in this repo" not in a["said"] and "In this folder Claude Code" in a["said"] and "~/shop/web/.claude/skills/pdf" in a["said"] for a in seen), seen)


def removing_what_leads_elsewhere():
    # Claude Code's link leads over one of the person's own. When this fails: the walk along `change.chain` in `removal`.
    home = new_home(("pdf",)); own = home / ".claude/skills"; own.unlink(); own.mkdir(); (home / "mid").symlink_to(".agents/skills/pdf"); (own / "pdf").symlink_to("../../mid"); was = all_of(home)
    no = [ask(home, "remove", "pdf", *more) for more in (["--preview"], [])]; case("a link outside the agents' folders that would lead to nothing is named, and nothing moves", [a["end"] for a in no] == ["Failed"] * 2 and "~/mid" in no[1]["said"] and all_of(home) == was, no)
    # Two versions, which differ only in what a look does not show, and one that a link leads to. When these fail: `versions` in `removal`.
    ends = []
    for how in ("bits", "the folder's own bits", "empty folder", "closed file", "link"):
        home = new_home(("pdf",)); copy = home / ".codex/skills/pdf"; skill_at(home, "store/pdf" if how == "link" else ".codex/skills/pdf", "pdf", "Use pdf."); at = home / ".agents/skills/pdf"; (copy.parent).mkdir(parents=True, exist_ok=True)
        if how == "link": copy.symlink_to("../../store/pdf"); (home / "store/pdf/more.md").write_text("x")
        else: (copy / "SKILL.md").write_bytes((at / "SKILL.md").read_bytes()); same = ask(home, "remove", "pdf", "--preview")["end"]
        if how == "bits": (copy / "SKILL.md").chmod(0o600)
        if how == "the folder's own bits": copy.chmod(0o700)
        if how == "empty folder": (copy / "extra").mkdir()
        if how == "closed file": (copy / "key").write_text("a"); (at / "key").write_text("b"); (copy / "key").chmod(0)
        no = ask(home, "remove", "pdf"); ends.append((how, same, no["end"], len(no["next"]), copy.exists() and at.exists(), how != "closed file" or "~/.codex/skills/pdf" in no["said"].split("can be read")[0]))
    case("versions that differ in bits, an empty folder, a closed file, or behind a link are a person's to choose from", all(e[1:] == ("Done", "Failed", 2, True, True) for e in ends), ends)
    # A person's own link to a skill says nothing of what may go; the real folder of one that Codex has by a link does. When these fail: `by_path`, or `typed_path`.
    home = new_home(("pdf",)); skill_at(home, "store/pdf", "pdf"); (home / ".codex/skills").mkdir(); (home / ".codex/skills/pdf").symlink_to("../../store/pdf"); (home / "short").symlink_to("store/pdf"); (home / "quick").symlink_to(".agents/skills/pdf"); was = all_of(home)
    no = [ask(home, "remove", word) for word in ("~/short", "~/quick", "~/short/.", "~/./quick/.")]; same = all_of(home) == was
    # Nothing is at a path through a folder that is not there, or through a file, whatever its end says.
    none = [ask(home, "remove", f"~/.agents/skills/{word}/../pdf") for word in ("missing", "pdf/SKILL.md/..")]; case("a path with a part that is not there takes nothing", [a["end"] for a in none] == ["Failed"] * 2 and all_of(home) == was, none)
    done = ask(home, "remove", str(home / "store/pdf"))
    case("a path that only leads to a skill takes nothing, and the skill's folder is named", [a["end"] for a in no] == ["Failed"] * 4 and same and all("It leads to ~/store/pdf" in a["said"] for a in no[::2]) and all("It leads to ~/.agents/skills/pdf" in a["said"] for a in no[1::2]) and done["end"] == "Done" and not (home / ".codex/skills/pdf").is_symlink() and (home / "store/pdf").exists(), [no, done])
    # The skill's file is a link out of its folder. When this fails: `led_to` in the package `change`.
    home = new_home(("pdf",)); file = home / ".agents/skills/pdf/SKILL.md"; (home / "src").mkdir(); file.rename(home / "src/pdf.md"); file.symlink_to("../../../src/pdf.md"); was = all_of(home); ends = [ask(home, *args)["end"] for args in (("remove", "pdf", "--preview"), ("remove", "pdf"), ("undo",), ("redo",), ("undo",))]
    case("a skill whose file is a relative link out of it goes and comes back", ends == ["Done"] * 5 and all_of(home) == was, ends)
    # A change by a build that called this command `away` and chose by other rules. When this fails: `same_removal`.
    ask(home, "remove", "pdf"); record = next(f for f in home.rglob("change.json") if '"asked":"remove pdf"' in f.read_text() and ".undone" not in str(f)); record.write_text(record.read_text().replace('"asked":"remove pdf"', '"asked":"away pdf"')); ends = [ask(home, "undo"), ask(home, "redo", "--preview"), ask(home, "redo")]
    case("a removal by an earlier build can be taken back, and is not made again", [a["end"] for a in ends] == ["Done", "Failed", "Failed"] and "an earlier version" in ends[2]["said"] and all_of(home) == was, ends)
    # An installer has the skill in its record since. When this fails: `same_removal`.
    ask(home, "remove", "pdf"); ask(home, "undo"); (home / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {"pdf": {"source": "acme/kit", "sourceType": "github", "sourceUrl": "https://github.com/acme/kit.git", "skillFolderHash": "x"}}})); was = all_of(home)
    no = [ask(home, *args) for args in (("redo", "--preview"), ("redo",))]; case("redo of a remove does not take the skill out of a record that names it only since, and offers remove", [a["end"] for a in no] == ["Failed"] * 2 and no[0]["said"] == no[1]["said"] and all_of(home) == was and ["remove", "pdf"] in [n["args"] for n in no[0]["next"]], no)


def removing_what_an_installer_put_there():
    def of(at, *args): return json.loads(program(at, home, *args).stdout)
    def rec(name, source="acme/kit"): return {"source": source, "sourceType": "github", "sourceUrl": f"https://github.com/{source}.git", "skillPath": f"skills/{name}/SKILL.md", "skillFolderHash": "x", "later": {"key": 1}}
    def table(name, source="acme/kit"): return f'[skills.{name}]\nsource = "{source}"\nresolved_url = "https://github.com/{source}.git"\nresolved_path = "skills/{name}"\n'
    # Both installers have pdf, the one also as one of all skills of a source, and `npx skills` has linked it for an agent this program does not know. When these fail: `struck` in core/app/remove.blood, then `dotagents_says`, then core/keys/records.blood.
    home = new_home(("pdf", "tax", "notes")); (home / ".trae/skills").mkdir(parents=True); (home / ".trae/skills/pdf").symlink_to("../../.agents/skills/pdf")
    npx, toml, lock = home / ".agents/.skill-lock.json", home / ".agents/agents.toml", home / ".agents/agents.lock"; npx.write_text(json.dumps({"version": 3, "skills": {n: rec(n) for n in ("pdf", "tax")}, "dismissed": {"x": True}}, indent=2))
    kept = '# Ours\nversion = 1\nagents = ["claude"]\n\n'; row = '[[skills]]\nname = "pdf" # for the reports\nsource = "acme/kit"\n\n'; every = '# The team\'s\n[[skills]]\nname = "*"\nsource = "acme/kit"\n'; toml.write_text(kept + row + every); lock.write_text(f"# By dotagents\nversion = 1\n\n{table('pdf')}\n{table('tax')}")
    was = all_of(home); would = ask(home, "remove", "pdf", "--preview"); same = all_of(home) == was; done = ask(home, "remove", "pdf"); left = all_of(home); now = json.loads(npx.read_text())
    case("remove takes a skill out of every record that names it, and changes nothing else in them", done["end"] == "Done" and now == {"version": 3, "skills": {"tax": rec("tax")}, "dismissed": {"x": True}} and toml.read_text() == kept + every + 'exclude = ["pdf"]\n' and lock.read_text() == f"# By dotagents\nversion = 1\n\n{table('tax')}", [done["said"], toml.read_text(), lock.read_text(), now])
    case("a preview writes nothing and names each file and link", same and all(p in a["said"] for a in (would, done) for p in ("~/.agents/skills/pdf", "~/.trae/skills/pdf", "~/.agents/.skill-lock.json", "~/.agents/agents.toml", "~/.agents/agents.lock")) and not (home / ".trae/skills/pdf").is_symlink() and "git" not in done["said"], [would["said"], done["said"]])
    ends = [ask(home, way)["end"] == "Done" and all_of(home) == to for way, to in (("undo", was), ("redo", left), ("undo", was), ("redo", left))]; case("undo brings the skill and its records back byte for byte, and redo takes them again", ends == [True] * 4, ends)
    # The installers wrote their records since. When this fails: `whole_set` in core/keys/records.blood.
    npx.write_text(json.dumps({**now, "skills": {**now["skills"], "new": rec("new")}}, indent=2)); lock.write_text(lock.read_text() + "\n" + table("new")); back = ask(home, "undo"); read = tomllib.loads(lock.read_text())["skills"], json.loads(npx.read_text())["skills"]
    case("undo puts a skill back into records that were written since, beside what is new there", back["end"] == "Done" and (home / ".agents/skills/pdf/SKILL.md").exists() and toml.read_text() == kept + row + every and all(set(r) == {"pdf", "tax", "new"} for r in read) and read[1]["pdf"] == rec("pdf"), [back["said"], read])
    # A whole source, in both. When this fails: `from_source`, or `all` in `dotagents_says`.
    ask(home, "undo"); done = ask(home, "remove", "acme/kit"); case("remove SOURCE takes its skills, its rows and the row for all of them", done["end"] == "Done" and [p.name for p in (home / ".agents/skills").iterdir()] == ["notes"] and "[[skills]]" not in toml.read_text() and ("skills" not in tomllib.loads(lock.read_text()) or set(tomllib.loads(lock.read_text())["skills"]) <= {"new"}), [done["said"], toml.read_text(), lock.read_text()])
    # One link of several. When this fails: `back` in `removal`.
    home = new_home(("pdf",)); (home / ".claude/skills").unlink(); (home / ".claude/skills").mkdir(); link = home / ".claude/skills/pdf"; link.symlink_to("../../.agents/skills/pdf"); npx = home / ".agents/.skill-lock.json"; npx.write_text(json.dumps({"version": 3, "skills": {"pdf": rec("pdf")}})); was = npx.read_text(); done = ask(home, "remove", "~/.claude/skills/pdf")
    case("of one link alone the record stays, and the answer says that its installer may put it back", done["end"] == "Done" and not link.is_symlink() and npx.read_text() == was and "npx skills may put back" in done["said"], done)
    # A repo, whose records others share. When this fails: `shared` in `removal`, or the lines of .gitignore in `dotagents_says`.
    repo = home / "shop"; (repo / ".git").mkdir(parents=True); [skill_at(home, f"shop/.agents/skills/{n}", n) for n in ("saw", "nail")]; (repo / "agents.toml").write_text('version = 1\n[[skills]]\nname = "*"\nsource = "acme/kit"\nexclude = ["old"]\n'); (repo / "agents.lock").write_text(f"version = 1\n\n{table('nail')}\n{table('saw')}"); (repo / ".agents/.gitignore").write_text("# By dotagents\n/skills/nail\n/skills/saw\n"); was = all_of(home)
    done = of(repo, "remove", "saw", "--here"); case("in a repo git no longer hides that name, and the answer says that others share the list", done["end"] == "Done" and (repo / ".agents/.gitignore").read_text() == "# By dotagents\n/skills/nail\n" and tomllib.loads((repo / "agents.toml").read_text())["skills"][0]["exclude"] == ["saw", "old"] and set(tomllib.loads((repo / "agents.lock").read_text())["skills"]) == {"nail"} and "~/shop/agents.toml is usually shared through git" in done["said"], [done["said"], (repo / "agents.toml").read_text()]); of(repo, "undo"); case("and undo in a repo is exact too", all_of(home) == was)
    # dotagents copied pdf from a folder of the person's, and only wrote mine down where it lay, as its `sync` does. When these fail: `is_original` in the package `sources`, or `removal`.
    home = new_home(("pdf", "mine")); source = home / ".agents/own/pdf"; skill_at(home, source, "pdf"); toml, lock = home / ".agents/agents.toml", home / ".agents/agents.lock"; toml.write_text('version = 1\n' + "".join(f'\n[[skills]]\nname = "{n}"\nsource = "{s}"\n' for n, s in (("pdf", "path:own/pdf"), ("mine", "path:skills/mine")))); lock.write_text('version = 1\n\n[skills.pdf]\nsource = "path:own/pdf"\n\n[skills.mine]\nsource = "path:skills/mine"\n')
    first = all_of(source); done = ask(home, "remove", "pdf"); case("the folder somewhere else that a skill was copied from stays as it is", done["end"] == "Done" and all_of(source) == first and not (home / ".agents/skills/pdf").exists() and "own/pdf" not in toml.read_text() + lock.read_text() and "only copy" not in done["said"], done)
    was = all_of(home); would, done = ask(home, "remove", "mine", "--preview"), ask(home, "remove", "mine"); left = toml.read_text() + lock.read_text(); gone = not (home / ".agents/skills/mine").exists(); back = ask(home, "undo")
    case("a skill that dotagents only wrote down goes with what is written of it, the answer says it is the only copy, and undo brings all of it back", (done["end"], gone, back["end"]) == ("Done", True, "Done") and "skills/mine" not in left and all("the only copy of mine" in a["said"] and "undo brings it back" in a["said"] for a in (would, done)) and all_of(home) == was, [would["said"], done["said"], left, back["said"]])
    # One made by hand, of a name that the list asks for and no install has brought yet. When this fails: `asked` in `removal`.
    skill_at(home, ".agents/skills/csv", "csv"); toml.write_text(toml.read_text() + '\n[[skills]]\nname = "csv"\nsource = "acme/kit"\n'); done = ask(home, "remove", "csv"); case("a list that only asks for a skill of that name lets go of it too", done["end"] == "Done" and "csv" not in toml.read_text() and "mine" in toml.read_text(), [done, toml.read_text()])
    toml.write_text(kept + every); done = ask(home, "remove", "acme/kit"); case("a source that brought no skill yet can go as well", done["end"] == "Done" and toml.read_text() == kept + "# The team's\n", [done, toml.read_text()])
    # Rows in braces are valid, and not how dotagents writes them. When this fails: `reads` in `struck`.
    toml.write_text('version = 1\nskills = [{ name = "pdf", source = "acme/kit" }]\n'); lock.write_text(f"version = 1\n\n{table('pdf')}"); skill_at(home, ".agents/skills/pdf", "pdf"); was = all_of(home); no = ask(home, "remove", "pdf")
    case("a record that cannot be changed safely stops it, and the installer's own command is named", no["end"] == "Failed" and all_of(home) == was and "@sentry/dotagents remove pdf -y" in no["said"] and "~/.agents/agents.toml" in no["said"], no)


def removing_beside_what_others_wrote():
    def of(*args): return json.loads(program(repo, home, *args).stdout)
    # A repo where dotagents and `npx skills` both put saw. What is asked of each record is asked before anything moves.
    home = new_home(("pdf",)); repo = home / "shop"; (repo / ".git").mkdir(parents=True); skill_at(home, "shop/.agents/skills/saw", "saw"); toml, npx = repo / "agents.toml", repo / "skills-lock.json"
    first = 'version = 1\n\n[[skills]]\nname = "saw"\nsource = "acme/kit"\n'; toml.write_text(first); (repo / "agents.lock").write_text('version = 1\n\n[skills.saw]\nsource = "acme/kit"\nresolved_url = "https://github.com/acme/kit.git"\nresolved_path = "skills/saw"\n')
    entry = {"source": "acme/kit", "sourceType": "github", "skillPath": "skills/saw/SKILL.md"}; ours = json.dumps({"version": 1, "skills": {"saw": entry}})
    # When this fails: the look at `change.under` after `struck` in `removal`.
    (home / "shared.json").write_text(ours); npx.symlink_to("../shared.json"); was = all_of(home); no = of("remove", "saw", "--here"); case("with --here a record that leads out of the repo is not written, and where it leads is named", no["end"] == "Failed" and "~/shop/skills-lock.json leads out of" in no["said"] and "~/shared.json" in no["said"] and all_of(home) == was, no); npx.unlink()
    # When this fails: `unread_record`, or `sides` in `removal`.
    npx.write_text(json.dumps({"version": 99, "skills": {"saw": entry}})); was = all_of(home); no = of("remove", "saw", "--here"); case("a record that cannot be read stops it, also when another one that can be read names the skill", no["end"] == "Failed" and "~/shop/skills-lock.json cannot be read" in no["said"] and "skills remove saw --yes" in no["said"] and all_of(home) == was, no)
    # A person's folder that a hidden one leads to, and a link to one file of the skill. When this fails: `npx_spots`, or `links` in `removal`.
    npx.write_text(ours); (repo / "mine/skills").mkdir(parents=True); (repo / ".settings").symlink_to("mine"); (repo / ".trae/skills").mkdir(parents=True); (repo / ".void/skills").mkdir(parents=True); links = [repo / "mine/skills/saw", repo / ".trae/skills/saw", repo / ".void/skills/saw"]
    for link, to in zip(links, ("", "/SKILL.md", "")): link.symlink_to("../../.agents/skills/saw" + to)
    done = of("remove", "saw", "--here"); case("only a link to the skill's own folder, in a real folder, counts as one that npx skills made", done["end"] == "Done" and [x.is_symlink() for x in links] == [True, True, False], done)
    # The person took another source for it since. When this fails: `taken` in core/keys/records.blood.
    rest = toml.read_text(); toml.write_text(rest + '\n[[skills]]\nname = "saw"\nsource = "other/kit"\n'); was = all_of(home); no = of("undo"); case("undo puts no second row beside a newer one for the same skill", no["end"] == "Failed" and "another row for skills.saw" in no["said"] and all_of(home) == was, no); toml.write_text(rest); of("undo")
    # The person asked for all skills of the source since. When this fails: `same_removal`.
    toml.write_text(first + '\n[[skills]]\nname = "*"\nsource = "acme/kit"\n'); was = all_of(home); no = of("redo"); same = all_of(home) == was; done = of("remove", "saw", "--here")
    case("redo is refused when the lists would now be changed in another way, and remove does it", no["end"] == "Failed" and same and [n["args"] for n in no["next"]] == [["remove", "saw", "--here"]] and done["end"] == "Done" and [(k["name"], k.get("exclude")) for k in tomllib.loads(toml.read_text())["skills"]] == [("*", ["saw"])], [no, done, toml.read_text()])
    # The same beside a row for every skill of the first source, which only stops leaving it out.
    of("undo"); toml.write_text('version = 1\n\n[[skills]]\nname = "*"\nsource = "acme/kit"\n'); of("remove", "saw", "--here"); rest = toml.read_text(); toml.write_text(rest + '\n[[skills]]\nname = "saw"\nsource = "other/kit"\n'); was = all_of(home); no = of("undo"); case("nor does it let a row for every skill bring it beside a newer one", no["end"] == "Failed" and "another row for skills" in no["said"] and all_of(home) == was, no); toml.write_text(rest); of("undo")
    # One link goes by its path, and the skill and what is written of it stay. When this fails: the condition of `unread_record` in `removal`.
    link = repo / ".claude/skills/saw"; link.parent.mkdir(parents=True, exist_ok=True); link.is_symlink() or link.symlink_to("../../.agents/skills/saw"); kept = npx.read_text(); npx.write_text("<<<<<<< HEAD\n"); done = of("remove", str(link), "--here"); case("one link can go while a record cannot be read", done["end"] == "Done" and not link.is_symlink() and (repo / ".agents/skills/saw").is_dir(), done); of("undo"); npx.write_text(kept)


def removing_by_id():
    # A reader that has the list, and puts `skills` and `gone` of each answer into it as docs/json.md says, has what a new list says in its folder, also when another folder's command made the change.
    # In the repo Claude Code has the repo's pdf only once the global one is gone, and Codex has the global tax with or without the repo's: only what can be chosen for it differs. lint is a plugin's skill with a link of the person's own to it. When these fail: `changed` in the package `app`, or the look from the reader's folder in `again`.
    def of(at, *args): return json.loads(program(at, home, *args).stdout)
    def listed(at): return {s["id"]: s for s in of(at, "list")["data"]["skills"]}
    home = new_home(("pdf", "notes")); repo = home / "shop"; repo.mkdir(); git_in(repo, "init", "-q"); skill_at(home, "shop/.claude/skills/pdf", "pdf"); skill_at(home, "shop/.opencode/skills/tax", "tax"); skill_at(home, ".codex/skills/tax", "tax"); skill_at(home, ".codex/skills/pdf", "pdf"); tool = home / ".claude/plugins/cache/shop/tools/1"
    for name in ("lint", "drill"): skill_at(home, tool / "skills" / name, name)
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(tool), "version": "1"}]}})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    (home / ".agents/skills/lint").symlink_to(tool / "skills/lint"); pdf, lint = str(home / ".agents/skills/pdf"), str(tool / "skills/lint"); stale, all_done = [], []
    # Claude Code has counted uses of lint under the plugin's name for it, and a plugin for this repo alone.
    log = home / ".claude/projects/-p/c1.jsonl"; log.parent.mkdir(parents=True); log.write_text(json.dumps({"type": "assistant", "cwd": str(repo), "sessionId": "c1", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "tools:lint"}}]}}, separators=(",", ":")) + "\n"); ask(home, "uses")
    till = home / ".claude/plugins/cache/shop/till/1"; skill_at(home, till / "skills/count", "count"); book = home / ".claude/plugins/installed_plugins.json"; book.write_text(json.dumps({"version": 2, "plugins": {**json.loads(book.read_text())["plugins"], "till@shop": [{"scope": "project", "projectPath": str(repo), "installPath": str(till), "version": "1"}]}}))
    (repo / ".claude/settings.json").write_text('{"enabledPlugins":{"till@shop":true}}'); source = home / "src/draw"; skill_at(home, source, "draw"); low = repo / "web"; low.mkdir()
    def plugged(at): return {(p["name"], p["scope"], p["repo"]): p for p in of(at, "sources")["data"]["sources"] if p["plugin"]}
    def step(at, args):
        mine, plugins = listed(at), plugged(at); done = of(at, *args); all_done.append((args, done)); data = done["data"]
        # Uses are counted by name, so when an ID comes, goes or gets another name, the records of those names are asked again. Where a skill comes from may change with any plugin.
        names = {mine[i]["name"] for i in data["gone"] if i in mine}
        for i in data["gone"]: mine.pop(i, None)
        for s in data["skills"]:
            was = mine.get(s["id"], {}); mine[s["id"]] = {**s, "record": was.get("record")}
            if was.get("name") != s["name"]: names |= {s["name"], was.get("name")}
        for p in data["plugins"]:
            key = tuple((p["after"] or p["before"])[k] for k in ("name", "scope", "repo")); plugins.pop(key, None)
            if p["after"]: plugins[key] = p["after"]
        now = listed(at)
        for i, s in mine.items():
            if s["name"] in names or data["plugins"]: s["record"] = now.get(i, {}).get("record")
        if done["end"] not in ("Done", "Partial") or mine != now or plugins != plugged(at): stale.append((at.name, args, done["said"], [(i, mine.get(i), now.get(i)) for i in mine.keys() | now.keys() if mine.get(i) != now.get(i)], plugins == plugged(at)))
    # From the home folder, the repo and below its top, with the command in one and its undo in another. When these fail: `from_here`, or `rows`.
    for args in (("add", str(source)), ("add", str(source), "--here")):
        for at, other in ((repo, home), (low, repo), (low, home)): step(at, args); step(other, ("undo",)); step(at, ("redo",)); step(at, ("undo",))
    for other in (home, low): step(repo, ("set", "till@shop", "off")); step(other, ("undo",)); step(other, ("redo",)); step(repo, ("undo",))
    case("so it is after add and for a repo's plugin, whichever folder the command runs in", not stale, [len(stale), *stale]); stale.clear()
    for at, other in ((home, repo), (repo, home)):
        for args in (("remove", "pdf"), ("undo",), ("redo",), ("undo",), ("remove", pdf), ("undo",), ("remove", "lint"), ("undo",)): step(at, args)
        for where, args in ((at, ("remove", "pdf")), (other, ("undo",)), (other, ("redo",)), (at, ("undo",)), (repo, ("remove", "pdf", "--here")), (at, ("undo",)), (at, ("redo",)), (other, ("undo",)), (repo, ("remove", "tax", "--here")), (at, ("undo",)), (at, ("redo",)), (at, ("undo",))): step(where, args)
    case("a list kept with the answers of remove, undo and redo is the list of the disk", not stale, [len(stale), *stale])
    gone = {args: (a["data"]["gone"], a["said"]) for args, a in all_done}
    case("remove names what is gone by its ID, and by an ID takes that one copy", sorted(gone["remove", "pdf"][0]) == sorted([pdf, str(home / ".codex/skills/pdf")]) and gone["remove", pdf][0] == [pdf], gone)
    case("after the link to a plugin's skill is gone, its plugin still has the skill, and the answer says so", gone["remove", "lint"][0] == [] and "Claude Code still has tools:lint" in gone["remove", "lint"][1], gone["remove", "lint"])
    # When this fails: the first lines of `remove`, or `plugins_of`.
    no = [ask(home, "remove", word) for word in ("drill", "tools:drill", str(tool / "skills/drill"))]; near = ask(home, "remove", "ntoes")
    case("a plugin's skill, by name or ID, gets the command for the plugin, and a mistyped name the closest one", all((a["end"], [n["args"] for n in a["next"]]) == ("Failed", [["remove", "tools@shop"]]) for a in no) and "Did you mean notes?" in near["said"], [no, near])
    # When this fails: `taken_away`.
    went = ask(home, "remove", "notes"); shown = json.loads(program(home, home, "show", "notes").stdout)
    (home / ".codex/skills/notes").symlink_to("../../nowhere"); ask(home, "remove", "~/.codex/skills/notes"); again = ask(home, "show", "notes")
    (home / ".codex/skills/tidy").symlink_to("../../nowhere"); ask(home, "remove", "~/.codex/skills/tidy"); case("a dead link that was cleaned up is not what show offers to bring back", "by remove notes. It cannot be taken back now, because a later change" in again["said"] and "taken away" not in ask(home, "show", "tidy")["said"], [again, shown])
    case("show of a skill that remove took says so, with the way back", shown["end"] == "Failed" and "taken away" in shown["said"] and [n["args"] for n in shown["next"]] == [["undo", went["undo"]]], shown)


def add_and_new():
    def loads(a, *whom): return {e["agent"]: e["state"] for s in a["data"]["skills"] if s["name"] == "pdf" for e in s["each"] if e["loads"] and e["agent"] in whom}
    home = new_home(("notes",)); own, at, source = home / ".claude/skills", home / ".agents/skills/pdf", home / "src/pdf-main"
    own.unlink(); (source / "scripts").mkdir(parents=True); (source / "empty").mkdir(); (source / ".git").mkdir(); (source / ".git/config").write_text("x"); (source / ".DS_Store").write_text("x")
    (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n"); (source / "scripts/run.sh").write_text("true\n"); (source / "scripts/run.sh").chmod(0o755); (source / "run").symlink_to("scripts/run.sh")
    was, ours = all_of(home), {k: v for k, v in all_of(source).items() if not k.startswith((".git", ".DS_Store"))}
    # When these fail: `place` in the package `app`, `change.planned`, or `disk.copy_in`.
    done = ask(home, "add", "src/pdf-main", "--preview")
    case("a preview of add says where it goes and writes nothing", done["end"] == "Done" and "~/.agents/skills/pdf" in done["said"] and all_of(home) == was, done)
    done = ask(home, "add", "src/pdf-main")
    case("add gives the skill to each agent, under the name in its header", (done["end"], loads(done, "claude", "codex"), done["data"]["left"]) == ("Done", {"claude": "auto", "codex": "auto"}, []) and bool(done["undo"]) and (own / "pdf/SKILL.md").exists(), done)
    case("the copy has the same files, bits and links, without what git and Finder keep", {k: (v[0], v[1] and v[1][0]) for k, v in all_of(at).items()} == {k: (v[0], v[1] and v[1][0]) for k, v in ours.items()}, all_of(at))
    same = ask(home, "add", "src/pdf-main")
    case("the same add again is Done and makes no change", (same["end"], same["undo"]) == ("Done", None), same)
    back = ask(home, "undo")
    past(home)
    case("undo leaves no trace", back["end"] == "Done" and all_of(home) == was, sorted(set(all_of(home).items()) ^ set(was.items())))
    ask(home, "redo"); (at / "SKILL.md").write_text((at / "SKILL.md").read_text() + "Mine.\n"); edited = all_of(home)
    ends = [ask(home, "undo"), ask(home, "add", "src/pdf-main")]
    past(home)
    case("undo and another add leave an edited skill alone and name it", [a["end"] for a in ends] == ["Failed"] * 2 and all("~/.agents/skills/pdf" in a["said"] for a in ends) and all_of(home) == edited, ends)
    at.rename(home / "mine"); back = ask(home, "undo")
    case("once it is moved away, undo takes the rest back", back["end"] == "Done" and not own.exists() and "Mine." in (home / "mine/SKILL.md").read_text(), back)
    # When this fails: `change.planned`, for a thing that undo found gone.
    past(home); again = [ask(home, "redo", "--preview"), ask(home, "redo")]
    case("what was moved away cannot be made again, and the preview, the command and history all say so", [a["end"] for a in again] == ["Failed"] * 2 and again[0]["said"] == again[1]["said"], again)
    # When these fail: `flaw` or `leading_out` in the package `app`.
    before = all_of(home); (source / "SKILL.md").write_text("---\nname: pdf\n---\n"); no = [ask(home, "add", "src/pdf-main")]
    (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n"); (source / "far").symlink_to("../../mine/SKILL.md"); no.append(ask(home, "add", "src/pdf-main")); (source / "far").unlink()
    case("a skill without a description, and one with a link out of it, are refused with the reason", [a["end"] for a in no] == ["Failed"] * 2 and "no description" in no[0]["said"] and "far -> ../../mine/SKILL.md" in no[1]["said"] and all_of(home).keys() == before.keys(), no)
    # Claude Code's folder is a link into a checkout of settings. When this fails: `lent` in `reach_of`.
    (home / "dotfiles").mkdir(); own.symlink_to("../dotfiles"); part = ask(home, "add", "src/pdf-main")
    case("nothing is written through an agent's folder that is a link, and that agent is named", part["end"] == "Partial" and [l["agent"] for l in part["data"]["left"]] == ["claude"] and list((home / "dotfiles").iterdir()) == [] and at.exists(), part)
    # When these fail: `unwritten` or `given_text` in the package `app`.
    made = ask(home, "new", "csv", given="\n---\nname: csv\ndescription: About csv.\n---\nÜse cut.  \n\n"); file = home / ".agents/skills/csv/SKILL.md"
    case("new writes the text from standard input as a skill", made["end"] == "Partial" and file.read_text() == "---\nname: csv\ndescription: About csv.\n---\nÜse cut.  \n\n" and oct(file.stat().st_mode & 0o777) == "0o644", made)
    named = ask(home, "new", given="\n\n---\ndescription: About ini.\nname: \"ini\" # mine\n---\nUse cat.\n"); case("new without a name takes the one in the header, also below an empty line", named["end"] in ("Done", "Partial") and (home / ".agents/skills/ini/SKILL.md").read_text().startswith("---\n"), named); ask(home, "undo")
    no = [ask(home, "new", "tab", given=text) for text in ("", "Use cut.\n", "---\nname: other\ndescription: x\n---\n")] + [ask(home, "new", "Not a name", given="x")]
    case("without a text, a header or the same name in it nothing is made", [a["end"] for a in no] == ["Failed"] * 4 and not (home / ".agents/skills/tab").exists(), no)
    # Claude Code's folder is moved by its variable, and pi's settings name a folder with skills. When these fail: `places_of`, or `in_vain` in the package `app`.
    home = new_home(("notes",)); (home / ".claude/skills").unlink(); (home / "claude").mkdir(); moved = {"CLAUDE_CONFIG_DIR": str(home / "claude")}
    source = home / "src/pdf"; source.mkdir(parents=True); (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n")
    done = ask(home, "add", "src/pdf", more=moved)
    case("the link goes where Claude Code looks in this run", done["end"] == "Done" and loads(done, "claude") == {"claude": "auto"} and os.readlink(home / "claude/skills/pdf") == "../../.agents/skills/pdf" and not (home / ".claude/skills").exists(), done)
    ask(home, "undo", more=moved); was = all_of(home); no = [past(home)[0], ask(home, "redo", "--preview"), ask(home, "redo")]
    case("redo is refused, and not offered, where Claude Code would not find the link", no[0]["next"] == [] and [a["end"] for a in no[1:]] == ["Failed"] * 2 and all_of(home) == was, no)
    (home / ".pi/agent/settings.json").write_text('{"skills": ["~/mine"]}'); (home / "mine").mkdir(); source.rename(home / "mine/pdf"); source.mkdir(); (source / "SKILL.md").write_text("---\nname: pdf\ndescription: Another.\n---\n")
    no = [ask(home, *args, more=moved) for args in (("add", "src/pdf"), ("redo",))]
    case("a skill of the name in a folder that pi's settings name stands in the way of add and redo", [a["end"] for a in no] == ["Failed"] * 2 and all("~/mine/pdf" in a["said"] for a in no), no)
    # A Mac with Claude Code alone, whose skills lie in a checkout of settings, and no shared folder yet. When these fail: `with_reach`, or `change.owns` and `change.mine`.
    home = new_home(("notes",)); (home / ".claude/skills").unlink(); subprocess.run(["rm", "-rf", str(home / ".codex"), str(home / ".agents/skills")], check=True); (home / "dotfiles").mkdir(); (home / ".claude/skills").symlink_to("../dotfiles")
    source = home / "src/pdf"; (source / "scripts").mkdir(parents=True); script = source / "scripts/run.sh"; script.write_text("true\n"); script.chmod(0o755); (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n"); was = all_of(home)
    said = {}
    for step, args in {"preview": ("add", "src/pdf", "--preview"), "add": ("add", "src/pdf"), "undo": ("undo",), "redo preview": ("redo", "--preview"), "redo": ("redo",), "undo again": ("undo",)}.items():
        said[step] = ask(home, *args)
        if step.startswith("undo"): case(f"{step}: a skill that no agent here has yet is taken back without a trace", said[step]["end"] == "Done" and all_of(home) == was, [said[step], sorted(set(all_of(home).items()) ^ set(was.items()))])
    # The person has given Claude Code a folder of its own since.
    link = home / ".claude/skills"; link.unlink(); said["redo without a link of its own"] = ask(home, "redo"); ask(home, "undo"); link.symlink_to("../dotfiles")
    told = {step: (a["end"], [(l["agent"], "~/.claude/skills/pdf -> ~/.agents/skills/pdf" in l["why"]) for l in a["data"]["left"]] if a["data"] else a["said"]) for step, a in said.items() if not step.startswith("undo")}
    case("add, redo and the preview of each name the agent that cannot get it, with the link to make", all(t == ("Partial", [("claude", True)]) for t in told.values()), told)
    # When this fails: `disk.copy_in`.
    done = ask(home, "add", "src/pdf", umask=0o077); bits = [oct((folder / "scripts").stat().st_mode & 0o777) for folder in (source, home / ".agents/skills/pdf") if folder.exists()]
    case("a Mac that closes new folders to others gets the same bits", done["end"] == "Partial" and bool(done["undo"]) and bits == ["0o755"] * 2, [done, bits])
    # When this fails: `place`, where `--here` is judged.
    repo = home / "repo"; (repo / ".git").mkdir(parents=True); (repo / ".agents").mkdir(); (repo / ".agents/skills").symlink_to(home / ".agents/skills"); ask(home, "undo"); was = all_of(home)
    no = [json.loads(program(repo, home, "add", "../src/pdf", "--here", *more).stdout) for more in (["--preview"], [])]
    case("--here is refused where the repo's folder of skills leads out of the repo", [a["end"] for a in no] == ["Failed"] * 2 and all("~/.agents/skills" in a["said"] for a in no) and all_of(home) == was, no)
    (repo / ".agents/skills").unlink(); below = repo / "docs"; below.mkdir(); seen = [json.loads(program(below, home, *args).stdout) for args in (("add", "../../src/pdf", "--here"), ("undo",), ("redo",))]
    case("--here below the repo's top puts the skill at the top, and add and redo say how it stands below, as their lists do", [a["end"] for a in seen] == ["Done"] * 3 and (repo / ".agents/skills/pdf/SKILL.md").exists() and all(as_listed(seen[i], "pdf") for i in (0, 2)), seen)
    (home / ".git").mkdir(); was = all_of(home); no = [json.loads(program(home / "src", home, "add", "pdf", "--here", *more).stdout) for more in (["--preview"], [])]
    case("--here is refused where the top of the repo is the home folder", [a["end"] for a in no] == ["Failed"] * 2 and all("home folder" in a["said"] for a in no) and all_of(home) == was, no)
    # When this fails: `change.planned`, which must ask `disk.whole` before it takes anything back.
    ask(home, "add", "src/pdf"); script = home / ".agents/skills/pdf/scripts/run.sh"; script.chmod(0o644); no = ask(home, "undo")
    case("a script that the person made not executable is an edit too, and undo leaves it", no["end"] == "Failed" and "~/.agents/skills/pdf" in no["said"] and script.exists() and oct(script.stat().st_mode & 0o777) == "0o644", no)
    # The added skill holds two examples that are skills too, and one of them has the name of a skill that is there. When this fails: `in_vain` in the package `app`, or `scan.inside`.
    home = new_home(("notes",)); source = home / "src/pdf"
    for folder, name in ((source, "pdf"), (source / "examples/one", "notes"), (source / "examples/two", "slides")): folder.mkdir(parents=True); (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\n")
    was = all_of(home); no = [ask(home, "add", "src/pdf", *more) for more in (["--preview"], [])]; same = all_of(home) == was
    (source / "examples/one/SKILL.md").unlink(); done = ask(home, "add", "src/pdf")
    case("a skill inside the added one is asked about too: a name that is taken is refused, and a new one is fine", [a["end"] for a in no] == ["Failed"] * 2 and all("called notes" in a["said"] and "examples/one" in a["said"] for a in no) and same and done["end"] == "Done", [no, done])
    # The person has linked to the added skill since. When this fails: `change.foreseen`.
    (home / "mine").mkdir(); (home / "mine/pdf").symlink_to(home / ".agents/skills/pdf"); (home / ".codex/skills").mkdir(parents=True, exist_ok=True); (home / ".codex/skills/pdf").symlink_to(home / "mine/pdf"); was = all_of(home); no = [ask(home, "undo", *more) for more in (["--preview"], [])]
    case("a link of the person's to the added skill stands in the way of undo, and its preview says so in the same words", [a["end"] for a in no] == ["Failed"] * 2 and no[0]["said"] == no[1]["said"] and ".codex/skills/pdf" in no[0]["said"] and all_of(home) == was, no)
    # Someone gave Claude Code a folder since, with something else where the link would go. When this fails: `reach_of` in the package `app`, whose `taken` is a reason to refuse for `add` alone.
    home = new_home(()); subprocess.run(["rm", "-rf", str(home / ".claude")], check=True); source = home / "src/pdf"; source.mkdir(parents=True); (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n")
    ask(home, "add", "src/pdf"); ask(home, "undo"); (home / ".claude/skills").mkdir(parents=True); (home / ".claude/skills/pdf").write_text("mine"); told = [ask(home, *args) for args in (("redo", "--preview"), ("redo",), ("undo",), ("add", "src/pdf"))]
    case("redo and its preview name the agent whose link has something else in its place, and add is refused", [(a["end"], [l["agent"] for l in a["data"]["left"]] if a["data"] else []) for a in told[:2]] == [("Partial", ["claude"])] * 2 and all("something else is at ~/.claude/skills/pdf" in a["said"] for a in told[:2]) and [a["end"] for a in told[2:]] == ["Done", "Failed"] and (home / ".claude/skills/pdf").read_text() == "mine", told)
    # A Mac with Grok Build and Claude Code. Of the two only Grok Build looks for a skill inside another. When this fails: `here` in the package `scan`.
    home = new_home(("notes",), (".claude", ".cursor")); source = home / "src/pdf"
    for folder, name in ((source, "pdf"), (source / "examples/one", "notes")): folder.mkdir(parents=True); (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\n")
    was = all_of(home); no = ask(home, "add", "src/pdf"); same = all_of(home) == was; (home / ".cursor").rmdir(); done = ask(home, "add", "src/pdf")
    case("a skill inside the added one whose name is taken is refused on a Mac with Grok Build, and fine with Claude Code alone", no["end"] == "Failed" and "called notes" in no["said"] and same and done["end"] == "Done", [no, done])
    # Claude Code's folder is a link to the shared one, which is not there yet. When this fails: `change.owns`.
    for to in ("../.agents/skills", "{home}/.agents/skills"):
        home = new_home(()); link = home / ".claude/skills"; link.unlink(missing_ok=True); link.symlink_to(to.format(home=home)); subprocess.run(["rm", "-rf", str(home / ".agents")], check=True)
        source = home / "src/pdf"; source.mkdir(parents=True); (source / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf.\n---\n"); was = os.readlink(link)
        done, there = ask(home, "add", "src/pdf"), sorted(p.name for p in link.iterdir()); back = ask(home, "undo")
        case(f"a dead link to the shared folder, {to}, comes to life by add and is dead again after undo", (done["end"], there, back["end"]) == ("Done", ["pdf"], "Done") and loads(done, "claude") == {"claude": "auto"} and os.readlink(link) == was and not link.exists(), [done, back])


def list_and_show():
    """What a person asks of a library: which skills there are, where, whether they are used, and all about one."""
    home = new_home(("pdf", "notes", "slides", "tables")); real = home / ".agents/skills"; shop = home / "shop"
    (home / ".claude/skills").unlink()
    skill_at(home, ".claude/skills/pdf", "pdf").write_text("---\nname: pdf\ndescription: About pdf.\n---\nUse the pdf.\nThen stop.\n")
    (real / "pdf/read.py").write_text("print(1)\n"); (home / ".claude/skills/tables").symlink_to("../../.agents/skills/tables")
    skill_at(home, ".claude/skills/synced/theirs", "theirs"); skill_at(home, "shop/.agents/skills/till", "till"); (shop / ".git").mkdir()
    tools = home / ".claude/plugins/cache/shop/tools/1.0.0"; skill_at(home, tools / "skills/lint", "lint"); (tools / ".claude-plugin").mkdir(); (tools / ".claude-plugin/plugin.json").write_text('{"name":"tools"}')
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(tools), "version": "1.0.0"}]}})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    (home / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {"slides": {"source": "owner/repo", "sourceType": "github", "sourceUrl": "https://github.com/owner/repo.git", "skillPath": "skills/slides/SKILL.md", "skillFolderHash": "a" * 40}}}))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    log = home / ".claude/projects/-p/c1.jsonl"; log.parent.mkdir(parents=True); log.write_text(json.dumps({"type": "assistant", "cwd": str(shop), "sessionId": "c1", "timestamp": now, "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "pdf"}}]}}, separators=(",", ":")) + "\n")
    for name in ("slides", "tables"): ask(home, "set", name, "off", "--agent", "codex")
    def names(*args): return [s["name"] for s in ask(home, "list", *args)["data"]["skills"]]

    # When this fails: `list`, where it filters, or `of_plugins`.
    found = {"all": names(), "off for Codex": names("--agent", "codex", "--state", "off"), "Codex and not Claude Code": names("--agent", "codex", "--not", "claude"), "from a repo": names("--source", "owner/repo"), "by hand": names("--source", "by-hand"), "by its description": names("about pdf")}
    case("list finds skills by agent, state, source and text", found == {"all": ["notes", "pdf", "pdf", "slides", "tables", "theirs", "tools:lint"], "off for Codex": ["slides", "tables"], "Codex and not Claude Code": ["notes"], "from a repo": ["slides"], "by hand": ["notes", "pdf", "pdf", "tables"], "by its description": ["pdf", "pdf"]}, found)
    here = json.loads(program(shop, home, "list", "--here").stdout)["data"]["skills"]
    case("list --here has the repo's own skill alone", [(s["name"], s["repo"]) for s in here] == [("till", str(shop))], here)

    # When this fails: `last_count` or `counted`. Before the first count nothing is known, and a skill of an agent without a history never is.
    first = ask(home, "list", "--not-used")["data"]; counted = {s["name"]: s["used"] and s["used"]["sessions"] for s in ask(home, "uses")["data"]["skills"]}
    rows = ask(home, "list")["data"]; mine = {s["name"]: s["record"]["used"] and s["record"]["used"]["sessions"] for s in rows["skills"]}
    case("list has the uses that uses counted, and --not-used leaves out what is not known", (first["skills"], first["counted"]) == ([], None) and mine == counted and mine["tools:lint"] == 0 and None in counted.values() and set(names("--not-used")) == {n for n in mine if mine[n] == 0} and "pdf" not in names("--not-used"), [counted, mine, names("--not-used")])

    # The window shows the uses of a chosen agent from this field. When this fails: `by_agent` in `part_of`.
    alone = {a["id"]: {s["id"]: s["record"] for s in ask(home, "list", "--agent", a["id"])["data"]["skills"]} for a in rows["agents"]}
    each = {a: {s["id"]: next(b["used"] for b in s["record"]["by_agent"] if b["agent"] == a) for s in rows["skills"]} for a in alone}
    case("each row of list has the uses by each agent, as list --agent has them, which leaves the field out", all(each[a][i] == r["used"] and "by_agent" not in r for a, of in alone.items() for i, r in of.items()) and len({str(x) for x in each.values()}) > 1, [each, alone])

    # When this fails: `id` in `answer.skills`, or `by_id`. The page of a skill, its buttons and the list are about the same copy.
    row = next(s for s in rows["skills"] if s["path"] == str(home / ".claude/skills/pdf")); page = ask(home, "show", row["id"])["data"]["skills"]
    # What `set --here` accepts is in `show` alone.
    def listed(stand): return {k: v for k, v in stand.items() if k != "can_here"}
    case("show takes an ID and gives that one copy as list has it, with its text and size", [(s["id"], [listed(e) for e in s["each"]], listed(s["all"])) for s in page] == [(row["id"], row["each"], row["all"])] and page[0]["text"] == "Use the pdf.\nThen stop.\n" and page[0]["size"] == {"files": 1, "bytes": len((home / ".claude/skills/pdf/SKILL.md").read_bytes())}, page)
    done = ask(home, "set", row["id"], "off"); after = ask(home, "undo", done["undo"])
    case("set takes an ID too, and both copies of the skill are off", done["end"] == after["end"] == "Done" and {s["id"] for s in done["data"]["skills"]} == {str(real / "pdf"), row["id"]} and all(s["all"]["state"] == "off" for s in done["data"]["skills"]), done)
    (home / "mine").mkdir(); (home / "mine/SKILL.md").write_text("---\nname: mine\ndescription: Mine.\n---\n")
    new = ask(home, "add", str(home / "mine")); gone = ask(home, "undo", new["undo"])
    case("undo of add names the skill that is gone by its ID", gone["data"]["gone"] == [new["data"]["skills"][0]["id"]], gone)

    # When this fails: `history` in `show`, `closest`, or `compare`.
    past = ask(home, "show", "pdf")["data"]
    case("show has the last changes to the skill, and offers the name closest to a wrong one", [(c["asked"], c["state"]) for c in past["changes"]] == [("set pdf off", "taken-back")] and "Did you mean slides?" in ask(home, "show", "sldies")["said"], [past["changes"], ask(home, "show", "sldies")])
    both = ask(home, "show", "pdf", "--diff")["data"]; other = both["new"][0]
    case("show --diff has the lines that differ and the file that only one copy has", (both["old"]["id"], other["id"]) == (str(real / "pdf"), row["id"]) and [(f["path"], f["state"]) for f in other["files"]] == [("SKILL.md", "changed"), ("read.py", "removed")]
        and [(l["kind"], l["old"], l["new"], l["text"]) for l in other["files"][0]["lines"]][3:] == [("same", 4, 4, "---"), ("removed", 5, None, "Use pdf."), ("added", None, 5, "Use the pdf."), ("added", None, 6, "Then stop.")], both)


def missing_skills():
    """Follow a warning to its copy, then install what was missing. When this fails, check required and missing_for."""
    home = new_home(("report", "quiet"), TWO)
    (home / ".claude/skills").unlink()
    report = home / ".agents/skills/report"
    # Only Codex reads report. Claude Code has the target, so a search by name alone would miss the problem.
    skill_at(home, ".claude/skills/review", "review")
    ask(home, "set", "quiet", "off")
    (report / "SKILL.md").write_text('''---
name: report
description: Assemble a report.
---
Call the Skill tool with "review".
Call the Skill tool with "quiet".
Use the `format` skill. Run /other.
If installed, read `../optional/SKILL.md`.
Call the Skill tool with "extra" only if available.
Call the Skill tool twice, for "draft" and "finish" only if installed.
If installed, read ../charts/SKILL.md and ../graphs/SKILL.md.
See also [more](../more/SKILL.md).
Do not read [old notes](../old/SKILL.md).

    Call the Skill tool with "demo".
    Read ../sample/SKILL.md.

Read ../fallback/SKILL.md (optional).
Do not read ../retired/SKILL.md.
```
Call the Skill tool with "example".
```
''')
    refs = report / "references"
    refs.mkdir()
    (refs / "steps.md").write_text("# Steps\nRead [forms](../../forms/SKILL.md).\n")
    # An unknown version of the installer record hides ownership only.
    (home / ".agents/.skill-lock.json").write_text('{"version":4,"skills":{}}')
    looked, listed, shown = ask(home, "look"), ask(home, "list", "--problems", "report"), ask(home, "show", str(report))
    warnings = [p for p in looked["data"]["problems"] if p["kind"] == "missing-skill"]
    missing = shown["data"]["skills"][0].get("missing", [])
    case("a skill installed for another agent and a missing sibling have their own evidence in look, filtered list and show",
         [(x["skill"], x["file"], x["line"], x["agents"]) for x in missing] == [("review", "SKILL.md", 5, ["codex"]), ("forms", "references/steps.md", 2, ["codex"])]
         and [s.get("missing") for s in listed["data"]["skills"]] == [missing]
         and [(p["ids"], p["agents"]) for p in warnings] == [([str(report)], ["codex"])]
         and all(x["why"] and x["why"] in warnings[0]["why"] and all(x["why"] in a["said"] and f'{x["file"]}, line {x["line"]}' in a["said"] for a in (looked, listed, shown)) for x in missing),
         [missing, warnings, listed["said"], looked["said"]])
    # One reader who can reach review is enough. The relative path must work from the actual folder.
    (home / ".claude/skills/report").symlink_to(report)
    skill_at(home, ".agents/skills/forms", "forms")
    case("when a reader can reach each target the warnings go away, including on the page of the same copy",
         not any(p["kind"] == "missing-skill" for p in ask(home, "look")["data"]["problems"])
         and not ask(home, "list", "--problems", "report")["data"]["skills"]
         and "missing" not in ask(home, "show", str(report))["data"]["skills"][0])

    # The only reader that could call review now needs the person to start it.
    ask(home, "set", "review", "ask", "--agent", "claude")
    asked = ask(home, "show", str(report))["data"]["skills"][0].get("missing", [])
    ask(home, "set", "review", "off", "--agent", "claude")
    case("the Skill tool loses access on ask but a deliberate off is left alone",
         [x["skill"] for x in asked] == ["review"] and "missing" not in ask(home, "show", str(report))["data"]["skills"][0], asked)

    # The checkout itself is outside every agent's skills folder.
    home = new_home((), TWO)
    outside = home / "work"
    page = skill_at(home, "work/report", "report")
    page.open("a").write("Read ../forms/SKILL.md.\n")
    (page.parent / "steps.md").write_text("Read ../tables/SKILL.md.\n")
    shared = home / ".agents/skills"
    shared.mkdir(parents=True)
    (shared / "report").symlink_to(page.parent)
    watch = ask(home, "list")["data"]["watch"]
    case("the watch includes just the linked skill's referenced siblings, even before they exist",
         all(any((outside / n / "SKILL.md").is_relative_to(p) for p in watch) for n in ("forms", "tables"))
         and not any((outside / "unrelated").is_relative_to(p) for p in watch), watch)


def who_needs_it():
    """A person asks of pdf which skills need it, and turns it off, sets it to ask and takes it away: each answer names the skills that this stops, and it is done all the same."""
    home = new_home(("pdf", "docx", "notes"), (*TWO, ".config/opencode")); real = home / ".agents/skills"
    def says(name, text): (real / name).mkdir(exist_ok=True); (real / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\n{text}\n")
    says("pdf", "Read `../docx/SKILL.md` first, then `../ocr/SKILL.md`."); (real / "pdf/forms.md").write_text("Forms.\n")
    says("report", 'Call the Skill tool with "pdf".'); says("letters", "Read [the forms](../pdf/forms.md)."); says("check", "Once done, use `pdf` to review the work."); says("index", "- `pdf`: makes PDFs"); says("shared", "Read forms.md."); (real / "shared/forms.md").symlink_to("../pdf/forms.md")
    def at(name): return [str(real / name)] if (real / name).exists() else []
    def link(name, how, line, text, file="SKILL.md"): return {"skill": name, "ids": at(name), "how": how, "file": file, "line": line, "text": text}

    # When this fails: `links.read`, or `with_links`. A skill that is needed and not there has no ID.
    line = "Read `../docx/SKILL.md` first, then `../ocr/SKILL.md`."; shown = ask(home, "show", "pdf"); links = shown["data"]["skills"][0].get("links")
    case("show has the skills that pdf needs, and those that need or name it, each with its line", links == {"to": [link("docx", "reads", 5, line), link("ocr", "reads", 5, line)], "from": [link("check", "starts", 5, "Once done, use `pdf` to review the work."), link("letters", "reads", 5, "Read [the forms](../pdf/forms.md)."), link("report", "starts", 5, 'Call the Skill tool with "pdf".'), link("shared", "reads", None, None, "forms.md"), link("index", "mentions", 5, "- `pdf`: makes PDFs")], "not_known": []}
        and "ocr: needs it, reads a file of it, and no copy of it is found from here. SKILL.md, line 5: Read" in shown["said"] and "links" not in ask(home, "list")["data"]["skills"][0], links)

    # When these fail: `stops_working`, or `starts_ask` in the table of agents. Off moves no folder, so a skill that reads a file of pdf is not named.
    def named(answer): return {name for name in ("check", "report", "letters", "shared", "index") if f" {name} (SKILL.md, line 5)" in answer["said"] or f" {name} (forms.md, a link on the disk)" in answer["said"]}
    def twice(*args): return [ask(home, *args, "--preview"), ask(home, *args)]
    both = twice("set", "pdf", "ask"); ask(home, "undo")
    case("set ask names the skills that have an agent start pdf, by a call or in plain words, for the agents that then cannot, and does it", all((x["end"], named(x)) == ("Done", {"check", "report"}) and "With pdf only when asked, 2 skills still tell Claude Code and Codex to use it, which then does not work: check (SKILL.md, line 5) and report (SKILL.md, line 5)." in x["said"] for x in both), both)
    both = twice("set", "pdf", "off"); ask(home, "undo")
    case("set off names them for OpenCode too", all((x["end"], named(x)) == ("Done", {"check", "report"}) and "2 skills still tell Claude Code, Codex and OpenCode to use it" in x["said"] for x in both), both)
    ask(home, "set", "report", "check", "off", "--agent", "codex")
    alone, without, together = ask(home, "set", "pdf", "off", "--preview"), ask(home, "set", "pdf", "off", "--agent", "codex", "--preview"), ask(home, "set", "pdf", "report", "check", "off", "--preview")
    case("a skill that the agent has off, or that goes off with pdf, is not named", "2 skills still tell Claude Code and OpenCode to use it" in alone["said"] and not named(without) and not named(together), [alone, without, together])
    both = twice("remove", "pdf"); ask(home, "undo")
    case("remove names those that start pdf and those that read its files, and does it", all((x["end"], named(x)) == ("Done", {"check", "report", "letters", "shared"}) and "to use it or read its files, which then does not work" in x["said"] for x in both), both)

    for n in range(5): says(f"more{n}", "Use the `pdf` skill.")
    many = ask(home, "set", "pdf", "off", "--preview")["said"]
    case("of many it names five, says how many more there are and what shows them all", "7 skills still tell" in many and "(SKILL.md, line 5) and 2 more. skill-studio show pdf names them all." in many, many)

    # When this fails: the limits in `links_of`. What was not read is not known, and never "none".
    says("manuals", "Many pages."); (real / "manuals/pages").mkdir()
    for n in range(1000): (real / "manuals/pages" / f"{n}.md").write_text("A page.\n")
    own, other, off = ask(home, "show", "manuals")["data"]["skills"][0].get("links"), ask(home, "show", "pdf")["data"]["skills"][0].get("links"), ask(home, "set", "pdf", "off", "--preview")
    lost = [{"id": str(real / "manuals"), "why": "it has more than 1000 Markdown files"}]
    case("the links of a skill with too many files are not known, and are not called none", own and (own["to"], own["not_known"], other["not_known"]) == (None, lost, lost) and "needs it is not known: manuals, since it has more than 1000 Markdown files." in off["said"], [own, other, off["said"]])


def what_worked_before():
    """A warning names what worked from the folder one stands in and then does not: skills of a repo, two copies of pdf, files that were never there, and what cannot be read."""
    home = new_home(("pdf",), TWO); real, shop = home / ".agents/skills", home / "shop"; (shop / ".git").mkdir(parents=True); (shop / "web").mkdir()
    def says(at, name, text): (at / name).mkdir(parents=True, exist_ok=True); (at / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\n{text}\n")
    def there(at, *args): return json.loads(program(at, home, *args).stdout)["said"]
    says(shop / ".claude/skills", "bill", "Use the `pdf` skill."); says(shop / "web/.claude/skills", "page", "Use the `pdf` skill.")

    # When these fail: the looks that `stops_working` gets in `removal`, `set_here` and `set`.
    gone = there(shop, "remove", "pdf", "--preview")
    case("remove in a repo names the skill of that repo that starts pdf", "1 skill still tells Claude Code to use it, which then does not work: bill (SKILL.md, line 5)." in gone, gone)
    below = there(shop / "web", "set", "pdf", "off", "--here", "--preview")
    case("set --here below the top of a repo names the skill that lies there", "page (SKILL.md, line 5)" in below, below)
    says(shop / ".agents/skills", "pdf", "Of the shop."); says(real, "report", "Use the `pdf` skill.")
    both = there(shop, "set", "pdf", "ask", "--preview")
    case("an agent that still has another copy of pdf to start is not named", "allow_implicit_invocation" in both and "Codex to use it" not in both and "still tell" not in both, both)

    # When these fail: `leads`, or `links_of` gives not every link.
    says(real, "report", "Use the `pdf` skill.\nRead `../pdf/SKILL.md`."); says(real, "letters", "Read `../pdf/template.md`."); ask(home, "set", "pdf", "off")
    gone = ask(home, "remove", "pdf", "--preview")["said"]
    case("with pdf off, remove names a skill for the file that it reads, and none for a file that was never there", "to read its files, which then does not work: report (SKILL.md, line 6)." in gone and "letters" not in gone, gone)
    says(home / "src", "ink", "Of my own."); (real / "ink").symlink_to(home / "src/ink"); says(real, "pen", "Read `../ink/SKILL.md`."); says(real, "quill", "Read ink.md."); (real / "quill/ink.md").symlink_to("../ink/SKILL.md")
    gone = ask(home, "remove", "ink", "--preview")["said"]
    case("remove of a skill that is a link to its folder names those that read it by way of that link", "to read its files, which then does not work: pen (SKILL.md, line 5) and quill (ink.md, a link on the disk)." in gone, gone)
    says(real, "bundle", "Has cards."); says(real / "bundle", "cards", "In a bundle."); says(real, "reader", "Read cards.md."); (real / "reader/cards.md").symlink_to("../bundle/cards/SKILL.md"); shown = ask(home, "show", "cards")["data"]["skills"][0]["links"]["from"]
    # When this fails: the innermost folder in `links_of`.
    case("a link into a skill that lies in another one is about the inner one", [x["skill"] for x in shown] == ["reader"], shown)
    # When this fails: `innermost` in `links_of`. Only the disk tells which skill lies at a path: tools groups skills, and bundle is one itself.
    says(real / "tools", "dice", "Read `more.md`."); (real / "tools/dice/more.md").write_text("More.\n"); says(real, "roller", "Read `../tools/dice/more.md`."); says(real, "gamer", "Read `../tools/dice/SKILL.md`."); says(real, "bundle", "Read `cards/SKILL.md`."); (real / "bundle/short.md").symlink_to("cards/SKILL.md")
    says(real, "box", "Read short.md."); says(real / "box", "chips", "In a box."); (real / "box/short.md").symlink_to("chips/SKILL.md")
    def by(name): return [x["skill"] for x in ask(home, "show", name)["data"]["skills"][0]["links"]["from"]]
    seen = {name: (by(name), [n for n in ("roller", "gamer", "reader", "bundle", "box", "dice", "cards") if f" {n} (" in ask(home, "remove", name, "--preview")["said"]]) for name in ("dice", "cards", "chips")}
    case("a path to a skill in a folder of skills, or inside another skill, is about that one, for show and for remove", seen == {"dice": (["gamer", "roller"], ["roller", "gamer"]), "cards": (["bundle", "reader"], ["reader", "bundle"]), "chips": (["box"], ["box"])} and [x["skill"] for x in ask(home, "show", "gamer")["data"]["skills"][0]["links"]["to"]] == ["dice"], seen)
    (home / ".claude/skills").unlink(); own = home / ".claude/skills"; says(own, "pdf", "Of Claude."); (own / "pdf/template.md").write_text("Dear\n"); (own / "letters").symlink_to(real / "letters")
    (home / ".grok").mkdir(); gone = ask(home, "remove", str(own / "pdf"), "--preview")["said"]
    case("a file that is reached by the link in one folder alone is named for the agents that look there", "1 skill still tells Claude Code and Grok Build to read its files, which then does not work: letters (SKILL.md, line 5)." in gone, gone)

    # When this fails: `closed` in `with_links`. What cannot be read may name pdf.
    with closed(real / "letters/SKILL.md"):
        shown = ask(home, "show", "report"); links = shown["data"]["skills"][0]["links"]
        case("a skill that cannot be read is not known to name nothing", [x["id"] for x in links["not_known"]] == [str(real / "letters")] and "No other skill that could be read names report." in shown["said"], shown["said"])

    # When this fails: `links_of` opens what is no file, and waits for ever.
    os.mkfifo(real / "report/x.md"); ended = []
    for args in (["show", "pdf"], ["set", "pdf", "auto"], ["set", "pdf", "off"], ["undo"], ["remove", str(own / "pdf")], ["undo"]):
        try: ended.append(subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, timeout=10).returncode)
        except subprocess.TimeoutExpired: ended.append("waits")
    case("a named pipe in a skill holds nothing up", ended == [0] * 6, ended)


def copies_repos_and_plugins():
    """One name in two folders and in a plugin, a repo with a plugin of its own, and what cannot be read."""
    home = new_home(("pdf", "lint")); real, shop = home / ".agents/skills", home / "shop"; (home / ".claude/skills").unlink(); (shop / ".git").mkdir(parents=True)
    copy = skill_at(home, ".claude/skills/pdf", "pdf"); copy.write_text((real / "pdf/SKILL.md").read_text().replace("\n", "\r\n")); own = str(copy.parent)
    for folder, text, bits in ((real / "pdf", "echo a\n", 0o755), (copy.parent, "echo a\n", 0o644)): (folder / "run.sh").write_text(text); (folder / "run.sh").chmod(bits)
    (real / "pdf/end.md").write_text("one\n"); (copy.parent / "end.md").write_text("one"); (real / "pdf/mixed.md").write_bytes(b"a\r\nb\nc\r\n"); (copy.parent / "mixed.md").write_bytes(b"a\nb\r\nc\r\n")
    plugins, installed = home / ".claude/plugins/cache/shop", {}
    for name, skill, install in (("tools", "lint", {"scope": "user"}), ("till", "count", {"scope": "project", "projectPath": str(shop)})):
        at = plugins / name / "1.0.0"; skill_at(home, at / "skills" / skill, skill); (at / ".claude-plugin").mkdir(); (at / ".claude-plugin/plugin.json").write_text(json.dumps({"name": name}))
        installed[f"{name}@shop"] = [{**install, "installPath": str(at), "version": "1.0.0"}]
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": installed})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    (shop / ".claude").mkdir(); (shop / ".claude/settings.json").write_text('{"enabledPlugins":{"till@shop":true}}')
    log = home / ".claude/projects/-p/c1.jsonl"; log.parent.mkdir(parents=True)
    log.write_text(json.dumps({"type": "assistant", "cwd": str(shop), "sessionId": "c1", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "tools:lint"}}]}}, separators=(",", ":")) + "\n")
    lint = plugins / "tools/1.0.0/skills/lint"
    def sessions(answer): return {s["name"]: s["record"]["used"] and s["record"]["used"]["sessions"] for s in answer["data"]["skills"]}

    # When this fails: `candidates` or `whose`. A use of a plugin's skill is none of another skill called the same.
    counted = {s["name"]: s["used"]["sessions"] for s in ask(home, "uses", "lint", "--agent", "claude")["data"]["skills"]}
    seen = [sessions(ask(home, "list", "lint")), sessions(ask(home, "show", "lint")), {**sessions(ask(home, "show", str(real / "lint"))), **sessions(ask(home, "show", str(lint)))}]
    case("list, show and uses count a use of tools:lint for that skill alone", counted == {"tools:lint": 1} and all(s["tools:lint"] == 1 and s["lint"] is None for s in seen), [counted, seen])

    # When this fails: the `can` of the row in `set`, or `no_plugin`.
    before = files(home); no = ask(home, "set", str(real / "pdf"), "off", "--agent", "claude"); whole = ask(home, "set", str(lint), "off")
    case("set ID does only what that copy's own row can, and a plugin's skill leads to its plugin", no["end"] == whole["end"] == "Failed" and "does not look where this copy is" in no["said"] and [n["args"] for n in whole["next"]] == [["set", "tools@shop", "off"]] and files(home) == before, [no, whole])

    # When this fails: `differing`, `ends` or `copies_named`.
    apart = ask(home, "show", "pdf", "--diff"); told = {f["path"]: f["why"] for f in apart["data"]["new"][0]["files"]}
    case("show --diff tells of the right to run, of Windows line ends and of a missing last one", list(told) == ["SKILL.md", "end.md", "mixed.md", "run.sh"] and told["mixed.md"] == "Their line ends differ." and "other has the line ends of Windows" in told["SKILL.md"] and "first has a line end after" in told["end.md"] and "first may be run" in told["run.sh"] and all(w in apart["said"] for w in told.values()), apart)
    pair = [[c["id"] for c in ask(home, "show", name, "--diff")["data"]["new"]] for name in ("lint", str(lint), "tools:lint")]
    case("show --diff compares the copies that show has, a plugin's too", pair == [[str(lint)], [], []], pair)

    # When this fails: `of_plugins`, or the counts of `summary`.
    here, all_of = json.loads(program(shop, home, "list", "--here").stdout)["data"]["skills"], json.loads(program(shop, home, "list", "--agent", "claude", "--state", "auto").stdout)["data"]["skills"]
    tally = json.loads(program(shop, home, "look").stdout)["data"]["agents"][0]
    case("the skill of a plugin for one repo is that repo's, and look counts plugins as list does", [(s["name"], s["repo"]) for s in here] == [("till:count", str(shop))] and (tally["auto"], tally["here"]) == (len(all_of), 1) == (3, 1), [here, tally])

    # When this fails: `folder_of` or `elsewhere`.
    skill_at(home, "up/.agents/skills/far", "far"); (home / "up/in/.git").mkdir(parents=True)
    spelled = [json.loads(program(real.parent, home, "show", word).stdout)["data"]["skills"][0]["id"] for word in ("skills/lint", "./skills/lint")]
    far = [json.loads(program(home / "up/in", home, "set", word, "ask").stdout) for word in (str(home / "up/.agents/skills/far"), "far")]
    case("a path to a skill needs no ./, and one above the repo is told where to change it", spelled == [str(real / "lint")] * 2 and all(a["end"] == "Failed" and "skill of ~/up" in a["said"] for a in far), [spelled, far])

    # When this fails: `left` in `set`, or `about` in `show`.
    (home / ".codex/skills").mkdir(); (home / ".codex/skills/pdf").symlink_to(copy.parent)
    ask(home, "set", "pdf", "off", "--agent", "codex"); part = ask(home, "set", "pdf", "ask")
    case("left has each copy that stays as it was", part["end"] == "Partial" and sorted((l["id"], l["agent"]) for l in part["data"]["left"]) == [(str(real / "pdf"), "codex"), (own, "codex")] and part["said"].count("stays off for Codex") == 1, part)
    ask(home, "set", "tools@shop", "off"); past = ask(home, "show", "tools:lint")["data"]["changes"]
    case("the last changes to a plugin's skill are those of its plugin", [c["asked"] for c in past] == ["set tools@shop off"], past)

    # When this fails: `of_plugins`, `compare`, or `uses_lost`.
    index = next((home / ".agents/skill-studio-blood/uses").glob("*.json"))
    with closed(lint / "SKILL.md", copy, index):
        rows, apart, page, seen = (ask(home, *args) for args in (["list"], ["show", "pdf", "--diff"], ["show", "pdf"], ["look"]))
        named = [{u["path"] for u in a["data"]["unread"]} for a in (rows, apart, page, seen)]
        case("what cannot be read is named: a plugin's skill, another copy and the count of uses", {str(lint / "SKILL.md"), str(copy), str(index)} <= named[0] & named[2] & named[3] and str(copy) in named[1] and apart["data"]["new"] == [] and "one copy" not in apart["said"] and "nothing to compare" not in apart["said"], [apart["said"], named])
        case("a count that cannot be read is not known, and not called missing", rows["data"]["counted"] is None and all(s["record"]["used"] is None for s in rows["data"]["skills"]) and not rows["next"] and "not counted yet" not in rows["said"] + page["said"] + seen["said"], [rows["next"], page["said"]])


def what_to_watch():
    # A reader that follows the disk looks again only for a change at one of these paths or below. When this fails: `disk.watch`, or `app.run`, where it is told what to leave out.
    home = new_home(); repo = home / "r"; (repo / "a").mkdir(parents=True); tool = home / ".claude/plugins/cache/shop/tools/1"; missed, still, seen, more = [], [], [], {"HOME": str(home)}
    def look():
        data = json.loads(run(repo / "a", "list", "--json", more=more).stdout)["data"]
        return data["watch"], [[{**s, "record": s["record"]["sources"]} for s in data["skills"]], data["unread"]]
    def skill(name): return f"---\nname: {name}\ndescription: About {name}.\n---\n"
    def after(what, change, link=""):
        (watch, was), had = look(), files(home); change(); now = files(home)
        for name in {link} if link else {n for n in had | now if had.get(n) != now.get(n)} or {"r/.git/HEAD"}:
            seen.append(name); real = str(home / link) if link else os.path.realpath(home / name)
            if not any(real == p or real.startswith(p + "/") for p in watch): missed.append([what, name])
        if look()[1] == was: still.append(what)
    def write(name, text): after(name, lambda: ((home / name).parent.mkdir(parents=True, exist_ok=True), (home / name).write_text(text)))
    for n, folder in enumerate((".claude", ".codex", ".config/opencode", ".pi/agent", ".cursor", ".grok")): write(f"{folder}/skills/own{n}/SKILL.md", skill(f"own{n}"))
    skill_at(home, "r/.claude/skills/theirs7", "theirs7"); after("a new repo", lambda: (repo / ".git").mkdir())
    git_in(repo, "init", "-q")
    for n, folder in enumerate((".claude", ".codex", ".opencode", ".agents", ".cursor", ".grok")): write(f"r/{folder}/skills/theirs{n}/SKILL.md", skill(f"theirs{n}"))
    write("r/a/.pi/skills/theirs6/SKILL.md", skill("theirs6")); write(".pi/agent/trust.json", json.dumps({str(repo): True})); write(".grok/trusted_folders.toml", f'[folders."{repo}"]\ntrusted = true\ndecided_at = 1\n')
    for agent, own in (("claude", 0), ("codex", 1), ("opencode", 2), ("pi", None), ("grok", 5)):
        if agent == "grok": (home / ".cursor").rename(home / "no-app")
        after(f"set for {agent}", lambda: ask(home, "set", "pdf", "off", "--agent", agent))
        if own is not None: after(f"set for {agent} in a repo", lambda: program(repo / "a", home, "set", f"theirs{own}", "off", "--here", "--agent", agent))
    # pi goes by the settings of the folder it is started in alone.
    write("r/a/.pi/settings.json", '{"skills":["!theirs3"]}'); after("set for all", lambda: ask(home, "set", "own1", "ask")); write(".agents/skills/own0/agents/openai.yaml", "policy:\n  allow_implicit_invocation: false\n"); write(".agents/skills/own0/SKILL.md", skill("other"))
    # What a link leads to, also when it is not there yet, and settings that are kept elsewhere.
    (home / ".agents/skills/far").symlink_to(home / "work/far"); write("work/far/SKILL.md", skill("far")); write("work/far/SKILL.md", skill("farther"))
    (home / "dots").mkdir(); (home / ".codex/config.toml").rename(home / "dots/codex.toml"); (home / ".codex/config.toml").symlink_to("../dots/codex.toml"); write("dots/codex.toml", "")
    (home / ".agents/agents.toml").write_text('version = 1\n\n[[skills]]\nname = "pdf"\nsource = "acme/pdf"\n'); write(".agents/agents.lock", 'version = 1\n\n[skills.pdf]\nsource = "acme/pdf"\nresolved_url = "https://github.com/acme/pdf"\nresolved_path = "pdf"\n')
    skill_at(tool, "skills/lint", "lint"); write(".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(tool), "version": "1"}]}})); write(".claude/plugins/cache/shop/tools/1/skills/new/SKILL.md", skill("new"))
    write(".claude/settings.json", '{"enabledPlugins":{"tools@shop":true}}')
    # In a plugin's folder of Codex, which is listed as a whole; behind a folder that is a link, which one move leads elsewhere; and a file that pi's settings name before it is there.
    plugin = home / ".codex/plugins/cache/shop/tools/1"; (plugin / "skills").mkdir(parents=True); (plugin / "skills/deep").symlink_to(home / "work/deep"); write("work/deep/SKILL.md", skill("deep")); write("work/deep/SKILL.md", skill("deeper"))
    write(".pi/agent/settings.json", json.dumps({"skills": [str(home / "work/late/SKILL.md")]})); write("work/late/SKILL.md", skill("late"))
    for to in "ab": skill_at(home, f"moved/{to}/skills/in-{to}", f"in-{to}"); (home / f"now-{to}").symlink_to(f"moved/{to}")
    more["CODEX_HOME"] = str(home / "now-a"); after("a link that leads elsewhere", lambda: (home / "now-b").replace(home / "now-a"), "now-a"); write("moved/b/config.toml", f'[[skills.config]]\npath = "{home}/now-a/skills/in-b/SKILL.md"\nenabled = false\n')
    case("every file that changes what list says lies at or below a path of its watch, for each agent, in a repo, through links and for plugins", not missed and not still and len(seen) > 40, [missed, still, len(seen)])
    watch = look()[0]; case("and no agent's logs, none of what the program keeps for itself, and no folder of an agent as a whole", not [p for p in watch for log in (".claude/projects/x", ".codex/sessions/x", ".local/share/opencode/x", ".pi/agent/sessions/x", ".grok/sessions/x", ".agents/skill-studio-blood/uses", "r/.git/index", "Documents/x", "moved/b/sessions/x") if f"{home}/{log}".startswith(p + "/")], watch)


def all_my_repos():
    # When these fail: `known_repos`, `list_repos` or `track` in core/app/repo.blood, `list` with `--all-repos`, or `met_in` in the package `uses`. checks/uses/repos.py has the logs of every agent.
    home = new_home(); src, wants = home / "src", home / ".agents/wants.toml"; today = time.strftime("%Y-%m-%d")
    for name, own in (("shop", ["lint", "pdf"]), ("old", ["old"]), ("new", ["ship"]), ("none", []), ("gone", ["lost"])):
        (src / name / ".git").mkdir(parents=True)
        for skill in own: skill_at(src / name, f".claude/skills/{skill}", skill)
    (src / "README.md").write_text("Mine.\n"); (src / "shop/web").mkdir(); tree = home / "trees/shop-2"; tree.mkdir(parents=True); (src / "shop/.git/worktrees/shop-2").mkdir(parents=True)
    git_in(src / "shop", "init", "-q")
    (tree / ".git").write_text(f"gitdir: {src}/shop/.git/worktrees/shop-2\n"); skill_at(tree, ".claude/skills/lint", "lint")
    def session(id, folder, skill=None):
        """A session of Claude Code, as it writes one, that calls a skill or none."""
        log = home / f".claude/projects/-p/{id}.jsonl"; log.parent.mkdir(parents=True, exist_ok=True); base = {"cwd": str(folder), "sessionId": id, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}
        said = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": "Skill", "input": {"skill": skill}}]}} if skill else {"type": "user", "message": {"content": "hello"}}
        log.write_text(json.dumps({**said, **base}, separators=(",", ":")) + "\n"); return log
    def known(): return {r["folder"]: (r["skills"], r["added"], r["last"]) for r in ask(home, "repo")["data"]["repos"]}
    def every(*args): return ask(home, "list", "--all-repos", *args)
    def rows(answer): return sorted((s["name"], s["folder"], s["repo"], str(s["each"]), str(s["record"])) for s in answer["data"]["skills"])
    first = [ask(home, "repo"), every()]
    case("before uses ran, repo and list --all-repos say that no session was looked for, and offer uses", known() == {} and all(["uses"] in [n["args"] for n in a["next"]] and "not looked for" in a["said"] for a in first), first)
    for n, folder in enumerate((src / "shop/web", tree, src / "old", src / "none", src / "gone", home)): session(f"s{n}", folder, ["pdf", "lint", "pdf"][n] if n < 3 else None)
    shutil.rmtree(src / "gone"); ask(home, "uses")
    case("a repo is known by a session below it, or in its worktree; one that is gone or without skills, the worktree and the home folder are not there", known() == {"~/src/shop": (2, False, today), "~/src/old": (1, False, today)}, known())
    whole = every(); parts = [ask(home, "list"), *(ask(home, "list", "--here", "--repo", str(src / n)) for n in ("shop", "old"))]
    case("list --all-repos has what list has in the home folder, and list --here in each repo", rows(whole) == sorted(r for p in parts for r in rows(p)) and len(whole["data"]["skills"]) == whole["data"]["found"] == 5, [rows(whole), parts])
    case("a filter and a limit work on the rows of all repos", [s["folder"] for s in every("pdf", "--limit", "2")["data"]["skills"]] == ["~/.agents/skills/pdf", "~/src/shop/.claude/skills/pdf"] and [s["name"] for s in every("--here")["data"]["skills"]] == ["lint", "old", "pdf"])
    watch = whole["data"]["watch"]; seen = {f: any(f"{src}/{f}".startswith(p + "/") for p in watch) for f in ("shop/.claude/skills/x/SKILL.md", "old/.claude/skills/x/SKILL.md", "none/.claude/skills/x/SKILL.md", "shop/web/x")}
    case("its watch has the places of every repo where a skill can come, and no other", list(seen.values()) == [True, True, True, False], [seen, watch])
    was = files(home); shown = ask(home, "repo", "hide", str(src / "old"), "--preview"); same = files(home) == was; hid = ask(home, "repo", "hide", str(src / "old")); session("s7", src / "old/web"); ask(home, "uses")
    case("repo hide keeps one out after a new session, and its preview writes nothing", same and shown["end"] == hid["end"] == "Done" and list(known()) == ["~/src/shop"] and tomllib.loads(wants.read_text())["options"] == {"hidden_repos": ["~/src/old"]} and not [r for r in rows(every()) if r[0] == "old"], [shown, hid])
    # As a shell writes out `~/src/*`.
    more = ask(home, "repo", "add", *sorted(map(str, src.iterdir()))); left = more["said"].split("Left out: ")[-1].split(". ")[0]
    case("repo add takes several, brings back a hidden one, and names those without a skill", more["end"] == "Done" and left == "~/src/README.md, ~/src/none" and known() == {"~/src/new": (1, True, None), "~/src/old": (1, True, today), "~/src/shop": (2, True, today)} and tomllib.loads(wants.read_text())["options"]["hidden_repos"] == [], [more, known()])
    back = [ask(home, "undo")["end"], list(known()), ask(home, "undo", hid["undo"])["end"], sorted(known()), {k: v for k, v in files(home).items() if "s7" not in str(k)} == was]
    case("undo takes back an add, and then the hide", back == ["Done", ["~/src/shop"], "Done", ["~/src/old", "~/src/shop"], True], back)
    # Everything of an answer, but the time of a count and the ID of a change.
    plain = lambda ran: re.sub(r"\d{8}T\d{6}-\d+|\d\d:\d\d(:\d\d)?", "", ran.stdout); place = src / "shop/web"; (place / "mine").mkdir(); (place / "mine/SKILL.md").write_text("---\nname: mine\ndescription: Mine.\n---\nHi.\n"); unlike = []
    for args in (["look"], ["list"], ["list", "--here"], ["show", "lint"], ["sources"], ["uses", "--here"], ["set", "lint", "ask", "--here", "--preview"], ["remove", "lint", "--here", "--preview"], ["set", "pdf", "off", "--here"], ["add", "./mine", "--here"]):
        there = program(place, home, *args); json.loads(there.stdout)["undo"] and ask(home, "undo"); here = program(home, home, *args, "--repo", str(place)); json.loads(here.stdout)["undo"] and ask(home, "undo", "--repo", str(place))
        if plain(there) != plain(here) or here.returncode not in (0, 4): unlike.append([args, there.stdout, here.stdout])
    case("every command with --repo PATH answers what it does in that folder", not unlike and ask(home, "list", "--repo", str(src / "nix"))["end"] == "WrongUse", unlike)
    case("and a worktree can be asked for", [s["repo"] for s in ask(home, "list", "--here", "--repo", str(tree))["data"]["skills"]] == [str(tree)])
    with closed(src / "old"):
        shut = every(); case("one closed repo is named once, and hides no other", [u["path"] for u in shut["data"]["unread"]] == [str(src / "old")] and sum(s["repo"] == str(src / "shop") for s in shut["data"]["skills"]) == 2 and [u["path"] for u in ask(home, "repo")["data"]["unread"]] == [str(src / "old")], shut)
    # The record as reader 21 wrote it knew the folder of a use, and nothing of other sessions. A log that is gone is only known by that.
    log = session("s8", src / "new", "ship"); ask(home, "uses"); record = next((home / ".agents/skill-studio-blood/uses").glob("*.json")); saved = json.loads(record.read_text()); del saved["met"]; saved["reader"] = 21; record.write_text(json.dumps(saved)); log.unlink()
    asked = ask(home, "repo"); ask(home, "uses")
    case("a record of the version before asks for uses first, and then a repo of a saved use is known without its log", ["uses"] in [n["args"] for n in asked["next"]] and asked["data"]["counted"] is None and known().get("~/src/new") == (1, False, today), [asked, known()])


def what_is_worth_changing():
    """Each thing that keeps `advice` silent about a skill, and each advice run as the command it is. Beside `named`, all skills here are unused but `typed` and `called`. When this fails: `advice`."""
    home = new_home(("unused", "typed", "called", "named", "cut", "fresh", "kept"), TWO); logs = home / ".claude/projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(home / "src")); now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    def log(path, *records): path.parent.mkdir(parents=True, exist_ok=True); path.write_text("".join(json.dumps({"cwd": str(home / "src"), "sessionId": path.stem, "timestamp": now, "version": "2.1.358", **r}, separators=(",", ":")) + "\n" for r in records))
    # The home's skills are kept in git, as people do with their dotfiles, and `ours` is a skill of a project's repo.
    (home / ".agents/.git").mkdir(); (home / "src/.git").mkdir(parents=True); skill_at(home / "src", ".claude/skills/ours", "ours")
    with (home / ".agents/skills/called/SKILL.md").open("a") as file: file.write("Then use the `named` skill.\n")
    plugin = home / ".claude/plugins/cache/shop/tools/1.0.0"; skill_at(plugin, "skills/drill", "drill"); (plugin / ".claude-plugin").mkdir(); (plugin / ".claude-plugin/plugin.json").write_text('{"name":"tools","version":"1.0.0"}')
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(plugin), "version": "1.0.0"}]}})); (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}')
    # Unpacked from an archive: by its dates it was made long ago.
    os.utime(home / ".agents/skills/fresh", (1.7e9, 1.7e9))
    names = ["unused", "typed", "called", "named", "cut", "fresh", "kept"]; about = lambda n: re.search("description: (.*)", (home / f".agents/skills/{n}/SKILL.md").read_text())[1]
    log(logs / "c1.jsonl", {"type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": names, "content": "\n".join(f"- {n}: {'Abo…' if n == 'cut' else about(n)}" for n in names)}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "called"}}]}}, {"type": "user", "uuid": "u1", "message": {"content": "<command-name>/typed</command-name>"}},
        {"type": "user", "isMeta": True, "parentUuid": "u1", "message": {"content": [{"type": "text", "text": f"Base directory for this skill: {home}/.agents/skills/typed\n"}]}})
    def noted(change):
        """Counts, and changes what the count wrote down of when it found each skill, as if it had run for longer."""
        ask(home, "uses"); [index] = (home / ".agents/skill-studio-blood/uses").glob("*.json"); found = json.loads(index.read_text()); change(found); index.write_text(json.dumps(found))
    def long_ago(found): [s.update(last=s["last"] - 31 * 86400 * 10**9) for s in found["skills"] if not s["folder"].endswith("/fresh")]
    def told(at=home):
        d = json.loads(program(at, home, "advice").stdout)["data"]; return {x["name"]: x["next"]["args"] for x in d["advice"]}, {n: x["why"] for x in d["left_out"] for n in x["names"]}, d["advice"]
    entries = "\n".join(f"- {n}: {about(n)} (file: {home}/.agents/skills/{n}/SKILL.md)" for n in names); given = {"type": "response_item", "payload": {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": f"<skills_instructions>\n### Available skills\n{entries}\n</skills_instructions>"}]}}
    first = ask(home, "advice"); noted(lambda found: found.pop("skills")); young = told()
    case("advice asks for a count when there is none, and with a count from before it noted when skills came it advises nothing", first["data"]["counted"] is None and ["uses"] in [n["args"] for n in first["next"]] and young[0] == {} and "30 days" in young[1]["unused"], [first["said"], young])
    noted(long_ago); alone = told(); said = ask(home, "advice")["said"]
    case("an agent that is installed and was never used stops no advice, and the answer names it", alone[0].get("unused") == ["set", "unused", "off"] and all(x["agents"] == ["claude"] for x in alone[2]) and "Codex left no history" in said, [alone, said])
    log(home / ".codex/sessions/x1.jsonl", {"type": "session_meta", "payload": {"id": "x1", "cwd": str(home)}}, given)
    with closed(home / ".codex/sessions"): ask(home, "uses"); gap = told(); ask(home, "agents", "hide", "codex"); hidden = told(); ask(home, "agents", "show", "codex")
    case("while the history of an agent is closed nothing is advised for its skills, unless it is hidden", gap[0] == {} and "Whether Codex used it is not known" in gap[1]["unused"] and "unused" in hidden[0], [gap, hidden])
    ask(home, "uses"); before = told()[0]; ask(home, "set", "kept", "auto"); advice, left, rows = told()
    case("off is advised for a skill nobody used, and ask for one that only the person started", advice == {"unused": ["set", "unused", "off"], "typed": ["set", "typed", "ask"]} and {x["name"]: x["reason"] for x in rows} == {"unused": "unused", "typed": "only-typed"} and all(x["agents"] == ["claude", "codex"] and x["chars"] == len(about(x["name"])) for x in rows), [advice, left])
    case("nothing is advised for a skill that is new, named by another or cut from a list, each with the reason, nor for one of a plugin or that an agent used", {n: next((w for w in ("30 days", "Another skill", "whole description") if w in why), why) for n, why in left.items()} == {"fresh": "30 days", "named": "Another skill", "cut": "whole description"}, left)
    inside = told(home / "src"); case("a repo's own skill is held back there, and those of a home that is kept in git are not", "this repo" in inside[1].get("ours", "") and inside[0] == advice, inside)
    case("a skill the person chose auto for is not advised about again", "kept" in before and "kept" not in {**advice, **left}, before)
    ends = {n: [ask(home, *args, "--preview")["end"], ask(home, *args)["end"]] for n, args in advice.items()}; after = told()
    case("each advice can be run as it stands, and is not given again", all(e == ["Done", "Done"] for e in ends.values()) and after[0] == {}, [ends, after])
    noted(lambda found: found.update(ran="2026-01-02T10:00:00Z")); old = ask(home, "advice"); case("a count of long ago is no ground for advice", old["data"]["counted"] is None and "2026-01-02" in old["said"], old)


def advice_for_every_folder():
    """What `advice` asked from the home folder has to know of: the history of changes, every known repo, and the count of another Mac. `spare` is advised all along. When this fails: `put_since`, `named_by_others` and `chose` in `advice`, or `histories`."""
    names = ("spare", "pdf", "notes", "lint"); home = new_home(names, (".claude",)); repo = home / "r"; (repo / ".git").mkdir(parents=True); now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()); long = 31 * 86400 * 10**9
    git_in(repo, "init", "-q")
    skill_at(repo, ".claude/skills/ship", "ship").open("a").write("Then use the `notes` skill.\n"); log = home / ".claude/projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(repo)) / "c1.jsonl"; log.parent.mkdir(parents=True)
    log.write_text(json.dumps({"cwd": str(repo), "sessionId": "c1", "timestamp": now, "version": "2.1.358", "type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": names, "content": "\n".join(f"- {n}: About {n}." for n in names)}}, separators=(",", ":")) + "\n")
    index = lambda at: next((at / ".agents/skill-studio-blood/uses").glob("*.json"))
    def told(at=home): d = json.loads(program(at, home, "advice").stdout)["data"]; return sorted(x["name"] for x in d["advice"]), {n: x["why"] for x in d["left_out"] for n in x["names"]}
    ask(home, "uses"); found = json.loads(index(home).read_text()); [s.update(last=s["last"] - long) for s in found["skills"]]; index(home).write_text(json.dumps(found)); before, inside = told(), told(repo)
    case("a skill that one of another known repo names is held back from every folder, with the repo", [x[0] for x in (before, inside)] == [["lint", "pdf", "spare"]] * 2 and "the repo ~/r names it" in before[1].get("notes", "") and "Another skill names it" in inside[1].get("notes", ""), [before, inside])
    program(repo, home, "set", "lint", "ask", "--here"); here = told()
    case("a skill the person chose something for in one repo is held back from every folder", here[0] == ["pdf", "spare"] and "in ~/r alone" in here[1].get("lint", ""), here)
    skill_at(home, "download/pdf", "pdf").open("a").write("Another one.\n"); ends = [ask(home, *args)["end"] for args in (("remove", "pdf"), ("add", str(home / "download/pdf")), ("uses",))]; again = told()
    case("a skill that was taken away and another put in its place is perhaps new", ends == ["Done"] * 3 and again[0] == ["spare"] and "30 days" in again[1].get("pdf", ""), [ends, again])
    # Another Mac used Claude Code until 45 days ago, and this one never did.
    old = json.loads(index(home).read_text()); back = lambda t: t - 45 * 86400 * 10**9
    old.update(machine="other", ran=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 45 * 86400)), seen=[], met=[], skills=[], known=[{**k, "since": back(k["since"]) - long, "until": back(k["until"])} for k in old["known"]])
    home = new_home(names, (".claude",)); ask(home, "uses"); file = index(home); found = json.loads(file.read_text()); [s.update(last=s["last"] - long) for s in found["skills"]]; file.write_text(json.dumps(found)); file.with_name("other.json").write_text(json.dumps(old))
    unused = ask(home, "list", "--not-used", "--days", "30"); late = told(home)
    case("the count of another Mac proves nothing for the days after it", bool(old["known"]) and unused["data"]["skills"] == [] and late[0] == [], [old["known"], [s["name"] for s in unused["data"]["skills"]], late])


def the_limit_of_a_list():
    """`limit` with lists of Claude Code that are made up. That `all` really holds every description, and that undo brings the settings back, checks/agents/e2e.py asks the agents themselves."""
    names = [f"zl{i}" for i in range(10)]; home = new_home(names); repo = home / "r"; (repo / ".git").mkdir(parents=True); own = home / ".claude/settings.json"
    for n in names: (home / ".agents/skills" / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: {n * 160}\n---\nBody\n")
    log = home / ".claude/projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(repo)) / "c1.jsonl"; log.parent.mkdir(parents=True); own.write_text('{"skillListingBudgetFraction": 0.001}'); before = own.read_bytes()
    def listed(bare, more=()): log.write_text(json.dumps({"cwd": str(repo), "sessionId": "c1", "timestamp": "2099-01-01T00:00:00.000Z", "version": "2.1.358", "type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": [*names, *more], "content": "\n".join([f"- {n}" if n in bare else f"- {n}: {n * 160}" for n in names] + [f"- {n}" for n in more])}}, separators=(",", ":")) + "\n")
    def there(*args, more={}): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=repo, env={"HOME": str(home), "PATH": "/usr/bin:/bin", **more}, capture_output=True, text=True, timeout=60).stdout)
    offers = lambda *args: ["limit", "claude", "all"] in [n["args"] for n in there(*args)["next"]]; listed(names[5:])
    # A window draws its button from `next`. When this fails: `more_room`.
    seen = [offers("look"), offers("show", "zl7"), offers("limit", "claude")]; case("look, show and limit offer the command that makes room", all(seen), seen)
    # When this fails: `sources.limit_of` misses what Claude Code goes by before the person's own file, or `set_limit` writes a value that does nothing.
    (repo / ".claude").mkdir(); shared = repo / ".claude/settings.json"; shared.write_text('{"skillListingBudgetFraction": 0.002}')
    by_repo = there("limit", "claude", "all"); shared.unlink(); by_shell = there("limit", "claude", "0.5", more={"SLASH_COMMAND_TOOL_CHAR_BUDGET": "2500"})
    case("a limit that goes before the person's own is named, and nothing is written", by_repo["end"] == by_shell["end"] == "Failed" and "~/r/.claude/settings.json" in by_repo["said"] and "SLASH_COMMAND_TOOL_CHAR_BUDGET" in by_shell["said"] and own.read_bytes() == before, [by_repo, by_shell])
    # The list stays the one that was cut: only the limit that counts now says whether there is something to do. When this fails: `Room.need`.
    done = there("limit", "claude", "all"); written = own.read_bytes(); again = there("limit", "claude", "all")
    case("limit all writes once, and then there is nothing to change, whatever the last list shows", (done["end"], again["end"], again["undo"]) == ("Done", "Done", None) and done["undo"] and written != before and own.read_bytes() == written and "Nothing to change" in again["said"], [done, again])
    # The model has a million tokens of context, so the list was whole at a limit that is too low for a smaller one. A vendor's server gives skills without a description, and a person can ask for the name alone.
    # When this fails: `all` changes a list that came whole, by the start of `Room.need`, `Room.not_by_limit`, or `asked` in the package `view`.
    own.write_text('{"skillListingBudgetFraction": 0.0025, "skillOverrides": {"zl9": "name-only"}}'); listed(["zl9"], ["vendor:docx", "vendor:pptx"]); a = there("limit", "claude"); d = a["data"]["list"]; same = there("limit", "claude", "all")
    case("a list that came whole with the settings of today is left as it is, whatever an estimate says", (d["by_name"], d["not_by_limit"], a["data"]["all"]) == (3, 3, None) and not offers("limit", "claude") and not offers("look") and same["undo"] is None and "Nothing to change" in same["said"], [a, same])
    # Codex gives 1,024 characters of a description at most, and fewer when its list is full. When this fails: `capped` in the package `view` takes what the list had no room for as cut for its length.
    long = {n: n + " long words" * 140 for n in names}; config = home / ".codex/config.toml"; config.parent.mkdir(exist_ok=True); config.write_text("[skills]\nmax_context_tokens = 900\n[features]\nomit_skill_descriptions = false\n")
    for n in names: (home / ".agents/skills" / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: {long[n]}\n---\nBody\n")
    def codex_gave(entries, version): rollout.write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in ({"type": "session_meta", "timestamp": "2099-01-01T00:00:00.000Z", "payload": {"id": "x1", "cwd": str(repo), "cli_version": version}}, {"type": "response_item", "timestamp": "2099-01-01T00:00:00.000Z", "payload": {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": f"<skills_instructions>\n### Available skills\n{entries}\n</skills_instructions>"}]}})))
    entries = "\n".join(f"- {n}: {long[n][:284] if n != 'zl0' else long[n][:1021] + '...'} (file: {home}/.agents/skills/{n}/SKILL.md)" for n in names); rollout = home / ".codex/sessions/x1.jsonl"; rollout.parent.mkdir()
    codex_gave(entries, "0.180.0"); a = there("limit", "codex"); d = a["data"]["list"] or {}; case("a long description that came with less than Codex gives of any was cut by the limit", (d.get("cut"), d.get("capped")) == (9, 1) and ["limit", "codex", "all"] in [n["args"] for n in a["next"]], a)
    # Before an update Codex gave every description, and now its settings alone say that it gives none. When this fails: `names` in `Room.need` goes by the last list.
    config.write_text("[skills]\nmax_context_tokens = 9000\n"); codex_gave("\n".join(f"- {n}: {long[n][:1021]}... (file: {home}/.agents/skills/{n}/SKILL.md)" for n in names), "0.175.0"); a = there("limit", "codex"); done = there("limit", "codex", "all")
    case("a list that an older Codex wrote with descriptions does not hide that it gives none now", a["data"]["descriptions"] is False and ["limit", "codex", "all"] in [n["args"] for n in a["next"]] and bool(done["undo"]) and "omit_skill_descriptions = false" in config.read_text(), [a, done])
    # The page of an agent in the window. When this fails: `Room.parts`, or `whole` in `show_limit`.
    (home / ".agents/skills/zl3/SKILL.md").write_text("---\nname: zl3\ndescription: Short.\n---\nBody\n"); own.write_text('{"skillListingBudgetFraction": 0.001}'); listed(names[5:]); d = there("limit", "claude")["data"]; g = d["list"]
    case("the parts of a list add up, and the skills that take the most of it are named with their size", (g["skills"], g["whole"] + g["cut"] + g["capped"] + g["by_name"], g["by_name"], len(d["longest"])) == (10, 10, 5, 5) and "zl3" not in [x["name"] for x in d["longest"]] and all(x["id"] == str(home / ".agents/skills" / x["name"]) and x["size"] > 1000 for x in d["longest"]) and d["room"] == "0.001 of the model's context, set by ~/.claude/settings.json", d)
    # When this fails: `no_limit`, or `limit` takes an agent for one with a limit.
    others = {k: there("limit", k, "all") for k in ("pi", "opencode", "grok")}; case("an agent without a known limit is refused with the reason", all(a["end"] == "Failed" and ("has no limit" in a["said"]) == (k in ("pi", "opencode")) for k, a in others.items()), others)


def uses_of_a_closed_history():
    """What `uses` does not know, since a folder of an agent's logs is closed, `list` and `show` do not know either, until a count reads it again. When this fails: `part` in `uses.refresh`, or `last_count`."""
    home = new_home(); (home / "r/.git").mkdir(parents=True); skill_at(home / "r", ".agents/skills/own", "own"); ask(home, "repo", "add", str(home / "r")); logs = home / ".codex/sessions"
    for name in ("open", "closed"): (logs / name).mkdir(parents=True); (logs / name / f"{name}.jsonl").write_text(json.dumps({"type": "session_meta", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "payload": {"id": name, "cwd": str(home / "r")}}, separators=(",", ":")) + "\n")
    codex = ["--agent", "codex", "--days", "all"]
    def told():
        """What each command says of the uses of the skills pdf and own by Codex, and which it says are not used."""
        rows = lambda *more: {s["name"]: s["record"]["used"] and s["record"]["used"]["sessions"] for s in ask(home, "list", *more, *codex)["data"]["skills"] if s["name"] in ("pdf", "own")}
        counted = {s["name"]: s["used"] and s["used"]["sessions"] for s in json.loads(program(home / "r", home, "uses", *codex).stdout)["data"]["skills"] if s["name"] in ("pdf", "own")}
        shown = json.loads(program(home / "r", home, "show", "pdf").stdout)["data"]["skills"][0]["record"]["used"]
        return counted, rows("--repo", str(home / "r")), rows("--all-repos"), rows("--all-repos", "--not-used"), "    ?  " in next(l for l in run(home, "list", "pdf", *codex).stdout.splitlines() if l.startswith("  pdf ")), shown and shown["sessions"]
    known = {"pdf": 0, "own": 0}; nothing = {"pdf": None, "own": None}; first = told()
    # The window tells by this whether a day without a use is a day of which not all is known. When this fails: `closed` in `histories`, or `heard_of`.
    def more(): return [{a["id"]: a["may_have_more"] for a in data["agents"] if a["id"] in ("codex", "claude")} for data in (ask(home, "uses")["data"], ask(home, "list")["data"]["counted"])]
    apart = [more()]
    with closed(logs / "closed"): shut = told(); apart.append(more())
    # A folder that is closed after the count takes nothing from what it found.
    again = told()
    with closed(logs / "closed"): later = ask(home, "show", "pdf")["data"]["skills"][0]["record"]["used"]
    case("while a folder of an agent's logs is closed no command says that a skill was not used, and once it was read again each does", first[:5] == again[:5] == (known, known, known, known, False) and shut == (nothing, nothing, nothing, {}, True, None), [first, shut, again])
    case("uses and list tell an agent whose history cannot be read from one that left none", apart == [[{"codex": n, "claude": False}] * 2 for n in (False, True)], apart)
    case("a history that is closed after the count changes nothing in what it found", later == ask(home, "show", "pdf")["data"]["skills"][0]["record"]["used"], later)


def what_a_repo_goes_by():
    # When these fail: `known_repos` or `track` in core/app/repo.blood, `scan.own`, `row_key`, or `change.taken_back`.
    home = new_home(); src, wants = home / "src", home / ".agents/wants.toml"; mine = '[options]\nadded_repos = [\n  "~/src/c", # mine\n  "~/src/c",\n]\n'
    for name in "abc": (src / name / ".git").mkdir(parents=True); skill_at(src / name, f".claude/skills/{name}", name)
    def lists(): return tomllib.loads(wants.read_text())["options"]
    def folders(): return [r["folder"] for r in ask(home, "repo")["data"]["repos"]]
    wants.write_text(mine); once = folders(); hid = ask(home, "repo", "hide", str(src / "c")); left = lists() if hid["end"] == "Done" else {}
    case("a repo that is listed twice, over several lines, is one repo, and repo hide takes it out", once == ["~/src/c"] and left == {"added_repos": [], "hidden_repos": ["~/src/c"]} and "# mine" in wants.read_text(), [once, hid])
    for do, to in (("add", "added_repos"), ("hide", "hidden_repos")):
        wants.write_text(mine.replace("added_repos", to)); first = ask(home, "repo", do, str(src / "a")); ask(home, "repo", do, str(src / "b")); own = ["~/src/c"] * 2
        back = ask(home, "undo", first["undo"]); less = lists(); again = ask(home, "redo")
        case(f"undo and redo of one repo {do} leave the entries beside it", (back["end"], less, again["end"], lists()) == ("Done", {to: ["~/src/b", *own]}, "Done", {to: ["~/src/b", "~/src/a", *own]}) and "# mine" in wants.read_text(), [back, less, again])

    wants.write_text('[options]\nadded_repos = ["~/src/a", "~/src/b", "~/src/p", "~/src/q"]\n'); lint = skill_at(home, ".claude/plugins/cache/shop/tools/1.0.0/skills/lint", "lint"); top = lint.parents[2]; (src / "p/.git").mkdir(parents=True)
    (top / ".claude-plugin").mkdir(); (top / ".claude-plugin/plugin.json").write_text('{"name":"tools","version":"1.0.0"}')
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "project", "projectPath": str(src / n), "installPath": str(top), "version": "1.0.0"} for n in "abp"]}}))
    for name, on in (("a", "true"), ("b", "false"), ("p", "true")): (src / name / ".claude").mkdir(exist_ok=True); (src / name / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":%s}}' % on)
    (home / ".pi/agent/settings.json").write_text('{"skills":["~/src/q/skills"]}'); (src / "q/.git").mkdir(parents=True); skill_at(src / "q", "skills/quiz", "quiz")
    every = lambda *args: [(s["name"], s["repo"]) for s in ask(home, "list", "--all-repos", *args)["data"]["skills"] if s["repo"]]
    case("a plugin that is on in one repo and off in another has a row for each", every("--state", "off", "--agent", "claude") == [("tools:lint", str(src / "b"))] and every("tools:lint") == [("tools:lint", str(src / n)) for n in "ab"], every())
    no = ask(home, "repo", "add", str(src / "p"), str(src / "q")); case("repo, repo add and list --all-repos agree that a repo with no skill in a usual folder of its own is none", no["end"] == "Failed" and folders() == ["~/src/a", "~/src/b"] and {r for _, r in every()} == {str(src / "a"), str(src / "b")}, [no, folders(), every()])
    # OpenCode's history is read by sqlite3, and this one says when it is asked. To say how a header can be mended, or to change one, no history is needed either.
    skill_at(home, ".agents/skills/odd", "odd").write_text("---\nname: odd\ndescription: Use when: odd\n---\nHi.\n"); assert "fix" in str(ask(home, "list", "odd"))
    db = home / ".local/share/opencode/opencode.db"; db.parent.mkdir(parents=True); db.write_text(""); (home / "own").mkdir(); (home / "own/sqlite3").write_text('#!/bin/sh\ntouch "$HOME/own/asked"\necho "[]"\n'); (home / "own/sqlite3").chmod(0o755)
    for args in (["repo"], ["list", "--all-repos"], ["fix", "odd", "--preview"], ["set", "pdf", "off"], ["undo"]): ask(home, *args, path=f"{home}/own:/usr/bin:/bin"); case(f"{' '.join(args)} asks for no history of an agent", not (home / "own/asked").exists()); (home / "own/asked").unlink(missing_ok=True)

    was = files(home); no = [ask(home, *args) for args in (["remove", "pdf", "--repo", ""], ["set", "pdf", "off", "--agent", ""], ["list", "--source", ""], ["add", "./pdf", "--pin", " "], ["repo", "hide", ""], ["remove", ""], ["undo", ""])]
    case("an empty word or value is wrong, and nothing runs", {a["end"] for a in no} == {"WrongUse"} and files(home) == was, no)
    case("a list that looks for no text has every skill", [s["id"] for s in ask(home, "list", "")["data"]["skills"]] == [s["id"] for s in ask(home, "list")["data"]["skills"]] != [])
    case("list --all-repos is the same with --repo", ask(home, "list", "--all-repos", "--repo", str(src / "a")) == ask(home, "list", "--all-repos"))

    (home / "shut/x/.git").mkdir(parents=True); skill_at(home / "shut/x", ".claude/skills/x", "x"); wants.write_text('[options]\nadded_repos = ["~/shut/x", "~/src/a"]\n')
    with closed(home / "shut"): shut = ask(home, "repo"); case("an added repo in a closed folder is one that cannot be read, not one without skills", shut["data"]["empty"] == [] and [u["path"] for u in shut["data"]["unread"]] == [str(home / "shut/x")] and folders() == ["~/src/a"], shut)
    (home / ".claude/projects/-p").mkdir(parents=True); (home / ".claude/projects/-p/s.jsonl").write_text(json.dumps({"type": "user", "message": {"content": "hello"}, "cwd": str(src / "b"), "sessionId": "s", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}, separators=(",", ":")) + "\n")
    ask(home, "uses"); found = folders(); wants.write_text('form = 2\n[options]\nhidden_repos = ["~/src/b"]\n'); later = ask(home, "repo")
    with closed(wants): shut = ask(home, "repo")
    case("while the choices file does not tell which repos are hidden none is looked at, and the answer says why", found == ["~/shut/x", "~/src/a", "~/src/b"] and all(a["data"]["repos"] == [] and [u["path"] for u in a["data"]["unread"]] == [str(wants)] and "hidden" in a["said"] for a in (later, shut)), [found, later, shut])


def what_needs_the_person():
    """`problems` in the answer of `look`, which a window draws its first page from. When these fail: `core/app/problems.blood`, or `summary` in the package `app`."""
    names = ("deck", "notes", "csv", "memo", "lint"); home = new_home(names); (home / ".claude/skills").unlink(); shared = home / ".agents/skills"; (shared / "csv/SKILL.md").write_text(f"---\nname: csv\ndescription: {'Reads tables. ' * 70}\n---\nHi.\n"); clean = ask(home, "look")["data"]["problems"]
    for n in ("notes", "memo"): (shared / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: Use when: asked\n---\nHi.\n")
    skill_at(home, ".claude/skills/deck", "deck").open("a").write("Another one.\n"); (home / ".claude/skills/csv").symlink_to(shared / "csv"); (shared / "gone").symlink_to(home / "nowhere"); (shared / "csv/run.py").write_text("import zlib\n\nexec(zlib.decompress(DATA))\n")
    ask(home, "set", "lint", "off"); (home / ".codex/config.toml").unlink()
    # Its newest list is from a repo, and the window asks from the home folder.
    (home / ".claude/settings.json").write_text('{"skillListingBudgetFraction": 0.001}'); log = home / ".claude/projects/-r/c1.jsonl"; log.parent.mkdir(parents=True)
    log.write_text(json.dumps({"cwd": str(home / "r"), "sessionId": "c1", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "version": "2.1.358", "type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": ["deck"], "content": "- deck"}}, separators=(",", ":")) + "\n")
    found = ask(home, "look")["data"]; limit = ask(home, "limit", "claude"); rows = found["problems"]; by = {(x["kind"], x["name"]): x for x in rows}; ids = {s["id"] for s in ask(home, "list")["data"]["skills"]}
    case("a home with nothing wrong has no problems", clean == [], clean)
    case("each skill has one entry for each reason, the worst first", [(x["kind"], x["name"]) for x in rows] == [("refused", "memo"), ("refused", "notes"), ("choice", "lint"), ("copies", "deck"), ("link", "gone"), ("script", "csv"), ("list", None)], [(x["kind"], x["name"]) for x in rows])
    case("the same reason has the same words, and fix is offered for each skill it mends", by["refused", "memo"]["say"] == by["refused", "notes"]["say"] == "Cannot be loaded by pi" and [by["refused", n]["next"][0]["args"] for n in ("memo", "notes")] == [["fix", str(shared / n)] for n in ("memo", "notes")], rows)
    case("the copies are named by the IDs that list has, and a dead link has none", all(set(x["ids"]) <= ids for x in rows) and len(by["copies", "deck"]["ids"]) == 2 and by["link", "gone"]["ids"] == [] and by["link", "gone"]["at"] == ["~/.agents/skills/gone"], rows)
    case("a list without enough room is named also when it is from another folder, as limit has it", limit["data"]["list"]["by_name"] == 1 and limit["data"]["list"]["in_folder"] is False and by["list", None]["agents"] == ["claude"] and by["list", None]["next"][0]["args"] == ["limit", "claude", "all"], [rows, limit])
    ends = [ask(home, *x["next"][0]["args"])["end"] for x in rows if x["next"]]; left = [x["kind"] for x in ask(home, "look")["data"]["problems"]]
    case("each command offered can be run as it stands, and what it mends is gone", ends == ["Done"] * 4 and not {"refused", "choice", "list"} & set(left), [ends, left])
    chosen = home / ".agents/wants.toml"; told = []
    for line in ('notes = "maybe"', 'notes = { nobody = "off" }', 'elsewhere = "off"'):
        chosen.write_text(f"[skills]\n{line}\n"); data = ask(home, "look")["data"]; told.append(([(x["say"], x["name"], x["at"]) for x in data["problems"] if x["kind"] == "choice"], any("wants.toml" in n for n in data["needs"])))
    at = ["~/.agents/wants.toml"]; case("a choice that stops the others, or that cannot be, is a problem, and one for a skill that is not here is none", told == [([("What you chose cannot be used", None, at)], True), ([("Cannot be as you chose", "notes", at)], True), ([], True)], told)
    bare = new_home(()); (bare / ".claude/plugins").mkdir(); (bare / ".claude/plugins/installed_plugins.json").write_text('{"version":2}'); alone = ask(bare, "look")["data"]["problems"]
    case("a list of plugins that cannot be read says that a plugin's skill may be missing", [(x["kind"], x["say"]) for x in alone] == [("unread", "Could not be read, so a plugin's skill, or where a skill is from, may be missing")], alone)


def one_plugin_of_two_agents():
    """Claude Code and Codex each have a plugin of the same name. What is asked of one is never done to, or told of, the other."""
    home = new_home(("pdf",)); lints = {}
    for agent, own in (("claude", ".claude-plugin"), ("codex", ".codex-plugin")):
        at = home / f".{agent}/plugins/cache/shop/tools/1.0.0"; lints[agent] = skill_at(home, at / "skills/lint", "lint"); (at / own).mkdir(); (at / own / "plugin.json").write_text('{"name":"tools","version":"1.0.0"}')
    claude, codex = (str(lints[agent].parent) for agent in ("claude", "codex")); side = lints["codex"].parent / "agents/openai.yaml"; side.parent.mkdir(); side.write_text("policy:\n  allow_implicit_invocation: true\n")
    (home / ".claude/plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(lints["claude"].parents[2]), "version": "1.0.0"}]}}))
    (home / ".claude/settings.json").write_text('{"enabledPlugins":{"tools@shop":true}}'); (home / ".codex/config.toml").write_text('[plugins."tools@shop"]\nenabled = true\n')

    # When this fails: `offer`.
    before = files(home); asked = [ask(home, "set", codex, "off", "--agent", "codex"), ask(home, "set", codex, "off"), ask(home, "set", codex, "pdf", "off", "--agent", "codex")]
    case("a plugin's skill of Codex leads to Codex, never to Claude Code's plugin of that name", all(a["end"] == "Failed" and a["next"] == [] and "/plugins in Codex" in a["said"] for a in asked) and files(home) == before, asked)

    # When this fails: `about` in `show`.
    done = ask(home, "set", "tools@shop", "off"); past = [[c["asked"] for c in ask(home, "show", one)["data"]["changes"]] for one in (claude, codex)]
    case("a change to Claude Code's plugin is none to Codex's of that name", past == [["set tools@shop off"], []] and [s["id"] for s in done["data"]["skills"]] == [claude], [past, done])

    # When this fails: `add_turned`, `not_read`, or `of_plugins`.
    with closed(lints["claude"], side):
        turned, rows, uses, no = ask(home, "set", "tools@shop", "auto"), ask(home, "list"), ask(home, "uses"), ask(home, "uses", "tools:count")
        case("a plugin that is turned on while a skill of it cannot be read gives no data", (turned["end"], turned["data"]) == ("Done", None), turned)
        case("list and uses name the same that cannot be read, and a name that is not there may be in it", {u["path"] for u in rows["data"]["unread"]} == {u["path"] for u in uses["data"]["unread"]} == {str(lints["claude"]), str(side)} and str(lints["claude"].relative_to(home)) in no["said"] and "no skill" not in no["said"], [rows["data"]["unread"], uses["data"]["unread"], no])
        stand = next(e for s in rows["data"]["skills"] if s["id"] == codex for e in s["each"] if e["agent"] == "codex")
        case("a state that is not known has its own why", stand["state"] is None and "openai.yaml" in stand["why"], stand)
    with closed(lints["claude"].parents[2] / ".claude-plugin/plugin.json"):
        turned = ask(home, "set", "tools@shop", "off"); case("nor does one whose own file cannot be read, so that its skills are not known", (turned["end"], turned["data"]) == ("Done", None), turned)

    # When this fails: `offer`, or `set_plugin` where the agent is not one that has the plugin.
    other = ask(home, "set", "tools@shop", "off", "--agent", "grok"); (home / ".claude/plugins/installed_plugins.json").unlink(); other = [other, ask(home, "set", "tools@shop", "off", "--agent", "claude")]
    case("a plugin asked of an agent that does not have it is refused, with no command for the agent that does", all(a["end"] == "Failed" and a["next"] == [] and "codex plugin" not in a["said"] and "no other agent" not in a["said"] and "is a plugin of" in a["said"] for a in other), other)


def keeping_the_newest():
    """Of the folders that changes keep, those of the newest 20 stay and older ones go to the Trash. The program's own variable names a stand-in for the Mac's `trash`: no check may reach the real one. `own/trash`, first on PATH, is another program of that name."""
    names = [f"s{n:02}" for n in range(1, 23)]; takes = 'n="$HOME/.Trash/$(basename "$1")"; while [ -e "$n" ]; do n="$n 2"; done; mv "$1" "$n"'
    def a_home(does=takes, claude=()):
        home = new_home(names); (home / ".Trash").mkdir(); tool(home, does); tool(home, "true", "own")
        # Claude Code's own folder has a link to each skill of `claude`, and no other skill.
        if claude: (home / ".claude/skills").unlink(); (home / ".claude/skills").mkdir(); [(home / ".claude/skills" / name).symlink_to(f"../../.agents/skills/{name}") for name in claude]
        return home
    def tool(home, does, at="tools"): (home / at).mkdir(exist_ok=True); (home / at / "trash").write_text(f'#!/bin/sh\necho "$1" >> "$HOME/{at}/asked"\n{does}\n'); (home / at / "trash").chmod(0o755)
    def go(home, *args): return ask(home, *args, path=f"{home}/own:/usr/bin:/bin", more={"SKILL_STUDIO_TRASH": f"{home}/tools/trash"})
    def rows(home): return {c["id"]: c for c in go(home, "history", "--limit", "99")["data"]["changes"]}
    def tree(at): return [(str(p.relative_to(at)), oct(p.lstat().st_mode), os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else "") for p in [at, *sorted(at.rglob("*"))]]
    def trash(home): return sorted(re.sub(r", \d[^)]*\)$", ")", p.name) for p in (home / ".Trash").iterdir())
    def in_trash(home, name): return [p.parent for p in sorted((home / ".Trash").rglob("SKILL.md")) if f"name: {name}\n" in p.read_text()]
    def asked(home): return (home / "tools/asked").read_text().splitlines() if (home / "tools/asked").exists() else []
    def removed(home, some): return [go(home, "remove", name)["undo"] for name in some]
    def called(*some): return [f"{name} (kept by Skill Studio)" for name in some]
    def loads(home, name): return [(e["loads"], e["state"]) for s in go(home, "show", name)["data"]["skills"] for e in s["each"]]
    def follow(home, why):
        """Does what an answer says brings a skill back from the Trash: its two lines, as they are, in a shell."""
        lines = [l.strip().replace("skill-studio undo", f"'{PROGRAM}' undo") for l in why.splitlines() if l.startswith("  mv ") or l.startswith("  skill-studio undo ")]
        return len(lines) == 2 and subprocess.run(["sh", "-ec", "\n".join(lines)], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin", "SKILL_STUDIO_TRASH": f"{home}/tools/trash"}, capture_output=True, text=True).returncode == 0
    today = lambda: time.strftime("%Y-%m-%d")

    # When these fail: `trim` or `in_trash` in core/change/kept.blood, or `ready`, which asks for it.
    home = a_home(claude=["s01"]); first = home / ".agents/skills/s01"; (first / "scripts").mkdir(); (first / "scripts/run.sh").write_text("echo a\n"); (first / "scripts/run.sh").chmod(0o755); (first / "run").symlink_to("scripts/run.sh"); (first / "scripts").chmod(0o750)
    # dotagents wrote s01 down where it lay, so its folder goes with a row and an entry.
    records = [home / ".agents/agents.toml", home / ".agents/agents.lock"]; [f.write_text(f'version = 1\n\n{head}\nsource = "path:skills/s01"\n') for f, head in zip(records, ('[[skills]]\nname = "s01"', "[skills.s01]"))]; written = [f.read_text() for f in records]
    off = go(home, "set", "s01", "off")["undo"]; other = go(home, "set", "s22", "off")["undo"]; was = tree(first), loads(home, "s01")
    day = today(); ids = removed(home, names[:20]); before = trash(home); last = go(home, "remove", names[20]); ids.append(last["undo"]); seen = rows(home); gone = seen[ids[0]]
    case("the 21st removal sends the first folder to the Trash, whole and in a parcel with the skill's name", (before, trash(home), last["end"]) == ([], called("s01"), "Done") and tree(in_trash(home, "s01")[0]) == was[0], [before, trash(home), last["said"]])
    case("the history says when its copy went to the Trash and how to have the skill again, and offers nothing for it", gone["state"] == "in-effect" and gone["next"] == [] and any(f"went to the Trash on {d}, as “{next((home / '.Trash').iterdir()).name}”" in gone["why"] for d in (day, today())) and f"skill-studio undo {ids[0]}" in gone["why"] and all(seen[i]["next"] for i in ids[1:]), gone)
    no = [go(home, "undo", ids[0]), go(home, "undo", ids[0], "--preview"), go(home, "show", "s01")]
    case("undo of it and show say the same, and offer nothing that cannot work", [a["end"] for a in no] == ["Failed"] * 3 and all("went to the Trash" in a["said"] for a in no) and all(n["args"][0] != "undo" for a in no for n in a["next"]), no)
    # Undo and redo around the limit: a folder that comes back leaves the count, and what was turned last is the newest.
    ends = [go(home, *args)["end"] for args in (("undo", ids[1]), ("redo",), ("undo", ids[1]), ("remove", names[21]), ("undo",))]; now = trash(home); ends += [go(home, "undo", i)["end"] for i in ids[2:]]
    case("undo and redo around the limit send nothing more, and the newest 20 can all be taken back", now == called("s01") and ends == ["Done"] * 24 and all((home / ".agents/skills" / n / "SKILL.md").exists() for n in names[1:]), [now, ends])
    # When this fails: `to_undo`.
    past = go(home, "undo"); case("undo steps over a removal whose folder is in the Trash, and takes back the change before it", past["end"] == "Done" and rows(home)[other]["state"] == "taken-back" and rows(home)[ids[0]]["state"] == "in-effect", past)
    link = home / ".claude/skills/s01"; without = [f.read_text() for f in records]; went = follow(home, no[0]["said"])
    case("the two lines of that answer bring the skill back as it was, with the link for Claude Code and what dotagents wrote of it", went and not any("s01" in t for t in without) and [f.read_text() for f in records] == written and trash(home) == [] and link.is_symlink() and link.resolve() == first and (tree(first), loads(home, "s01")) == was, [no[0]["said"], was])

    # Two versions of one name, removed on one day, and one has a link that leads out of it. When this fails: `parcel` has one name for both, or `reasons` names another way back.
    home = a_home(claude=["s02"]); (home / ".agents/shared.md").write_text("for all"); both = [home / folder / "skills/s01" for folder in (".agents", ".claude")]; (both[0] / "more.md").symlink_to("../../shared.md"); skill_at(home, both[1], "s01"); (both[1] / "SKILL.md").write_text("---\nname: s01\ndescription: another version\n---\n"); was = [tree(at) for at in both]
    two = [go(home, "remove", "~/.claude/skills/s01")["undo"], go(home, "remove", "s01")["undo"]]; removed(home, names[1:20]); early = rows(home)[two[0]]["why"]
    case("while a later removal of the same name can be taken back, the history says to do that first", trash(home) == called("s01") and 0 < early.find("Take that back first") < early.find("mv ") and two[1] in early, early)
    go(home, "remove", "s21"); seen = rows(home); sent = trash(home); went = [follow(home, seen[i]["why"]) for i in reversed(two)]
    case("two versions of a skill are told apart in the Trash, and each comes back to its own place, also with a link that leads out of it", sent == called("s01", "s01") and went == [True, True] and [tree(at) for at in both] == was, [sent, went, [seen[i] for i in two]])

    # Two copies of one skill, and a Trash that takes one thing alone. When this fails: `parcel`, or one call for each folder.
    home = a_home('[ -e "$HOME/.Trash/one" ] || mv "$1" "$HOME/.Trash/one"', claude=["s02"]); shutil.copytree(home / ".agents/skills/s01", home / ".claude/skills/s01"); ids = removed(home, names[:21]); row = rows(home)[ids[0]]
    case("both copies of a skill go in one parcel, by one call", len(asked(home)) == 1 and len(in_trash(home, "s01")) == 2 and row["next"] == [] and "went to the Trash" in row["why"], [asked(home), in_trash(home, "s01"), row])

    # What does not go is as kept as before. When these fail: `spare_of` or `unpack`.
    for how, does in (("the Trash refuses it", "exit 1"), ("the command is stopped before it goes", "kill -9 $PPID")):
        home = a_home(does, claude=["s02"]); off = go(home, "set", "s01", "off")["undo"]; shutil.copytree(home / ".agents/skills/s01", home / ".claude/skills/s01"); both = [home / folder / "skills/s01" for folder in (".agents", ".claude")]; was = [tree(at) for at in both]; ids = removed(home, names[:20]); run(home, "remove", "s21", more={"SKILL_STUDIO_TRASH": f"{home}/tools/trash"}); seen = rows(home)
        held = go(home, "undo", off); case(f"when {how}, its undo is offered and the choice before it is held back", len(asked(home)) == 1 and trash(home) == [] and [n["args"] for n in seen[ids[0]]["next"]] == [["undo", ids[0]]] and not seen[off]["next"] and held["end"] == "Failed" and "a later change is about the same" in held["said"], [asked(home), seen[ids[0]], seen[off], held])
        tool(home, takes); go(home, "remove", "s22"); sent = trash(home); back = go(home, "undo", ids[0]); then = [tree(at) if at.exists() else "" for at in both]; old = go(home, "undo", off)
        case(f"when {how}, it is not sent again, undo brings both copies back, and then the choice can be taken back", sent == called("s02") and back["end"] == old["end"] == "Done" and then == was, [sent, back, old])
    home = a_home(); ids = removed(home, names[:21]); next((home / ".Trash").iterdir()).rename(asked(home)[0]); row = rows(home)[ids[0]]; go(home, "remove", "s22"); sent = trash(home); back = go(home, "undo", ids[0])
    case("after Put Back in the Finder undo is offered and works, and the next removal does not send it again", [n["args"] for n in row["next"]] == [["undo", ids[0]]] and sent == called("s02") and back["end"] == "Done" and (home / ".agents/skills/s01/SKILL.md").exists(), [row, sent, back])

    # What `undo` took out again is a folder kept too, and the newest one, however old its change is.
    home = a_home(); [skill_at(home, home / "src" / name, name) for name in ("early", "extra")]; early = go(home, "add", "src/early")["undo"]; go(home, "undo"); add = go(home, "add", "src/extra")["undo"]; removed(home, names[:20]); row = rows(home)[early]
    case("an add that was taken back long ago gives its folder too, and the history says why it cannot be made again", trash(home) == called("early") and row["state"] == "taken-back" and row["next"] == [] and "made again" in row["why"] and "went to the Trash" in row["why"] and "skill-studio add FOLDER" in row["why"], [trash(home), row])
    took = go(home, "undo", add); now = trash(home); again = go(home, "redo")
    case("an old add that was just taken back keeps its folder for redo, and the oldest removal gives way", (took["end"], now, again["end"]) == ("Done", called("early", "s01"), "Done") and (home / ".agents/skills/extra/SKILL.md").exists(), [took, now, again])
    # When this fails: `to_redo`.
    home = a_home(); more = [f"a{n:02}" for n in range(1, 22)]; [skill_at(home, home / "src" / name, name) for name in more]; first = go(home, "set", "s01", "off")["undo"]; [go(home, "add", f"src/{name}") for name in more]; go(home, "undo", first); [go(home, "undo") for _ in more]; now = trash(home); ends = [go(home, "redo")["end"] for _ in range(21)]
    case("redo steps over an add whose folder is in the Trash, and makes the change before it again", now == called("a21") and ends == ["Done"] * 21 and rows(home)[first]["state"] == "in-effect" and go(home, "redo")["end"] == "Failed", [now, ends, rows(home)[first]])

    # Nothing takes it: no such tool, one that ends well and moves nothing, or a home without a Trash.
    for how in ("no tool", "a tool that does nothing", "no Trash"):
        home = a_home("true")
        if how == "no tool": (home / "tools/trash").unlink()
        if how == "no Trash": (home / ".Trash").rmdir()
        done = [go(home, "remove", name) for name in names[:21]]; ways = [bool(c["next"]) for c in rows(home).values()]; back = go(home, "undo", done[0]["undo"])
        case(f"with {how} the folder stays, the command says Done, and undo works", [a["end"] for a in done] == ["Done"] * 21 and "Trash" not in done[-1]["said"] and all(ways) and len(asked(home)) == (how == "a tool that does nothing") and back["end"] == "Done", [done[-1], ways, asked(home), back])

    # When this fails: `trim` goes by the time alone. The clock was ahead while the first 20 were made: their records say 2099.
    home = a_home(); root = home / ".agents/skill-studio-blood/changes"; ids = removed(home, names[:20])
    def signed(r): f = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False); text = f"{r['n']} Turn.{r['turn']} {r['when']} {f(r['seen'])} {f(r['flips'])} {f(r['back'])}".encode(); return hashlib.sha1(b"blob %d\0" % len(text) + text).hexdigest()
    for i in ids:
        file = root / i / "turn.0.kept"; r = json.loads(file.read_text()); assert signed(r) in json.dumps(r["sum"]), "the record is signed in another way now: change `signed`"
        was = signed(r); r["when"] = f"2099{i[4:]}"; file.write_text(json.dumps(r, separators=(",", ":"), ensure_ascii=False).replace(was, signed(r))); (root / i).rename(root / r["when"])
    last = go(home, "remove", "s21"); now = trash(home); back = go(home, "undo", last["undo"])
    case("the change just made never goes itself, also when the clock was turned back", now == called("s01") and back["end"] == "Done", [now, last, back])
    home = a_home(); (home / ".Trash").rmdir(); skill_at(home, home / "src/early", "early"); early = go(home, "add", "src/early")["undo"]; go(home, "undo"); removed(home, names[:21]); (home / ".Trash").mkdir(); same = go(home, "undo", early)
    case("a command that finds its change taken back already sends nothing", same["said"].startswith("Taken back already") and trash(home) == [], [same, trash(home)])

    # When this fails: `planned`, for a file that is gone.
    home = a_home(); off = go(home, "set", "s01", "off")["undo"]; at = home / ".agents/skills/s01"; at.rename(home / "aside"); row = rows(home)[off]; no = go(home, "undo", off); (home / "aside").rename(at); back = go(home, "undo", off)
    case("a choice for a skill whose folder was moved away is not taken back: history and undo say why, and once it is back undo works", row["next"] == [] and no["end"] == "Failed" and all("it is not there any more" in said for said in (row["why"], no["said"])) and back["end"] == "Done" and "disable-model-invocation" not in (at / "SKILL.md").read_text(), [row, no, back])

    # Two removals whose undo was stopped before it wrote down what it does, so the next command cannot settle it. One is let go of.
    home = a_home(); ids = removed(home, names[:2]); root = home / ".agents/skill-studio-blood/changes"; [(root / i).rename(root / f"{i}.undoing") for i in ids]; free = go(home, "undo", ids[1], "--let-go")
    kept = [root / f"{ids[0]}.undoing", root / f"{ids[1]}.let-go"]; were = [tree(k) for k in kept]; ends = [go(home, "remove", name)["end"] for name in names[2:]]; early = trash(home); skill_at(home, ".agents/skills/more", "more"); go(home, "remove", "more")
    case("a change that did not finish, or was let go of, is not touched and not counted", [tree(k) for k in kept] == were and all(any(k.glob("*/SKILL.md")) for k in kept) and (free["end"], set(ends), early, trash(home)) == ("Done", {"Done"}, [], called("s03")), [free, ends, early, trash(home)])
    case("another program called trash on PATH is never started", not list(Path(BASE).glob("*/own/asked")))


with tempfile.TemporaryDirectory() as BASE:
    all_my_repos()
    what_a_repo_goes_by()
    uses_of_a_closed_history()
    what_is_worth_changing()
    advice_for_every_folder()
    the_limit_of_a_list()
    what_needs_the_person()
    one_plugin_of_two_agents()
    copies_repos_and_plugins()
    list_and_show()
    missing_skills()
    who_needs_it()
    what_worked_before()
    add_and_new()
    keeping_the_newest()
    which_agents_count()
    skills_no_agent_loads()
    hiding_an_agent_later()
    removing()
    removing_by_id()
    removing_what_an_installer_put_there()
    removing_beside_what_others_wrote()
    removing_from_a_repo()
    removing_what_leads_elsewhere()
    what_cannot_be_read()
    what_to_watch()
    faults_in_a_header()
    scripts_that_hide_code()
    one_agent_and_many_skills()
    settings_of_a_repo()
    one_repo_alone()
    any_one_change()
    what_undo_goes_by()
    any_order_of_undo()
    what_did_not_finish()
    home = new_home()
    (home / "case.toml").write_text('a = 1\n')
    every_command(home, "pdf", home / "case.toml")
    ask(home, "apply")

    # When these fail: what `set` puts into its answer.
    done = ask(home, "set", "pdf", "ask")
    row = done["data"]["skills"][0] if done["data"]["skills"] else {}
    case("set answers with the skill as it is now, and with the change to undo", bool(done["undo"]) and row.get("name") == "pdf" and row["all"]["state"] == "ask" and row["mark"] and row["repo"] is None, done)
    same = ask(home, "set", "pdf", "ask")
    case("a set of what holds already is Done and makes no change", (same["end"], same["undo"]) == ("Done", None), same)
    ask(home, "set", "pdf", "off", "--agent", "codex")
    part = ask(home, "set", "pdf", "ask")
    case("a set for all agents that leaves one as it was is Partial and names it", part["end"] == "Partial" and [l["agent"] for l in part["data"]["left"]] == ["codex"], part)

    # When these fail: `answer.print`, or the reading of the words. As text, what is no success goes to stderr alone.
    before = files(home)
    for args, number in ((["set", "pdf", "off", "--frob"], 2), (["pdff"], 2), (["set", "pdf", "of"], 2), (["set", "no-such-skill", "off"], 1), (["set", "pdf", "auto", "--agent", "claude"], 1), (["show", "no-such-skill"], 1), (["undo", "20200101T000000-000"], 1), (["redo"], 1)):
        asked, text = run(home, *args, "--json"), run(home, *args)
        case(f"{' '.join(args)} exits with {number}, and only the answer is on stdout", asked.returncode == text.returncode == number and not broken(args[0], asked) and not text.stdout and bool(text.stderr), [asked, text])
    case("a refused command changes no file", files(home) == before)

    # A run that was killed before its change was recorded as made. When this fails: `write` in the package `app`.
    made = ask(home, "set", "pdf", "auto")["undo"]; root = home / ".agents/skill-studio-blood/changes"
    (root / made / "turn.0.kept").rename(root / made / "turn.0"); (root / made).rename(root / f"{made}.making")
    first, second = ask(home, "set", "pdf", "auto"), ask(home, "set", "pdf", "ask")
    case("a run that settles an earlier change first answers without data, and the next one with it", (first["end"], first["data"]) == ("Done", None) and bool(second["data"]), [first, second])

    # When this fails: the wait for the lock.
    with open(home / ".skill-studio-blood.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        start = time.time(); busy = ask(home, "set", "pdf", "off"); waited = time.time() - start
        # A person presses Ctrl-C, or the window sends SIGTERM. When this fails: the wait for the lock looks for a stop, or the watch in `main`. A stop before the first edit, and between two, is a test of the package `change`.
        stops, before = {}, files(home)
        for how in (signal.SIGTERM, signal.SIGINT):
            began = time.time()
            waiting = subprocess.Popen([PROGRAM, "set", "pdf", "off", "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, text=True)
            time.sleep(0.5); waiting.send_signal(how); said = json.loads(waiting.communicate()[0])
            stops[how.name] = (said["end"], "stop" in said["said"], waiting.returncode, time.time() - began < 1.5, files(home) == before)
    case("a second run waits 2 s and is Busy", busy["end"] == "Busy" and 1.9 < waited < 4, [waited, busy])

    case("a run that gets SIGTERM or SIGINT while it waits says so at once, and nothing is changed", all(s == ("Failed", True, 1, True, True) for s in stops.values()), stops)

    # A person develops a skill in a repo and installs it for the whole Mac by a link; the repo has a skill of its own beside it, whose SKILL.md is a link. When these fail: `mark`, or `facts.in_repo`.
    home = new_home(); repo = home / "work"
    for folder in (repo / "skills/dev", repo / ".agents/skills/own"): folder.mkdir(parents=True)
    (repo / ".git").mkdir()
    (repo / "skills/dev/SKILL.md").write_text("---\nname: dev\ndescription: About dev.\n---\nUse dev.\n")
    (repo / "own.md").write_text("---\nname: own\ndescription: About own.\n---\nUse own.\n")
    (repo / ".agents/skills/own/SKILL.md").symlink_to("../../../own.md")
    (home / ".agents/skills/dev").symlink_to(repo / "skills/dev")
    shown = {}
    for name in ("dev", "own"):
        ran = subprocess.run([PROGRAM, "show", name, "--json"], cwd=repo, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        shown[name] = json.loads(ran.stdout)["data"]["skills"][0]
    blob = lambda path: hashlib.sha1(b"blob %d\0" % len(path.read_bytes()) + path.read_bytes()).hexdigest()
    case("a skill reached by a link has the mark of the text that is shown", shown["dev"]["mark"] == blob(repo / "skills/dev/SKILL.md") and shown["own"]["mark"] == blob(repo / "own.md"), shown)
    case("a skill linked into the home folder is global in its repo too, and the repo's own is not", (shown["dev"]["repo"], shown["own"]["repo"]) == (None, str(repo)), shown)
    # pi's settings for the whole Mac name the repo's folder, and the home folder holds a skill of the same name. When this fails: `scan.place_at`.
    copies = [folder / ".agents/skills/both/SKILL.md" for folder in (home, repo)]
    for file in copies: file.parent.mkdir(); file.write_text("---\nname: both\ndescription: About both.\n---\nUse both.\n")
    (home / ".pi/agent/settings.json").write_text('{"skills":["~/work/.agents/skills"]}')
    ran = subprocess.run([PROGRAM, "set", "both", "ask"], cwd=repo, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    case("set in a repo whose folder pi's own settings name changes the repo's copy alone, and stores no wish", ran.returncode == 0 and ["disable-model-invocation: true" in file.read_text() for file in copies] == [False, True] and not (home / ".agents/wants.toml").exists(), ran.stdout)

    # When this fails: `answer.tame`.
    home = new_home()
    (home / ".agents/skills/pdf/SKILL.md").write_text('---\nname: "pdf\\e[31m\\u009b"\ndescription: "Red \\e]0;x\\a"\n---\nBody \x1b[2J\n')
    shown = [run(home, *args) for args in (["look"], ["show", "pdf"], ["set", "pdf", "ask"], ["history"])] + [run(home, "show", "pdf", "--json")]
    raw = {c for r in shown for c in r.stdout + r.stderr if (ord(c) < 32 and c not in "\n\t") or 127 <= ord(c) < 160}
    case("codes that steer a terminal never come out raw, and JSON still has them", not raw and "\x1b[2J" in json.loads(shown[-1].stdout)["data"]["skills"][0]["text"], [raw, shown[-1].stdout[:300]])

    if len(sys.argv) > 2:
        home = Path(sys.argv[2]).resolve()
        assert home != Path.home().resolve(), "give a copy of the home, not the home itself"
        first = sorted(p.parent.name for p in home.glob(".agents/skills/*/SKILL.md"))[0]
        print("in the copy of a home:")
        every_command(home, first, home / ".codex/config.toml")

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
