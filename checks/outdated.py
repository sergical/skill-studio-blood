"""Asks the built program which skills have a newer version, and holds the answer against git repos made here.

Usage: outdated.py PROGRAM [--real]. It works in temporary homes, without a network and without the logins of whoever runs it. The program asks no
address that is a folder, so git's own server, `git daemon`, gives out the repos made here on 127.0.0.1 while this runs. One case waits the 30 seconds after which a source
that does not answer is given up. With --real it does another part instead: it reads the records of this Mac, which it does not change, asks the real sources without a login, and
holds each answer against `git ls-remote` and `git diff`. It prints counts, and no name. Beside each check stands what to change in the program when it fails.
"""
import collections, concurrent.futures, http.server, json, os, re, socket, subprocess, sys, tempfile, threading, time, tomllib
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
CLEAN = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
# What git may use here. The program gets this from itself alone, so that a check sees when it does not.
KINDS = {"GIT_ALLOW_PROTOCOL": "https:http:ssh:git"}
PATH = os.environ["PATH"]
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:1500])


def git(at, *args):
    done = subprocess.run(["git", "-C", str(at), "-c", "user.name=a", "-c", "user.email=a@example.org", *args], env={"PATH": PATH, "HOME": str(BASE), **CLEAN, **KINDS}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode: raise SystemExit(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def run(home, *args, more={}):
    room = Path(BASE) / "room"; room.mkdir(exist_ok=True)
    return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(room), **CLEAN, **more}, capture_output=True, text=True, timeout=300)


def ask(home, *args, **more): return json.loads(run(home, "outdated", *args, "--json", **more).stdout)
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def served(name): return f"git://127.0.0.1:{PORT}/{name}"
def new_home(): return Path(tempfile.mkdtemp(dir=BASE)).resolve()
# Reads YAML from the input, takes out what a switch writes, and prints what is left as Ruby sees it, with text and numbers told apart. It makes no objects, since the files are other people's.
RUBY = """require 'date'; h = YAML.safe_load(STDIN.read, permitted_classes: [Date, Time], aliases: true) || {}
%w[disable-model-invocation user-invocable].each { |k| h.delete(k) }
{'policy' => %w[allow_implicit_invocation], 'metadata' => %w[opencode/autoinvoke opencode/slash]}.each { |k, all| all.each { |x| h[k].delete(x) } if h[k].is_a?(Hash); h.delete(k) if h[k].nil? || h[k] == {} }
print h.inspect"""


def means(path, raw):
    """What a file of a skill says without the settings of a switch: for YAML what Ruby's parser reads and its comments, but for the one a switch writes, and for any other text the text."""
    text = raw.decode(errors="replace"); head, body = text, ""
    if path == "SKILL.md":
        parts = re.match(r"---[ \t]*\r?\n(.*?)^---[ \t]*\r?$(.*)", text, re.S | re.M)
        if not parts: return raw
        head, body = parts.groups()
    elif path != "agents/openai.yaml": return raw
    done = subprocess.run(["ruby", "-ryaml", "-e", RUBY], input=head, capture_output=True, text=True)
    return raw if done.returncode else (done.stdout, [l.strip() for l in head.splitlines() if l.lstrip().startswith("#") and not l.startswith("# Before Skill Studio, user-invocable was ")], body)


def differ(path, was, now):
    """Whether somebody edited a file from `was` to `now`, None where it is missing. A switch may make Codex's file."""
    if path == "agents/openai.yaml": was, now = was or b"", now or b""
    return was != now and (None in (was, now) or means(path, was) != means(path, now))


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


def dotagents(home, rows, folder=".agents"):
    """The two records of dotagents, in a repo with an empty `folder`. A row is source, address, pin, commit, and its skills by name and folder."""
    lists, locks = "version = 1\n", "version = 1\n"
    for source, address, pin, at, skills in rows:
        for name, inside in skills.items():
            lists += f'\n[[skills]]\nname = "{name}"\nsource = "{source}"\n' + (f'ref = "{pin}"\n' if pin else "")
            locks += f'\n[skills.{name}]\nsource = "{source}"\nresolved_url = "{address}"\nresolved_path = "{inside}"\nresolved_commit = "{at}"\n'
    write(home / folder / "agents.toml", lists); write(home / folder / "agents.lock", locks)


