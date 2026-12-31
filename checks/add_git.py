"""Asks the built program which skills a git repo has, and what one of them holds, and compares that with repos made here.

Usage: add_git.py PROGRAM [--quick | --update | --reported | --real]. It works in temporary homes, without a network and without the logins of whoever runs it: git's own server, `git daemon`, gives out the repos made here on
127.0.0.1, also under the names they would have on GitHub. One case waits the 30 seconds after which a source that does not answer is given up, beside all others, and --quick leaves it out. --update runs the cases of `update` alone. --reported runs the reported source flow alone.
With --real it does another part instead: it asks public repos on GitHub without a login, and compares the list with a plain `git clone` that is counted here a second way. Beside each check stands what to change in the program when it fails.
"""
import concurrent.futures, hashlib, http.server, json, os, re, shutil, socket, ssl, stat, subprocess, sys, tempfile, threading, time, tomllib
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
PATH = os.environ["PATH"]
CLEAN = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:1500])


def git(at, *args):
    done = subprocess.run(["git", "-C", str(at), "-c", "user.name=a", "-c", "user.email=a@example.org", *args], env={"PATH": PATH, "HOME": str(BASE), **CLEAN}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode: raise SystemExit(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def run(home, *args, more={}):
    return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), **more}, capture_output=True, text=True, timeout=300)


def ask(home, *args, **more): return json.loads(run(home, "add", *args, "--json", **more).stdout)
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def text_of(name, more=""): return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n{more}"
def all_of(home): return {str(p.relative_to(home)): (p.lstat().st_mode, os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else "") for p in home.rglob("*")}
def led(a): return a["data"] and (a["data"]["source"]["commit"], folders(a))
def folders(a): return [k["inside"] for k in (a["data"] or {"skills": []})["skills"]]


def commit(repo, files):
    if not (repo / ".git").exists(): repo.mkdir(parents=True); git(repo, "init", "-q", "-b", "main"); git(repo, "config", "uploadpack.allowFilter", "true")
    for path, text in files.items(): write(repo / path, text)
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "x")
    return git(repo, "rev-parse", "HEAD")


def kit():
    """A repo with a skill of every kind that matters to the list. Gives its first commit, which is tagged v1.0, the last one, and that of a branch with a slash in its name."""
    repo = BASE / "acme/kit"
    files = {f"{at}/SKILL.md": text_of(at.rpartition("/")[2]) for at in ("skills/hammer", "skills/.curated/saw", "skills/nail", "tools/nail", "skills/hammer/examples/inner", "tests/data/sample", ".claude/skills/own")}
    files |= {"skills/bare/SKILL.md": "Use it.\n", "skills/tax/SKILL.md": text_of("Tax Forms"), "skills/hammer/notes.txt": "one\r\ntwo\n", "skills/hammer/run.py": "import zlib\nexec(zlib.decompress(DATA))\n", "agents/judge.md": "Judge.\n", "agents/README.md": "x\n", "skills/hammer/agents/part.md": "x\n"}
    first = commit(repo, files | {"skills/nail/old.txt": "x\n"}); git(repo, "tag", "-a", "v1.0", "-m", "x"); git(repo, "tag", "v1.1")
    git(repo, "checkout", "-q", "-b", "fix/it"); side = commit(repo, {"skills/hammer/SKILL.md": text_of("hammer", "Fixed.\n")}); git(repo, "checkout", "-q", "main")
    (repo / "skills/hammer/more").symlink_to("SKILL.md")
    return repo, first, commit(repo, {"README.md": "Kit\n"}), side


def the_list(repo, first, last, side):
    home = BASE / "home"; log = BASE / "git.log"
    write(home / ".agents/skills/hammer/SKILL.md", text_of("hammer")); write(home / ".agents/skills/saw/SKILL.md", text_of("saw")); (home / ".claude").mkdir()
    write(home / ".agents/skills/nail/SKILL.md", text_of("nail")); past = home / ".agents/skill-studio-blood/changes"; past.mkdir(parents=True); past.chmod(0o755)
    write(home / ".agents/agents.toml", "version = 1\n" + "".join(f'[[skills]]\nname = "{n}"\nsource = "{s}"\n' for n, s in (("hammer", "acme/kit"), ("nail", "acme/iron"))))
    write(home / ".agents/agents.lock", "version = 1\n" + "".join(f'[skills.{n}]\nsource = "{s}"\nresolved_url = "https://github.com/{s}.git"\nresolved_path = "skills/{n}"\nresolved_commit = "{first}"\n' for n, s in (("hammer", "acme/kit"), ("nail", "acme/iron"))))
    write(BASE / "bin/git", f'#!/bin/sh\necho "$@" >> "{log}"\nexec {subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()} "$@"\n'); (BASE / "bin/git").chmod(0o755)
    was = all_of(home); a = ask(home, "acme/kit", more={"PATH": f"{BASE}/bin:{PATH}"}); d = a["data"]; by = {k["inside"]: k for k in d["skills"]}
    # When this fails: `pick` and `aside` in fetch/offer.blood.
    case("listed is each skill but one inside another, in a hidden folder outside `skills` or in one for tests, and those are named", (sorted(by), sorted(d["left_out"])) == (["skills/.curated/saw", "skills/bare", "skills/hammer", "skills/nail", "skills/tax", "tools/nail"], [".claude/skills/own", "skills/hammer/examples/inner", "tests/data/sample"]), d)
    case("with name, description and the commit it was read at", (by["skills/hammer"]["name"], by["skills/hammer"]["about"], d["source"]) == ("hammer", "About hammer.", {"name": "acme/kit", "address": "https://github.com/acme/kit", "pin": None, "commit": last, "inside": "."}), d)
    # When this fails: `flaw` in app/add.blood, or its use in app/offer.blood.
    case("one that agents would refuse says why it cannot be added", {i: k["can_add"] for i, k in by.items()} == {i: i not in ("skills/bare", "skills/tax") for i in by} and "Tax Forms" in by["skills/tax"]["why"] and by["skills/hammer"]["why"] is None, d)
    # When this fails: `twins`.
    case("one that is here already says so, and whether it is from this source, which is not known of one that no record names", [[(x["folder"], x["same_source"]) for x in by[i]["here"]] for i in ("skills/hammer", "skills/.curated/saw", "skills/nail")] == [[(f"{home}/.agents/skills/hammer", True)], [(f"{home}/.agents/skills/saw", None)], [(f"{home}/.agents/skills/nail", False)]], d)
    case("helper agents are named, and a file of a skill is none", d["helpers"] == ["agents/judge.md"], d["helpers"])
    case("two requests bring the list, however many skills there are", sum(" fetch " in l for l in log.read_text().splitlines()) == 2 and "ls-remote" not in log.read_text(), log.read_text())
    text = run(home, "add", "acme/kit").stdout
    case("the text says the same", all(x in text for x in (f"acme/kit has 6 skills, at commit {last[:7]}", "nail (tools/nail): About nail.", "Cannot be added: Tax Forms is called", "already, from this source: ~/.agents/skills/hammer", "Not listed: 3 skills", "does not install: agents/judge.md")), text)
    # When these fail: core/sources/typed.blood, or `offers` for a pin.
    whole, one = folders(a), ["skills/hammer"]
    forms = {("https://github.com/acme/kit",): (last, whole), ("https://github.com/acme/kit.git?tab=readme-ov-file#use",): (last, whole), ("github.com/acme/kit/",): (last, whole), ("acme/kit/skills/hammer",): (last, one), ("acme/kit/tests",): (last, ["tests/data/sample"]),
        ("https://github.com/acme/kit/tree/main/skills/hammer/",): (last, one), ("https://github.com/acme/kit/tree/fix/it/skills/hammer?x=1",): (side, one), ("https://github.com/acme/kit/blob/fix/it/skills/hammer/SKILL.md#use",): (side, one), ("https://github.com/acme/kit/tree/fix/it",): (side, whole), ("https://github.com/acme/kit/tree/fix/it", "skills/hammer", "--preview"): (side, one), ("https://skills.sh/acme/kit/hammer",): (last, one), ("acme/kit", "--pin", "v1.0"): (first, whole), ("acme/kit@v1.0",): (first, whole), ("acme/kit", "--pin", first): (first, whole), ("acme/kit", "--pin", "fix/it"): (side, whole)}
    seen = {args: ask(home, *args) for args in forms}
    case(f"each of {len(forms)} spellings leads to the right commit and folder", all(led(a) == forms[args] for args, a in seen.items()), {args: led(a) or a["said"] for args, a in seen.items() if led(a) != forms[args]})
    # When this fails: `is_from_git`.
    other = BASE / "other"; write(other / "acme/kit/SKILL.md", text_of("mine")); here = run(other, "add", "acme/kit", "--preview")
    case("a folder that is here goes before the repo of that name", "would put mine at ~/.agents/skills/mine" in here.stdout, here)
    # When this fails: `words_for`, or where `from_git` asks for --preview. In `other` the short name of the repo is a folder, and in `clean` there is nothing.
    clean = BASE / "clean"; clean.mkdir()
    asks = [(at, n["args"]) for at, args in ((clean, ("acme/kit", "hammer", "--pin", "v1.0")), (clean, ("https://github.com/acme/kit/tree/fix/it", "skills/hammer")), (other, ("https://github.com/acme/kit", "hammer", "--pin", "v1.0", "--preview")), (other, ("https://github.com/acme/kit", "nail", "--pin", "v1.0", "--preview")), (other, ("https://github.com/acme/kit/tree/v1.0/skills/hammer", "hamer", "--preview"))) for n in ask(at, *args)["next"]]
    line = run(other, "add", "https://github.com/acme/kit", "--pin", "v1.0").stdout.splitlines()[-1].split(": skill-studio ")[1].replace("NAME", "hammer"); asks.append((other, line.split()))
    got = [led(json.loads(run(at, *args, *(() if "--preview" in args else ("--preview",)), "--json").stdout)) for at, args in asks]
    case(f"each of {len(asks)} commands it offers leads to the same commit and folder", got == [(first, one)] * 2 + [(side, one)] * 2 + [(first, one), (first, ["skills/nail"]), (first, ["tools/nail"]), (first, one), (first, one)], list(zip(asks, got)))
    return home, was


def odd_ones(home):
    """Skills that are more than text and scripts: with attributes that name a filter of the person's git, with a link that leads out, and too large."""
    repo = BASE / "acme/odd"; at = repo / "skills"; (at / "linked").mkdir(parents=True); (at / "linked/run.py").symlink_to("/etc/hosts"); write(at / "big/data", ""); os.truncate(at / "big/data", 51 << 20)
    git(repo, "init", "-q", "-b", "main"); git(repo, "config", "uploadpack.allowFilter", "true")
    commit(repo, {f"skills/{n}/SKILL.md": text_of(n) for n in ("model", "linked", "big", "many")} | {"skills/long/SKILL.md": text_of("long", "x" * (2 << 20))} | {f"skills/many/{i}": "" for i in range(2000)}
        | {"skills/model/.gitattributes": "*.txt ident eol=crlf\n*.bin filter=lfs\n", "skills/model/a.txt": "$Id$\nb\n", "skills/model/a.bin": "version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 5\n"})
    a = {n: ask(home, "acme/odd", n, "--preview") for n in ("model", "linked", "big", "many", "long")}; [model], [linked] = (a[n]["data"]["skills"] if a[n]["data"] else [{}] for n in ("model", "linked"))
    # When this fails: `Shelf.put`, or `Tool.PlainGit`. `ran` is what the filter in the person's git settings leaves.
    want = {l.split("\t")[1]: int(l.split()[3]) for l in git(repo, "ls-tree", "-r", "-l", "HEAD:skills/model").splitlines()}
    case("no filter of the person's git is started, and the skill's own git attributes change no file", not (BASE / "ran").exists() and {f["path"]: f["bytes"] for f in model.get("files", [])} == want, [a["model"], want, (BASE / "ran").exists()])
    # When these fail: `whole` in app/offer.blood.
    case("a skill with a file in Git LFS cannot be added", model.get("can_add") is False and "Git LFS" in model["why"] and "a.bin" in model["why"], a["model"])
    text = run(home, "add", "acme/odd", "linked", "--preview").stdout
    case("the scripts of one with a link that leads out are not looked at, and it says so", linked.get("can_add") is False and "scripts" not in linked and "not looked at, because it has links that lead out" in text, [a["linked"], text])
    text = run(home, "add", "acme/odd", "long", "--preview").stdout
    case("one of more than 2,000 files or 50 MB is not shown, and of a SKILL.md over 2 MB it says how much was read", "2001 files, and at most 2000" in a["many"]["said"] and "51 MB, and at most 50" in a["big"]["said"] and "of which only the first 2 MB were read" in text, [a["many"]["said"][:300], a["big"]["said"][:300], text[:400]])


def one_skill(home, repo):
    a = ask(home, "acme/kit", "hammer", "--preview"); [k] = a["data"]["skills"]; folder = repo / "skills/hammer"
    want = {str(p.relative_to(folder)): (0, os.readlink(p)) if p.is_symlink() else (p.stat().st_size, None) for p in folder.rglob("*") if p.is_symlink() or p.is_file()}
    # When this fails: `Shelf.put`, or `whole` in app/offer.blood. The person's git here changes line ends.
    case("a preview has the text and each file with its size, byte for byte as in the repo", {f["path"]: (f["bytes"], f["link"]) for f in k["files"]} == want and k["skill_md"] == (folder / "SKILL.md").read_text(), [k, want])
    text = run(home, "add", "acme/kit", "hammer", "--preview").stdout
    case("it warns of a script that hides code, and calls nothing safe", [(x["file"], x["line"]) for x in k["scripts"]["may_hide"]] == [("run.py", 2)] and "May hide code: hammer, run.py, line 2" in text and "does not mean that it is safe" in text and "Use hammer." in text, [k["scripts"], text])
    two = ask(home, "acme/kit", "nail", "--preview"); each = [json.loads(run(home, *n["args"], "--json").stdout) for n in two["next"]]
    case("two skills with one name are named by folder, and either can be asked for", two["end"] == "Failed" and [folders(x) for x in each] == [["skills/nail"], ["tools/nail"]], [two, each])
    own = ask(home, "acme/kit", ".claude/skills/own", "--preview"); near = ask(home, "acme/kit", "hamer", "--preview")
    case("one that is not listed can be read by its folder, and a mistyped name gets the closest one", own["data"] and folders(own) == [".claude/skills/own"] and "Did you mean hammer?" in near["said"], [own, near])


