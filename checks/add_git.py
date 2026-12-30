"""Asks the built program which skills a git repo has, and what one of them holds, and compares that with repos made here.

Usage: add_git.py PROGRAM [--quick | --real]. It works in temporary homes, without a network and without the logins of whoever runs it: git's own server, `git daemon`, gives out the repos made here on
127.0.0.1, also under the names they would have on GitHub. One case waits the 30 seconds after which a source that does not answer is given up, beside all others, and --quick leaves it out.
With --real it does another part instead: it asks public repos on GitHub without a login, and compares the list with a plain `git clone` that is counted here a second way. Beside each check stands what to change in the program when it fails.
"""
import concurrent.futures, http.server, json, os, re, socket, subprocess, sys, tempfile, threading, time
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
    forms = {("https://github.com/acme/kit",): (last, whole), ("https://github.com/acme/kit.git?tab=readme-ov-file#use",): (last, whole), ("github.com/acme/kit/",): (last, whole), (f"git://127.0.0.1:{PORT}/acme/kit",): (last, whole), ("acme/kit/skills/hammer",): (last, one), ("acme/kit/tests",): (last, ["tests/data/sample"]),
        ("https://github.com/acme/kit/tree/main/skills/hammer/",): (last, one), ("https://github.com/acme/kit/tree/fix/it/skills/hammer?x=1",): (side, one), ("https://github.com/acme/kit/blob/fix/it/skills/hammer/SKILL.md#use",): (side, one), ("https://github.com/acme/kit/tree/fix/it",): (side, whole), ("https://github.com/acme/kit/tree/fix/it", "skills/hammer", "--preview"): (side, one), ("https://skills.sh/acme/kit/hammer",): (last, one), ("acme/kit", "--pin", "v1.0"): (first, whole), ("acme/kit@v1.0",): (first, whole), ("acme/kit", "--pin", first): (first, whole), ("acme/kit", "--pin", "fix/it"): (side, whole)}
    seen = {args: ask(home, *args) for args in forms}
    case(f"each of {len(forms)} spellings leads to the right commit and folder", all(led(a) == forms[args] for args, a in seen.items()), {args: led(a) or a["said"] for args, a in seen.items() if led(a) != forms[args]})
    # When this fails: `is_from_git`.
    other = BASE / "other"; write(other / "acme/kit/SKILL.md", text_of("mine")); here = run(other, "add", "acme/kit", "--preview")
    case("a folder that is here goes before the repo of that name", "would put mine at ~/.agents/skills/mine" in here.stdout, here)
    # When this fails: `words_for`, or where `from_git` asks for --preview. In `other` the short name of the repo is a folder.
    asks = [(at, n["args"]) for at, args in ((home, ("acme/kit", "hammer", "--pin", "v1.0")), (home, ("https://github.com/acme/kit/tree/fix/it", "skills/hammer")), (other, ("https://github.com/acme/kit", "nail", "--pin", "v1.0", "--preview")), (other, ("https://github.com/acme/kit/tree/v1.0/skills/hammer", "hamer", "--preview"))) for n in ask(at, *args)["next"]]
    line = run(other, "add", "https://github.com/acme/kit", "--pin", "v1.0").stdout.splitlines()[-1].split(": skill-studio ")[1].replace("NAME", "hammer"); asks.append((other, line.split()))
    got = [led(json.loads(run(at, *args, "--json").stdout)) for at, args in asks]
    case(f"each of {len(asks)} commands it offers leads to the same commit and folder", got == [(first, one), (side, one), (first, ["skills/nail"]), (first, ["tools/nail"]), (first, one), (first, one)], list(zip(asks, got)))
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