def source(answer, name, pin=None): return next(s for s in answer["data"]["sources"] if s["name"] == name and pin in (None, s["pin"]))
def stands(source): return {k["name"]: (k["state"], k["edited"]) for k in source["skills"]}


def what_changed():
    home = new_home(); kit, tools, still = (Path(BASE) / n for n in ("kit", "tools", "still"))
    names = ("hammer", "saw", "drill", "file", "old", "plane", "asks", "level", "lamp")
    first = commit(kit, {f"skills/{n}/SKILL.md": text_of(n) for n in names} | {"skills/saw/teeth.txt": "20\n", "skills/asks/SKILL.md": text_of("asks").replace("---\nUse", "disable-model-invocation: true\n---\nUse"), "skills/lamp/SKILL.md": text_of("lamp").replace("---\nUse", "user-invocable: false\n---\nUse")}, "v1.2.0")
    git(kit, "branch", "stable")
    last = commit(kit, {"skills/saw/teeth.txt": "24\n", "skills/drill/SKILL.md": text_of("drill", "Slowly.\n"), "skills/old/SKILL.md": None, "skills/plane/SKILL.md": None, "tools/plane/SKILL.md": text_of("plane")})
    one = commit(tools, {"skills/glue/SKILL.md": text_of("glue")}, "v1.2.0"); commit(tools, {"skills/glue/SKILL.md": text_of("glue", "Wait.\n")}, "v1.9.0")
    ten = commit(tools, {"README.md": "Tools\n"}, "v1.10.0"); commit(tools, {"README.md": "More\n"})
    same = commit(still, {"skills/nail/SKILL.md": text_of("nail")})
    rows = [("acme/kit", served("kit"), first, first, {n: f"skills/{n}" for n in names if n != "level"}), ("acme/kit", served("kit"), "stable", first, {"level": "skills/level"}),
            ("acme/tools", served("tools"), "v1.2.0", one, {"glue": "skills/glue"}), ("acme/still", served("still"), "main", same, {"nail": "skills/nail"})]
    dotagents(home, rows)
    for _, address, _, at, skills in rows:
        for n, inside in skills.items(): install(home, n, Path(BASE) / address.rpartition("/")[2], inside, at)
    shared = home / ".agents/skills"
    write(shared / "notes/SKILL.md", text_of("notes"))
    write(shared / "drill/SKILL.md", text_of("drill", "My own line.\n")); write(shared / "file/mine.txt", "mine\n")
    for name, to in (("hammer", "ask"), ("saw", "off"), ("asks", "auto"), ("lamp", "ask")): assert run(home, "set", name, to).returncode == 0
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    # Counts how often git is started for the network.
    log, git_at = home / "git.log", subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
    write(home / "bin/git", f'#!/bin/sh\necho "$@" >> "{log}"\nexec {git_at} "$@"\n'); (home / "bin/git").chmod(0o755)
    a = ask(home, more={"PATH": f"{home}/bin:{PATH}"}); s = source(a, "acme/kit", first); had = stands(s)
    # When this fails: `compared` in fetch/compare.blood, and `Repo.look` for where a pin leads.
    case("a source pinned to a commit moved on, with the newest one", (s["moved"], s["pin"], s["newest"]) == (True, first, {"commit": last, "tag": None}), s)
    case("only a skill whose own folder changed is newer", {n: had[n][0] for n in ("hammer", "saw", "drill", "file", "asks")} == {"hammer": "same", "saw": "newer", "drill": "newer", "file": "same", "asks": "same"}, had)
    # When this fails: `changes` for a real edit, `plain` for a setting.
    case("an edit is told, also a new file, and what `set` wrote for ask, off and auto is none", {n: had[n][1] for n in ("hammer", "saw", "drill", "file", "asks", "lamp")} == {"hammer": False, "saw": False, "drill": True, "file": True, "asks": False, "lamp": False}, had)
    # When this fails: `place`.
    case("a skill that is gone from its place says so, and where it is now", [(k["state"], k["inside_now"]) for k in s["skills"] if k["name"] in ("old", "plane")] == [("gone", None), ("gone", "tools/plane")], s)
    # When this fails: `Repo.look` and `highest`.
    case("a branch that stands still is up to date though the repo moved", source(a, "acme/kit", "stable")["moved"] is False and source(a, "acme/still")["moved"] is False, a)
    case("a version tag leads to the highest version, not to the last by letters or to the branch", (source(a, "acme/tools")["newest"], stands(source(a, "acme/tools"))) == ({"commit": ten, "tag": "v1.10.0"}, {"glue": ("newer", False)}), a)
    case("the counts are those of the entries", (a["end"], a["data"]["newer"], a["data"]["moved"], a["data"]["unread"]) == ("Done", 3, 2, []), a["said"])
    # When this fails: `asked_all`, or the second request in `compared`.
    calls = [l for l in log.read_text().splitlines() if " fetch " in l and l.endswith(tuple("0123456789abcdef"))]
    case("a source is asked once however many skills it has, and once more only for the text of files a setting may be in", sum(served("kit") + " " in c for c in calls) == 2 and sum(served("still") + " " in c for c in calls) == 1, log.read_text())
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


