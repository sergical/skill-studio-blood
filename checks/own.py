"""Asks the built program to keep a skill that a person edited, so that no installer writes over it: `own`, `update --original`, and what the other commands say about it.

Usage: own.py PROGRAM [--real]. It works in temporary homes, without a network and without the logins of whoever runs it: `git daemon` gives out a repo made here on 127.0.0.1 under the name it would have on GitHub.
With --real it does another part instead: it has npm bring `skills` and dotagents, and asks each of them to install and update beside an edited skill. Beside each check stands what to change in the program when it fails.
"""
import json, os, re, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
BASE = Path(tempfile.mkdtemp(prefix="own.")).resolve()
ROOM = BASE / "room"
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:2500])


def env(home, **more): return {"HOME": str(home), "PATH": os.environ["PATH"], "TMPDIR": str(ROOM), "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "SKILL_STUDIO_TRASH": "/usr/bin/false", "DO_NOT_TRACK": "1", "DISABLE_TELEMETRY": "1", "NO_COLOR": "1", "CI": "1", **more}
def start(at, home, *args): return subprocess.run([str(a) for a in args], cwd=at, env=env(home), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
def do(home, *args, at=None): return json.loads(start(at or home, home, PROGRAM, *args, "--json").stdout)
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def text_of(name, more=""): return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n{more}"
def now(home): return {str(p.relative_to(home)): os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else "" for p in home.rglob("*") if "skill-studio-blood" not in str(p) and ".git/" not in str(p)}
def offers(a): return [n["args"] for n in a["next"]]


def git(at, *args):
    done = start(at, BASE, "git", *args)
    if done.returncode: raise SystemExit(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def commit(files):
    for path, text in files.items(): write(KIT / path, text)
    git(KIT, "add", "-A"); git(KIT, "commit", "-qm", "x")
    return git(KIT, "rev-parse", "HEAD")


KIT = BASE / "srv/acme/kit"
URL = "https://github.com/acme/kit.git"
NAMES = ("pdf", "csv")


def new(name, of, at=""):
    """A home, or a repo in it, with the skills of the first commit, as `npx skills` 1.13.1, or dotagents 3.5.0 with one row for all, leaves them."""
    home = BASE / "homes" / name; top = home / at; shared = top / ".agents/skills"; (home / ".claude").mkdir(parents=True)
    if at: top.mkdir(exist_ok=True); git(top, "init", "-q")
    for n in NAMES: shutil.copytree(OLD / "skills" / n, shared / n)
    write(top / ".claude/x", ""); (top / ".claude/skills").symlink_to("../.agents/skills")
    if of == "npx":
        skills = {n: {"source": "acme/kit", "sourceType": "github", "sourceUrl": URL, "skillPath": f"skills/{n}/SKILL.md", "commit": FIRST, "skillFolderHash": git(KIT, "rev-parse", f"{FIRST}:skills/{n}")} for n in NAMES}
        write(top / ("skills-lock.json" if at else ".agents/.skill-lock.json"), json.dumps({"version": 2 if at else 3, "skills": skills}, indent=2) + "\n")
    else:
        # It makes each link of the source one into its own copy of the source.
        cache = home / ".local/dotagents/acme/kit"; shutil.copytree(OLD, cache, symlinks=True)
        for n in NAMES:
            for p in (OLD / "skills" / n).rglob("*"):
                if p.is_symlink(): to = shared / n / p.relative_to(OLD / "skills" / n); to.unlink(); to.symlink_to(os.path.normpath(cache / "skills" / n / os.readlink(p)))
        write(top / ("agents.toml" if at else ".agents/agents.toml"), 'version = 1\nagents = ["claude"]\n\n# Mine.\n[[skills]]\nname = "*"\nsource = "acme/kit"\n')
        write(top / ("agents.lock" if at else ".agents/agents.lock"), "version = 1\n" + "".join(f'\n[skills.{n}]\nsource = "acme/kit"\nresolved_url = "{URL}"\nresolved_path = "skills/{n}"\nresolved_commit = "{FIRST}"\n' for n in NAMES))
        if at: write(top / ".agents/.gitignore", "".join(f"/skills/{n}\n" for n in NAMES))
    return home


def edit(top, more="Mine.\n"): at = top / ".agents/skills/pdf/SKILL.md"; at.write_text(at.read_text() + more)


def taken_up():
    home = new("taken", "dot"); d = home / ".agents"
    write(d / "wants.toml", f'form = 1\n\n[skills]\npdf = {{ from = "acme/kit", path = "skills/pdf", at = "{FIRST}" }}\n')
    write(d / "agents.toml", (d / "agents.toml").read_text() + 'exclude = ["pdf"]\n\n[[skills]]\nname = "pdf"\nsource = "path:skills/pdf"\n')
    write(d / "agents.lock", re.sub(r"\[skills.pdf\].*?\n\n", '[skills.pdf]\nsource = "path:skills/pdf"\n\n', (d / "agents.lock").read_text(), flags=re.S))
    a = do(home, "outdated", "pdf"); b = do(home, "update", "pdf")
    # When this fails: `only_lies` in app/outdated.blood.
    case("a row that sync of dotagents made for a skill where it lies is no second source of it", [(s["name"], s["installer"]) for s in a["data"]["sources"]] == [("acme/kit", "skill-studio")] and b["end"] == "Done" and "path:" not in b["said"] and "Newer." in (d / "skills/pdf/SKILL.md").read_text(), [a, b])


if __name__ == "__main__":
    for d in (ROOM, KIT): d.mkdir(parents=True)
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    write(BASE / "gitconfig", f'[url "git://127.0.0.1:{port}/"]\n insteadOf = https://github.com/\n[user]\n name = a\n email = a@example.org\n[init]\n defaultBranch = main\n')
    git(KIT, "init", "-q"); git(KIT, "config", "uploadpack.allowFilter", "true"); git(KIT, "config", "uploadpack.allowAnySHA1InWant", "true"); (KIT.parent / "kit.git").symlink_to("kit")
    write(KIT / "shared/terms.txt", "Terms.\n"); (KIT / "skills/pdf").mkdir(parents=True); (KIT / "skills/pdf/guide.txt").symlink_to("steps.txt"); (KIT / "skills/csv").mkdir(); (KIT / "skills/csv/terms.txt").symlink_to("../../shared/terms.txt")
    FIRST = commit({f"skills/{n}/SKILL.md": text_of(n) for n in NAMES} | {"skills/pdf/steps.txt": "one\n"})
    OLD = BASE / "old"; git(BASE, "clone", "-q", str(KIT), str(OLD)); LAST = commit({f"skills/{n}/SKILL.md": text_of(n, "Newer.\n") for n in NAMES} | {"skills/pdf/steps.txt": "two\n"})
    daemon = subprocess.Popen(["git", "daemon", "--export-all", "--reuseaddr", "--listen=127.0.0.1", f"--port={port}", f"--base-path={BASE / 'srv'}"], env=env(BASE), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(0.5)
    try:
        taken_up()
    finally: daemon.terminate(); daemon.wait(); shutil.rmtree(BASE)
    print(f"{len(wrong)} wrong"); sys.exit(1 if wrong else 0)