def refused(home, slow):
    said = {args: run(home, "add", *args) for args in (("https://me:secret@github.com/acme/kit",), ("ssh://me:secret@example.org/kit",), ("acme/kit@-x",), ("https://github.com/acme/kit/tree/-x/a",), ("file:///tmp/kit",), ("https://github.com/acme/kit/issues/3",), ("acme/kit", "hammer"), ("acme/kit", "--pin", "-x"))}
    # When this fails: core/sources/typed.blood, or the first lines of `from_git`.
    case("a login, a pin that begins with -, a file: address, another page, and adding for real are refused, each with a reason", [r.returncode for r in said.values()] == [1] * 7 + [2] and [w in r.stderr for w, r in zip(("logins that it has saved", "logins that it has saved", "-x cannot be", "-x cannot be", "Give its path", "no folder and no SKILL.md", "not put it on this Mac yet", "--pin needs PIN"), said.values())] == [True] * 8, said)
    # When this fails: `asked.words` is read before `asked.wrong`.
    bare = [("add",), ("add", "--json"), ("add", "--preview", "--json")] + [(c["name"],) for c in json.loads(run(home, "help", "--json").stdout)["data"] if c["words"] and not c["words"][0].startswith("[")]; none = {args: run(home, *args) for args in bare}
    case(f"each of {len(none)} commands without the word it needs says that", all(r.returncode == 2 and " needs " in r.stderr + r.stdout for r in none.values()), {args: (r.returncode, r.stderr) for args, r in none.items() if r.returncode != 2})
    tab = ask(home, "https://github.com/acme/kit/tree/main?key=secret#use", "hammer")
    case("no login is repeated, nor what stands behind ? in a web address", "secret" not in str([(r.stdout, r.stderr) for r in said.values()] + [tab]) and tab["next"][0]["args"][1] == "https://github.com/acme/kit/tree/main", [said, tab])

    class Locked(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="x"'); self.send_header("Content-Length", "0"); self.end_headers()
        def log_message(self, *_): pass
    locked = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Locked); threading.Thread(target=locked.serve_forever, daemon=True).start()
    commit(BASE / "acme/none", {"README.md": "x\n"}); empty = BASE / "empty"; empty.mkdir(); write(BASE / "fake/xcode-select", "#!/bin/sh\nexit 2\n"); (BASE / "fake/xcode-select").chmod(0o755)
    tries = {"no repo": ("acme/lost",), "no access": (f"http://127.0.0.1:{locked.server_port}/kit",), "no network": ("https://nohost.invalid/kit",), "no pin": ("acme/kit", "--pin", "nobranch"), "short commit": ("acme/kit", "--pin", "3f2c9e1"), "no folder": ("acme/kit/nowhere",), "no skill": ("acme/none",), "no such address": ("https://github.com/acme/lost?tab=a",)}
    why = {k: ask(home, *args) for k, args in tries.items()} | {k: ask(home, "acme/kit", more={"PATH": path}) for k, path in (("no git", str(empty)), ("no tools", f"{BASE}/fake:/usr/bin:/bin"))} | ({"too slow": slow.result()} if slow else {})
    words = {"no repo": "no login that may read it. Nor is there a folder acme/lost", "no access": "no login that may read it", "no network": "Is there a network?", "too slow": "did not answer within 30 seconds", "no pin": "no commit, branch or tag nobranch", "short commit": "all of its 40 signs", "no folder": "no folder nowhere", "no skill": "has no skill", "no such address": "no login that may read it", "no git": "no git on this Mac", "no tools": "no git on this Mac"}
    # When this fails: `reason` and `Repo.git` in fetch/fetch.blood, `offers`, or `from_git`.
    case(f"each of {len(why)} ways it can fail is said for itself", all(a["end"] == "Failed" and a["data"] is None and words[k] in a["said"] for k, a in why.items()) and "Nor is" not in why["no such address"]["said"] and all("xcode-select --install" in str(why[k]["next"]) for k in ("no git", "no tools")), {k: a["said"] for k, a in why.items()})
    locked.shutdown()