def who_starts():
    """The same four kinds of change as in a pack that says otherwise who may start its skills."""
    home, pack = new_home(), Path(BASE) / "pack"; asks = lambda n, more="": text_of(n, more).replace("---\nUse", "disable-model-invocation: true\n---\nUse")
    first = commit(pack, {"skills/quiet/SKILL.md": text_of("quiet"), "skills/loud/SKILL.md": asks("loud"), "skills/words/SKILL.md": text_of("words"), "skills/chosen/SKILL.md": asks("chosen"), "skills/codex/SKILL.md": text_of("codex")})
    commit(pack, {"skills/quiet/SKILL.md": asks("quiet"), "skills/loud/SKILL.md": text_of("loud"), "skills/words/SKILL.md": text_of("words", "Slowly.\n"), "skills/chosen/SKILL.md": asks("chosen", "Slowly.\n"),
                  "skills/codex/agents/openai.yaml": "policy:\n  allow_implicit_invocation: false\n"})
    names = ("quiet", "loud", "words", "chosen", "codex")
    dotagents(home, [("acme/pack", served("pack"), "main", first, {n: f"skills/{n}" for n in names})])
    for n in names: install(home, n, pack, f"skills/{n}", first); (home / ".claude/skills").mkdir(parents=True, exist_ok=True); (home / ".claude/skills" / n).symlink_to(home / ".agents/skills" / n)
    (home / ".codex").mkdir()
    done = run(home, "set", "chosen", "auto"); assert done.returncode == 0, done.stderr
    a = ask(home); turned = {k["name"]: {(t["name"], t["agent"], t["was"], t["now"]) for t in k.get("turned", [])} for k in source(a, "acme/pack")["skills"]}
    # When this fails: `starts_in` in fetch/compare.blood, `turns_of` in app/outdated.blood.
    case("a newer version that says otherwise who may start a skill is told, one with other words or for a skill the person chose for is not",
         (("quiet", "claude", "auto", "ask") in turned["quiet"], ("loud", "claude", "ask", "auto") in turned["loud"], {t[1:] for t in turned["codex"]}, turned["words"], turned["chosen"]) == (True, True, {("codex", "auto", "ask")}, set(), set()), turned)
    text = run(home, "outdated").stdout
    case("the text says it too", "Claude Code: automatic now, only when asked after an update, since the new version of quiet says so" in text, text)
    show_text(text)
    # A repo's own skill, where `set` writes into its copy and saves no choice, and a choice for that repo alone, which is none for the home folder.
    work = home / "work"; subprocess.run(["git", "init", "-q", str(work)], check=True, env={"PATH": PATH, "HOME": str(home), **CLEAN})
    dotagents(work, [("acme/pack", served("pack"), "main", first, {"words": "skills/words"})], ""); install(work, "words", pack, "skills/words", first)
    (work / ".claude/skills").mkdir(parents=True); (work / ".claude/skills/words").symlink_to(work / ".agents/skills/words")
    for args in (("words", "ask"), ("quiet", "off", "--here", "--agent", "claude")): done = run(home, "set", *args, "--repo", str(work)); assert done.returncode == 0, done.stderr
    there = [k for s in ask(home, "--repo", str(work))["data"]["sources"] if s["repo"] for k in s["skills"]]; at_home = next(k for k in source(ask(home), "acme/pack")["skills"] if k["name"] == "quiet")
    # When this fails: `with_own` in app/update.blood, or the choices in `tell_turns`.
    case("what set wrote into a repo's own skill holds, and a choice for that repo alone hides nothing at home",
         ([(k["state"], k.get("turned")) for k in there], "claude" in {t["agent"] for t in at_home.get("turned", [])}) == ([("newer", None)], True), (there, at_home))