def added(repo, first, last):
    """The skills are put on this Mac: `saw` has no script, `hammer` has one that may hide code, and nothing of the repo is here at first."""
    home = BASE / "own"; (home / ".claude").mkdir(parents=True); (home / ".codex").mkdir(); wants = home / ".agents/wants.toml"; mine = 'form = 1\n\n# mine\n[skills]\nzed = { claude-code = "ask" } # why\n'; write(wants, mine); write(home / ".agents/skills/zed/SKILL.md", text_of("zed"))
    def now(): return {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p}
    def do(*args, at=home): r = subprocess.run([PROGRAM, *args, "--json"], cwd=at, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig")}, capture_output=True, text=True, timeout=300); return json.loads(r.stdout)
    def line(name, path, at, pin="", more=""): return f'{name} = {{ {more}from = "acme/kit", path = "{path}", at = "{at}"{pin and f', pin = "{pin}"'} }}\n'
    was = now(); no = do("add", "acme/kit", "saw"); look = do("add", "acme/kit", "hammer", "--preview")
    # When these fail: `doubts_of` and `untrusted` in app/add.blood, or `offered`.
    case("a skill of a source that is new here is refused, with the command to read it and the one to trust it, and the preview says why for the window", no["end"] == "Failed" and "No skill from acme/kit is on this Mac yet" in no["said"] and [n["args"] for n in no["next"]] == [["add", "acme/kit", "skills/.curated/saw", x] for x in ("--preview", "--trust")] and (look["data"]["trust"], look["next"][0]["args"][-1]) == (["new-source", "may-hide-code"], "--trust") and now() == was, [no, look])
    a = do(*no["next"][1]["args"]); inside = "skills/.curated/saw"; place = home / ".agents/skills/saw"
    case("with --trust its files are those of the repo, Claude Code has a link to it, and one line in wants.toml says from where", a["end"] == "Done" and json.loads(run(home, "hashes", "--json").stdout)["data"][0]["hash"] == git(repo, "rev-parse", f"{last}:{inside}") and (home / ".claude/skills/saw").resolve() == place and wants.read_text() == mine + line("saw", inside, last), [a, wants.read_text()])
    hides, bare = do("add", "acme/kit", "hammer"), do("add", "acme/kit", "tools/nail", "--pin", first)
    case("a script that may hide code and a commit named by its hash take --trust also from a source that is known", [(x["end"], w in x["said"]) for x, w in ((hides, "hammer, run.py, line 2"), (bare, "anybody's copy"))] == [("Failed", True)] * 2, [hides, bare])
    # When this fails: `record` in wants/wants.blood, `recorded`, or `removal`.
    steps = [("set", "saw", "ask"), ("set", "saw", "off", "--agent", "codex"), ("add", "acme/kit", "skills/nail", "--pin", "v1.0"), ("set", "saw", "off"), ("remove", "saw"), ("add", "acme/kit", "saw"), ("set", "saw", "auto"), ("remove", "acme/kit"), ("add", "acme/kit", "hammer", "--trust")]
    seen, texts, ends = [now()], [], []
    for s in steps: ends.append(do(*s)["end"]); seen.append(now()); texts.append(wants.read_text())
    back, again = [], []
    for i in reversed(range(len(steps))): do("undo"); back.append(now() == seen[i])
    for i in range(len(steps)): do("redo"); again.append(now() == seen[i + 1])
    for _ in steps: do("undo")
    # Another skill was chosen for since: then the line alone is put back, not the file.
    b, x = do("remove", "saw"), do("set", "zed", "ask", "--agent", "codex"); do("undo", b["undo"]); back.append(line("saw", inside, last) in wants.read_text() and 'codex = "ask"' in wants.read_text()); do("undo", x["undo"]); back.append(now() == seen[0])
    case(f"undo of each of {len(steps)} commands leaves every file byte for byte as before it, and redo as after it", ends == ["Done"] * len(steps) and all(back + again), [ends, back, again, texts])
    case("a choice stands beside where the skill is from, and stays when that goes", texts[2] == mine + line("saw", inside, last, more='all = "ask", ').replace(" }", ', codex = "off" }') + line("nail", "skills/nail", first, "v1.0") and texts[7] == mine + 'saw = "auto"\n', texts)
    # When these fail: core/sources/skill_studio.blood, or `at` in the comparison of app/outdated.blood.
    do("set", "saw", "ask"); same, twice = do("outdated"), do("add", "acme/kit", "saw"); app = home / "app"; app.mkdir(); git(app, "init", "-q"); there = do("add", "acme/kit", "skills/nail", "--here", at=app); new = commit(repo, {f"{inside}/SKILL.md": text_of("saw", "New.\n")}); other = do("add", "acme/kit", "saw")
    known = do("sources", at=app)["data"]["sources"]; moved = do("outdated", at=app); text = run(home, "outdated").stdout
    case("sources, show and list know it, the line for one repo stands under that repo, and what `set` wrote is no other version", [(s["installer"], s["name"], s["repo"], [k["name"] for k in s["skills"]]) for s in known] == [("skill-studio", "acme/kit", None, ["saw"]), ("skill-studio", "acme/kit", str(app), ["nail"])] and "by Skill Studio from acme/kit" in run(home, "show", "saw").stdout and "saw" in run(home, "list", "--source", "acme/kit").stdout and '[repos."~/app"]\nnail = { from' in wants.read_text() and there["end"] == "Done" and "The same: saw" in str(same["said"]) and "Newer: saw" in text, [known, there, same["said"], moved["said"], wants.read_text()])
    # When this fails: where `place` looks for what is there.
    case("the same version again changes nothing, and another one is refused with the commit that is here", twice["end"] == "Done" and "Nothing to change" in twice["said"] and other["end"] == "Failed" and f"at commit {last[:7]}, and the one you ask for is at commit {new[:7]}" in other["said"], [twice, other])
    gone = do("remove", "acme/kit", "--here", at=app), do("remove", "acme/kit")
    case("remove SOURCE takes what came from it here, and no line says it any more", [g["end"] for g in gone] == ["Done"] * 2 and "from =" not in wants.read_text() and not place.exists() and not (app / ".agents/skills/nail").exists(), [gone, wants.read_text()])
    odd = BASE / "acme/ways"; commit(odd, {"skills/lead/SKILL.md": text_of("lead"), "skills/lead/a.txt": "a\n", "skills/two/SKILL.md": text_of("two")}); (odd / "skills/lead/up").symlink_to("."); (odd / "skills/lead/out").symlink_to("up/../two")
    blob = git(odd, "hash-object", "-w", "skills/lead/a.txt"); commit(odd, {}); git(odd, "update-index", "--add", "--cacheinfo", f"100644,{blob},skills/two/x.md", "--cacheinfo", f"100644,{git(odd, 'hash-object', '-w', 'skills/two/SKILL.md')},skills/two/X.md"); git(odd, "commit", "-qm", "x")
    way, path, two = do("add", "acme/ways", "lead", "--trust"), do("add", str(odd / "skills/lead")), do("add", "acme/ways", "two", "--trust")
    # When this fails: `leading_out`, or `Shelf.tree` and where `whole` asks it.
    case("a link that leads out by way of another one is refused, from a repo and from a folder, and so is a skill with two names that are one file here", all(x["end"] == "Failed" and w in x["said"] for x, w in ((way, "out -> up/../two"), (path, "out -> up/../two"), (two, "are not those of the repo"))), [way, path, two])


def several():
    """`add SOURCE a b c`, beside a home where each was added by itself."""
    def new(name): home = BASE / "several" / name; (home / ".claude").mkdir(parents=True); (home / ".codex").mkdir(); return home
    def do(home, *args): return json.loads(run(home, *args, "--json").stdout)
    # An undo of several leaves the folder that `add` made for them all, empty.
    def now(home): return {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p and not stat.S_ISDIR(x[0])}
    alone, both = new("alone"), new("both"); was = now(both); names = ("saw", "skills/nail", "hammer")
    for n in names: do(alone, "add", "acme/kit", n, "--trust")
    wrong_one, no, look = do(both, "add", "acme/kit", "saw", "hamer", "--trust"), do(both, "add", "acme/kit", *names), do(both, "add", "acme/kit", *names, "--preview"); still = now(both) == was
    # When these fail: `together` or `place_all` in app/add.blood, or `several` in `offered`.
    case("several skills of a source go in together or not at all: a wrong name, or doubts that nobody trusted yet, leave every file as it was", [x["end"] for x in (wrong_one, no)] == ["Failed"] * 2 and "Did you mean hammer?" in wrong_one["said"] and look["data"]["trust"] == ["new-source", "may-hide-code"] and still, [wrong_one, no, look["said"], look["data"]["trust"]])
    a = do(both, *look["next"][0]["args"]); after = now(both); do(both, "undo"); gone = now(both) == was; do(both, "redo")
    case("what the preview offers leaves the same files as adding them one by one, one undo takes all away, and redo brings them back", a["end"] == "Done" and {"hammer", "nail", "saw"} <= {k["name"] for k in a["data"]["skills"]} and after == now(alone) and gone and now(both) == after, [look["next"], a, sorted(p for p in {**after, **now(alone)} if after.get(p) != now(alone).get(p)), gone])
    two, nested = do(both, "add", "acme/kit", "nail", "saw", "--trust"), do(new("nested"), "add", "acme/kit", "hammer", "skills/hammer/examples/inner", "--trust")
    case("a name that two folders have is refused beside others as it is alone, with the folders to choose from, and so are two skills that bring one name", [x["end"] for x in (two, nested)] == ["Failed"] * 2 and [n["args"][2] for n in two["next"]] == ["skills/nail", "tools/nail"] and "two skills called inner" in nested["said"], [two, nested])
    b = new("folders"); a = do(b, "add", "acme/kit", "saw", ".claude/skills", "--trust")
    case("a folder that is not listed and has one skill goes in beside a name", a["end"] == "Done" and sorted(p.name for p in (b / ".agents/skills").iterdir()) == ["own", "saw"], a)
    # Claude Code comes after the first skill, so that one gets a link and the other its files.
    ends = []
    for first, way in (("hammer", lambda h: do(h, "add", "acme/kit", "hammer", "saw", "--preview")["next"][0]), ("saw", lambda h: do(h, "add", "acme/kit", "saw", "hammer")["next"][1])):
        home = BASE / "several" / f"after-{first}"; (home / ".codex").mkdir(parents=True); do(home, "add", "acme/kit", first, "--trust"); (home / ".claude").mkdir()
        offered = way(home); a = do(home, *offered["args"]); ends.append((a["end"], sorted(p.name for p in (home / ".claude/skills").glob("*")), offered, a["said"]))
    case("with one that is here and one that is not, what the program offers next links the first and adds the second", [e[:2] for e in ends] == [("Done", ["hammer", "saw"])] * 2, ends)


def two_hosts():
    """`team/kit` on GitHub for every folder and `team/kit` on GitLab in a repo, each with the skill `saw`. Both began with the same commit, as a fork does. What is asked of one, by its whole address, never touches the other."""
    home = BASE / "hosts"; app = home / "app"; (home / ".codex").mkdir(parents=True); app.mkdir(); git(app, "init", "-q"); at = {}
    for host, folder in (("github.com", "team/kit"), ("gitlab.com", "gitlab/team/kit")):
        if host == "github.com": first = commit(BASE / folder, {"skills/saw/SKILL.md": text_of("saw", "Shared.\n")}); began = first; shutil.copytree(BASE / folder, BASE / "gitlab/team/kit")
        commit(BASE / folder, {"skills/saw/SKILL.md": text_of("saw", f"Shared.\nNewer on {host}.\n")})
        root = home / ".agents" if host == "github.com" else app; at[host] = root if root == app else home / ".agents"
        write((app if root == app else home) / ".agents/skills/saw/SKILL.md", text_of("saw", "Shared.\n")); write(root / "agents.toml", 'version = 1\n[[skills]]\nname = "saw"\nsource = "team/kit"\n')
        write(root / "agents.lock", f'version = 1\n[skills.saw]\nsource = "team/kit"\nresolved_url = "https://{host}/team/kit"\nresolved_path = "skills/saw"\nresolved_commit = "{first}"\n')
    def do(*args): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=app, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300).stdout)
    def now(): both = {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p and ".git/" not in p}; return {h: {p: x for p, x in both.items() if p.startswith("app/") == (h == "gitlab.com")} for h in at}
    known = [(s["address"], s["name"], s["repo"]) for s in do("sources")["data"]["sources"]]; ends = []
    for host, more in (("github.com", []), ("gitlab.com", ["--here"])):
        other = next(h for h in at if h != host)
        address = next(a for a, *_ in known if host in a)
        # The record of the one from GitLab has its address, and nothing here says that short names mean GitLab: the last one is asked for by its own name.
        for word, what in (("update", address), ("remove", address), ("update", "saw")):
            # As the window does it: the address from `sources`, a preview, and the words of its confirm.
            was = now(); told = do(word, what, *more, "--preview"); a = do(*(told.get("confirm") or ["look"])); then = now(); do("undo"); back = now()
            ends.append((word, host, a["end"], then[other] == was[other], then[host] != was[host] and (word == "remove" or any(b"Newer on " + host.encode() in x[1] for x in then[host].values() if isinstance(x[1], bytes))), back == was, told["said"], a["said"]))
    # When this fails: `is_called` in sources/sources.blood, and who asks it.
    case("update and remove by a whole address change the skill from there and leave the one of another host with the same short name byte for byte", [e[2:6] for e in ends] == [("Done", True, True, True)] * 6, [known, ends])
    # The one from GitLab becomes the person's own, and what is new for it still comes from GitLab.
    was = all_of(home / ".agents/skills"); mine = do("own", "saw", "--here"); looked = [(s["installer"], s["address"], [k["state"] for k in s["skills"]]) for s in do("outdated", "saw")["data"]["sources"] if s["repo"]]; new = do("update", "saw", "--here")
    # When this fails: `came_of` in app/own.blood, or `address_of` in sources/dotagents.blood.
    case("a skill from GitLab that became the person's own is looked up and updated there, and not at the repo of that name on GitHub", (mine["end"], looked, new["end"], (app / ".agents/skills/saw/SKILL.md").read_text().endswith("Newer on gitlab.com.\n"), all_of(home / ".agents/skills") == was) == ("Done", [("skill-studio", "https://gitlab.com/team/kit", ["newer"])], "Done", True, True), [mine["said"], looked, new["said"], (home / ".agents/wants.toml").read_text()])
    # Another repo has it from an old record without an address, and since then short names were made to mean GitLab.
    app = home / "old"; app.mkdir(); git(app, "init", "-q"); write(app / ".agents/skills/saw/SKILL.md", text_of("saw", "Shared.\n")); write(app / "agents.toml", 'version = 1\ndefaultRepositorySource = "gitlab"\n[[skills]]\nname = "saw"\nsource = "team/kit"\n')
    write(app / "agents.lock", f'version = 1\n[skills.saw]\nsource = "team/kit"\nresolved_path = "skills/saw"\nresolved_commit = "{began}"\n'); was = all_of(app)
    looked = [(s["address"], s["commit"], [k["state"] for k in s["skills"]], s["why"]) for s in do("outdated", "saw")["data"]["sources"] if s["repo"]]; ends = [do(*x, "--here") for x in (("update", "saw"), ("update", "team/kit"), ("remove", "https://gitlab.com/team/kit"), ("remove", "https://github.com/team/kit"))]; kept = all_of(app) == was
    mine = do("own", "saw", "--here"); notes = (home / ".agents/wants.toml").read_text(); gone = do("undo") and do("remove", "team/kit", "--here")
    # When this fails: `address` in `dotagents_rows`, or `is_called` in sources/sources.blood.
    case("a short name in a record without an address is of no known host: nothing is looked up or written by what short names mean now, and its name still removes it", kept and [x[0] for x in looked] == [None] and "not known on which host" in (looked[0][3] or "") and all(a["end"] == "Failed" for a in ends) and '"~/old"' not in notes and gone["end"] == "Done", [looked, [a["said"] for a in ends], mine, notes, gone["said"]])


def as_previewed():
    """What `confirm` in a preview of `add` adds is what the preview told, or nothing."""
    base = BASE / "previewed"; src = base / "src/tidy"; write(src / "SKILL.md", text_of("tidy")); write(src / "run.py", "import zlib\nexec(zlib.decompress(DATA))\n"); ends = []
    def do(home, *args): return json.loads(run(home, *args, "--json").stdout)
    def files(home): return {p: x for p, x in all_of(home).items() if x[1] and "skill-studio-blood" not in p}
    def after(name, change, there=False):
        home = base / name; (home / ".codex").mkdir(parents=True); at = src
        if there: at = home / ".agents/skills/tidy"; shutil.copytree(src, at)
        (home / ".claude").mkdir(); told = do(home, "add", str(at), "--preview"); change(home); was = files(home); a = do(home, *told["confirm"])
        kept = files(home) == was; ends.append((name, a["end"], kept, a["said"])); return told, a
    told, a = after("same", lambda h: None)
    k = told["data"]["offered"][0]
    case("a folder on this Mac is told whole in a preview, with what its scripts may hide, and its confirm adds it", a["end"] == "Done" and a["undo"] and (k["name"], [f["path"] for f in k["files"]], len(k["scripts"]["may_hide"])) == ("tidy", ["SKILL.md", "run.py"], 1) and "May hide code: tidy, run.py" in told["said"] and "Use tidy." in told["said"], [told, a]); ends.clear()
    after("text", lambda h: write(h / ".agents/skills/tidy/SKILL.md", text_of("tidy", "Other.\n")), there=True)
    after("setting", lambda h: write(h / ".codex/config.toml", f'[[skills.config]]\npath = "{h}/.agents/skills/tidy/SKILL.md"\nenabled = false\n'))
    after("copied", lambda h: (shutil.copytree(src, h / ".agents/skills/tidy"), (h / ".claude/skills").mkdir(), (h / ".claude/skills/tidy").symlink_to("../../.agents/skills/tidy")))
    # When this fails: `read` in `place_all`.
    case("when the text, a setting or the skill itself came after the preview, its confirm changes nothing and says to look again", all(e[1:3] == ("Failed", True) and "Look at the preview again" in e[3] for e in ends), ends)
    # Codex has it from the repo, the person edited it, with a link to notes of their own, and then Claude Code came, which needs a link.
    home = base / "edited"; (home / ".codex").mkdir(parents=True); commit(BASE / "acme/plane", {"SKILL.md": text_of("plane")}); do(home, "add", "acme/plane", "plane", "--trust"); lies = home / ".agents/skills/plane"
    write(lies / "SKILL.md", text_of("plane", "Mine.\n")); write(lies / "run.py", "import zlib\nexec(zlib.decompress(DATA))\n"); write(home / "notes/a.md", "x"); (lies / "notes").symlink_to(home / "notes"); (home / ".claude").mkdir(); told = do(home, "add", "acme/plane", "plane", "--preview"); a = do(home, *(told.get("confirm") or ["look"])); k = told["data"]["skills"][0]
    # When this fails: `told` in `offered`.
    case("the preview of a skill that is here and was edited tells the one that is here, which is what the new link leads to", "Mine." in told["said"] and "May hide code: plane, run.py" in told["said"] and "Mine." in k["skill_md"] and k["scripts"] == do(home, "show", "plane")["data"]["skills"][0]["scripts"] and len(k["scripts"]["may_hide"]) == 1 and a["end"] == "Done" and (home / ".claude/skills/plane").resolve() == lies, [told, a])