# Prints the name in the header of each file given to it, as Ruby's own reader of YAML has it.
RUBY = "require 'json'; puts ARGV.map { |f| h = (YAML.safe_load(File.read(f)[/\\A---\\s*\\n(.*?)^---/m, 1].to_s) rescue nil); h.is_a?(Hash) ? h['name'] : nil }.to_json"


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


def one_real(home, name, copy, a, took, size):
    d, ours = a["data"], folders(a); there = {str(Path(dir).relative_to(copy)) for dir, _, files in os.walk(copy) if "SKILL.md" in files and not Path(dir, "SKILL.md").is_symlink()}
    names = json.loads(subprocess.run(["ruby", "-ryaml", "-e", RUBY, *(str(copy / i / "SKILL.md") for i in ours)], capture_output=True, text=True).stdout)
    differ = [(k["inside"], k["name"], n) for k, n in zip(d["skills"], names) if n and k["name"] != n]
    case(f"{name}: {len(ours)} listed and {len(d['left_out'])} named are the {len(there)} of a clone at {d['source']['commit'][:7]}, {took:.1f} s, {size} KB", there == {*ours, *d["left_out"]} and d["source"]["commit"] == git(copy, "rev-parse", "HEAD") and not differ, [there ^ {*ours, *d["left_out"]}, differ])
    case("  each one that is only named has a reason", all(has_reason(x, there) for x in d["left_out"]), d["left_out"])
    last = ours[-1]; [k] = ask(home, name, last if "/" in last else f"./{last}", "--preview")["data"]["skills"]; files = {l.split("\t")[1]: int(l.split()[3]) for l in git(copy, "ls-tree", "-r", "-l", f"HEAD:{last}").splitlines()}
    case(f"  a preview of {last} has its {len(files)} files with their sizes", {f["path"]: f["bytes"] for f in k["files"]} == files, [k["files"], files])


def has_reason(path, there):
    """Whether another skill is above `path`, or a folder that is hidden or for tests above any `skills`."""
    above = re.split(r"(?:^|/)skills/", path)[0].split("/")
    return any(path.startswith(f"{t}/") for t in there) or any(re.fullmatch(r"\..+|node_modules|dist|build|tests?|__tests__|fixtures|testdata|examples?|samples", p) for p in above)


with tempfile.TemporaryDirectory() as made:
    BASE = Path(os.path.realpath(made)); ROOM = BASE / "room"; ROOM.mkdir()
    if "--real" in sys.argv: write(BASE / "gitconfig", ""); the_real_ones()
    else:
        with socket.create_server(("127.0.0.1", 0)) as s: PORT = s.getsockname()[1]
        write(BASE / "gitconfig", f'[core]\n\tautocrlf = true\n[filter "lfs"]\n\tsmudge = touch {BASE}/ran && cat\n[url "git://127.0.0.1:{PORT}/"]\n\tinsteadOf = https://github.com/\n')
        daemon = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={PORT}", f"--base-path={BASE}", "--export-all", "--reuseaddr"], env={"PATH": PATH, "HOME": str(BASE), **CLEAN}, stderr=subprocess.DEVNULL)
        silent = socket.create_server(("127.0.0.1", 0))
        try:
            pool = concurrent.futures.ThreadPoolExecutor(1); bare = BASE / "bare"; bare.mkdir(); slow = None if "--quick" in sys.argv else pool.submit(ask, bare, f"http://127.0.0.1:{silent.getsockname()[1]}/kit")
            repo, *commits = kit(); home, was = the_list(repo, *commits); one_skill(home, repo); odd_ones(home); refused(home, slow)
            # When this fails: `drop_scratch` and where it is called, or `is_from_git` in `main`.
            case("nothing is left of what was fetched, and the home folder is byte for byte the same, with its modes", not any(ROOM.iterdir()) and all_of(home) == was, [list(ROOM.iterdir()), {p for p in {**was, **all_of(home)} if was.get(p) != all_of(home).get(p)}])
        finally: daemon.terminate(); daemon.wait()

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