def what_is_an_edit():
    """Edits that look like what a switch leaves, and the lines the Skill Studio before this one wrote, which are none."""
    home = new_home(); box = Path(BASE) / "box"; mine = home / ".agents/skills"
    codex = 'interface:\n  display_name: "Reader"\n  default_prompt: "Say \'done\' and use: it"\n'
    first = commit(box, {f"skills/{n}/SKILL.md": text_of(n) for n in ("shut", "body", "head", "prompt", "wrote", "tied", "tidy")} | {f"skills/{n}/agents/openai.yaml": codex for n in ("prompt", "wrote")} | {"skills/shut/notes.txt": "x\n", "a/guide/SKILL.md": text_of("guide"), "b/guide/SKILL.md": text_of("guide", "Another.\n"), "x/lamp/SKILL.md": text_of("lamp"), "p/fan/SKILL.md": text_of("fan"), "p/twin/SKILL.md": text_of("twin")})
    commit(box, {"a/guide/SKILL.md": None, "x/lamp/SKILL.md": None, "y/guide/SKILL.md": text_of("lamp"), "p/fan/SKILL.md": None, "p/twin/SKILL.md": None, "a/twin/SKILL.md": text_of("twin"), "q/twin/SKILL.md": text_of("twin"), "a/fan/SKILL.md": text_of("fan", "Another.\n"), "q/fan/SKILL.md": text_of("fan") + "More.\n"})
    rows = [("acme/box", served("box"), first, first, {n: f"skills/{n}" for n in ("shut", "body", "head", "prompt", "wrote", "tied", "tidy")} | {"guide": "a/guide", "lamp": "x/lamp", "fan": "p/fan", "twin": "p/twin"})]
    dotagents(home, rows)
    for n, inside in rows[0][4].items(): install(home, n, box, inside, first)
    write(mine / "body/SKILL.md", text_of("body", "---\n")); write(mine / "head/SKILL.md", text_of("head").replace("About", "All about"))
    write(mine / "prompt/agents/openai.yaml", codex.replace("'done'", "done"))
    write(mine / "wrote/SKILL.md", text_of("wrote").replace("---\nUse", 'metadata:\n  opencode/autoinvoke: "false"\n---\nUse'))
    write(mine / "wrote/agents/openai.yaml", "---\n" + codex.replace('"Reader"', "Reader") + "policy:\n  allow_implicit_invocation: false\n")
    (mine / "tied/more.md").symlink_to("SKILL.md"); (mine / "shut/notes.txt").chmod(0)
    a, text = ask(home), run(home, "outdated").stdout; (mine / "shut/notes.txt").chmod(0o644); s = source(a, "acme/box"); had = stands(s); by = {k["name"]: k for k in s["skills"]}
    # When this fails: `plain` and `unquoted` in fetch/compare.blood.
    case("a line of dashes in the text, a word of the header and quotes inside a prompt are edits", [had[n] for n in ("body", "head", "prompt")] == [("same", True)] * 3, had)
    case("what the older Skill Studio wrote in a header and in Codex's file is none", (had["wrote"], had["tidy"]) == (("same", False),) * 2, had)
    # When this fails: `files` and `may_be_ours`.
    case("a link that is only here is an edit", had["tied"] == ("same", True), had)
    # When this fails: `place`.
    case("a skill that is gone is not said to be in a folder that was there before, that another skill moved to, or that is one of two of its name", {n: (by[n]["state"], by[n]["inside_now"]) for n in ("guide", "lamp", "fan", "twin")} == {"guide": ("gone", None), "lamp": ("gone", "y/guide"), "fan": ("gone", None), "twin": ("gone", None)} and "any more: fan, guide, lamp (now in y/guide), twin" in text, [by, text])
    # When this fails: `aged` in app/outdated.blood.
    line = f"Nothing newer, and not known whether you edited it here: shut. {by['shut']['why']}\n"
    case("a file that cannot be read is named, in the text as in the JSON", had["shut"] == ("same", None) and "shut/notes.txt could not be read" in by["shut"]["why"] and line in text and "The same: tidy, wrote\n" in text, [by["shut"], text])
    show_text(text)