def exact():
    """`update` and `remove` with the ID that `sources` gives change what stands in that one record of that one source, where its name or its address fits a second one too."""
    first = commit(BASE / "pair/kit", {f"skills/{n}/SKILL.md": text_of(n) for n in "abcd"}); commit(BASE / "pair/kit", {f"skills/{n}/SKILL.md": text_of(n, "Newer.\n") for n in "abcd"}); url = "https://github.com/pair/kit"
    def row(name, source, more=""): return f'\n[[skills]]\nname = "{name}"\nsource = "{source}"\n{more}'
    def held(name, source, at=""): return f'\n[skills.{name}]\nsource = "{source}"\nresolved_path = "skills/{name}"\nresolved_commit = "{first}"\n' + (f'resolved_url = "{at}"\n' if at else "")
    def asks(at): return tomllib.loads((at / "agents.toml").read_text()).get("skills", [])
    def new(name): home = BASE / "exact" / name; (home / ".codex").mkdir(parents=True); return home
    def records(at, rows, locks): write(at / "agents.toml", "version = 1\n" + rows); write(at / "agents.lock", "version = 1\n" + locks)
    def do(home, *args, at=None): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=at or home, env={"HOME": str(home), "PATH": f"{home}/bin:{PATH}", "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300).stdout)
    def ids(home, at=None): return {tuple(k["name"] for k in s["skills"]): s["id"] for s in do(home, "sources", at=at)["data"]["sources"]}
    def here(home): return {p.parent.name: "Newer." in p.read_text() for p in sorted(home.rglob("skills/?/SKILL.md")) if "skill-studio-blood" not in str(p)}
    home = new("unknown"); [write(home / f".agents/skills/{n}/SKILL.md", text_of(n)) for n in "ab"]; records(home / ".agents", row("a", "pair/kit") + row("b", "pair/kit"), held("a", "pair/kit") + held("b", "pair/kit", url)); its = ids(home); lists = {n: [s["name"] for s in do(home, "list", "--source", its.get((n,), "?"))["data"]["skills"]] for n in "ab"}
    a = do(home, "update", its.get(("b",), "?")); b = do(home, "remove", its.get(("a",), "?")); left = asks(home / ".agents")
    # When this fails: `gather`, `id_of` or `is_called` in sources/sources.blood, or `lies_at` in sources/dotagents.blood.
    case("a skill of a known host and one of an unknown host are two sources, and the ID of each lists and changes that one, with its line in agents.toml", (a["end"], b["end"], here(home), lists, left) == ("Done", "Done", {"b": True}, {"a": ["a"], "b": ["b"]}, [{"name": "b", "source": "pair/kit"}]), [its, a["said"], b["said"], here(home), lists, left])
    home = new("all"); write(home / ".agents/skills/a/SKILL.md", text_of("a")); records(home / ".agents", 'defaultRepositorySource = "gitlab"\n' + row("a", url) + row("*", "pair/kit"), held("a", url, url)); a = do(home, "remove", url); left = asks(home / ".agents")
    # When this fails: `lies_at` in sources/dotagents.blood.
    case("removing a source on GitHub leaves the row for every skill of the one with that name on GitLab", (a["end"], left) == ("Done", [{"name": "*", "source": "pair/kit"}]), [a["said"], left])
    # Two mirrors at one commit, so that nothing but the address tells them apart.
    home = new("moved"); mirror = commit(BASE / "mirror/kit", {"skills/a/SKILL.md": text_of("a")}); commit(BASE / "mirror/kit", {"skills/a/SKILL.md": text_of("a", "Newer.\n")}); shutil.copytree(BASE / "mirror/kit", BASE / "gitlab/mirror/kit"); write(home / ".agents/skills/a/SKILL.md", text_of("a")); ends = []
    lock = lambda host: records(home / ".agents", row("a", "mirror/kit"), held("a", "mirror/kit", f"https://{host}/mirror/kit").replace(first, mirror))
    for word in ("ID", "mirror/kit", "late"):
        # The last one is changed by another program while the update is under way: as soon as its git is asked.
        lock("gitlab.com"); told = do(home, "update", ids(home).get(("a",), "?") if word == "ID" else "mirror/kit", "--trust", "--preview"); lock("github.com"); other = (home / ".agents/agents.lock").read_bytes()
        if word == "late": lock("gitlab.com"); wait = home / "bin"; write(wait / "git", f'#!/bin/sh\ncp {home}/other.lock {home}/.agents/agents.lock\nexec /usr/bin/git "$@"\n'); (wait / "git").chmod(0o755); (home / "other.lock").write_bytes(other)
        was = all_of(home / ".agents"); a = do(home, *told.get("confirm", ["look"])); now = all_of(home / ".agents"); was["agents.lock"] = (was["agents.lock"][0], other); ends.append((bool(told.get("confirm")), a["end"], {p for p in {*was, *now} if was.get(p) != now.get(p) and not p.startswith("skill-studio-blood")} == set(), a["said"], sorted({*now} ^ {*was})))
    # When this fails: `args` in `news_of` or `read` in `update`, app/update.blood.
    case("an update that was previewed from one host is refused once the record names another one, also at the same commits", [e[:3] for e in ends] == [(True, "Failed", True)] * 3, ends)
    home = new("below"); app = home / "app"; sub = app / "sub"; sub.mkdir(parents=True); git(app, "init", "-q"); write(app / ".agents/skills/a/SKILL.md", text_of("a")); records(app, row("a", "pair/kit"), held("a", "pair/kit", url)); records(sub, 'defaultRepositorySource = "gitlab"\n' + row("a", "pair/kit"), "")
    was, low = all_of(app), all_of(sub); its = {s["address"]: s["id"] for s in do(home, "sources", at=sub)["data"]["sources"]}; a = do(home, "remove", its.get(url, "?"), "--here", at=sub); after, same = asks(app), all_of(sub) == low; do(home, "undo", at=sub)
    # When this fails: `gone` in `removal`, app/remove.blood.
    case("removing a source by its ID leaves what a lower folder asks for from another host, and undo brings back both", (a["end"], after, same, all_of(app) == was) == ("Done", [], True, True), [its, a["said"], after, same])
    write(sub / ".agents/skills/a/SKILL.md", text_of("a", "Below.\n")); records(sub, row("a", "pair/kit"), held("a", "pair/kit", "https://gitlab.com/pair/kit")); do(home, "own", "a", "--here", at=app); low = all_of(sub); its = {s["installer"]: s["id"] for s in do(home, "sources", at=sub)["data"]["sources"]}; a = do(home, "remove", its.get("skill-studio", "?"), "--here", at=sub)
    # When this fails: `holders` in app/own.blood.
    case("the same for a skill that became the person's own first", (a["end"], (app / ".agents/skills/a").exists(), all_of(sub) == low) == ("Done", False, True), [its, a["said"]])
    home = new("shop"); at = home / ".claude/plugins"; write(at / "installed_plugins.json", json.dumps({"version": 2, "plugins": {f"{n}@shop": [{"scope": "user", "installPath": str(at / n), "version": "1", "installedAt": "2026-01-01T00:00:00Z", "lastUpdated": "2026-01-01T00:00:00Z"}] for n in ("tools", "paint")}}))
    write(at / "known_marketplaces.json", json.dumps({"shop": {"source": {"source": "github", "repo": "acme/shop"}, "installLocation": str(at / "shop"), "lastUpdated": "2026-01-01T00:00:00Z"}})); write(at / "shop/.claude-plugin/marketplace.json", json.dumps({"name": "shop", "plugins": [{"name": n, "source": f"./{n}"} for n in ("tools", "paint")]}))
    its = {s["name"]: s["id"] for s in do(home, "sources")["data"]["sources"]}; ends = [do(home, "remove", its.get(f"{n}@shop", "?"), "--preview")["said"] for n in ("tools", "paint")]
    # When this fails: `id_of` in sources/sources.blood.
    case("two plugins of one marketplace have an ID each", len({i.split(":")[0] for i in its.values()}) == 2 and "uninstall --keep-data tools@shop" in ends[0] and "uninstall --keep-data paint@shop" in ends[1], [its, ends])
    home = new("two"); [write(home / f".agents/skills/{n}/SKILL.md", text_of(n)) for n in "ab"]; records(home / ".agents", row("a", "pair/kit"), held("a", "pair/kit", url))
    write(home / ".agents/.skill-lock.json", json.dumps({"version": 3, "skills": {"b": {"source": "pair/kit", "sourceType": "github", "sourceUrl": f"{url}.git", "skillPath": "skills/b/SKILL.md", "installedAt": "2026-01-01T00:00:00.000Z", "updatedAt": "2026-01-01T00:00:00.000Z"}}}))
    its = ids(home); a = do(home, "remove", its.get(("a",), "?"), "--preview"); b = do(home, *a.get("confirm", ["look"])); after = here(home); do(home, "undo"); c = do(home, "redo"); again = here(home); do(home, "undo")
    case("the ID of a source of dotagents takes away only its skills and not those of npx skills from the same repo, and so does redo", (b["end"], after, c["end"], again, sorted(here(home))) == ("Done", {"b": False}, "Done", {"b": False}, ["a", "b"]), [its, a["said"], b["said"], c["said"], after, again])
    # One folder that two installers have on record, each from the repo of that name on another host.
    home = new("both"); commit(BASE / "gitlab/pair/kit", {"skills/a/SKILL.md": text_of("a", "GitLab.\n")}); [(BASE / f / "kit.git").symlink_to("kit") for f in ("pair", "gitlab/pair")]; write(home / ".agents/skills/a/SKILL.md", text_of("a")); records(home / ".agents", 'defaultRepositorySource = "gitlab"\n' + row("a", "pair/kit"), held("a", "pair/kit", f"{url}.git"))
    write(home / ".agents/.skill-lock.json", json.dumps({"version": 3, "skills": {"a": {"source": "pair/kit", "sourceType": "gitlab", "sourceUrl": "https://gitlab.com/pair/kit.git", "skillPath": "skills/a/SKILL.md", "installedAt": "2026-01-01T00:00:00.000Z", "updatedAt": "2026-01-01T00:00:00.000Z"}}}))
    its = {s["installer"]: s["id"] for s in do(home, "sources")["data"]["sources"]}; was = all_of(home / ".agents/skills"); ends = [do(home, "update", its.get(i, "?"), "--trust") for i in ("dotagents", "npx-skills")]; same = all_of(home / ".agents/skills") == was; a = do(home, "remove", its.get("dotagents", "?"), "--preview")
    case("a skill that two installers have from two hosts is not updated from either, and remove names both records", same and all("a was left alone" in e["said"] for e in ends) and "agents.toml" in a["said"] and ".skill-lock.json" in a["said"], [its, [e["said"] for e in ends], a["said"]])
    home = new("deep"); app = home / "app"; sub = app / "sub"; sub.mkdir(parents=True); git(app, "init", "-q")
    for at, n in ((app, "a"), (sub, "b")): write(at / f".agents/skills/{n}/SKILL.md", text_of(n)); records(at, row(n, "pair/kit"), held(n, "pair/kit", url))
    its = ids(home, sub); a = do(home, "update", its.get(("b",), "?"), "--here", at=sub); b = do(home, "update", its.get(("a",), "?"), "--here", "--trust", at=sub); c = do(home, "remove", its.get(("b",), "?"), "--here", at=sub)
    case("of two records in one repo the ID means the one it is from, and update says why it does not go by the lower one", (a["end"], "the records at its top" in a["said"], b["end"], c["end"], here(home)) == ("Failed", True, "Done", "Done", {"a": True}), [its, a["said"], b["said"], c["said"], here(home)])
    home = new("folder"); write(home / ".agents/own/a/SKILL.md", text_of("a")); write(home / ".agents/skills/a/SKILL.md", text_of("a")); records(home / ".agents", row("a", "path:own/a"), '\n[skills.a]\nsource = "path:own/a"\n'); its = ids(home); a = do(home, "remove", its.get(("a",), "?"))
    case("the ID of a folder on this Mac is no path", a["end"] == "Done" and not (home / ".agents/skills/a").exists() and (home / ".agents/own/a").exists(), [its, a["said"]])


def whose(repo, first, last):
    """Whose word counts for a source, and whose skill a line in wants.toml is about. Each case has a home of its own."""
    def new(name): home = BASE / "whose" / name; (home / ".claude").mkdir(parents=True); return home
    def do(home, *args, at=None, text=None): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=at or home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig")}, input=text, stdin=None if text else subprocess.DEVNULL, capture_output=True, text=True, timeout=300).stdout)
    def args_of(a): return [n["args"] for n in a["next"]]
    home = new("pins"); git(repo, "update-ref", "refs/pull/5/head", first); git(repo, "tag", "both", first); git(repo, "update-ref", "refs/heads/both", last); git(repo, "update-ref", f"refs/heads/{first}", last)
    pulls, both = [do(home, "add", "acme/kit", "--pin", p) for p in ("pull/5/head", "refs/pull/5/head")], do(home, "add", "acme/kit", "--pin", "both")
    # When these fail: `leads_to` in fetch/offer.blood, or `bare` in `offered`.
    case("a pull request is no pin", all(a["end"] == "Failed" and "no commit, branch or tag" in a["said"] for a in pulls), [a["said"][:300] for a in pulls])
    case("of a tag and a branch with one name it is the tag, and it says so", led(both) and led(both)[0] == first and "the tag and not the branch of that name" in both["said"], both["said"][:300])
    hashes = [do(home, "add", "acme/kit", "--pin", p) for p in (first, git(repo, "rev-parse", "v1.0"))]
    case("a whole hash takes --trust as a commit, also when a branch has it for a name and when it is that of a tag", [(led(a) and led(a)[0], "bare-commit" in (a["data"] or {"trust": []})["trust"]) for a in hashes] == [(first, True)] * 2, [(a["said"][:200], a["data"] and a["data"]["trust"]) for a in hashes])
    home = new("names"); commit(BASE / "team/tools", {"skills/saw/SKILL.md": text_of("saw"), "skills/drill/SKILL.md": text_of("drill")}); write(home / ".agents/skills/saw/SKILL.md", text_of("saw", "Mine.\n")); write(home / ".agents/agents.toml", 'version = 1\n[[skills]]\nname = "saw"\nsource = "team/tools"\n')
    write(home / ".agents/agents.lock", f'version = 1\n[skills.saw]\nsource = "team/tools"\nresolved_url = "https://gitlab.com/team/tools.git"\nresolved_path = "skills/saw"\nresolved_commit = "{first}"\n')
    a = do(home, "add", "team/tools", "drill"); b = do(home, "add", "team/tools", "saw", "--preview")
    # When this fails: `is_at` in sources/sources.blood, and where app/add.blood and app/offer.blood ask it.
    case("a source on GitLab does not vouch for the one of that name on GitHub", a["end"] == "Failed" and "No skill from team/tools is on this Mac yet" in a["said"] and [x["same_source"] for x in b["data"]["skills"][0]["here"]] == [False], [a, b["said"][:400]])
    # GitHub has a repo of that name too, by the record of npx skills.
    write(home / ".agents/skills/drill/SKILL.md", text_of("drill")); write(home / ".agents/.skill-lock.json", json.dumps({"version": 3, "skills": {"drill": {"source": "team/tools", "sourceType": "github", "sourceUrl": "https://github.com/team/tools.git", "skillPath": "skills/drill/SKILL.md", "installedAt": "2026-01-01T00:00:00.000Z", "updatedAt": "2026-01-01T00:00:00.000Z"}}}))
    here = [do(home, "remove", f"https://{host}/team/tools", "--preview")["said"] for host in ("github.com", "gitlab.com")]
    # When this fails: `is_called` in sources/sources.blood.
    case("a whole address means the source there, and not the one of that name on another host", [("drill" in x, "saw" in x) for x in here] == [(True, False), (False, True)], here)
    home = new("large"); large = BASE / "acme/large"; write(large / "skills/wide/run.py", ""); os.truncate(large / "skills/wide/run.py", 17 << 20); large_at = {"skills/wide/SKILL.md": text_of("wide"), "skills/thin/SKILL.md": text_of("thin")}; git(large, "init", "-q", "-b", "main"); git(large, "config", "uploadpack.allowFilter", "true"); commit(large, large_at)
    do(home, "add", "acme/large", "thin", "--trust"); a, b = do(home, "add", "acme/large", "wide"), do(home, "add", "acme/large", "wide", "--preview")
    # When this fails: `doubts_of`.
    case("a script that was not looked at takes --trust also from a source that is known, and is named", a["end"] == "Failed" and "Not looked at for hidden code: wide, run.py. It is larger than 16 MB." in a["said"] and b["data"]["trust"] == ["not-looked-at"], [a["said"], b["data"] and b["data"]["trust"]])
    home = new("mine"); wants = home / ".agents/wants.toml"; app = home / "app"; app.mkdir(); git(app, "init", "-q"); write(home / "src/hammer/SKILL.md", text_of("hammer", "Mine.\n")); seen = []
    for way, at, more, text in ((("add", str(home / "src/hammer")), home, (), None), (("new", "hammer"), home, (), text_of("hammer", "Mine.\n")), (("add", str(home / "src/hammer"), "--here"), app, ("--here",), None)):
        do(home, "add", "acme/kit", "hammer", "--trust", *more, at=at); place = at / ".agents/skills/hammer"; shutil.rmtree(place); (at / ".claude/skills/hammer").unlink(); was = wants.read_text()
        gone = [k["installed"] for s in do(home, "sources", at=at)["data"]["sources"] for k in s["skills"]]; made = do(home, *way, at=at, text=text); left = wants.read_text(); after = do(home, "remove", "acme/kit", *more, at=at)
        stays = (place / "SKILL.md").exists(); do(home, "undo", made["undo"], at=at); seen.append((gone, made["end"], "from =" in left, after["end"], stays, wants.read_text() == was))
        lines = do(home, "remove", "acme/kit", *more, at=at); seen[-1] += (lines["end"], "from =" in wants.read_text())
    # When this fails: `old` in `place`, or `installed` in `gather`.
    case("a skill of the person's own is not taken for the one of a repo that was gone from there, and undo brings the line back", [s[1:6] for s in seen] == [("Done", False, "Failed", True, True)] * 3, seen)
    case("one whose folder is gone is not installed, and remove SOURCE takes out its line", [(s[0], *s[6:]) for s in seen] == [([False], "Done", False)] * 3, seen)
    home = new("nested"); do(home, "add", "acme/kit", "hammer", "--trust"); gone = do(home, "remove", "acme/kit"); shows = [do(home, "show", n) for n in ("hammer", "inner")]
    # When this fails: the line about a note in `taken_away`.
    case("show has the way back for a removed skill and for the one that lay inside it", [args_of(x) for x in shows] == [[["undo", gone["undo"]]]] * 2, [gone["said"], shows])
    home = new("accounts"); commit(BASE / "tools.git", {"skills/drill/SKILL.md": text_of("drill")}); write(home / ".agents/skills/saw/SKILL.md", text_of("saw")); write(home / ".agents/agents.toml", 'version = 1\n[[skills]]\nname = "saw"\nsource = "alice@example.org:tools.git"\n')
    write(home / ".agents/agents.lock", f'version = 1\n[skills.saw]\nsource = "alice@example.org:tools.git"\nresolved_url = "alice@example.org:tools.git"\nresolved_path = "skills/saw"\nresolved_commit = "{first}"\n')
    a = do(home, "add", "bob@example.org:tools.git", "drill"); do(home, "add", "acme/kit", "hammer", "--trust"); ways = ("git@github.com:acme/kit", "ssh://git@github.com/Acme/kit.git", "https://github.com/acme/kit", "org-1@github.com:acme/kit"); there = [run(home, "list", "--source", w).stdout for w in ways]; own = run(home, "list", "--source", "alice@example.org:tools").stdout
    # When this fails: `key_of` in sources/sources.blood. git's settings here lead bob's address to the server of this check, so nothing goes out by ssh.
    case("a repo of alice does not vouch for the one of bob on the same server, and every spelling of a repo on GitHub is one source", a["end"] == "Failed" and "No skill from bob@example.org:tools.git is on this Mac yet" in a["said"] and all("hammer" in t for t in there) and "saw" in own and do(home, "remove", ways[1])["end"] == "Done", [a["said"], there, own])
    home = new("linked"); write(home / ".agents/skills/saw/SKILL.md", text_of("saw")); preview = ("add", "acme/kit", "saw", "--preview", "--pin", "v1.0"); look = do(home, *preview); made = do(home, *args_of(look)[0]) if look["next"] else look; again = do(home, *preview)
    # When this fails: `place` where it previews, or `trust` in `offered`.
    case("when the files are here and only a link is missing, the preview offers to make it without --trust, as add does, and then nothing more", [(x["data"]["trust"], "--trust" in x["said"]) for x in (look, again)] == [([], False)] * 2 and [len(args_of(x)) for x in (look, again)] == [1, 0] and "--trust" not in args_of(look)[0] and made["undo"] and (home / ".claude/skills/saw").is_symlink(), [look["said"][-500:], args_of(look), again["said"][-300:], args_of(again)])
    home = new("needed"); [do(home, "add", "acme/kit", n, "--trust") for n in ("hammer", "saw")]; write(home / ".claude/skills/shed/SKILL.md", text_of("shed") + "\nUse the `saw` skill, then read `../hammer/SKILL.md`.\n"); both = [do(home, "remove", "acme/kit", *x) for x in (("--preview",), ())]
    # When this fails: `stops` in `removal`.
    case("remove SOURCE names a skill that needs those that go", all(x["end"] == "Done" and "1 skill still tells Claude Code to use one of them or read their files, which then does not work: shed (" in x["said"] for x in both), [x["said"] for x in both])
    home = new("notes"); [do(home, "add", "acme/kit", n, "--trust") for n in ("hammer", "saw")]; note = "the note in ~/.agents/wants.toml that says where hammer and saw are from"
    shutil.rmtree(home / ".agents/skills/hammer"); (home / ".claude/skills/hammer").unlink(); mixed = [do(home, "remove", "acme/kit", *x)["said"].splitlines()[0] for x in (("--preview",), ())]; shown = do(home, "show", "hammer")["said"]; do(home, "undo")
    shutil.rmtree(home / ".agents/skills/saw"); (home / ".claude/skills/saw").unlink(); do(home, "remove", "acme/kit"); do(home, "undo"); alone = [do(home, "remove", "acme/kit", *x)["said"].splitlines()[0] for x in (("--preview",), ())]
    # When this fails: `gone` in `removal`, or `taken_away` in app/show.blood.
    case("remove SOURCE names the note of where its skills are from, also when a folder, or every one, was gone before", mixed == [f"remove acme/kit would take away the link ~/.claude/skills/saw, ~/.agents/skills/saw and {note}. Nothing was changed.", f"Took away the link ~/.claude/skills/saw, ~/.agents/skills/saw and {note}."] and "taken away" not in shown and alone == [f"remove acme/kit would take away {note}. Nothing was changed.", f"Took away {note}."], [mixed, shown, alone])
    home = new("words"); app = home / "app"; app.mkdir(); git(app, "init", "-q"); commit(BASE / "acme/top", {"SKILL.md": text_of("top")})
    no, look, two, far = (do(home, "add", "acme/kit", *x, "--here", at=app) for x in (("hammer",), ("hammer", "--preview"), ("nail", "--preview"), ("lost", "--preview"))); top = do(home, "add", "acme/top", "--preview"); did = do(home, *args_of(top)[0])
    # When these fail: `words_for`.
    case("each command it offers for --here has --here too", [len(args_of(a)) for a in (no, look, two, far)] == [2, 1, 2, 1] and all("--here" in args for a in (no, look, two, far) for args in args_of(a)), [args_of(a) for a in (no, look, two, far)])
    case("what it offers for a skill at the top of a repo adds it", did["undo"] and (home / ".agents/skills/top/SKILL.md").exists(), [args_of(top), did["said"][:300]])


def refused(home, slow):
    clean = BASE / "clean"; said = {args: run(clean, "add", *args) for args in (("https://me:secret@github.com/acme/kit",), ("ssh://me:secret@example.org/kit",), ("acme/kit@-x",), ("https://github.com/acme/kit/tree/-x/a",), ("file:///tmp/kit",), ("git://example.org/kit",), ("http://example.org/kit",), ("https://github.com/acme/kit/issues/3",), ("acme/kit", "hammer"), ("acme/kit", "--pin", "-x"))}
    # When this fails: core/sources/typed.blood, or the first lines of `from_git`.
    case("a login, a pin that begins with -, a file:, git: or http: address, another page, and a source that is new here are refused, each with a reason", [r.returncode for r in said.values()] == [1] * 9 + [2] and [w in r.stderr for w, r in zip(("logins that it has saved", "logins that it has saved", "-x cannot be", "-x cannot be", "Give its path", "and not with git", "With http nobody checks", "no folder and no SKILL.md", "this takes your word that you trust it", "--pin needs PIN"), said.values())] == [True] * 10, said)
    hits = []; key = BASE / "key.pem"
    class Asked(http.server.BaseHTTPRequestHandler):
        def do_GET(self): hits.append(self.path); self.send_error(404)
        def log_message(self, *_): pass
    plain = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Asked)
    class Leads(Asked):
        def do_GET(self): self.send_response(302); self.send_header("Location", f"http://127.0.0.1:{plain.server_port}{self.path}"); self.send_header("Content-Length", "0"); self.end_headers()
    subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(BASE / "cert.pem")], check=True, capture_output=True)
    leads = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Leads); tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(BASE / "cert.pem", key); leads.socket = tls.wrap_socket(leads.socket, server_side=True)
    for server in (plain, leads): threading.Thread(target=server.serve_forever, daemon=True).start()
    sent = ask(clean, f"https://127.0.0.1:{leads.server_port}/kit"); by_https = len(hits); own = ask(clean, f"http://127.0.0.1:{plain.server_port}/kit")
    # When this fails: GIT_ALLOW_PROTOCOL in tools/tools.blood.
    case("a server with https cannot send git on to one with http, and one with http on this Mac is asked", sent["end"] == "Failed" and "http" in sent["said"] and by_https == 0 and len(hits) > 0, [sent["said"], hits, own["said"]]); [s.shutdown() for s in (plain, leads)]
    # When this fails: `asked.words` is read before `asked.wrong`.
    bare = [("add",), ("add", "--json"), ("add", "--preview", "--json")] + [(c["name"],) for c in json.loads(run(home, "help", "--json").stdout)["data"] if c["words"] and not c["words"][0].startswith("[")]; none = {args: run(home, *args) for args in bare}
    case(f"each of {len(none)} commands without the word it needs says that", all(r.returncode == 2 and " needs " in r.stderr + r.stdout for r in none.values()), {args: (r.returncode, r.stderr) for args, r in none.items() if r.returncode != 2})
    tab = ask(clean, "https://github.com/acme/kit/tree/main?key=secret#use", "hammer")
    case("no login is repeated, nor what stands behind ? in a web address", "secret" not in str([(r.stdout, r.stderr) for r in said.values()] + [tab]) and tab["next"][0]["args"] == ["add", "acme/kit", "skills/hammer", "--pin", "main", "--preview"], [said, tab])

    class Locked(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="x"'); self.send_header("Content-Length", "0"); self.end_headers()
        def log_message(self, *_): pass
    locked = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Locked); threading.Thread(target=locked.serve_forever, daemon=True).start()
    commit(BASE / "acme/none", {"README.md": "x\n"}); empty = BASE / "empty"; empty.mkdir(); write(BASE / "fake/xcode-select", "#!/bin/sh\nexit 2\n"); (BASE / "fake/xcode-select").chmod(0o755)
    tries = {"no repo": ("acme/lost",), "no access": (f"http://127.0.0.1:{locked.server_port}/kit",), "no network": ("https://nohost.invalid/kit",), "no pin": ("acme/kit", "--pin", "nobranch"), "short commit": ("acme/kit", "--pin", "3f2c9e1"), "no folder": ("acme/kit/nowhere",), "no skill": ("acme/none",), "no such address": ("https://github.com/acme/lost?tab=a",)}
    why = {k: ask(home, *args) for k, args in tries.items()} | {k: ask(home, "acme/kit", more={"PATH": path}) for k, path in (("no git", str(empty)), ("no tools", f"{BASE}/fake:/usr/bin:/bin"))} | ({"too slow": slow.result()} if slow else {})
    words = {"no repo": "no login that may read it. Nor is there a folder acme/lost", "no access": "no login that may read it", "no network": "Is there a network?", "too slow": "did not answer within 30 seconds", "no pin": "no commit, branch or tag nobranch", "short commit": "all of its 40 signs", "no folder": "no folder nowhere", "no skill": "has no skill", "no such address": "no login that may read it", "no git": "no git on this Mac", "no tools": "no git on this Mac"}
    why["no git to add"] = json.loads(run(clean, "add", "acme/kit", "hammer", "--trust", "--json", more={"PATH": f"{BASE}/fake:/usr/bin:/bin"}).stdout); words["no git to add"] = "no git on this Mac"
    # When this fails: `reason` and `Repo.git` in fetch/fetch.blood, `offers`, or `from_git`.
    case(f"each of {len(why)} ways it can fail is said for itself", all(a["end"] == "Failed" and a["data"] is None and words[k] in a["said"] for k, a in why.items()) and "Nor is" not in why["no such address"]["said"] and all("xcode-select --install" in str(why[k]["next"]) for k in ("no git", "no tools", "no git to add")), {k: a["said"] for k, a in why.items()})
    locked.shutdown(); silent = socket.create_server(("127.0.0.1", 0)); waits = subprocess.Popen([PROGRAM, "add", f"http://127.0.0.1:{silent.getsockname()[1]}/kit", "pdf", "--trust"], cwd=clean, env={"HOME": str(clean), "PATH": PATH, "TMPDIR": str(BASE), **CLEAN}, stderr=subprocess.DEVNULL); silent.accept(); waits.terminate()
    # When this fails: `main` watches for a stop before git is done, and git then does not hear one.
    try: ended = waits.wait(5)
    except subprocess.TimeoutExpired: ended = None
    case("asked to stop while a source does not answer, it ends at once", ended == -15, ended)


def reported():
    """Two real repos served on loopback. Git's trace must show only the allowed fetches."""
    home, trace = BASE / "reported-home", BASE / "reported.trace"
    (home / ".claude").mkdir(parents=True)
    listed, clean = "https://reported-source.example/kit", "acme/clean"
    allow = "--allow-reported-source"
    with (BASE / "gitconfig").open("a") as config:
        config.write(f'[url "git://127.0.0.1:{PORT}/listed/"]\n\tinsteadOf = https://reported-source.example/\n')
    def call(*args):
        trace.write_text("")
        result = run(home, *args, "--json", more={"GIT_TRACE": str(trace)})
        return json.loads(result.stdout), trace.read_text()

    def revision(n):
        commit(BASE / "listed/kit", {f"{name}/SKILL.md": text_of(name, f"Revision {n}.\n") for name in ("atlas", "map")})
        commit(BASE / clean, {"map/SKILL.md": text_of("map", f"Revision {n}.\n")})

    def installed(name):
        return (home / ".agents/skills" / name / "SKILL.md").read_text()

    def snapshot():
        wants = home / ".agents/wants.toml"
        return (all_of(home / ".agents/skills"), all_of(home / ".claude/skills"),
                all_of(home / ".agents/skill-studio-blood/changes"), wants.read_bytes() if wants.exists() else None)

    def refused(*args):
        before = snapshot()
        a, log = call(*args)
        case(f"{' '.join(args[:2])} refuses before Git runs and leaves files and history alone",
             a.get("error") == "reported_source" and a["end"] == "Failed" and not log and listed not in a["said"]
             and a["undo"] is None and snapshot() == before, a)

    revision(0)
    # A failure here means the check in from_git came too late or accepted ordinary trust.
    refused("add", listed, "atlas", "--trust")
    before = snapshot()
    a, log = call("add", listed, "atlas", allow)
    case("allowing the fetch still requires trust to install", a["end"] == "Failed" and listed in log
         and any("--trust" in n["args"] for n in a["next"]) and a["undo"] is None and snapshot() == before, a)
    a, _ = call("add", listed, "atlas", allow, "--trust")
    b, _ = call("add", clean, "map", "--trust")
    case("both skills installed from local Git", a["end"] == b["end"] == "Done", [a, b])
    a, _ = call("look")
    case("the installed copy carries a warning", [p["name"] for p in a["data"]["problems"] if p["kind"] == "reported-source"] == ["atlas"], a)
    revision(1)
    refused("update", "map", "--from", listed, "--trust")
    refused("update", "atlas", "--trust")
    a, log = call("outdated")
    marked = [s for s in a["data"]["sources"] if s.get("reported_source")]
    case("outdated explains the skipped source and only offers the clean update",
         listed not in log and len(marked) == 1 and marked[0]["why"] and marked[0]["newest"] is None
         and [n["args"] for n in a["next"] if n["args"][:1] == ["update"]] == [["update", "map"]], a)
    # A failure here means news_of dropped a neighbour, or skipped after the fetch.
    a, log = call("update", "--all")
    case("bulk update fetched only the clean neighbour and left the reported copy at revision 0",
         a["end"] == "Done" and a["data"].get("skipped_reported") == ["atlas"] and listed not in log and clean in log
         and installed("atlas") == text_of("atlas", "Revision 0.\n") and installed("map") == text_of("map", "Revision 1.\n"), a)
    a, log = call("update", "atlas", allow)
    case("explicit permission updates the reported copy to revision 1", a["end"] == "Done" and listed in log and installed("atlas") == text_of("atlas", "Revision 1.\n"), a)
    reported_plugin()