def what_yaml_says():
    """Lines and quotes that look like those of a switch and are a person's own, beside some that say the same. Ruby's parser is the judge."""
    home = new_home(); repo = Path(BASE) / "yaml"; mine = home / ".agents/skills"; codex, skill = "agents/openai.yaml", "SKILL.md"
    prompt = "interface:\n  default_prompt: "; head = "---\nname: x\ndescription: "
    pairs = {"hash": (codex, prompt + '"Review issue #4"\n', prompt + "Review issue #4\n"), "escape": (codex, prompt + '"One.\\nTwo."\n', prompt + "One.\\nTwo.\n"), "number": (codex, prompt + '"12"\n', prompt + "12\n"), "truth": (codex, prompt + '"yes"\n', prompt + "yes\n"),
        "blank": (codex, prompt + '"Go "\n', prompt + "Go \n"), "empty": (codex, prompt + '""\n', prompt + "\n"), "policy": (codex, prompt + "|\n    Write\n    policy:\n    to it\n", prompt + "|\n    Write\n    to it\n"), "label": (codex, prompt + '|\n    Label: "tab"\n', prompt + "|\n    Label: tab\n"),
        "nested": (codex, prompt + "Go\n  policy:\n", prompt + "Go\n"), "meta": (skill, head + "|\n  Use\n  metadata:\n  here\n---\nGo.\n", head + "|\n  Use\n  here\n---\nGo.\n"), "slash": (skill, head + "|\n  opencode/slash: x\n  Use\n---\nGo.\n", head + "|\n  Use\n---\nGo.\n"),
        "plain": (codex, prompt + '"Read it, then stop"\n', "---\n" + prompt + "Read it, then stop\npolicy:\n  allow_implicit_invocation: false\n"), "single": (codex, prompt + '"Use: it"\n', prompt + "'Use: it'\n"), "ours": (skill, head + "Use\n---\nGo.\n", head + 'Use\nmetadata:\n  opencode/autoinvoke: "false"\n  opencode/slash: "true"\n---\nGo.\n')}
    first = commit(repo, {f"skills/{n}/{path}": was for n, (path, was, _) in pairs.items()} | {f"skills/{n}/SKILL.md": text_of(n) for n, p in pairs.items() if p[0] == codex})
    dotagents(home, [("acme/yaml", served("yaml"), first, first, {n: f"skills/{n}" for n in pairs})])
    for n, (path, _, now) in pairs.items(): install(home, n, repo, f"skills/{n}", first); write(mine / n / path, now)
    had = {n: k[1] for n, k in stands(source(ask(home), "acme/yaml")).items()}; right = {n: differ(p, was.encode(), now.encode()) for n, (p, was, now) in pairs.items()}
    # When this fails: `alike`, `said` and `is_no_text` in fetch/compare.blood.
    case("quotes and lines a switch may write are an edit exactly where the YAML then says something else", had == right and [n for n in right if not right[n]] == ["plain", "single", "ours"], [had, right])