def reported_plugin():
    """The marketplace and the plugin it offers can be two different repos."""
    home = BASE / "plugin-home"
    root, market = home / ".claude/plugins", home / "shop"
    plugin = root / "cache/shop/tools/1"
    listed = "https://reported-source.example/repo"
    write(plugin / "skills/drill/SKILL.md", text_of("drill"))
    write(root / "installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [
        {"scope": "user", "installPath": str(plugin), "version": "1"}]}}))

    def marketplace(url):
        write(root / "known_marketplaces.json", json.dumps({"shop": {"source": {"source": "git", "url": url}, "installLocation": str(market)}}))

    def catalog(url):
        return json.dumps({"name": "shop", "plugins": [{"name": "tools", "source": {"source": "url", "url": url}}]})

    # Record exactly which actions the CLI starts. Refresh only replaces the local catalog.
    current = market / ".claude-plugin/marketplace.json"
    current_catalog = catalog("https://clean.example/tools")
    write(current, current_catalog)
    write(home / "next.json", catalog(listed))
    write(home / "bin/claude", """#!/bin/sh
echo "$@" >> "$HOME/actions"
if [ "$2" = marketplace ]; then cp "$HOME/next.json" "$HOME/shop/.claude-plugin/marketplace.json"; fi
echo '{"outcome":"ok"}'
""")
    (home / "bin/claude").chmod(0o755)
    def update(*args):
        return json.loads(run(home, "update", "tools@shop", "--json", *args, more={"PATH": f"{home}/bin:/usr/bin:/bin"}).stdout)

    marketplace(listed)
    warning = json.loads(run(home, "list", "--problems", "--json").stdout)["data"]["skills"]
    denied = [update("--preview"), update()]
    case("a reported marketplace marks the external plugin and blocks even a refresh",
         [s["name"] for s in warning if s["record"].get("reported_source")] == ["tools:drill"]
         and all(a.get("error") == "reported_source" and a["undo"] is None for a in denied)
         and not (home / "actions").exists(), [warning, denied])
    (home / "actions").unlink(missing_ok=True)
    write(current, current_catalog)
    marketplace("https://clean.example/shop")
    before = all_of(plugin)
    a = update()
    actions = (home / "actions").read_text().splitlines() if (home / "actions").exists() else []
    case("a newly reported plugin source stops the update after the marketplace refresh",
         a.get("error") == "reported_source" and a["undo"] is None and all_of(plugin) == before
         and len(actions) == 1 and actions[0].startswith("plugin marketplace update "), [a, actions])


def updated():
    """`update`: from the first commit of a repo to its newest, with what a person chose, edited and pinned on the way. Each case has a home of its own."""
    shelf = BASE / "acme/shelf"; ask_line = "disable-model-invocation: true\n"; hides = "import zlib\nexec(zlib.decompress(DATA))\n"
    def skill(name, more=""): return text_of(name, more).replace("---\nUse", f"{ask_line}---\nUse") if name == "vise" and not more else text_of(name, more)
    first = commit(shelf, {f"skills/{n}/SKILL.md": skill(n) for n in ("saw", "plane", "vise", "drill", "hinge", "hook", "jig")} | {"skills/saw/old.txt": "x\n", "skills/saw/run.sh": "ls\n", "skills/jig/parts/bolt/SKILL.md": text_of("bolt")}); git(shelf, "tag", "v1")
    commit(BASE / "acme/away", {"skills/lamp/SKILL.md": text_of("lamp")}); names = ("saw", "plane", "vise", "drill", "hinge", "hook", "jig")
    def new(name, *skills): home = BASE / "updated" / name; (home / ".claude").mkdir(parents=True); (home / ".codex").mkdir(); [do(home, "add", "acme/shelf", n, "--trust") for n in skills]; return home
    def start(home, *args, at=None, **more): return subprocess.run([PROGRAM, *args], cwd=at or home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"} | more, capture_output=True, text=True, timeout=300)
    def do(home, *args, **more): return json.loads(start(home, *args, "--json", **more).stdout)
    def now(home): return {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p}
    def tree(at, name): return git(shelf, "rev-parse", f"{at}:skills/{name}")
    def hashes(home): return {k["path"].rpartition("/")[2]: k["hash"] for k in do(home, "hashes")["data"]}
    def stands(home, *more, at=None): return {k["name"]: {e["agent"]: e["state"] for e in k["each"]} for k in do(home, "list", *more, at=at)["data"]["skills"]}
    def wants(home): return (home / ".agents/wants.toml").read_text()
    def args_of(a): return [n["args"] for n in a["next"]]
    plain, chosen, mixed, pinned, silent = new("plain", "saw"), new("chosen", "saw", "plane", "vise"), new("mixed", *names), new("pinned"), new("silent", "saw")
    do(mixed, "add", "acme/away", "lamp", "--trust"); do(pinned, "add", "acme/shelf", "saw", "--pin", "v1", "--trust"); branch, branched = git(shelf, "branch", "--show-current"), new("branched"); do(branched, "add", "acme/shelf", "saw", "--pin", branch, "--trust"); app = chosen / "app"; app.mkdir(); git(app, "init", "-q")
    for args in (("saw", "ask"), ("plane", "off", "--agent", "codex"), ("vise", "ask")): do(chosen, "set", *args)
    do(chosen, "set", "plane", "off", "--agent", "claude", "--here", at=app); do(chosen, "add", "acme/shelf", "drill", "--here", at=app); do(chosen, "set", "drill", "off", "--here", at=app)
    write(mixed / ".agents/skills/drill/SKILL.md", text_of("drill", "Mine.\n")); (mixed / ".claude/skills/hinge").unlink(); shutil.rmtree(mixed / ".agents/skills/hinge"); write(mixed / ".agents/skills/shed/SKILL.md", text_of("shed") + "\nUse the `bolt` skill.\n"); (BASE / "acme/away").rename(BASE / "acme/gone")
    for x in ("hinge", "saw/old.txt", "jig/parts"): git(shelf, "rm", "-rq", f"skills/{x}")
    last = commit(shelf, {f"skills/{n}/SKILL.md": skill(n, "Newer.\n") for n in names if n != "hinge"} | {"skills/saw/new.txt": "y\n", "skills/hook/run.py": hides, "skills/jig/more/clip/SKILL.md": text_of("clip")}); git(shelf, "tag", "v2")

    was = now(plain); look = do(plain, "update", "saw", "--preview"); text = start(plain, "update", "saw", "--preview").stdout; held = now(plain) == was; news = do(plain, "outdated"); other = do(plain, "add", "acme/shelf", "saw"); a = do(plain, "update", "saw"); after = now(plain)
    # When these fail: `news_of` or `update` in app/update.blood.
    case("the preview says from which commit to which and names each file, and changes nothing", held and look["end"] == "Done" and [(u["name"], u["from"], u["to"], [(f["path"], f["state"]) for f in u["files"]]) for u in look["data"]["updates"]] == [("saw", first, last, [("SKILL.md", "changed"), ("new.txt", "added"), ("old.txt", "removed")])] and all(x in text for x in (f"from commit {first[:7]} to {last[:7]}", "+ Newer.", "new.txt", "old.txt")), [look, text])
    case("update brings the skill to the newest commit, with the files of the repo, and the link and the choices file say so", a["end"] == "Done" and hashes(plain)["saw"] == tree(last, "saw") and (plain / ".claude/skills/saw").is_symlink() and f'at = "{last}"' in wants(plain) and first not in wants(plain) and {p for p in {**was, **after} if was.get(p) != after.get(p)} == {".agents/wants.toml", *(f".agents/skills/saw/{f}" for f in ("SKILL.md", "new.txt", "old.txt"))}, [a, wants(plain)])
    case("outdated and add of the newest commit name that command", ["update", "saw"] in args_of(news) and args_of(other) == [["update", "saw"]], [args_of(news), other])
    back = do(plain, "undo"); undone = now(plain) == was; again = do(plain, "redo", PATH=f"{BASE}/empty"); same = do(plain, "update", "saw", "--trust")
    case("one undo brings back every byte, redo needs no git, and then there is nothing newer", undone and again["end"] == "Done" and now(plain) == after and same["end"] == "Done" and same["undo"] is None and "Nothing to change" in same["said"], [back, again, same["said"]])

    was = stands(chosen), stands(chosen, at=app); before = now(chosen); a = do(chosen, "update", "--all"); b = do(chosen, "update", "drill", "--here", at=app); has = stands(chosen), stands(chosen, at=app); unmet = do(chosen, "apply", "--preview")
    # When this fails: `kept_in`, or where `update` asks `wanted`. The author of vise asked for `ask` until this version.
    case("only when asked, off for one agent and off in one repo hold, also where the author changed that, and apply has nothing to do", (a["end"], b["end"]) == ("Done", "Done") and has == was and was[0]["vise"]["claude"] == "ask" and unmet["data"]["skills"] == [] and "already matches" in unmet["said"] and "Newer." in (chosen / ".agents/skills/vise/SKILL.md").read_text() and "Newer." in (app / ".agents/skills/drill/SKILL.md").read_text(), [a, b, was, has, unmet["said"]])
    do(chosen, "undo"); do(chosen, "undo"); case("and undo of both brings back every byte", now(chosen) == before, {p for p in {**before, **now(chosen)} if before.get(p) != now(chosen).get(p)})

    was = now(mixed); look = do(mixed, "update", "--all", "--preview"); a = do(mixed, "update", "--all"); why = {k: next((l["why"] for l in (a["data"] or {"left": []})["left"] if k in l["why"]), "") for k in ("drill", "hinge", "hook", "lamp")}
    # When this fails: `may`, or `news_of`.
    case("one edited, one gone from here, one that hides code only now and one whose source is gone are named, and stop none of the others", a["end"] == "Partial" and [u["name"] for u in a["data"]["updates"]] == ["jig", "plane", "saw", "vise"] and all(w in why[k] for k, w in (("drill", "SKILL.md, line 6 here and line 6 in the new version"), ("hinge", "folder is gone"), ("hook", "hook, run.py, line 2"), ("lamp", "no git repo at its address"))) and all(now(mixed)[f".agents/skills/{n}/SKILL.md"] == was[f".agents/skills/{n}/SKILL.md"] for n in ("drill", "hook", "lamp")) and ["update", "hook", "--trust"] in args_of(a), [why, a])
    case("it says which skills inside another came and went, and who still needs one that went", all(w in x["said"] for x in (look, a) for w in ("clip", "bolt", "shed (")), [look["said"], a["said"]])
    no = do(mixed, "update", "drill"); trusted = do(mixed, "update", "hook", "--trust")
    case("asked for by name, an edited one is a failure, and --trust brings the one that hides code", (no["end"], trusted["end"]) == ("Failed", "Done") and hashes(mixed)["hook"] == tree(last, "hook"), [no, trusted])

    was = now(pinned); stays = do(pinned, "update", "saw"); quiet = do(pinned, "update", "--all"); held = now(pinned) == was; news = do(pinned, "outdated"); moved = do(pinned, "update", "saw", "--pin", "v2"); at_two = wants(pinned); on = do(pinned, "update", "saw", "--newest"); at_none = wants(pinned); lost = do(pinned, "update", "saw", "--pin", "v9")
    # When this fails: `Named` in fetch/fetch.blood, or `may`.
    case("a tag stays until --pin names another or --newest none, and every answer says how", held and (stays["end"], quiet["end"], moved["end"], on["end"], lost["end"]) == ("Failed", "Done", "Done", "Done", "Failed") and "v1" in stays["said"] and args_of(stays)[0] == ["update", "saw", "--newest"] and ["update", "saw", "--pin", "v2"] in args_of(news) and 'pin = "v2"' in at_two and "pin" not in at_none and hashes(pinned)["saw"] == tree(last, "saw") and "no commit, branch or tag v9" in lost["said"], [stays, quiet, args_of(news), moved, on, lost])

    a = do(branched, "update", "saw")
    case("a skill pinned to a branch goes to the newest commit of it and keeps the pin", a["end"] == "Done" and [(u["from"], u["to"], u["pin"]) for u in a["data"]["updates"]] == [(first, last, branch)] and f'pin = "{branch}"' in wants(branched) and f'at = "{last}"' in wants(branched), [a, wants(branched)])

    server = socket.create_server(("127.0.0.1", 0)); server.settimeout(20); file = silent / ".agents/wants.toml"; file.write_text(wants(silent).replace('"acme/shelf"', f'"http://127.0.0.1:{server.getsockname()[1]}/kit"')); was = now(silent); waits = subprocess.Popen([PROGRAM, "update", "saw"], cwd=silent, env={"HOME": str(silent), "PATH": PATH, "TMPDIR": str(BASE), **CLEAN}, stderr=subprocess.DEVNULL)
    # When this fails: `main` watches for a stop before git is done.
    try: server.accept(); waits.send_signal(2); ended = waits.wait(5)
    except (TimeoutError, subprocess.TimeoutExpired): ended = waits.kill()
    case("Ctrl-C while a source does not answer ends it at once and changes nothing", ended == -2 and now(silent) == was, ended)


def left_alone():
    """`update`: what a person did by hand in a skill or chose for it is never lost, and what they are told to do then works."""
    rack = BASE / "acme/rack"; hers = "user-invocable: false\n"; asks = "disable-model-invocation: true\n"; hand, wards, moved = ("mark", "word", "tie", "bits", "nest"), "ward", "clamp"; names = (*hand, wards, moved, "turn", "still", "bundle", "bundle/leaf")
    def page(name, line="", more=""): return text_of(name.rpartition("/")[2], more).replace("---\nUse", f"{line}---\nUse")
    commit(rack, {f"skills/{n}/SKILL.md": page(n, {wards: asks, "word": "user-invocable: no\n"}.get(n, "")) for n in names} | {"skills/bits/run.sh": "ls\n"}); (rack / "skills/tie/current").symlink_to("SKILL.md"); first = commit(rack, {"README.md": "Rack\n"}); git(rack, "tag", "stable")
    def start(home, *args): return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300)
    def do(home, *args): return json.loads(start(home, *args, "--json").stdout)
    def new(name, *skills): home = BASE / "left" / name; (home / ".claude").mkdir(parents=True); (home / ".codex").mkdir(); [do(home, "add", "acme/rack", n, "--trust") for n in skills]; return home
    def held(home): return {p: x for p, x in all_of(home / ".agents/skills").items()}
    def why(a): return [l["why"] for l in (a["data"] or {"left": []})["left"]]
    def stands(home, name): return {e["agent"]: e["state"] for k in do(home, "list")["data"]["skills"] if k["name"] == name for e in k["each"]}
    edited, chose, away, many = new("edited", *hand, "bundle"), new("chose", wards, moved), new("away", moved), new("many", *hand, wards, moved, "turn"); do(many, "add", "acme/rack", "still", "--pin", "stable", "--trust"); at = edited / ".agents/skills"
    write(at / "mark/SKILL.md", page("mark", hers)); (at / "tie/current").unlink(); write(at / "tie/current", "my only copy\n"); (at / "bits/run.sh").chmod(0o755); git(at / "nest", "init", "-q"); do(edited, "set", "leaf", "ask"); do(edited, "set", "word", "ask"); page_here = at / "word/SKILL.md"; page_here.write_text(page_here.read_text().replace("user-invocable: true", "user-invocable: false")); do(chose, "set", wards, "ask", "--agent", "claude")
    last = commit(rack, {f"skills/{n}/SKILL.md": page(n, {wards: hers, "turn": asks}.get(n, ""), "Newer.\n") for n in names if n != "still"})

    def folders_of(all): return {p: x for p, x in all.items() if p.split("/")[0] in ("word", "nest")}
    was = held(edited); a = do(edited, "update", "--all"); now = held(edited)
    # When this fails: `changes` or `is_set` in fetch/compare.blood.
    case("a line about who starts it, another word below our mark, a file for a link, a file that may run now and a checkout are edits, and stay. A checkout and lines that the new version changed too keep the skill as it is", a["end"] == "Partial" and {u["name"]: u["kept"] for u in a["data"]["updates"] if "kept" in u} == {"mark": ["SKILL.md"], "tie": ["current"], "bits": ["run.sh"]} and [w.split(" ")[0] for w in why(a)] == ["nest", "word"] and "has a git repo of its own" in why(a)[0] and hers in (at / "mark/SKILL.md").read_text() and all(now[f"{n}/SKILL.md"] != was[f"{n}/SKILL.md"] for n in ("mark", "tie", "bits")) and all(now[p] == was[p] for p in ("tie/current", "bits/run.sh")) and folders_of(now) == folders_of(was), [a["said"], a["data"]])
    # When this fails: `settable`, or `kept_in`.
    case("a skill inside another holds what was chosen for it, and that is no edit", [u["name"] for u in (a["data"] or {"updates": []}).get("updates", []) if "kept" not in u] == ["bundle"] and stands(edited, "leaf")["codex"] == "ask" and "Newer." in (at / "bundle/leaf/SKILL.md").read_text(), a["said"])
    a = do(chose, "update", "--all"); text = (chose / ".agents/skills/ward/SKILL.md").read_text()
    # When this fails: `unheld_by`.
    case("a skill whose new version cannot hold what was chosen is left alone and named, and the others are not", a["end"] == "Partial" and any(w.startswith("ward was left alone, because its new version cannot hold what you chose for it. ") for w in why(a)) and "Newer." not in text and stands(chose, wards)["claude"] == "ask" and [u["name"] for u in a["data"]["updates"]] == [moved], a)
    before = held(away); do(away, "update", moved); place = away / ".agents/skills" / moved; page_here = place / "SKILL.md"; page_here.write_text(page_here.read_text() + "Mine.\n"); no = do(away, "undo"); place.rename(away / "mine"); back = do(away, "undo"); again = held(away) == before; redo = do(away, "redo"); still = held(away) == before; anew = do(away, "update", moved)
    # When this fails: `planned` in change/change.blood, for a `Put` with nothing at its place.
    case("undo after the edited folder was moved away, as it says, brings the old version back, and then update the new one", no["end"] == "Failed" and "Move it to another place" in no["said"] and back["end"] == "Done" and again and redo["end"] == "Failed" and still and anew["end"] == "Done" and "Mine." in (away / "mine/SKILL.md").read_text(), [no, back, redo, anew])
    text = start(many, "update", "turn", "--preview").stdout; of = do(many, "outdated", "acme/rack"); pin = do(many, "update", "still"); a = do(many, "update", "acme/rack"); turned = {t["agent"]: (t["was"], t["now"]) for u in (a["data"] or {"updates": []}).get("updates", []) if u["name"] == "turn" for t in u.get("turned", [])}
    # When this fails: `stand_in` and where `update` calls it.
    case("an agent that stands to a skill otherwise after an update is named with what was and what is, also in the preview", "Claude Code: automatic before, only when asked after it, since the new version of turn says so" in text and "Claude Code: automatic before, only when asked now, since the new version of turn says so" in a["said"] and turned["claude"] == ("auto", "ask"), [text, a["said"], turned])
    # When this fails: `can_update` in app/outdated.blood, or `May.Newest`.
    case("outdated of one source offers to update that source, and a pinned skill with nothing newer names its pin and the way out", ["update", "acme/rack"] in [n["args"] for n in of["next"]] and not any("--all" in n["args"] for n in of["next"]) and pin["end"] == "Done" and "stable" in pin["said"] and ["update", "still", "--newest"] in [n["args"] for n in pin["next"]], [of["next"], pin])


def choices_hold():
    """`update` and a saved choice about a skill inside the updated one, or for one repo alone: it holds after the update too, or that skill is not updated."""
    keep = BASE / "acme/keep"; says = "policy:\n  allow_implicit_invocation: {}\n"; hers = text_of("guard").replace("---\nUse", "user-invocable: false\n---\nUse")
    asks = text_of("gate").replace("---\nUse", "disable-model-invocation: true\n---\nUse")
    commit(keep, {f"skills/{n}/{f}": text for n in ("east", "west") for f, text in (("SKILL.md", text_of(n)), ("child/SKILL.md", text_of("child")), ("child/agents/openai.yaml", says.format("false")))} | {"skills/gate/SKILL.md": asks, "skills/guard/SKILL.md": text_of("guard"), "skills/bundle/SKILL.md": text_of("bundle"), "skills/bundle/leaf/SKILL.md": text_of("leaf"), "skills/bundle/leaf/agents/openai.yaml": says.format("false")}); git(keep, "tag", "stable")
    last = commit(keep, {"skills/east/child/agents/openai.yaml": says.format("true"), "skills/west/child/agents/openai.yaml": "{policy: {allow_implicit_invocation: true}}\n", "skills/gate/SKILL.md": text_of("gate"), "skills/guard/SKILL.md": hers, "skills/bundle/SKILL.md": text_of("bundle", "Newer.\n"), "skills/bundle/leaf/agents/openai.yaml": says.format("true")})
    def do(home, *args, at=None): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=at or home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300).stdout)
    def stands(home, name, agent, at=None): return next((e["state"] for k in do(home, "list", at=at)["data"]["skills"] if k["name"] == name for e in k["each"] if e["agent"] == agent), None)
    def new(name): home = BASE / "hold" / name; (home / ".claude").mkdir(parents=True); (home / ".codex").mkdir(); (home / "p").mkdir(); git(home / "p", "init", "-q"); return home
    def turned(a): return [(t.get("name"), t["agent"], t["was"], t["now"]) for u in (a["data"] or {"updates": []})["updates"] for t in u["turned"]]

    free, chose = new("free"), new("chose"); [do(h, "add", "acme/keep", "bundle", "--pin", "stable", "--trust") for h in (free, chose)]; do(chose, "set", "leaf", "ask", "--agent", "codex")
    look, a, b = do(chose, "update", "bundle", "--newest", "--preview"), do(chose, "update", "bundle", "--newest"), do(free, "update", "bundle", "--newest")
    # When this fails: `chosen_in` in app/update.blood, or for the last part where `update` calls `stand_in`.
    case("a saved choice for a skill inside the updated one holds, and without one the answer names that skill", a["end"] == "Done" and turned(look) == turned(a) == [] and stands(chose, "leaf", "codex") == "ask" and last in (chose / ".agents/wants.toml").read_text() and turned(b) == [("leaf", "codex", "ask", "auto")] and "Codex: only when asked before, automatic now, since the new version of leaf in bundle says so" in b["said"], [look, a, b])
    for what, here in (("a repo's own skill", ["--here"]), ("a skill for every folder", [])):
        home = new("own" if here else "all"); p = home / "p"; do(home, "add", "acme/keep", "guard", "--pin", "stable", "--trust", *here, at=p); do(home, "set", "guard", "ask", "--agent", "claude", "--here", at=p); had = stands(home, "guard", "claude", p); was = all_of(home / ".agents"), all_of(p); a = do(home, "update", "guard", "--newest", *here, at=p)
        # When this fails: `chosen_in`, or `unheld_by`.
        case(f"{what} whose new version cannot hold the choice for one repo is left alone, and the skill, the agent and the repo are named", had == "ask" and a["end"] == "Failed" and all(w in a["said"] for w in ("guard was left alone", "Claude Code in ~/p", "guard would be off")) and stands(home, "guard", "claude", p) == "ask" and [{k: v for k, v in x.items() if "skill-studio-blood" not in k} for x in (all_of(home / ".agents"), all_of(p))] == [{k: v for k, v in x.items() if "skill-studio-blood" not in k} for x in was], [had, a])
    home = new("two"); p = home / "p"; do(home, "add", "acme/keep", "guard", "--pin", "stable", "--trust"); do(home, "set", "guard", "ask", "--agent", "claude", "--here", at=p); write(p / ".claude/skills/guard/SKILL.md", text_of("guard", "Ours.\n")); at = lambda: {k["folder"]: e["state"] for k in do(home, "list", at=p)["data"]["skills"] for e in k["each"] if k["name"] == "guard" and e["agent"] == "claude"}; had = at(); a = do(home, "update", "guard", "--newest")
    # When this fails: `chosen_from` asks only the repo's own copies.
    case("a choice for one repo holds for the copy that the agent loads there, also when the repo has one of its own", had.get("~/.agents/skills/guard") == "ask" and a["end"] == "Failed" and "Claude Code in ~/p" in a["said"] and at() == had, [had, at(), a])
    home = BASE / "hold/pair"; (home / ".claude").mkdir(parents=True); [do(home, "add", "acme/keep", n, "--pin", "stable", "--trust") for n in ("east", "west")]; (home / ".codex").mkdir(); do(home, "set", "child", "ask", "--agent", "codex"); a = do(home, "update", "east", "west", "--newest"); d = a["data"] or {"updates": [], "left": []}
    # When this fails: `unheld_by` pairs a skill in one folder with that of the same name in another.
    case("of two skills with one of the same name inside, only the one that cannot hold the choice for it is left alone", a["end"] == "Partial" and [u["name"] for u in d["updates"]] == ["east"] and [l["id"].rpartition("/")[2] for l in d["left"]] == ["west"], a)
    home = new("lost"); p = home / "p"; file = p / ".claude/settings.local.json"; do(home, "add", "acme/keep", "gate", "--pin", "stable", "--trust"); do(home, "set", "gate", "ask", "--agent", "claude", "--here", at=p)
    file.write_text("{}")
    git(p, "add", ".claude/settings.local.json")
    file.unlink()
    preview, no = [do(home, "update", "gate", "--newest", *more) for more in (["--preview"], [])]
    held = not file.exists() and last not in (home / ".agents/wants.toml").read_text()
    yes = do(home, *no["next"][0]["args"])
    # When this fails: settings reapplied by `update` outside the skill.
    case("update names a tracked setting and waits before changing the skill or restoring the setting",
         held and no.get("error") == "shared_settings" and yes["end"] == "Done" and last in (home / ".agents/wants.toml").read_text()
         and all(a.get("shared_settings") == [{"path": str(file), "tracked": True}] for a in (preview, no, yes))
         and all("~/p/.claude/settings.local.json" in a["said"] and "skillOverrides.gate" in a["said"] for a in (preview, yes))
         and stands(home, "gate", "claude", p) == "ask" and file.is_file(), [preview, no, yes])


def whoever_counts():
    """`update` beside an agent that is hidden, and of a skill that no agent loads."""
    pack = BASE / "acme/pack"; first = commit(pack, {f"skills/{n}/SKILL.md": text_of(n) for n in ("lens", "wick", "burr")} | {"skills/lens/leaf/SKILL.md": text_of("leaf")})
    def do(home, *args): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300).stdout)
    def new(name, *agents): home = BASE / "counts" / name; [(home / a).mkdir(parents=True) for a in agents]; do(home, "add", "acme/pack", name, "--trust"); return home
    def stands(home, name): return {e["agent"]: e["state"] for k in do(home, "list")["data"]["skills"] if k["name"] == name for e in k["each"]}
    lens, wick = new("lens", ".claude", ".codex", ".config/opencode"), new("wick", ".claude"); (wick / ".claude/skills/wick").unlink(); burr = new("burr", ".claude", ".pi/agent"); do(burr, "agents", "hide", "pi")
    do(lens, "set", "lens", "ask"); do(lens, "set", "leaf", "ask"); inner = ".agents/skills/lens/leaf"; both = lambda: [stands(lens, n) for n in ("lens", "leaf")]; chose = both(); do(lens, "agents", "hide", "codex", "claude"); last = commit(pack, {f"skills/{n}/SKILL.md": text_of(n, "Newer.\n") for n in ("lens", "wick")} | {"skills/lens/leaf/SKILL.md": text_of("leaf", "Newer.\n"), "skills/burr/SKILL.md": text_of("burr").replace("About", "Use when:"), "skills/lens/agents/openai.yaml": "interface:\n  display_name: Lens\n"})
    plan, a = do(lens, "update", "lens", "--preview"), do(lens, "update", "lens"); own = [(lens / at / "SKILL.md").read_text() for at in (".agents/skills/lens", inner)]; do(lens, "agents", "show", "codex", "claude")
    # When this fails: `kept_in`, which goes by the files and not by the agents, or `also_hidden` in the preview.
    case("what was chosen for an agent holds in the new version also while it is hidden, also for a skill inside it, and the answer and the preview name it", a["end"] == "Done" and all("Newer." in x for x in own) and all(x["codex"] == "ask" for x in chose) and chose[0]["claude"] == "ask" and both() == chose and all("Claude Code and Codex, which are hidden" in x["said"] for x in (plan, a)) and [x["id"] for x in a["data"]["agents"]] == ["opencode"], [chose, both(), plan, a])
    both = [do(burr, "update", "burr", *more) for more in (["--preview"], [])]
    # When this fails: `unseen` in `read_new`.
    case("a new version that a hidden agent would not load any more is not put in place", all(x["end"] == "Failed" and "would not be loaded by pi, which is hidden" in x["said"] for x in both), both)
    news, a = do(wick, "outdated"), do(wick, "update", "wick"); has = (wick / ".agents/skills/wick/SKILL.md").read_text(); back = do(wick, "undo")
    # When this fails: `sources.places_at`, or what `update` takes from the look `a`.
    case("a skill that no agent here loads is in outdated, and is updated and taken back as any other", ["update", "wick"] in [n["args"] for n in news["next"]] and a["end"] == "Done" and [(u["from"], u["to"]) for u in a["data"]["updates"]] == [(first, last)] and "Newer." in has and back["end"] == "Done" and "Newer." not in (wick / ".agents/skills/wick/SKILL.md").read_text(), [news, a, back])


# Prints the name in the header of each file given to it, as Ruby's own reader of YAML has it.
RUBY = "require 'json'; puts ARGV.map { |f| h = (YAML.safe_load(File.read(f)[/\\A---\\s*\\n(.*?)^---/m, 1].to_s) rescue nil); h.is_a?(Hash) ? h['name'] : nil }.to_json"