def which_addresses():
    """What git is started with for an address, and what of it is shown."""
    home = new_home(); at = "3f2c9e1" + "0" * 33; log = home / "log"
    for name, code in (("git-remote-odd", 1), ("ssh", 255)): write(home / "bin" / name, f'#!/bin/sh\necho "{name} $@" >> "{log}"\nexit {code}\n'); (home / "bin" / name).chmod(0o755)
    dotagents(home, [("acme/odd", "odd://git.example.org/odd", None, at, {"a": "a"}), ("acme/ext", f"ext::{home}/bin/git-remote-odd", None, at, {"b": "b"}), ("acme/here", f"file://{BASE}/kit", None, at, {"c": "c"}), ("acme/url", "ssh://reader:secret@git.example.org/kit.git", None, at, {"d": "d"}),
        ("acme/short", "writer@git.example.org:pen.git", None, at, {"e": "e"}), ("acme/web", "https://holder:secret@nohost.invalid/kit.git?token=secret", None, at, {"f": "f"}), ("acme/token", "https://holder@nohost.invalid/more.git", None, at, {"g": "g"}), ("acme/both", "ssh://gull%3Asecret@git.example.org/pot.git", None, at, {"h": "h"})])
    more = {"PATH": f"{home}/bin:{PATH}"}; a, text = ask(home, more=more), run(home, "outdated", more=more).stdout; started = log.read_text(); of = {s["name"]: s for s in a["data"]["sources"]}
    # When this fails: GIT_ALLOW_PROTOCOL in tools/tools.blood.
    case("an address of an unknown kind starts no program", "git-remote-odd" not in started and all("is of a kind that is not asked" in of[n]["why"] for n in ("acme/odd", "acme/ext")), [started, of])
    # When this fails: `unasked` in app/outdated.blood.
    case("a file: address is a folder on this Mac and is not asked", "folder on this Mac" in of["acme/here"]["why"], of["acme/here"])
    # When these fail: `no_login` in sources/sources.blood.
    case("ssh gets the user of an address, and the answer shows it", all(f"{u}@git.example.org" in started for u in ("reader", "writer")) and (of["acme/url"]["address"], of["acme/short"]["address"]) == ("ssh://reader@git.example.org/kit.git", "writer@git.example.org:pen.git"), [started, of])
    case("no password, and nothing before the @ of a web address, is given to ssh or shown", not any(w in t for w in ("secret", "holder", "gull") for t in (started, text, json.dumps(a))), [started, text])


def other_records():
    """npx skills with its older record and its newer one, and a plugin of a Claude Code whose folder was moved."""
    home = new_home(); kit = Path(BASE) / "papers"
    first = commit(kit, {"skills/pdf/SKILL.md": text_of("pdf"), "skills/tax/SKILL.md": text_of("tax"), "skills/tax/metadata.json": "{}\n", "skills/ink/SKILL.md": text_of("ink"), "skills/nib/SKILL.md": text_of("nib"), "plugins/shop/skills/drill/SKILL.md": text_of("drill"), "plugins/shop/skills/saw/SKILL.md": text_of("saw"), "plugins/shop/skills/saw/data/metadata.json": "{}\n"})
    last = commit(kit, {"skills/pdf/SKILL.md": text_of("pdf", "New.\n")})
    tree = lambda n: git(kit, "rev-parse", f"{first}:skills/{n}")
    row = lambda n, **more: {"source": "acme/papers", "sourceType": "github", "sourceUrl": served("papers"), "skillPath": f"skills/{n}/SKILL.md", **more}
    write(home / ".agents/.skill-lock.json", json.dumps({"version": 3, "skills": {"pdf": row("pdf", skillFolderHash=tree("pdf")), "tax": row("tax", skillFolderHash=tree("tax"), commit=first), "ink": row("ink", skillFolderHash=tree("ink")), "nib": row("nib", skillFolderHash="1" * 40)}}))
    for n in ("pdf", "tax", "ink", "nib"): install(home, n, kit, f"skills/{n}", first)
    (home / ".agents/skills/tax/metadata.json").unlink(); write(home / ".agents/skills/nib/SKILL.md", text_of("nib", "As it was long ago.\n"))
    root = home / "moved/plugins"; here = root / "cache/market/shop/1.0.0"
    for n in ("drill", "saw"): write(here / f"skills/{n}/SKILL.md", text_of(n))
    write(root / "marketplaces/market/.claude-plugin/marketplace.json", json.dumps({"name": "market", "plugins": [{"name": "shop", "source": "./plugins/shop"}]}))
    write(root / "known_marketplaces.json", json.dumps({"market": {"source": {"source": "git", "url": served("papers")}, "installLocation": str(root / "marketplaces/market")}}))
    write(root / "installed_plugins.json", json.dumps({"version": 2, "plugins": {"shop@market": [{"scope": "user", "installPath": str(here), "version": "1.0.0", "gitCommitSha": first}]}}))
    a = ask(home, more={"CLAUDE_CONFIG_DIR": str(home / "moved")}); old, new, plugin = (next(s for s in a["data"]["sources"] if s["installer"] == i and (s["commit"] is None) == none) for i, none in (("npx-skills", True), ("npx-skills", False), ("claude-plugin", False)))
    # When this fails: `tree` in sources/npx_skills.blood, and `leaves_out` in sources.blood.
    case("npx skills: compared by the folder's hash when its record has no commit, also when the source has lost the old one, and a file it leaves out is no edit", (old["moved"], stands(old), new["moved"], stands(new)) == (None, {"pdf": ("newer", False), "ink": ("same", False), "nib": ("newer", None)}, True, {"tax": ("same", False)}), a)
    # When this fails: `entries`, or claude_plugins.blood in the package `sources`.
    case("a plugin's source moved without touching its skills, and one that lost a file of its own here is edited", (plugin["moved"], plugin["newest"]["commit"], stands(plugin)) == (True, last, {"drill": ("same", False), "saw": ("same", True)}), a)
    # A marketplace that names a commit: its list here is as old as the last time Claude Code asked. When this fails: `asked_all`.
    write(root / "marketplaces/market/.claude-plugin/marketplace.json", json.dumps({"name": "market", "plugins": [{"name": "shop", "source": {"source": "git-subdir", "url": served("papers"), "path": "plugins/shop", "sha": first}}]}))
    [plugin] = ask(home, "shop@market", more={"CLAUDE_CONFIG_DIR": str(home / "moved")})["data"]["sources"]
    case("a plugin at the commit that its marketplace's old list names is not called up to date", plugin["moved"] is None and plugin["newest"]["commit"] == first and "skill-studio update shop@market" in plugin["why"], plugin)


def not_known():
    """Sources that do not answer, beside one that does."""
    class Locked(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="x"'); self.send_header("Content-Length", "0"); self.end_headers()
        def log_message(self, *_): pass
    locked = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Locked); threading.Thread(target=locked.serve_forever, daemon=True).start()
    silent = socket.create_server(("127.0.0.1", 0))
    home = new_home(); good = Path(BASE) / "good"; at = commit(good, {"skills/pdf/SKILL.md": text_of("pdf")}); commit(good, {"README.md": "x\n"})
    for name in ("branch", "forced"): commit(Path(BASE) / name, {"skills/pdf/SKILL.md": text_of("pdf")})
    rows = [("acme/good", served("good"), at, at, {"pdf": "skills/pdf"}), ("acme/locked", f"http://127.0.0.1:{locked.server_port}/locked", None, at, {"a": "a"}), ("acme/silent", f"http://127.0.0.1:{silent.getsockname()[1]}/silent", None, at, {"b": "b"}),
            ("acme/away", "https://nohost.invalid/away", None, at, {"c": "c"}), ("acme/lost", served("lost"), None, at, {"d": "d"}), ("acme/branch", served("branch"), "nobranch", at, {"e": "e"}), ("acme/forced", served("forced"), None, "3f2c9e1" + "0" * 33, {"f": "skills/pdf"})]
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