def moved():
    """`update NAME --from SOURCE`: a skill that came from one repo comes from a fork of it from then on."""
    old = BASE / "acme/desk"; fork = BASE / "me/desk"; fork.parent.mkdir(exist_ok=True); names = ("nib", "ink", "cork", "cap", "pen"); first = commit(old, {f"skills/{n}/SKILL.md": text_of(n) for n in names})
    git(BASE, "clone", "-q", str(old), str(fork)); git(fork, "config", "uploadpack.allowFilter", "true"); git(fork, "rm", "-rq", "skills/cap"); last = commit(fork, {"skills/nib/SKILL.md": text_of("nib", "The fork.\n"), "skills/nib/more.txt": "x\n", "skills/ink/SKILL.md": text_of("ink", "Mine.\n"), "skills/cork/SKILL.md": text_of("cork", "The fork.\n"), "tools/pen/SKILL.md": text_of("pen", "The other.\n")})
    home, late = BASE / "moved", BASE / "late"
    def do(home, *args): return json.loads(run(home, *args, "--json", more={"SKILL_STUDIO_TRASH": "/usr/bin/false"}).stdout)
    def now(home): return {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p}
    def line(name): return next(l for l in (home / ".agents/wants.toml").read_text().splitlines() if l.startswith(f"{name} = "))
    def args_of(a): return [n["args"] for n in a["next"]]
    for at in (home, late): (at / ".claude").mkdir(parents=True); [do(at, "add", "acme/desk", n, "--trust") for n in (names if at == home else ("nib",))]
    do(home, "set", "nib", "ask"); write(home / ".agents/skills/ink/SKILL.md", text_of("ink", "Mine.\n")); write(home / ".agents/skills/cork/SKILL.md", text_of("cork", "Mine.\n")); was = now(home)

    no = do(home, "update", "nib", "--from", "me/desk"); ink = do(home, "update", "ink", "--from", "me/desk"); look = do(home, "update", "nib", "--from", "me/desk", "--preview"); held = now(home) == was
    # When this fails: the trust of `read_new` in app/update.blood.
    case("--from asks for --trust when no skill here is from that source yet, also when no file would change, and its command names the source", held and [x["end"] for x in (no, ink, look)] == ["Failed", "Failed", "Done"] and args_of(no) == [["update", "nib", "--from", "me/desk", x] for x in ("--preview", "--trust")] and "No skill from me/desk is on this Mac yet" in ink["said"] and args_of(look)[0] == args_of(no)[1], [no, ink, look])
    a = do(home, *args_of(no)[1]); after = now(home); news = [[(u["name"], u["before"], u["from"], u["to"], [(f["path"], f["state"]) for f in u["files"]]) for u in x["data"]["updates"]] for x in (look, a)]
    # When this fails: `led_to` or `new_source` in app/update.blood, or `studio_moves`.
    case("it brings the skill of the new source, the preview said the same, what the person chose holds, and the record names the new source and the one before", a["end"] == "Done" and news[0] == news[1] == [("nib", "acme/desk", first, last, [("SKILL.md", "changed"), ("more.txt", "added")])] and f"nib, from acme/desk at commit {first[:7]} to commit {last[:7]} of me/desk" in a["said"] and "The fork." in after[".agents/skills/nib/SKILL.md"][1].decode() and all(x in line("nib") for x in ('from = "me/desk"', 'path = "skills/nib"', f'at = "{last}"', 'before = "acme/desk"', 'claude-code = "ask"' if "claude-code" in line("nib") else 'all = "ask"')) and {e["agent"]: e["state"] for k in do(home, "list")["data"]["skills"] if k["name"] == "nib" for e in k["each"]}["claude"] == "ask", [news, a["said"], line("nib")])
    back = do(home, "undo"); undone = now(home) == was; again = do(home, "redo"); case("one undo brings back every byte, the record too, and redo the move", undone and back["end"] == again["end"] == "Done" and now(home) == after, [back, again])
    shown = do(home, "show", "me/desk"); then = do(home, *args_of(shown)[0]) if shown["next"] else {}
    # When this fails: `show_source` in app/sources.blood.
    case("show of the new source says where the skill came from before, and its command shows how the one there differs", "from acme/desk before" in shown["said"] and [f["path"] for u in then["data"]["updates"] for f in u["files"]] == ["SKILL.md", "more.txt"] and now(home) == after, [shown, then])

    was = now(home); ink = do(home, "update", "ink", "--from", "me/desk"); has = now(home); cork = do(home, "update", "cork", "--from", "me/desk", "--trust")
    # When this fails: `led_to`, which asks the new source whether the files here are its own.
    case("an edited skill goes when the edit is in the new source, and then only the record changes, and one with another edit stays, with the commands to have it anew that keep the word of trust", ink["end"] == "Done" and 'from = "me/desk"' in line("ink") and {p for p in has if has[p] != was.get(p)} == {".agents/wants.toml"} and cork["end"] == "Failed" and "you edited it here" in cork["said"] and any(n["args"][0] == "add" and "--trust" in n["args"] for n in cork["next"]) and now(home) == has, [ink, cork])
    cap, pen, there = (do(home, "update", *x) for x in (("cap", "--from", "me/desk"), ("pen", "--from", "me/desk"), ("nib", "--from", "me/desk"))); held = now(home) == has; one = do(home, *args_of(pen)[1]); wrong_use = [run(home, "update", *x, "--from", "me/desk").returncode for x in (("nib", "cap"), ("--all",))]
    # When this fails: `new_source`, or `read_words`.
    case("a skill the new source does not have is refused, of two with its name the answer has the command for each, one that is from there already says so, and so do several names", held and [x["end"] for x in (cap, pen, there, one)] == ["Failed", "Failed", "Failed", "Done"] and "me/desk has no skill called cap" in cap["said"] and args_of(pen) == [["update", "pen", "--from", f"me/desk/{x}/pen"] for x in ("skills", "tools")] and 'path = "tools/pen"' in line("pen") and "is from me/desk already" in there["said"] and args_of(there) == [["update", "nib"]] and wrong_use == [2, 2], [cap, pen, there, one, wrong_use])

    git(fork, "tag", "v1"); tagged = git(fork, "rev-parse", "v1"); commit(fork, {"skills/pen/SKILL.md": text_of("pen", "Later.\n")}); app = late / "app"; app.mkdir(); git(app, "init", "-q"); do(late, "add", "acme/desk", "cork", "--here", "--trust", "--repo", str(app))
    pen = do(home, "update", "pen", "--from", "https://github.com/me/desk/tree/v1", "--trust", "--preview"); cork = do(late, "update", "cork", "--from", "me/desk@v1", "--preview", "--repo", str(app)); offers = args_of(pen); there = do(home, *offers[0])
    # When this fails: `again_for`, by which every offer is spelled.
    case("a command that it offers has the source, the pin and all else that was asked", offers == [["update", "pen", "--from", f"me/desk/{x}/pen", "--pin", "v1", "--trust", "--preview"] for x in ("skills", "tools")] and there["end"] == "Done" and [(u["to"], u["pin"]) for u in there["data"]["updates"]] == [(tagged, "v1")] and args_of(cork) == [["update", "cork", "--from", "me/desk@v1", "--here", "--preview"]], [pen, there, cork])

    old.rename(BASE / "acme/no-desk"); a = do(late, "update", "nib", "--from", "me/desk", "--trust")
    # When this fails: `led_to`, which then asks the fork for the installed commit.
    case("a skill whose old repo is gone moves to a fork that still has the installed commit", a["end"] == "Done" and "The fork." in (late / ".agents/skills/nib/SKILL.md").read_text(), a)
    # `me/apart` shares no commit with the old repo. Its nib is the one that the person wrote into the folder here, and its cork says more than the one here.
    asks = "disable-model-invocation: true\n---\nUse"; mine = text_of("nib", "Mine.\n"); commit(BASE / "me/apart", {"skills/nib/SKILL.md": mine, "skills/cork/SKILL.md": text_of("cork").replace("---\nUse", asks)}); (BASE / "acme/no-desk").rename(old); apart = BASE / "apart"; (apart / ".claude").mkdir(parents=True); [do(apart, "add", "acme/desk", n, "--trust") for n in ("nib", "cork", "cap")]; do(apart, "set", "nib", "ask"); file = apart / ".agents/skills/nib/SKILL.md"; chosen = mine.replace("---\nUse", asks); file.write_text(chosen)
    commit(fork, {"skills/cap/SKILL.md": text_of("cap").replace("---\nUse", asks)}); a = do(apart, "update", "cap", "--from", "me/desk", "--trust")
    # When this fails: what `update` in app/update.blood takes for the same.
    case("a fork whose only change is the setting of its author is exchanged, and the agent goes by it", a["end"] == "Done" and [f["path"] for f in a["data"]["updates"][0]["files"]] == ["SKILL.md"] and asks in (apart / ".agents/skills/cap/SKILL.md").read_text() and [(t["was"], t["now"]) for t in a["data"]["updates"][0]["turned"]] == [("auto", "ask")], a)
    old.rename(BASE / "acme/no-desk"); a = do(apart, "update", "nib", "--from", "me/apart", "--trust"); was = now(apart); b = do(apart, "update", "cork", "--from", "me/apart", "--trust")
    # When this fails: `unsure` in `read_new`.
    case("with the old repo gone, files that are the new source's with the saved choice in them need nothing of it, and others stay, with the reason", a["end"] == "Done" and a["data"]["updates"][0]["files"] == [] and file.read_text() == chosen and 'from = "me/apart"' in (apart / ".agents/wants.toml").read_text() and b["end"] == "Failed" and "cork was left alone" in b["said"] and "is not known" in b["said"] and now(apart) == was, [a, b])