def leads_to(url, pin):
    """The commit a pin leads to, by `git ls-remote`: None when the source cannot be read, and "" when it has no such pin."""
    done = subprocess.run(["git", "ls-remote", url, "HEAD", *([f"refs/heads/{pin}", "refs/tags/*"] if pin else [])], env={"PATH": PATH, "HOME": str(BASE), **CLEAN, **KINDS}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode: return None
    refs = {ref: at for at, ref in (l.split("\t") for l in done.stdout.splitlines())}
    number = lambda tag: re.fullmatch(r"(.*?)(\d+(?:\.\d+)*)", tag)
    if pin and f"refs/tags/{pin}" in refs and number(pin):
        same = [m for m in (number(r[10:]) for r in refs if r.startswith("refs/tags/")) if m and m[1] == number(pin)[1]]
        pin = max(same, key=lambda m: [int(n) for n in m[2].split(".")])[0]
    return next((refs[r] for r in (f"refs/heads/{pin}", f"refs/tags/{pin}^{{}}", f"refs/tags/{pin}") if r in refs), refs.get("HEAD", "") if not pin or re.fullmatch("[0-9a-f]{7,40}", pin) else "")


def one_address(url, rows, ours, count):
    """Holds every answer about the source at `url` against a repo fetched here, with its files."""
    repo = Path(tempfile.mkdtemp(dir=BASE)); git(repo, "init", "-q")
    fetched, leads = {}, {}
    def fetch(at):
        """Whether the source has the commit `at`. It is then here too."""
        if at not in fetched: fetched[at] = subprocess.run(["git", "-C", str(repo), "fetch", "-q", "--depth=1", url, at], env={"PATH": PATH, "HOME": str(BASE), **CLEAN, **KINDS}, stdin=subprocess.DEVNULL, capture_output=True).returncode == 0
        return fetched[at]
    for installer, name, url, inside, at, tree, *given in rows:
        s, k = given or ours[(installer, name)]; count[f"{installer}: skills"] += 1
        named = None if len(s["pin"] or "") == 40 else s["pin"]
        if named not in leads: leads[named] = leads_to(url, named)
        if leads[named] is None: count["not to be read without a login"] += 1; case_quiet(k["state"] is None and s["newest"] is None and s["why"], "a source that cannot be read is not known"); continue
        new = s["pin"] if installer == "claude-plugin" and len(s["pin"] or "") == 40 else leads[named]
        if not new or not fetch(new): count["its pin is not in the source"] += 1; case_quiet(k["state"] is None and s["newest"] is None and s["why"], "a pin that the source does not have is not known"); continue
        case_quiet(s["newest"]["commit"] == new, "the newest commit is the one git ls-remote gives for the pin")
        # The commit that a marketplace's list on this Mac names is as old as that list, so standing at it is not known to be up to date.
        listed = installer == "claude-plugin" and len(s["pin"] or "") == 40
        if at: case_quiet(s["moved"] is None and s["why"] if listed and at == new else s["moved"] == (at != new), "moved on")
        if at and not fetch(at): count["installed commit is not in the source"] += 1; case_quiet((k["state"], k["edited"]) == ("same", False) or (k["state"] in (None, "gone") and k["edited"] is None and k["why"]), "without the installed commit only files that are the newest are known"); continue
        there = subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{new}:{'' if inside == '.' else inside + '/'}SKILL.md"], capture_output=True).returncode == 0
        if not there: want = "gone"
        elif at: want = "newer" if subprocess.run(["git", "-C", str(repo), "diff", "--quiet", at, new, "--", inside], env={"PATH": PATH, **CLEAN}).returncode else "same"
        else: want = "newer" if git(repo, "rev-parse", f"{new}:{inside}") != tree else "same"
        case_quiet(k["state"] == want, "each skill's state is that of git diff of its folder"); count[f"{installer}: {k['state']}"] += 1
        if not at or not k["folders"]: continue
        # Whether it was edited: the installed files from git, without any line a switch writes, beside those here.
        then, now = Path(tempfile.mkdtemp(dir=BASE)), Path(k["folders"][0])
        git(repo, "archive", "-o", str(then / "all.tar"), at, "--", inside); subprocess.run(["tar", "-x", "-f", str(then / "all.tar"), "-C", str(then)], check=True); (then / "all.tar").unlink()
        sides = [{str(p.relative_to(d)): p.read_bytes() for p in d.rglob("*") if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts and p.name != ".DS_Store"} for d in (then / inside, now)]
        if installer == "npx-skills": sides[0] = {p: had for p, had in sides[0].items() if p in sides[1] or Path(p).name != "metadata.json"}
        case_quiet(k["edited"] == any(differ(f, sides[0].get(f), sides[1].get(f)) for f in {*sides[0], *sides[1]}), "edited or not"); count[f"edited: {k['edited']}"] += 1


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
    else:
        with socket.create_server(("127.0.0.1", 0)) as s: PORT = s.getsockname()[1]
        daemon = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={PORT}", f"--base-path={BASE}", "--export-all", "--reuseaddr"], env={"PATH": PATH, "HOME": BASE, **CLEAN}, stderr=subprocess.DEVNULL)
        try: what_changed(); who_starts(); what_is_an_edit(); what_yaml_says(); which_addresses(); other_records(); not_known()
        finally: daemon.terminate(); daemon.wait()

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