def by_others():
    """`update` for skills that `npx skills` and dotagents installed, with records as skills 1.13.1 and dotagents 3.5.0 write them: the new folder, and the new version in the record, are one change."""
    bench = BASE / "acme/bench"; names = ("saw", "plane", "drill"); url = "https://github.com/acme/bench.git"
    first = commit(bench, {f"skills/{n}/SKILL.md": text_of(n) for n in names} | {"skills/saw/metadata.json": "{}\n", "skills/saw/run.sh": "ls\r\n", "skills/drill/steps.txt": "one\n", "skills/drill/bits/a.txt": "a\n"}); (bench / "skills/drill/guide.txt").symlink_to("steps.txt"); (bench / "skills/drill/more").symlink_to("bits"); first = commit(bench, {}); git(bench, "tag", "v1"); (BASE / "acme/bench.git").symlink_to("bench")
    def tree(at, name): return git(bench, "rev-parse", f"{at}:skills/{name}")
    def do(home, *args, at=None): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=at or home, env={"HOME": str(home), "PATH": PATH, "TMPDIR": str(ROOM), **CLEAN, "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "SKILL_STUDIO_TRASH": "/usr/bin/false"}, capture_output=True, text=True, timeout=300).stdout)
    def now(home): return {p: x for p, x in all_of(home).items() if "skill-studio-blood" not in p}
    def brought(a): return sorted(u["name"] for u in (a["data"] or {}).get("updates") or [])
    def why(a, name): return next((l["why"] for l in (a["data"] or {"left": []})["left"] if l["why"].startswith(f"{name} ")), "")
    def stands(home, name): return {e["agent"]: e["state"] for k in do(home, "list")["data"]["skills"] if k["name"] == name for e in k["each"]}
    def hash_of(folder):
        """The hash that a project's skills-lock.json has for a skill's folder."""
        out = hashlib.sha256()
        for p in sorted((p for p in folder.rglob("*") if p.is_file() and p.name != "metadata.json"), key=lambda p: str(p.relative_to(folder)).encode()): text = p.read_bytes().replace(b"\r\n", b"\n"); out.update(f"{p.relative_to(folder)}\0{len(text)}\0".encode() + text)
        return out.hexdigest()
    def new(name, of, at="", ref=""):
        """A home, or a repo in it, with the three skills at the first commit, by the installer `of`. `*` is one row for all."""
        home = BASE / "others" / name; top = home / at; (home / ".claude").mkdir(parents=True); shared = top / ".agents/skills"
        if at: top.mkdir(); git(top, "init", "-q")
        for n in names: shutil.copytree(bench / "skills" / n, shared / n, ignore=shutil.ignore_patterns("metadata.json") if of == "npx" else None)
        (top / ".claude").mkdir(exist_ok=True); (top / ".claude/skills").symlink_to("../.agents/skills")
        if of == "npx":
            own = {n: {"source": "acme/bench", "sourceType": "github", **({"ref": ref} if ref else {}), "skillPath": f"skills/{n}/SKILL.md", "commit": first, **({"computedHash": hash_of(shared / n)} if at else {"sourceUrl": url, "skillFolderHash": tree(first, n), "installedAt": "2026-12-29T10:15:30.130Z", "updatedAt": "2026-12-29T10:15:30.130Z"}), "later": [1, 2]} for n in names}
            write(top / ("skills-lock.json" if at else ".agents/.skill-lock.json"), json.dumps({"version": 2 if at else 3, "skills": own, "dismissed": {"x": True}}, indent=2) + "\n")
        else:
            rows = "".join(f'\n[[skills]] # {n}\nname = "{n}"\nsource = "acme/bench"\nref = "{ref or first}" # mine\n' for n in (("*",) if of == "*" else names))
            write(top / ("agents.toml" if at else ".agents/agents.toml"), f'version = 1\nagents = ["claude"]\n{rows}'); write(top / ("agents.lock" if at else ".agents/agents.lock"), "# Auto-generated by dotagents. Do not edit.\nversion = 1\n" + "".join(f'\n[skills.{n}]\nsource = "acme/bench"\nresolved_url = "{url}"\nresolved_path = "skills/{n}"\nresolved_ref = "{ref or first}"\nresolved_commit = "{first}"\n' for n in names))
        return home
    npx, dot, star, repo, tags = new("npx", "npx"), new("dot", "dot"), new("star", "*"), new("repo", "npx", at="p"), [new(f"tag-{of}", of, ref="v1") for of in ("npx", "dot")]
    links, mates, other, copies, anew, leads = new("links", "npx"), new("mates", "*"), new("other", "dot"), new("copies", "npx"), new("anew", "dot"), new("leads", "npx", at="p")
    unknown = [(new(f"unknown-{i}", of, at=at), f"{at}/{file}" if at else f".agents/{file}") for i, (of, at, file) in enumerate((("npx", "", ".skill-lock.json"), ("npx", "p", "skills-lock.json"), ("dot", "", "agents.toml"), ("dot", "", "agents.lock")))]
    homes = {n: new(f"go-{n}", of, at=at) for n, of, at in (("npx", "npx", ""), ("repo", "npx", "p"), ("dot", "dot", ""), ("star", "*", ""))}
    # The next install of dotagents writes over an edit in every skill of the row that moved.
    middle = commit(bench, {"skills/saw/more.txt": "More.\n"}); write(mates / ".agents/skills/plane/SKILL.md", text_of("plane", "Mine.\n")); a = do(mates, "update", "saw")
    # When this fails: `shares` of `may`.
    case("dotagents: an edited skill is named as edited when another one of its row moves, also when the source has nothing new for it, and so is what the next install does to it", a["end"] == "Partial" and brought(a) == ["saw"] and "you edited it here" in why(a, "plane") and "asks for the new version of plane too, so the next install of dotagents writes over" in a["said"] and first in (mates / ".agents/agents.lock").read_text() and middle in (mates / ".agents/agents.toml").read_text(), a)
    for home in (npx, dot, star): write(home / ".agents/skills/plane/SKILL.md", text_of("plane", "Mine.\n")); do(home, "set", "saw", "ask")
    last = commit(bench, {f"skills/{n}/SKILL.md": text_of(n, "Newer.\n") for n in (*names, "chisel")}); git(bench, "tag", "v2")

    for of, home, files in (("npx skills", npx, (".agents/.skill-lock.json",)), ("dotagents", dot, (".agents/agents.toml", ".agents/agents.lock"))):
        was = now(home); news = do(home, "outdated"); look = do(home, "update", "--all", "--preview"); held = now(home) == was; a = do(home, "update", "--all"); after = now(home); said = b"".join(after[f][1] for f in files).decode(); had = b"".join(was[f][1] for f in files).decode()
        # The record as it was, with the new version of these two and nothing else.
        parts = re.split(r'(?=\n    "[a-z]+": \{|\n\[)', had); want = "".join((x.replace(first, last).replace(tree(first, "saw"), tree(last, "saw")).replace(tree(first, "drill"), tree(last, "drill")) if re.match(r'\n    "(saw|drill)"|\n\[skills\.(saw|drill)\]|\n\[\[skills\]\] # (saw|drill)', x) else x) for x in parts)
        # When these fail: `news_of` in app/update.blood, or `npx_moves` and `dotagents_moves` in sources/.
        case(f"{of}: update --all brings two and leaves the edited one, the choice holds, and the record has the new version of those two alone", held and ["update", "drill", "saw"] in [n["args"] for n in news["next"]] and a["end"] == "Partial" and brought(look) == brought(a) == ["drill", "saw"] and "you edited it here" in why(a, "plane") and "Newer." in after[".agents/skills/saw/SKILL.md"][1].decode() and after[".agents/skills/plane/SKILL.md"] == was[".agents/skills/plane/SKILL.md"] and stands(home, "saw")["claude"] == "ask" and said == want, [news["next"], look["said"], a, said, want])
        back = do(home, "undo"); undone = now(home) == was; again = do(home, "redo"); case(f"{of}: one undo brings back every byte, the record too, and redo the update", undone and back["end"] == again["end"] == "Done" and now(home) == after, [back, again])
        # When this fails: `edits_of`, or the border of a change in keys/records.blood.
        file = home / files[-1]; file.write_text(file.read_text().replace("resolved_path", "later = 1\nresolved_path").replace('"x": true', '"x": false')); mine = file.read_text(); back = do(home, "undo"); case(f"{of}: undo keeps what the installer wrote beside it since then", back["end"] == "Done" and file.read_text() == mine.replace(last, first).replace(tree(last, "saw"), tree(first, "saw")).replace(tree(last, "drill"), tree(first, "drill")), [back, file.read_text()])

    was = now(star); look = do(star, "update", "saw", "--preview"); a = do(star, "update", "saw"); after = now(star); list_at, lock_at = (after[f".agents/agents.{x}"][1].decode() for x in ("toml", "lock"))
    # When this fails: `Source.together`, or `Found.settled`.
    case("dotagents: the skills of one row for all come together and both answers say so first, an edited one stays with its entry, and a new one of the source is named and not added", a["end"] == "Partial" and brought(look) == brought(a) == ["drill", "saw"] and all("saw and drill come together, since ~/.agents/agents.toml has one version for them" in x["said"].split("\n")[1] and "chisel" in x["said"] for x in (look, a)) and "next install of dotagents writes over" in a["said"] and "you edited it here" in why(a, "plane") and list_at == was[".agents/agents.toml"][1].decode().replace(first, last) and lock_at.count(first) == 2 and lock_at.count(last) == 4 and not (star / ".agents/skills/chisel").exists(), [look["said"], a, list_at, lock_at])
    do(star, "undo"); case("dotagents: and undo of that brings back every byte", now(star) == was)

    was = now(repo / "p"); asks = do(repo, "update", "--all", "--here", at=repo / "p"); a = do(repo, "update", "--all", "--here", "--trust", at=repo / "p"); lock = json.loads((repo / "p/skills-lock.json").read_text())["skills"]; do(repo, "undo", at=repo / "p")
    # When this fails: `npx_hash`.
    case("npx skills: in a repo its record has the commit and its own hash of the new files, once the person says that they trust a source that only the repo names", asks["end"] == "Failed" and "takes your word that you trust it" in asks["said"] and a["end"] == "Done" and brought(a) == ["drill", "plane", "saw"] and all((lock[n]["commit"], lock[n]["later"]) == (last, [1, 2]) for n in names) and lock["saw"]["computedHash"] == hash_of(bench / "skills/saw") and now(repo / "p") == was, [a, lock])

    for of, home in zip(("npx skills", "dotagents"), tags):
        def refs(): return re.findall(r'\bref"?(?:: | = )"([^"]+)"', "".join(p.read_text() for p in (home / ".agents").iterdir() if p.is_file()))
        was = now(home); stays = do(home, "update", "saw"); held = now(home) == was; moved = do(home, "update", "saw", "--pin", "v2"); two = refs(); on = do(home, "update", "saw", "--newest"); none = refs()
        # When this fails: `may`, or the `ref` of `Source.moves`.
        case(f"{of}: a tag stays, --pin writes another one for that skill alone, and --newest none", held and (stays["end"], moved["end"], on["end"]) == ("Failed", "Done", "Done") and "v1" in stays["said"] and two == ["v2", "v1", "v1"] and none == ["v1", "v1"], [stays, moved, two, on, none])

    seen = []
    for file in ("guide.txt", "more/a.txt"):
        at = links / ".agents/skills/drill" / file; was = at.read_text(); at.write_text("Mine.\n"); told = [k["edited"] for o in do(links, "outdated", "drill")["data"]["sources"] for k in o["skills"]]; a = do(links, "update", "drill"); seen.append((told, a["end"], "you edited it here" in a["said"], at.read_text())); at.write_text(was)
    a = do(links, "update", "drill")
    # When this fails: `Repo.copied` or `changes` in fetch/compare.blood.
    case("a file that the installer put for a link of the source, or in the folder it put for one, is an edit once a person wrote in it, and none before", seen == [([True], "Failed", True, "Mine.\n")] * 2 and a["end"] == "Done" and brought(a) == ["drill"], [seen, a])

    file = other / ".agents/agents.toml"; file.write_text(file.read_text().replace('source = "acme/bench"', 'source = "acme/kit"', 1).replace(first, "v7", 1)); was = now(other); a = do(other, "update", "saw"); held = now(other) == was; b = do(other, "remove", "saw")
    # When this fails: `decides` in sources/dotagents.blood.
    case("dotagents: a skill whose row a person changed to another source stays, with the reason, and remove takes that row away too", held and a["end"] == "Failed" and "agents.lock says that it is from acme/bench, and agents.toml does not ask for it from there" in a["said"] and b["end"] == "Done" and "acme/kit" not in file.read_text(), [a, b, file.read_text()])

    # The fork has another folder for them.
    fork = BASE / "me/bench"; fork.parent.mkdir(exist_ok=True); git(BASE, "clone", "-q", str(bench), str(fork)); git(fork, "config", "uploadpack.allowFilter", "true"); git(fork, "mv", "skills", "tools"); mine = commit(fork, {"tools/saw/SKILL.md": text_of("saw", "The fork.\n")}); into = git(fork, "rev-parse", f"{mine}:tools/saw"); seen = {}
    for n, home in homes.items():
        at, here = (home / "p", ["--here"]) if n == "repo" else (home, []); was = now(at); a = do(home, "update", "saw", "--from", "me/bench", "--trust", *here, at=at); has = now(at); do(home, "undo", at=at); back = now(at) == was; do(home, "redo", at=at); seen[n] = (a, was, has, back and now(at) == has)
    def lock(n, file): was, has = (json.loads(seen[n][i][file][1])["skills"] for i in (1, 2)); return {k: v for k, v in has["saw"].items() if v != was["saw"].get(k)}, all(was[x] == has[x] for x in ("plane", "drill"))
    files = {n: [seen[n][2][f".agents/agents.{x}"][1].decode() for x in ("toml", "lock")] for n in ("dot",)}; had = [seen["dot"][1][f".agents/agents.{x}"][1].decode() for x in ("toml", "lock")]
    # When these fail: `npx_source` or `dotagents_source` in sources/, or `skill_rows` in keys/records.blood for undo.
    case("npx skills: --from writes the new source into its record as its own add does, for the Mac and in a repo, and undo and redo give back every byte", all(seen[n][0]["end"] == "Done" and seen[n][3] for n in ("npx", "repo")) and lock("npx", ".agents/.skill-lock.json") == ({"source": "me/bench", "sourceUrl": "https://github.com/me/bench.git", "skillPath": "tools/saw/SKILL.md", "commit": mine, "skillFolderHash": into}, True) and lock("repo", "skills-lock.json") == ({"source": "me/bench", "skillPath": "tools/saw/SKILL.md", "commit": mine, "computedHash": hash_of(fork / "tools/saw")}, True), [seen["npx"][0], seen["repo"][0], lock("npx", ".agents/.skill-lock.json"), lock("repo", "skills-lock.json")])
    row = f'name = "saw"\nsource = "acme/bench"\nref = "{first}" # mine\n'; line = had[1].split("[skills.saw]")[1].split("\n\n")[0]
    case("dotagents: --from changes the row and the lock of that skill alone, and undo and redo give back every byte", seen["dot"][0]["end"] == "Done" and seen["dot"][3] and files["dot"][0] == had[0].replace(row, row.replace("acme/", "me/").replace(first, mine) + 'path = "tools/saw"\n') and files["dot"][1] == had[1].replace(line, line.replace(url, "https://github.com/me/bench").replace("acme/", "me/").replace("skills/saw", "tools/saw").replace(first, mine)), [seen["dot"][0], files["dot"], had])
    toml = homes["dot"] / ".agents/agents.toml"; do(homes["dot"], "undo"); text = toml.read_text(); ends = []
    for rule in ("", 'github_orgs = ["acme"]\n', 'github_orgs = ["acme", "me"]\n'): toml.write_text(f"{text}\n[trust]\n{rule}"); ends.append(do(homes["dot"], "update", "saw", "--from", "me/bench", "--trust"))
    case("dotagents: a source that [trust] in agents.toml does not allow, also when that is empty, is refused, since its next install would fail, and one that it allows is taken", [x["end"] for x in ends] == ["Failed", "Failed", "Done"] and "[trust] in agents.toml does not allow me/bench" in ends[0]["said"], ends)
    a, was, has, _ = seen["star"]; case("dotagents: a skill of a row for all cannot get another source, and the answer says why and what to do", a["end"] == "Failed" and was == has and "one row of agents.toml asks for all skills of acme/bench" in a["said"] and [["remove", "saw"], ["add", "me/bench", "tools/saw", "--trust"]] == [n["args"] for n in a["next"]], a)

    shutil.copytree(copies / ".agents/skills/saw", copies / ".elsewhere/skills/saw"); shutil.copytree(copies / ".agents/skills/saw", copies / "skills/saw"); two = [copies / f"{x}/skills/saw/SKILL.md" for x in (".agents", ".elsewhere")]; was = now(copies); a = do(copies, "update", "saw"); both = [p.read_text() for p in two]; wrote = (copies / "skills/saw/SKILL.md").read_text(); do(copies, "undo"); undone = now(copies) == was; two[1].write_text("Mine.\n"); was = now(copies); b = do(copies, "update", "saw")
    # When this fails: `Source.copies`.
    case("npx skills: every copy gets the new version, also that of an agent this program does not know, but not the folder `skills` where its author writes it, and with one of them edited none does and the answer names them", a["end"] == "Done" and "Newer." not in wrote and all("Newer." in t for t in both) and undone and b["end"] == "Failed" and now(copies) == was and "you edited it here" in b["said"] and "~/.elsewhere/skills/saw" in b["said"], [a, both, b])

    was = now(anew); a = do(anew, "update", "saw", "--newest"); said, lock = ((anew / f".agents/agents.{x}").read_text() for x in ("toml", "lock")); do(anew, "undo")
    # When this fails: `pin` in `read_new`.
    case("dotagents: --newest takes a commit out of the row, so that it follows the source, and undo brings it back", a["end"] == "Done" and said.count("ref = ") == 2 and last not in said and lock.count("resolved_ref") == 2 and lock.count(last) == 1 and now(anew) == was, [a, said, lock])

    seen = []
    for home, file in unknown:
        file = home / file; text = file.read_text(); (root, here) = (file.parent, ["--here"]) if file.parent.name == "p" else (home, [])
        for has in ("9", "0"):
            file.write_text(re.sub(r'(version"?(?:: | = ))\d', rf"\g<1>{has}", text)); was = now(root); ends = [do(home, *args, *here, at=root)["end"] for args in (("update", "saw", "--trust"), ("remove", "saw"))]
            if ends != ["Failed"] * 2 or now(root) != was: seen.append((str(file), has, ends))
    # When this fails: `both_of` in sources/dotagents.blood, or `npx_version`.
    case("a record of a version that this program does not know is written by neither update nor remove, for each of the four", not seen, seen)

    os.mkfifo(BASE / "pipe"); (bench / "skills/saw/out").symlink_to(BASE / "pipe"); commit(bench, {}); was = now(leads / "p"); a = do(leads, "update", "saw", "--here", "--trust", at=leads / "p")
    # When this waits for ever: `whole` comes after `moves` in `read_new`. The pipe is what a link in the new version leads to.
    case("npx skills: nothing is read through a link of the new version that leads out of it, and the skill stays with the command of its installer", a["end"] == "Failed" and "lead out of it" in a["said"] and any("skills update saw --project" in n["say"] for n in a["next"]) and now(leads / "p") == was, a)


def the_real_ones():
    home = BASE / "home"; home.mkdir(); log = BASE / "size.log"; real = subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
    # After each run of git, how much lies in the folder for what was fetched.
    write(BASE / "bin/git", f'#!/bin/sh\n{real} "$@"; c=$?\nfor a in "$@"; do case "$a" in --git-dir=*) du -sk "${{a#--git-dir=}}/objects" 2>/dev/null >> "{log}";; esac; done\nexit $c\n'); (BASE / "bin/git").chmod(0o755)
    names, asked = ("vercel-labs/agent-skills", "anthropics/skills", "vercel-labs/skills", "openai/skills", "wshobson/agents", "microsoft/skills"), {}
    for name in names:
        start = time.time(); a = ask(home, name); took = time.time() - start
        log.unlink(missing_ok=True); ask(home, name, more={"PATH": f"{BASE}/bin:{PATH}"}); asked[name] = (a, took, int(log.read_text().split()[-2]))
    copies = {name: BASE / name.replace("/", "_") for name in names}
    with concurrent.futures.ThreadPoolExecutor(3) as pool: list(pool.map(lambda name: git(BASE, "clone", "-q", "--depth=1", f"https://github.com/{name}", str(copies[name])), names))
    for name in names: one_real(home, name, copies[name], *asked[name])
    real_adds(home, copies["vercel-labs/skills"]); real_update(home, copies["vercel-labs/skills"])


def one_real(home, name, copy, a, took, size):
    d, ours = a["data"], folders(a); there = {str(Path(dir).relative_to(copy)) for dir, _, files in os.walk(copy) if "SKILL.md" in files and not Path(dir, "SKILL.md").is_symlink()}
    names = json.loads(subprocess.run(["ruby", "-ryaml", "-e", RUBY, *(str(copy / i / "SKILL.md") for i in ours)], capture_output=True, text=True).stdout)
    differ = [(k["inside"], k["name"], n) for k, n in zip(d["skills"], names) if n and k["name"] != n]
    case(f"{name}: {len(ours)} listed and {len(d['left_out'])} named are the {len(there)} of a clone at {d['source']['commit'][:7]}, {took:.1f} s, {size} KB", there == {*ours, *d["left_out"]} and d["source"]["commit"] == git(copy, "rev-parse", "HEAD") and not differ, [there ^ {*ours, *d["left_out"]}, differ])
    case("  each one that is only named has a reason", all(has_reason(x, there) for x in d["left_out"]), d["left_out"])
    last = ours[-1]; [k] = ask(home, name, last if "/" in last else f"./{last}", "--preview")["data"]["skills"]; files = {l.split("\t")[1]: int(l.split()[3]) for l in git(copy, "ls-tree", "-r", "-l", f"HEAD:{last}").splitlines()}
    case(f"  a preview of {last} has its {len(files)} files with their sizes", {f["path"]: f["bytes"] for f in k["files"]} == files, [k["files"], files])


def real_adds(home, copy):
    """A skill of a public repo is put on this Mac by a branch, a tag and a whole commit, and its files are held against a plain clone."""
    name, inside = "vercel-labs/skills", "skills/find-skills"; git(copy, "fetch", "-q", "--unshallow", "--tags"); tag = git(copy, "describe", "--tags", "--abbrev=0"); old = git(copy, "rev-list", "HEAD", "--", inside).split()[-1]
    for i, (kind, pin) in enumerate((("no pin", ""), ("branch", "main"), ("tag", tag), ("commit", old))):
        at = home / f"real{i}"; (at / ".claude").mkdir(parents=True); a = json.loads(run(at, "add", name, "find-skills", *(("--pin", pin) if pin else ()), "--trust", "--json").stdout); seen = [x["hash"] for x in json.loads(run(at, "hashes", "--json").stdout)["data"]]
        want = git(copy, "rev-parse", f"{'origin/' if kind == 'branch' else ''}{pin or 'HEAD'}^{{commit}}"); rest = (at / ".agents/wants.toml").read_text() if a["end"] == "Done" else ""
        case(f"{name}, {kind} {pin}: the placed files are {git(copy, 'rev-parse', f'{want}:{inside}')[:12]}, as in a clone at {want[:7]}", a["end"] == "Done" and seen == [git(copy, "rev-parse", f"{want}:{inside}")] and f'at = "{want}"' in rest and (f'pin = "{pin}"' in rest) == bool(pin), [a["said"], seen, rest])


def real_update(home, copy):
    """The same skill goes from its first commit to the newest one, with the files of a plain clone."""
    inside, at = "skills/find-skills", home / "real3"; old = git(copy, "rev-list", "HEAD", "--", inside).split()[-1]; last = git(copy, "rev-parse", "HEAD"); file = at / ".agents/wants.toml"
    a = json.loads(run(at, "update", "find-skills", "--newest", "--trust", "--json").stdout); seen = [x["hash"] for x in json.loads(run(at, "hashes", "--json").stdout)["data"]]
    case(f"vercel-labs/skills, update from {old[:7]} to {last[:7]}: {git(copy, 'rev-parse', f'{old}:{inside}')[:12]} becomes {git(copy, 'rev-parse', f'{last}:{inside}')[:12]}, as in a clone", a["end"] == "Done" and [(u["from"], u["to"]) for u in a["data"]["updates"]] == [(old, last)] and seen == [git(copy, "rev-parse", f"{last}:{inside}")] and f'at = "{last}"' in file.read_text() and "pin" not in file.read_text(), [a, seen])


def has_reason(path, there):
    """Whether another skill is above `path`, or a folder that is hidden or for tests above any `skills`."""
    above = re.split(r"(?:^|/)skills/", path)[0].split("/")
    return any(path.startswith(f"{t}/") for t in there) or any(re.fullmatch(r"\..+|node_modules|dist|build|tests?|__tests__|fixtures|testdata|examples?|samples", p) for p in above)


with tempfile.TemporaryDirectory() as made:
    BASE = Path(os.path.realpath(made)); ROOM = BASE / "room"; ROOM.mkdir()
    if "--real" in sys.argv: write(BASE / "gitconfig", ""); the_real_ones()
    else:
        with socket.create_server(("127.0.0.1", 0)) as s: PORT = s.getsockname()[1]
        write(BASE / "gitconfig", f'[core]\n\tautocrlf = true\n[filter "lfs"]\n\tsmudge = touch {BASE}/ran && cat\n[url "git://127.0.0.1:{PORT}/"]\n\tinsteadOf = https://github.com/\n\tinsteadOf = bob@example.org:\n[url "git://127.0.0.1:{PORT}/gitlab/"]\n\tinsteadOf = https://gitlab.com/\n[http]\n\tsslVerify = false\n')
        daemon = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={PORT}", f"--base-path={BASE}", "--export-all", "--reuseaddr"], env={"PATH": PATH, "HOME": str(BASE), **CLEAN}, stderr=subprocess.DEVNULL)
        silent = socket.create_server(("127.0.0.1", 0))
        try:
            if "--reported" in sys.argv: raise StopIteration(reported())
            if "--hosts" in sys.argv: raise StopIteration((two_hosts(), exact()))
            if "--update" in sys.argv: raise StopIteration((updated(), left_alone(), choices_hold(), whoever_counts(), by_others(), moved()))
            pool = concurrent.futures.ThreadPoolExecutor(1); bare = BASE / "bare"; bare.mkdir(); slow = None if "--quick" in sys.argv else pool.submit(ask, bare, f"http://127.0.0.1:{silent.getsockname()[1]}/kit")
            repo, *commits = kit(); home, was = the_list(repo, *commits); one_skill(home, repo); several(); as_previewed(); odd_ones(home); refused(home, slow); whose(repo, *commits[:2]); two_hosts(); exact(); updated(); left_alone(); choices_hold(); whoever_counts(); by_others(); moved(); added(repo, *commits[:2]); reported()
            # When this fails: `drop_scratch` and where it is called, or `is_from_git` in `main`.
            case("nothing is left of what was fetched, and the home folder is byte for byte the same, with its modes", not any(ROOM.iterdir()) and all_of(home) == was, [list(ROOM.iterdir()), {p for p in {**was, **all_of(home)} if was.get(p) != all_of(home).get(p)}])
        except StopIteration: pass
        finally: daemon.terminate(); daemon.wait()

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
