"""Stops a writing command at every call that changes the disk, and checks what the next commands leave.

Usage: cuts.py <program> <cut library> <folder for homes>. checks/cut.c is the library. It numbers every
such call the program makes, and at one of them kills the run after the call, refuses the call, or, for
a write, writes half the bytes and kills the run.

CUTS_ONLY="fix update" runs a part of it, for a step that changed those commands: the cases that stop `fix`
or `update`, and those that stop the `undo` or `redo` of one. A word may also be the name of one case.
CUTS_ONLY=list names every word and its cases. A part ends well when none of its checks failed. It is not
the whole check: that one, with no CUTS_ONLY, also fails when one kind of check never ran. AGENTS.md says
who runs which. CUTS_WORKERS is how many homes are worked on at a time, 6 unless it says otherwise.

CUTS_KEEP=FILE writes each case down in FILE once all of it passed. A run that was cut off, or failed in
another case, is started again with the same FILE and does not run those cases again, as long as the
program, this script and the library are the very same. Their numbers count as if they had run.

Each case builds a home and names a command. The command runs once whole, to list its calls and to see
whether it works. Then, for each call and each way of stopping, it runs in a fresh home and is stopped
there. What must hold afterwards is one state, not one of several:

- A turn is kept once its record has its ending. Whether it is, is read right after the stop, before any
  other command runs. A run stopped before that must be taken back by the next
  command: every file and folder outside the program's own is the very one it was before, with its bits
  and its words, every agent stands to both skills as before, the list of changes is as before, and no
  note of an unfinished setup is left. A run stopped after that must leave what the whole command leaves.
- The command with a refused call may instead say that the change is still open. The command after it
  must still reach the one state above.
- How the command with a refused call exits is held against the disk: with 0 exactly when its turn is
  kept, with 1 only when every file outside the program's own is the one it was, and with 4 otherwise.
- Then the same command runs again, whole, and must do what it did in a home where nothing was stopped.
  So a failed try leaves the history usable. For some cases the second try is refused too, at each call
  it really makes after the first refusal, and both refusals must have happened.
- Where a stopped run left something new on the disk, a second home gets the same stop, and then a person
  adds an empty folder to each new folder and in the place of each folder that went away, or writes each
  new file again with the same words. While setup is unfinished, they make a folder beside the folder of
  changes, or give the new `.agents` folder other bits. The next command must leave all of that where it
  is and, for what is inside the change's own new folders, say that the change is still open.
- The same stop again, and then something that has nothing to do with the change: a person installs
  another skill and writes the notes skill's file again with the same words. The next command must still
  take the turn back and end it, and leave what the person did.
- The same stop again, and then a person takes the owner's right to write from each new file. The next
  command must leave those files and say that the change is still open.
- The same stop again, the command that takes back stopped at each of its calls, and then a person leans
  on what the stopped run brought: Claude Code gets each skill folder that is there by a link, in the home folder
  or in a repository the next command runs from, there also beside a skill of Claude Code's own in the
  home folder with the same name. The link must go on leading to the skill.
- The links also come in three other shapes: a chain of two links, a path that passes through the skill
  folder by `..` and ends at another skill, and an agent's whole skills folder linked to the folder above.
- A link to each skill folder that is there is made just before each call of the command, with no stop,
  and just before each call of the command that takes back after a kill: so also between a look and the
  move that follows it. The links must lead to their skills when the command ends and after two more.
- A file of the person's comes to the place of a new link just before the move that puts the link there. It must
  stay, and the command must fail.
- `fix` mends a header, is killed, and then a person links that skill for pi, which could not read it before. The next command must not take it away from pi.
- The command that takes the turn back is itself stopped at each of its calls, once by a kill and once
  by a refused call: after the kill alone, and after each thing a person did above, read-only files included. So it is also stopped
  in the middle of looking at what it took back. Stops after which it makes the very same calls are tried once.

- A change that cannot be settled, because an agent wrote its settings after the kill, is taken back by its ID, and is let go of. Each of the two is
  stopped at each of its calls, and the history must then still show a way out that works.
- `undo` and `redo` of a skill turned off for every agent are stopped at each of their calls, and then a person gives Claude Code another model, in the
  settings file the change writes. The same command, asked for again, and the opposite one, each must leave the disk as the whole commands do.

- The 21st removal is stopped at each call it makes once its turn is kept, while the two copies of the oldest one go to the Trash in their parcel, and with a Trash that refuses it. Every copy must be whole, and
  the two both here or both in the Trash. While they are here the history must offer the undo, which must work, also when it is stopped while it puts the copies back, and asked for again. The next removal, itself stopped at each of those calls, must send each parcel once and no more.

The state is checked right after the first command that follows a stop, which runs from another folder,
and again after a second one. Two cases start in a home that has no `.agents` folder yet.

A flush changes nothing a later look can see, so the later kinds of check are not run again for a stop
at a flush: the stop at the call before it left the same disk.

It fails when the library is not loaded, when a stop that was asked for did not happen, and when
nothing was checked.
"""
import atexit, concurrent.futures, hashlib, json, os, re, shutil, socket, stat, subprocess, sys, tempfile, time
from pathlib import Path

BIN, LIB, BASE = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve()
OURS = "skill-studio-blood"
OWN = (f".{OURS}.lock", f".{OURS}.setup", f".{OURS}.new")
OPEN = (".making", ".undoing", ".redoing")
SAID_OPEN = ("stays open", "left as it is", "Left as they are", "could not be fully reversed", "move it away to go on")
QUICK = os.environ.get("CUTS_ONLY", "").split()
# The commands that `done` runs to build a case's home, while `about` asks for them.
SETUP = None
failures = []
for above in [BASE, *BASE.parents]:
    # An agent would take a skill there for one of the test's own, and commands that should write would find nothing to do.
    if any((above / d / "skills").is_dir() for d in (".agents", ".claude", ".opencode")): sys.exit(f"FOLDER must not lie below a folder with skills of its own, as {above} has")
checked = stops = 0
kinds = {"added by hand": 0, "unrelated changes by hand": 0, "files closed to writing": 0, "kills of the command that takes back": 0, "refused calls of the command that takes back": 0, "stops of the command that takes back after a change by hand": 0, "links to what a stopped run brought": 0, "links made just before a call": 0, "second refused tries": 0, "stops on the way out of a stuck change": 0, "stops with the settings changed by hand": 0}


class Run:
    def __init__(self, code, said, lines):
        self.code, self.said = code, said
        self.calls = [line for line in lines if line != "fired"]
        self.fired = "fired" in lines


def run(h, args, cwd=None, at=None, how="after", then=""):
    log = BASE / f"{h.name}.calls"
    log.unlink(missing_ok=True)
    env = dict(HOME=str(h), PATH=f"/bin:/usr/bin:{h}/bin", SKILL_STUDIO_TRASH=f"{h}/tools/trash", TMPDIR=str(BASE), DYLD_INSERT_LIBRARIES=LIB, CUT_LOG=str(log))
    if at:
        env.update(CUT_AT=str(at), CUT_HOW=how, CUT_RUN=then)
    r = subprocess.run([BIN, *args], cwd=cwd or (h / "r" if "--here" in args else h), env=env, input=CSV if args[0] == "new" else "", capture_output=True, text=True)
    lines = log.read_text().splitlines() if log.exists() else []
    log.unlink(missing_ok=True)
    return Run(r.returncode, r.stdout + r.stderr, lines)


def changes(h):
    root = h / ".agents" / OURS / "changes"
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


def kept(h):
    """How many turns have their ending: one more than before means the stopped command's turn is kept."""
    root = h / ".agents" / OURS / "changes"
    return len(list(root.glob("*/turn.*.kept"))) if root.is_dir() else 0


AGENTS = ("Claude Code:", "Codex:", "OpenCode:", "pi:", "Cursor:", "Grok Build:")


class State:
    """What a person or an agent can see of a home. `ids` says which file or folder each path is."""

    def __init__(self, h, stands=None):
        self.shape, self.ids = [], {}
        for root, dirs, files in os.walk(h):
            dirs[:] = sorted(d for d in dirs if d != OURS and not (d in OWN and Path(root) == h))
            for name in sorted(dirs + files):
                p = Path(root) / name
                # The program's own files in the home folder, and an `.agents` folder that holds its finished folder of changes and nothing else.
                if p.parent == h and (name in OWN or (name == ".agents" and os.listdir(p) == [OURS] and (p / OURS / "changes").is_dir())):
                    continue
                st = p.lstat()
                what = os.readlink(p) if p.is_symlink() else "folder" if p.is_dir() else hashlib.sha1(p.read_bytes()).hexdigest()
                rel = str(p.relative_to(h))
                self.shape.append(f"{rel} {stat.S_IMODE(st.st_mode):o} {what}".replace(str(h), "~"))
                self.ids[rel] = st.st_ino
        # The other lines of `show` have the minute of a change, or are about the history, which is compared below.
        self.stands = stands or "\n".join(line for name in ("notes", "pdf") for line in run(h, ["show", name]).said.replace(str(h), "~").split("\n") if line.startswith(AGENTS))
        # The changes that count, oldest first: each by what its folder's name says of it.
        names = changes(h)
        self.history = [n.partition(".")[2] for n in names if not n.endswith((".dropped", ".draft"))]
        self.open = any(n.endswith(OPEN) for n in names)
        self.left = [n for n in OWN[1:] if (h / n).exists()]

    def files(self):
        """Every file and link outside the program's own, with what it holds, its bits and which file it is."""
        return [(line, self.ids[line.rsplit(" ", 2)[0]]) for line in self.shape if not line.endswith(" folder")]

    def same(self, other, ids):
        return (self.shape, self.stands, self.history, self.left, self.open) == (other.shape, other.stands, other.history, [], False) and (not ids or self.ids == other.ids)


def skill(p, name):
    p.mkdir(parents=True)
    (p / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\n")
    return p


def every_agent(h):
    """The folder of every agent: one whose folder is not there does not count, so nothing is written for it."""
    for folder in (".claude", ".codex", ".config/opencode", ".pi/agent", ".cursor", ".grok"): (h / folder).mkdir(parents=True)


def home(h):
    """pdf and notes, and rules that turn notes off for OpenCode once its settings file leads to them."""
    pdf = skill(h / ".agents/skills/pdf", "pdf")
    skill(h / ".agents/skills/notes", "notes")
    (pdf / "rules").write_text('{"permission":{"skill":{"notes":"deny"}}}')
    every_agent(h)
    (h / "elsewhere").mkdir()
    return pdf, h / ".config/opencode/opencode.json"


def done(h, *commands):
    for command in commands:
        if SETUP is not None: SETUP.append(command.split()[0])
        assert run(h, command.split()).code == 0, command


# The settings lead through the folder a write makes or takes away, so the write changes how notes stands.
def parent_set(h):
    pdf, settings = home(h)
    settings.symlink_to(f"{pdf}/agents/../rules")
    return "set pdf ask"


def parent_undo(h):
    pdf, settings = home(h)
    done(h, "set pdf ask")
    settings.symlink_to(f"{pdf}/agents/../rules")
    return "undo"


def parent_redo(h):
    pdf, settings = home(h)
    done(h, "set pdf ask", "undo")
    settings.symlink_to(f"{pdf}/agents/../rules")
    return "redo"


# The settings lead through the second copy of pdf, which is removed or comes back.
def copy_undo(h):
    pdf, settings = home(h)
    copy = skill(h / ".codex/skills/pdf", "pdf")
    done(h, "remove ~/.codex/skills/pdf")
    settings.symlink_to(f"{copy}/../../../.agents/skills/pdf/rules")
    return "undo"


def copy_remove(h):
    pdf, settings = home(h)
    copy = skill(h / ".codex/skills/pdf", "pdf")
    (copy / "in").mkdir()
    settings.symlink_to(f"{copy}/in/../../../../.agents/skills/pdf/rules")
    return "remove ~/.codex/skills/pdf"


# The settings lead through the folder of changes, which the first writing command makes.
def history(h):
    pdf, settings = home(h)
    settings.symlink_to(f"{h}/.agents/{OURS}/changes/../../skills/pdf/rules")
    return "set pdf ask"


# Nothing stands in the way: the command works, and a stopped one is taken back whole.
def plain_set(h):
    home(h)
    return "set pdf ask"


def plain_undo(h):
    home(h)
    done(h, "set notes off --agent codex", "set pdf ask")
    return "undo"


# Two changes taken back, the older one first: redo is about the one taken back last.
def plain_redo(h):
    home(h)
    done(h, "set notes off --agent codex", "set pdf ask")
    done(h, *(f"undo {name}" for name in changes(h)))
    return "redo"


def one_remove(h):
    home(h)
    skill(h / ".codex/skills/pdf", "pdf")
    return "remove ~/.codex/skills/pdf"


# A skill that every agent has: its folder with a script, a link and a folder of its own, and Claude Code's link to it.
def plain_remove(h):
    done(h, plain_add(h))
    return "remove csv"


def undo_remove(h):
    done(h, plain_remove(h))
    return "undo"


def redo_remove(h):
    done(h, plain_remove(h), "undo")
    return "redo"


# The same skill as `npx skills` puts it there, which one line of its record names.
def npx_remove(h):
    done(h, plain_add(h))
    (h / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {n: {"source": "acme/kit", "sourceType": "github", "skillPath": f"src/{n}/SKILL.md"} for n in ("csv", "tax")}}, indent=2))
    return "remove csv"


# And as dotagents does: the list that asks for every skill of its source, and the record of what is installed.
def dotagents_remove(h):
    done(h, plain_add(h))
    (h / ".agents/agents.toml").write_text('version = 1\n\n[[skills]]\nname = "*"\nsource = "acme/kit"\n')
    (h / ".agents/agents.lock").write_text("version = 1\n" + "".join(f'\n[skills.{n}]\nsource = "acme/kit"\nresolved_path = "src/{n}"\n' for n in ("csv", "tax")))
    return "remove csv"


# A choice for one repo alone, whose lines are gone: apply makes a file, and a folder for one, in the repo.
def repo_apply(h):
    home(h)
    subprocess.run(["git", "init", "-q", "--template=", str(h / "r")], env={"HOME": str(h), "PATH": "/bin:/usr/bin"}, check=True)
    (h / ".agents/wants.toml").write_text('form = 1\n\n[repos."~/r"]\npdf = "off"\n')
    return "apply"


# A repo whose lock names two skills that are not there, nor is its `.agents` folder. A script stands in for `skills`: it copies them.
def repo_restore(h):
    home(h)
    subprocess.run(["git", "init", "-q", "--template=", str(h / "r")], env={"HOME": str(h), "PATH": "/bin:/usr/bin"}, check=True)
    rows = {}
    for name in ("csv", "tax"):
        text = (skill(h / "kit" / name, name) / "SKILL.md").read_bytes()
        rows[name] = {"source": "acme/kit", "sourceType": "github", "skillPath": f"skills/{name}/SKILL.md", "computedHash": hashlib.sha256(f"SKILL.md\0{len(text)}\0".encode() + text).hexdigest()}
    (h / "r/skills-lock.json").write_text(json.dumps({"version": 2, "skills": rows}, indent=2))
    (h / "bin").mkdir()
    (h / "bin/skills").write_text('#!/bin/sh\nmkdir -p .agents && cp -R "${0%/*}/../kit" .agents/skills\n')
    os.chmod(h / "bin/skills", 0o755)
    return "apply --here --trust"


# The folder the write puts its file in was there before, empty and closed to others: it stays, as closed.
def repo_add(h):
    home(h)
    skill(h / "r/.claude/skills/own", "own")
    (h / "r/.git").mkdir()
    return "repo add r"


def private_folder(h):
    pdf, settings = home(h)
    (pdf / "agents").mkdir()
    os.chmod(pdf / "agents", 0o700)
    done(h, "set pdf ask")
    settings.symlink_to(f"{pdf}/agents/../rules")
    return "undo"


# No `.agents` folder yet: only Claude Code has the two skills, and the first writing command makes the folder.
def no_shared(h):
    every_agent(h)
    skill(h / ".claude/skills/pdf", "pdf")
    skill(h / ".claude/skills/notes", "notes")
    (h / "elsewhere").mkdir()
    return "set pdf ask"


# The same, and the settings lead through the `.agents` folder that the command would make.
def no_shared_link(h):
    no_shared(h)
    (h / ".claude/skills/pdf/rules").write_text('{"permission":{"skill":{"notes":"deny"}}}')
    (h / ".config/opencode/opencode.json").symlink_to(f"{h}/.agents/../.claude/skills/pdf/rules")
    return "set pdf ask"


# A header that pi refuses, mended and as it was, beside another copy that it refuses too.
def plain_fix(h):
    pdf, _ = home(h)
    for folder in (pdf, skill(h / ".pi/agent/skills/pdf", "pdf")): (folder / "SKILL.md").write_text("---\nname: pdf\ndescription: About pdf: all of it.\n---\nUse pdf.\n")
    return f"fix {pdf}"


def undo_fix(h):
    done(h, plain_fix(h))
    return "undo"


# The change in the middle of three that wrote the same two files.
def middle_undo(h):
    home(h)
    skill(h / ".agents/skills/lint", "lint")
    done(h, *(f"set {name} off --agent codex" for name in ("lint", "pdf", "notes")))
    return f"undo {changes(h)[1]}"


# A skill from a folder, with a script, a link and a folder of its own, for Claude Code by a link in a new folder too.
def plain_add(h):
    home(h)
    (skill(h / "src/csv", "csv") / "scripts/more").mkdir(parents=True)
    (h / "src/csv/SKILL.md").write_text(CSV)
    (h / "src/csv/scripts/run.sh").write_text("cut -d, -f1\n")
    os.chmod(h / "src/csv/scripts/run.sh", 0o755)
    (h / "src/csv/run").symlink_to("scripts/run.sh")
    return "add src/csv"


def undo_add(h):
    done(h, plain_add(h))
    return "undo"


def served():
    """Has git's own server give out a repo with the skill of `plain_add` on 127.0.0.1, which has another version since the tag v1, once, and gives the settings by which git finds it there as acme/kit and as me/kit on GitHub."""
    if "at" not in GIT:
        plain_add(BASE / "acme/kit")
        (BASE / "me").symlink_to("acme")
        clean = dict(PATH="/bin:/usr/bin", HOME=str(BASE), GIT_CONFIG_GLOBAL="/dev/null")
        for args in ("init -q -b main", "add src", "-c user.name=a -c user.email=a@example.org commit -qm x", "tag v1", "rm -q src/csv/run", "-c user.name=a -c user.email=a@example.org commit -qm y"): subprocess.run(["git", "-C", str(BASE / "acme/kit"), *args.split()], env=clean, check=True)
        with socket.create_server(("127.0.0.1", 0)) as s: port = s.getsockname()[1]
        server = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={port}", f"--base-path={BASE}", "--export-all", "--reuseaddr"], env=clean, stderr=subprocess.DEVNULL)
        atexit.register(server.terminate)
        time.sleep(1)
        GIT["at"] = f'[url "git://127.0.0.1:{port}/"]\n\tinsteadOf = https://github.com/\n'
    return GIT["at"]


GIT = {}


# The same skill from a git repo, with the line that says so in the wants file, which is new too.
def git_add(h):
    home(h)
    (h / ".gitconfig").write_text(served())
    return "add acme/kit csv --trust"


def undo_git(h):
    done(h, git_add(h))
    return "undo"


# Its next version, with what `set` wrote into the one that is there and the line that says which it is.
def git_update(h):
    git_add(h)
    done(h, "add acme/kit csv --pin v1 --trust")
    done(h, "set csv ask")
    return "update csv --newest"


# The same for a skill that `npx skills` or dotagents installed, whose record says which version it is.
def of_installer(h):
    git_add(h)
    done(h, "add acme/kit csv --pin v1 --trust")
    (h / ".agents/wants.toml").unlink()
    return [subprocess.run(["git", "-C", str(BASE / "acme/kit"), "rev-parse", what], capture_output=True, text=True, check=True).stdout.strip() for what in ("v1", "v1:src/csv")]


def npx_update(h):
    at, tree = of_installer(h)
    (h / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "skills": {"csv": {"source": "acme/kit", "sourceType": "github", "sourceUrl": "https://github.com/acme/kit", "skillPath": "src/csv/SKILL.md", "skillFolderHash": tree, "commit": at}}}, indent=2))
    # Its copy for an agent that this program does not know moves with it.
    shutil.copytree(h / ".agents/skills/csv", h / ".elsewhere/skills/csv", symlinks=True)
    return "update csv"


def dotagents_update(h):
    at, _ = of_installer(h)
    (h / ".agents/agents.toml").write_text(f'version = 1\n\n[[skills]]\nname = "csv"\nsource = "acme/kit"\nref = "{at}"\n')
    (h / ".agents/agents.lock").write_text(f'version = 1\n\n[skills.csv]\nsource = "acme/kit"\nresolved_url = "https://github.com/acme/kit"\nresolved_path = "src/csv"\nresolved_ref = "{at}"\nresolved_commit = "{at}"\n')
    return "update csv"


# An installer's record lets go of a skill that a person edited: `agents.toml`, `agents.lock` and the choices file change, and a link in the skill. It is two skills in one change, and a row for all of another source.
def dotagents_own(h):
    dotagents_update(h)
    csv, cache = h / ".agents/skills/csv", h / ".local/dotagents/acme/kit/src/csv"
    shutil.copytree(csv, cache, symlinks=True)
    (csv / "guide.md").symlink_to(cache / "SKILL.md")
    shutil.copytree(csv, h / ".agents/skills/table", symlinks=True)
    wants, lock = h / ".agents/agents.toml", h / ".agents/agents.lock"
    row, has = wants.read_text().split("\n\n", 1)[1], lock.read_text().split("\n\n", 1)[1]
    with open(wants, "a") as f: f.write("\n" + row.replace('"csv"', '"table"') + 'path = "src/csv"\n\n[[skills]]\nname = "*"\nsource = "acme/other"\n')
    with open(lock, "a") as f: f.write("\n" + has.replace("[skills.csv]", "[skills.table]"))
    return "own csv table"


# The folder that holds a person's edit, which stands nowhere else, is exchanged.
def original(h):
    npx_update(h)
    with open(h / ".agents/skills/csv/SKILL.md", "a") as f: f.write("Mine.\n")
    return "update csv --original"


# The same for an edit that is merged with the new version, and stays.
def merged(h):
    git_update(h)
    with open(h / ".agents/skills/csv/SKILL.md", "a") as f: f.write("Mine.\n")
    return "update csv --newest"


# The key by which a row is told from others, its source, changes with it.
def dotagents_move(h):
    dotagents_update(h)
    return "update csv --from me/kit --trust"


# The old version goes back to where nothing is, after a person moved the new one away.
def undo_moved(h):
    done(h, git_update(h))
    (h / ".agents/skills/csv").rename(h / "mine")
    return "undo"


# The first skill in the shared folder, which is not there yet.
def first_new(h):
    no_shared(h)
    return "new csv"


# Installing the shipped skill also clears the source of a previous copy that is gone.
def install_skill(h):
    home(h)
    (h / ".agents/wants.toml").write_text('form = 1\n[skills]\nskill-studio = { from = "acme/kit", path = "skills/skill-studio", at = "' + "a" * 40 + '" }\n')
    return "skill"


def undo_new(h):
    done(h, first_new(h))
    return "undo"


CSV = "---\nname: csv\ndescription: About csv.\n---\n"
# Two skills in one change, and in one of them the key that only OpenCode reads.
def many_set(h):
    pdf, _ = home(h)
    file = pdf / "SKILL.md"
    file.write_text(file.read_text().replace("---\n", "---\nmetadata:\n  opencode/autoinvoke: true\n", 1))
    skill(h / ".agents/skills/lint", "lint")
    return "set pdf lint ask"


CASES = [plain_add, undo_add, git_add, undo_git, git_update, npx_update, dotagents_update, dotagents_own, original, merged, dotagents_move, undo_moved, first_new, undo_new, install_skill, middle_undo, many_set, plain_fix, undo_fix, parent_set, parent_undo, parent_redo, copy_undo, copy_remove, history, plain_set, plain_undo, plain_redo, one_remove, plain_remove, undo_remove, redo_remove, npx_remove, dotagents_remove, repo_apply, repo_restore, repo_add, private_folder, no_shared, no_shared_link]
# Cases stopped twice before a whole run.
TWICE = [plain_undo]
# Cases where, after each stop, what history and the two previews pick is held against what was picked before: the same command run again whole must take that one.
PICKS = [plain_undo, plain_redo]
NEXT = ["set", "missing", "ask"]


def fresh(case):
    h = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    return h, case(h).split()


def check(ok, what, said=""):
    global checked
    checked += 1
    if not ok:
        failures.append(f"FAILED: {what}{': ' if said else ''}{said.strip()[:300]}")


class Whole:
    """What the case's command does in a home where nothing is stopped."""

    def __init__(self, case):
        h, cmd = fresh(case)
        self.before = State(h)
        r = run(h, cmd)
        self.code, self.calls, self.after = r.code, r.calls, State(h)
        shutil.rmtree(h)


def named(whole, k):
    number, call, *path = whole.calls[k - 1].split(" ", 2)
    return f"{call} {'/'.join(path[0].split('/')[-2:]) if path else ''}".strip()


def landed(whole, what, h, before, turn_kept):
    """The one state that must hold after a stop and the command that followed. Whether the stopped turn is kept was settled at the stop, before any other command ran."""
    now = State(h)
    if turn_kept:
        check(now.same(whole.after, False), f"{what}: the turn was kept, and the home is not as the whole command leaves it")
    else:
        check(now.same(before, True), f"{what}: the turn was not kept, and the home is not as it was before")


def settled(case, whole, what, h, before, turn_kept, cmd):
    """After a stop and the commands that followed: the one state that must hold, and the history still usable."""
    landed(whole, what, h, before, turn_kept)
    if not turn_kept:
        again = run(h, cmd)
        check(again.code == whole.code and State(h).same(whole.after, False), f"{what}: the same command, run again whole, does not do what it does in a fresh home", again.said)


def trace(h, r):
    """Which calls a run made, without what differs from home to home."""
    return [re.sub(r"\d{8}T\d{6}-\d{3}", "ID", c.partition(" ")[2].replace(str(h), "~")) for c in r.calls]


def picks(h):
    """The change that history offers to redo, and those that `redo` and `undo` name in a preview."""
    rows = json.loads(run(h, ["history", "--json"]).said)["data"]["changes"]
    named = [re.findall(r"change (\d{8}T\d{6}-\d{3})", run(h, [word, "--preview"]).said)[:1] for word in ("redo", "undo")]
    return [[row["id"] for row in rows if ["redo", row["id"]] in [n["args"] for n in row["next"]]], *named]


def stop(case, whole, k, how):
    """One stop at call `k`, then two commands, the first from another folder."""
    global stops
    h, cmd = fresh(case)
    before, was_kept, first = State(h, whole.before.stands), kept(h), picks(h) if case in PICKS else []
    r = run(h, cmd, at=k, how=how)
    turn_kept = kept(h) > was_kept
    stops += 1
    what = f"{case.__name__}, {how} call {k} ({named(whole, k)})"
    if case in PICKS:
        now = picks(h)
        check(now[0] == now[1] and (turn_kept or now == first), f"{what}: history, the previews of redo and of undo pick {now}, and before the stop they picked {first}")
    check(r.fired and (how == "fail" or r.code == -9), f"{what}: the stop did not happen")
    if how == "fail":
        now = State(h)
        told = any(s in r.said for s in SAID_OPEN) and (now.open or now.left)
        true = 0 if turn_kept else 1 if now.files() == before.files() else 4
        check(r.code == true, f"{what}: the command exits with {r.code}, and what is on the disk is {true}", r.said)
        check(now.same(whole.after if turn_kept else before, not turn_kept) or told, f"{what}: the home is not as it must be, and the command did not say a change is open", r.said)
    more = run(h, NEXT, cwd=h / "elsewhere")
    landed(whole, f"{what}, right after the next command, run from another folder", h, before, turn_kept)
    run(h, NEXT)
    settled(case, whole, f"{what}, after the next two commands", h, before, turn_kept, cmd)
    shutil.rmtree(h)
    return trace(h, more)


def stopped(h, what, j, jhow, count=True):
    """The command that takes back, stopped at its call `j`. Nothing when `j` is 0."""
    if j:
        r = run(h, NEXT, at=j, how=jhow)
        kinds["stops of the command that takes back after a change by hand"] += count
        check(r.fired, f"{what}: the stop of the next command at its call {j} ({jhow}) did not happen")
    return f", then the next command stopped at its call {j} ({jhow})" if j else ""


def meddle(case, whole, k, how, j=0, jhow="after"):
    """A kill after call `k`, then a person adds to what the run left: an empty folder in each new folder, each new file written again, or other bits on a new `.agents`."""
    h, cmd = fresh(case)
    before, was_kept = State(h, whole.before.stands), kept(h)
    run(h, cmd, at=k)
    now, mine = State(h, "-"), []
    setup, made = (h / OWN[1]).exists(), h / ".agents" / OURS / "changes"
    if kept(h) == was_kept:
        for rel in [r for r in now.ids if now.ids[r] != before.ids.get(r)]:
            p = h / rel
            if how == "folder" and p.is_dir() and not p.is_symlink():
                (p / "mine").mkdir()
                mine.append(p / "mine")
            if how == "file" and p.is_file() and not p.is_symlink():
                words = p.read_bytes()
                p.unlink()
                p.write_bytes(words)
                mine.append(p)
        # An empty folder where a folder stood that the run moved away.
        for rel in [r for r in before.ids if r not in now.ids and how == "folder"]:
            if (h / rel).parent.is_dir() and not os.path.lexists(h / rel) and f"{rel} " in "\n".join(l for l in before.shape if l.endswith(" folder")) + " ":
                (h / rel).mkdir()
                mine.append(h / rel)
        # While the folder of changes is half made: an empty folder beside it, and a file in it.
        if how == "folder" and made.is_dir() and setup:
            (made.parent / "mine").mkdir()
            (made / ".DS_Store").write_bytes(b"")
            mine += [made.parent / "mine", made / ".DS_Store"]
        if how == "bits" and setup and ".agents" not in before.ids and (h / ".agents").is_dir():
            os.chmod(h / ".agents", 0o700)
            mine.append(h / ".agents")
    ids = [p.lstat().st_ino for p in mine]
    follows = []
    if mine:
        kinds["added by hand"] += 1
        what = f"{case.__name__}, killed after call {k} ({named(whole, k)}), then a {how} changed by hand"
        what += stopped(h, what, j, jhow)
        r = run(h, NEXT)
        follows = trace(h, r)
        if mine[-1].name == ".DS_Store":
            there = [p for p in h.rglob(".DS_Store") if p.lstat().st_ino == ids[-1]]
            check(bool(there) and (h / OWN[1]).exists() and r.code != 0 and any(s in r.said for s in SAID_OPEN), f"{what}: the file must be kept, the note stay, and the command say so", r.said)
            mine, ids = mine[:-1], ids[:-1]
        elif how == "bits":
            check((h / ".agents").is_dir() and stat.S_IMODE((h / ".agents").lstat().st_mode) == 0o700, f"{what}: the bits a person gave the new .agents folder are gone", r.said)
        elif not setup and any(p.parent != h / ".agents" for p in mine):
            check(State(h).open and any(s in r.said for s in SAID_OPEN), f"{what}: the change must stay open, and the command say so", r.said)
        # What a person put in a folder outside the program's own stays there, also in an `.agents` folder that an unfinished setup made.
        check(all(p.exists() and p.lstat().st_ino == i for p, i in zip(mine, ids)), f"{what}: what the person changed is not where they left it", r.said)
    shutil.rmtree(h)
    return follows


def unrelated(case, whole, k, j=0, jhow="after"):
    """A kill after call `k`, then a person installs another skill and writes the notes skill's file again. One command must end the turn."""
    h, cmd = fresh(case)
    before, was_kept = State(h, whole.before.stands), kept(h)
    run(h, cmd, at=k)
    turn_kept = kept(h) > was_kept
    notes = next(p for p in (h / ".agents/skills/notes/SKILL.md", h / ".claude/skills/notes/SKILL.md") if p.exists())
    words = notes.read_bytes()
    notes.unlink()
    notes.write_bytes(words)
    # Where the stopped run made the shared folder itself, or took it away, what is put in there keeps the change open: `meddle` asks that.
    into = ".agents" if (".agents/skills" in before.ids) == (h / ".agents/skills").exists() else ".codex"
    extra = skill(h / into / "skills/extra", "extra")
    ids = [extra.lstat().st_ino, notes.lstat().st_ino]
    kinds["unrelated changes by hand"] += 1
    what = f"{case.__name__}, killed after call {k} ({named(whole, k)}), then another skill installed and the notes file written again"
    what += stopped(h, what, j, jhow)
    r = run(h, NEXT, cwd=h / "elsewhere")
    check([extra.lstat().st_ino, notes.lstat().st_ino] == ids, f"{what}: what the person did is not as they left it")
    now, want = State(h), whole.after if turn_kept else before
    # The home without the person's skill, and without the folders above it where the person made them.
    theirs = [f"{rel} " for rel in (into, f"{into}/skills") if rel not in want.ids] + [f"{into}/skills/extra"]
    now.shape = [line for line in now.shape if not line.startswith(tuple(theirs))]
    for rel in [r for r in now.ids if r not in want.ids or r == str(notes.relative_to(h))]:
        now.ids.pop(rel)
    before.ids.pop(str(notes.relative_to(h)), None)
    # Where there was no `.agents` folder, it is the person's skill that made one, with whatever the settings make of that.
    if ".agents" not in want.ids:
        now.stands = want.stands
    check(now.same(want, not turn_kept), f"{what}: one command did not leave the home as it must be, but for what the person did")
    shutil.rmtree(h)
    return trace(h, r)


def closed(case, whole, k, j=0, jhow="after"):
    """A kill after call `k`, then a person takes the right to write from each new file. They stay, and the change stays open."""
    h, cmd = fresh(case)
    before, was_kept = State(h, whole.before.stands), kept(h)
    run(h, cmd, at=k)
    now = State(h, "-")
    # A copy that was removed, and a skill that was added or removed, move whole, with whatever bits their files have: they are not asked here.
    mine = [h / rel for rel in now.ids if now.ids[rel] != before.ids.get(rel) and (h / rel).is_file() and not (h / rel).is_symlink() and not rel.startswith((".codex/", ".agents/skills/csv/", ".agents/skills/skill-studio/", "r/.agents/skills/"))] if kept(h) == was_kept else []
    for p in mine:
        os.chmod(p, 0o444)
    follows = []
    if mine:
        kinds["files closed to writing"] += 1
        what = f"{case.__name__}, killed after call {k} ({named(whole, k)}), then each new file closed to writing"
        what += stopped(h, what, j, jhow)
        r = run(h, NEXT)
        follows = trace(h, r)
        check(all(p.exists() and p.lstat().st_ino == now.ids[str(p.relative_to(h))] for p in mine), f"{what}: a file closed to writing was taken away", r.said)
        check(State(h).open and any(s in r.said for s in SAID_OPEN), f"{what}: the change must stay open, and the command say so", r.said)
    shutil.rmtree(h)
    return follows


WHERE = ("the home folder", "a repository", "a repository, beside a skill of the home folder with the same name")
SHAPES = ("by a chain of links", "by a path that passes through the folder and ends at another skill", "with the whole skills folder linked")


def leaned(case, whole, k, where, j=0, jhow="after"):
    """A kill after call `k`, the command that takes back stopped at its call `j`, and then a person leans on what the stopped run brought: Claude Code, in the home
    folder or in a repository, gets each skill folder that is there by a link to it. The next command runs from there. The link must go on leading to the skill.
    `where` may instead say the shape of the link: a chain of two links, a path that only passes through the folder, or an agent's whole skills folder linked to the folder above."""
    h, cmd = fresh(case)
    run(h, cmd, at=k)
    what = f"{case.__name__}, killed after call {k} ({named(whole, k)})"
    what += stopped(h, what, j, jhow, False) + f", then Claude Code given each skill folder by a link, in {where}"
    now, base, links = State(h, "-"), h / "work" if where in WHERE[1:] else h, []
    if base != h:
        (base / ".git").mkdir(parents=True)
    # Every skill folder that is there now, also one that a taking back brought again as the very folder it was.
    folders = [h / r for r in now.ids if (h / r / "SKILL.md").is_file() and not (h / r).is_symlink()]
    if where == SHAPES[2]:
        # Each folder that holds skill folders becomes the whole skills folder of an agent that has none yet.
        slots = [p for p in (h / ".claude/skills", h / ".codex/skills", h / ".pi/agent/skills") if not os.path.lexists(p)]
        for above, slot in zip(sorted({f.parent for f in folders}), slots):
            slot.parent.mkdir(parents=True, exist_ok=True)
            slot.symlink_to(os.path.relpath(above, slot.parent))
            # A skill that a stopped `add`, or undo of a `remove`, brought goes again: a link to the whole folder is no link to that skill, and still leads to the folder.
            links += [slot / f.name for f in folders if f.parent == above and f.name not in ("csv", "skill-studio")]
        folders = []
    for folder in folders:
        link = base / ".claude/skills" / f"{folder.name}-{len(links)}"
        link.parent.mkdir(parents=True, exist_ok=True)
        # A skill of Claude Code's own in the home folder under the same name: it may not stand in for the link.
        if where == WHERE[2]:
            skill(h / ".claude/skills" / link.name, re.search(r"^name: (.*)$", (folder / "SKILL.md").read_text(), re.M)[1])
        to = str(folder)
        if where == SHAPES[0]:
            hop = h / "hops" / link.name
            hop.parent.mkdir(exist_ok=True)
            hop.symlink_to(os.path.relpath(folder, hop.parent))
            to = os.path.relpath(hop, link.parent)
        if where == SHAPES[1]:
            to = f"{folder}/../{os.path.relpath(next((f for f in folders if f != folder), folder), folder.parent)}"
        link.symlink_to(to)
        links.append(link)
    if links:
        kinds["links to what a stopped run brought"] += 1
        for n in (1, 2):
            r = run(h, NEXT, cwd=base)
            gone = [str(link).replace(str(h), "~") for link in links if not (link / "SKILL.md").is_file()]
            check(not gone, f"{what}: after {n} more commands a link no longer leads to its skill: {gone}", r.said)
    shutil.rmtree(h)


def raced(case, whole, k, j=0):
    """Just before call `k` of the command, Claude Code gets each skill folder that is there at that instant by a link. With `j`, the command is killed after call `k`
    and the links are made just before call `j` of the command that takes back. The links must lead to their skills when that command ends, and after two more."""
    h, cmd = fresh(case)
    spots = [f"{h}/{above}/{name}" for above in (".agents/skills", ".codex/skills", ".claude/skills") for name in ("pdf", "notes")]
    then = "; ".join(f"[ -f '{p}/SKILL.md' ] && [ ! -L '{p}' ] && mkdir -p '{h}/.claude/skills' && ln -s '{p}' '{h}/.claude/skills/race-{i}'" for i, p in enumerate(spots)) + "; true"
    if j:
        run(h, cmd, at=k)
    r = run(h, NEXT if j else cmd, at=j or k, how="before", then=then)
    links = sorted((h / ".claude/skills").glob("race-*"))
    what = f"{case.__name__}, {f'killed after call {k}, then ' if j else ''}each skill folder linked just before call {j or k} of the {'next ' if j else ''}command"
    check(r.fired, f"{what}: the call was not reached")
    if links:
        kinds["links made just before a call"] += 1
        for n in (0, 1, 2):
            if n:
                r = run(h, NEXT)
            gone = [os.readlink(link).replace(str(h), "~") for link in links if not (link / "SKILL.md").is_file()]
            check(not gone, f"{what}: after {n} more commands a link no longer leads to its skill: {gone}", r.said)
    shutil.rmtree(h)


def filled():
    """A file of the person's own comes to the place of a new link just before the move that would put the link there. It must stay, the command must fail, and nothing else may be left."""
    h, cmd = fresh(plain_add)
    skill(h / ".claude/skills/own", "own")
    whole = run(h, cmd)
    run(h, ["undo"])
    shutil.rmtree(h)
    h, cmd = fresh(plain_add)
    skill(h / ".claude/skills/own", "own")
    before, place = State(h), h / ".claude/skills/csv"
    k = next((n for n, line in enumerate(whole.calls, 1) if line.split()[1] == "rename" and line.endswith("/.claude/skills/csv")), 0)
    r = run(h, cmd, at=k, how="before", then=f"printf mine > '{place}'")
    check(r.fired and r.code != 0 and place.is_file() and not place.is_symlink() and place.read_text() == "mine", f"a file put at a link's place just before call {k} is not there any more", r.said)
    place.unlink(missing_ok=True)
    run(h, NEXT)
    check(State(h).same(before, True), "after a file came to a link's place, the refused command left something behind", r.said)
    shutil.rmtree(h)


def read_later():
    """`fix` of a skill of Codex's own is killed right before its record gets its ending. Then a person links the skill for pi, which reads it only since it is mended. `apply` must not take the mended header away from pi, and must say that the change is still open."""
    def leaf(h):
        file = skill(h / ".codex/skills/leaf", "leaf") / "SKILL.md"
        file.write_text("---\nname: leaf\ndescription: % Read a leaf\n---\nLeaf.\n")
        return "fix leaf"
    h, cmd = fresh(leaf)
    k = next(i for i, call in enumerate(run(h, cmd).calls) if call.endswith("turn.0.kept"))
    shutil.rmtree(h)
    h, cmd = fresh(leaf)
    run(h, cmd, at=k)
    (h / ".pi/agent/skills").mkdir(parents=True)
    (h / ".pi/agent/skills/leaf").symlink_to("../../../.codex/skills/leaf")
    r = run(h, ["apply"])
    check('"% Read a leaf"' in (h / ".codex/skills/leaf/SKILL.md").read_text() and any(s in r.said for s in SAID_OPEN), "a stopped fix, and then pi given the skill: apply takes the mended header away, or does not say that the change is open", r.said)
    shutil.rmtree(h)


def deep(case, whole, k, j, how):
    """A kill after call `k`, the next command stopped at its call `j`, then two commands."""
    h, cmd = fresh(case)
    before, was_kept = State(h, whole.before.stands), kept(h)
    run(h, cmd, at=k)
    turn_kept = kept(h) > was_kept
    r = run(h, NEXT, at=j, how=how)
    kinds["kills of the command that takes back" if how == "after" else "refused calls of the command that takes back"] += 1
    what = f"{case.__name__}, killed after call {k}, the next command stopped at its call {j} ({how})"
    check(r.fired, f"{what}: the stop did not happen")
    run(h, NEXT, cwd=h / "elsewhere")
    landed(whole, f"{what}, right after the command that follows", h, before, turn_kept)
    run(h, NEXT)
    settled(case, whole, what, h, before, turn_kept, cmd)
    shutil.rmtree(h)


def twice(case, whole, k, j=0):
    """The command with call `k` refused, then again with call `j` refused, then two commands. With `j` 0 the second run is whole, and its calls are counted."""
    h, cmd = fresh(case)
    before, was_kept = State(h, whole.before.stands), kept(h)
    first = run(h, cmd, at=k, how="fail")
    calls = 0
    if kept(h) == was_kept:
        second = run(h, cmd, at=j, how="fail") if j else run(h, cmd)
        calls = len(second.calls)
        if j:
            kinds["second refused tries"] += 1
            what = f"{case.__name__}, call {k} refused, then call {j} refused"
            check(first.fired and second.fired, f"{what}: one of the two refusals did not happen")
            turn_kept = kept(h) > was_kept
            run(h, NEXT)
            settled(case, whole, what, h, before, turn_kept, cmd)
    shutil.rmtree(h)
    return calls


def stuck(h, way):
    """A change that no command can settle by itself: `set pdf off --agent codex` killed right before its record got its ending, and Codex's settings written again since. Gives its ID and the way out of it."""
    home(h)
    (h / ".codex/config.toml").write_text('model = "x"\n')
    trial = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    shutil.copytree(h, trial, symlinks=True, dirs_exist_ok=True)
    set_off = "set pdf off --agent codex".split()
    k = next(i for i, call in enumerate(run(trial, set_off).calls) if call.endswith("turn.0.kept"))
    shutil.rmtree(trial)
    run(h, set_off, at=k)
    file = h / ".codex/config.toml"
    file.write_text(file.read_text().replace('"x"', '"y"'))
    id = changes(h)[-1].partition(".")[0]
    return id, ["undo", id, *way]


def way_out(way, k, how):
    """One of the two ways out of a stuck change, stopped at its call `k`, or whole with `k` 0: gives how many calls that makes. Afterwards the history must show the change with both ways, or as taken back,
    in effect with its undo, or let go, and each way it shows must work, also after another command that changes something. Letting go changes no file, before the stop or after."""
    global stops
    h = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    id, cmd = stuck(h, way)
    what = f"a stuck change, {'let go' if way else 'taken back'}, {how} call {k}"
    before = State(h)
    row = lambda: next(c for c in json.loads(run(h, ["history", "--json"]).said)["data"]["changes"] if c["id"] == id)
    both = [["undo", id], ["undo", id, "--let-go"]]
    check([n["args"] for n in row()["next"]] == both, f"{what}: the history must offer both ways before it", str(row()))
    r = run(h, cmd, at=k, how=how)
    if k:
        stops += 1
        kinds["stops on the way out of a stuck change"] += 1
        check(r.fired, f"{what}: the stop did not happen")
    end, held_on = "let-go" if way else "taken-back", row()
    if not k or how == "fail":
        check((r.code == 0) == (held_on["state"] == end), f"{what}: the command exits with {r.code}, and the change is {held_on['state']}", r.said)
    if way:
        check(State(h, "-").files() == before.files(), f"{what}: letting go must change no file")
    run(h, NEXT, cwd=h / "elsewhere")
    now, before = row(), State(h)
    ways = [n["args"] for n in now["next"]]
    check(now["state"] == end or ways == both or (now["state"] == "in-effect" and ways == both[:1]), f"{what}: the history must show the change as {end}, or with its ways out", str(now))
    if now["state"] != end:
        last = run(h, cmd)
        # A change that is in effect by now has nothing to let go of: its undo is the way.
        check(last.code == 0 and row()["state"] == end, f"{what}: the same way, tried again, must work", last.said)
    if way:
        check(State(h).files() == before.files(), f"{what}: letting go again must change no file")
        check(run(h, "set pdf auto".split()).code == 0, f"{what}: the skill can be set again")
    settings, wants = (h / ".codex/config.toml").read_text(), h / ".agents/wants.toml"
    check('model = "y"' in settings and (way or "pdf" not in settings) and "pdf" not in (wants.read_text() if wants.exists() and not way else ""), f"{what}: what Codex wrote must stay, and what the change wrote go", settings)
    shutil.rmtree(h)
    return len(r.calls)


def turned_off(redo):
    """pdf turned off for every agent, beside a model in Claude Code's settings, and with `redo` taken back: gives the home, the change's ID, and the two commands that take it back and make it again, the one to stop first."""
    h = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    home(h)
    skill(h / ".claude/skills/own", "own")
    (h / ".claude/settings.json").write_text('{\n  "model": "x"\n}\n')
    done(h, "set pdf off")
    id = changes(h)[-1].partition(".")[0]
    undo, again = ["undo", id], ["redo"]
    if redo:
        done(h, " ".join(undo))
    return h, id, *((again, undo) if redo else (undo, again))


def other_model(h):
    """The person's own edit, in a file the change writes and not of a key it writes."""
    file = h / ".claude/settings.json"
    file.write_text(file.read_text().replace('"x"', '"y"'))


def on_disk(h):
    """Every file outside the program's own, how the agents stand, and Claude Code's settings by what they say: an object left empty says nothing."""
    now, settings = State(h), json.loads((h / ".claude/settings.json").read_text())
    return [line for line in now.shape if not line.startswith(".claude/settings.json ")] + [f"{k}: {v}" for k, v in settings.items() if v != {}] + [now.stands]


def gone_on(redo, k=0, how="after", other_first=False, want=()):
    """`undo` or `redo` stopped at its call `k`, then the other model, then the same command again, the opposite one, and the same: the disk after each is `want`. With `other_first` the opposite one comes
    first. With `k` 0 the command runs whole: gives its calls and the disk after each."""
    global stops
    h, id, cmd, other = turned_off(redo)
    was_kept = kept(h)
    r = run(h, cmd, at=k, how=how)
    turn_kept = kept(h) > was_kept
    other_model(h)
    what = f"{cmd[0]} of a skill turned off, {how} call {k}, then another model written by hand"
    if k:
        stops += 1
        kinds["stops with the settings changed by hand"] += 1
        check(r.fired, f"{what}: the stop did not happen")
    seen, steps = [], [other, cmd, other] if other_first else [cmd, other, cmd]
    for n, step in enumerate(steps):
        # What is there already is not asked for again: only `undo` with an ID takes that.
        if not (n == 0 and step == cmd and turn_kept):
            got = run(h, step)
            check(got.code == 0, f"{what}: {', then '.join(s[0] for s in steps[:n + 1])} must work", got.said)
        seen.append(on_disk(h))
        if k:
            check(seen[n] == want[step == other], f"{what}: after {', then '.join(s[0] for s in steps[:n + 1])} the disk must be as the whole commands leave it", str(set(seen[n]) ^ set(want[step == other])))
    shutil.rmtree(h)
    return r.calls, seen


SKILLS = [f"t{n:02}" for n in range(1, 23)]
TAKES = 'echo "$1" >> "$HOME/tools/asked"; mv "$1" "$HOME/.Trash/"'
REFUSES = 'echo "$1" >> "$HOME/tools/asked"; exit 1'


def tree(p):
    return [(str(q.relative_to(p)), stat.S_IMODE(q.lstat().st_mode), os.readlink(q) if q.is_symlink() else q.read_bytes() if q.is_file() else "") for q in [p, *sorted(p.rglob("*"))]]


def trash_tool(h, does):
    """The stand-in for the Mac's `trash`, which `run` names. Only a home with a `.Trash` makes the program ask for one."""
    (h / "tools").mkdir(exist_ok=True)
    (h / "tools/trash").write_text(f"#!/bin/sh\n{does}\n")
    os.chmod(h / "tools/trash", 0o755)


def full_home(does):
    """A home where the newest 20 changes keep a folder, the IDs of the two oldest, and what each skill holds. The first skill has a second copy."""
    h = Path(tempfile.mkdtemp(dir=BASE)).resolve()
    for name in SKILLS:
        at = skill(h / ".agents/skills" / name, name)
        (at / "scripts").mkdir(mode=0o750)
        (at / "scripts/run.sh").write_text(name)
        (at / "run").symlink_to("scripts/run.sh")
    was = {name: tree(h / ".agents/skills" / name) for name in SKILLS}
    shutil.copytree(h / ".agents/skills" / SKILLS[0], h / ".claude/skills" / SKILLS[0], symlinks=True)
    done(h, *(f"remove {name}" for name in SKILLS[:20]))
    (h / ".Trash").mkdir()
    trash_tool(h, does)
    return h, sorted(changes(h))[:2], was


def copies_of(h, name):
    """Every place that has the folder of a skill, whatever the folder is called there: its own, a change's, or the Trash."""
    return [p.parent for p in h.rglob("SKILL.md") if p.read_text().startswith(f"---\nname: {name}\n")]


def handed(does, k, how, then, j=0, jhow="after"):
    """The 21st removal, stopped at call `k` once its turn is kept, while the parcel of the oldest is on its way to the Trash. Then history offers its undo when and only when it is still here. That undo, or the next removal, which sends what was not sent yet, is stopped at its call `j` too."""
    global stops
    more = None
    h, (oldest, second), was = full_home(does)
    r = run(h, ["remove", SKILLS[20]], at=k or None, how=how)
    what = f"the way to the Trash ({'taken' if does == TAKES else 'refused'}), {how} call {k}"
    if k:
        stops += 1
        check(r.fired and (how == "fail" or r.code == -9), f"{what}: the stop did not happen")
    check(not k or how != "fail" or r.code == 0, f"{what}: the removal itself went well, and the command exits with {r.code}", r.said)
    homes = [h / ".agents/skills" / SKILLS[0], h / ".claude/skills" / SKILLS[0]]
    taken = lambda name: [p for p in copies_of(h, name) if h / ".Trash" in p.parents]

    def whole(when):
        for name in SKILLS:
            at, many = copies_of(h, name), 2 if name == SKILLS[0] else 1
            check(len(at) == many and all(tree(p) == was[name] for p in at) and len(taken(name)) in (0, many), f"{what}, {when}: every copy of {name} must be whole, all here or all in the Trash, and they are at {at}")
        row = next(row for row in json.loads(run(h, ["history", "--json"]).said)["data"]["changes"] if row["id"] == oldest)
        here = not taken(SKILLS[0])
        check(bool(row["next"]) == here == (run(h, ["undo", oldest, "--preview"]).code == 0) and (here or "went to the Trash" in row["why"]), f"{what}, {when}: history must offer the undo while the copies are here, and else say where they are", str(row))
        return here

    here = whole("right after")
    at = [str(p.relative_to(h)).replace(oldest, "ID") for p in copies_of(h, SKILLS[0])]
    if then == "undo" and here:
        back = more = run(h, ["undo", oldest], at=j or None, how=jhow)
        if j:
            what += f", and the undo, {jhow} call {j}"
            check(more.fired, f"{what}: the stop did not happen")
            for name in SKILLS[:21]:
                check(all(tree(p) == was[name] for p in copies_of(h, name)) and len(copies_of(h, name)) == (2 if name == SKILLS[0] else 1), f"{what}: every copy of {name} must be whole", str(copies_of(h, name)))
            back = run(h, ["undo", oldest])
        check(back.code == 0 and sorted(copies_of(h, SKILLS[0])) == homes, f"{what}: the undo that history offers must bring both copies back", back.said)
    if then == "next":
        trash_tool(h, TAKES)
        more = run(h, ["remove", SKILLS[21]], at=j or None, how=jhow)
        if j:
            what += f", and the next removal, {jhow} call {j}"
            check(more.fired, f"{what}: the stop did not happen")
            whole("right after")
            run(h, ["undo"])
            more = run(h, ["remove", SKILLS[21]])
        check(more.code == 0, f"{what}: the next removal must work", more.said)
        whole("after the next removal")
        asked = (h / "tools/asked").read_text().splitlines() if (h / "tools/asked").exists() else []
        noted = [any((h / ".agents" / OURS / "changes" / i).glob("skill-studio-sent*")) for i in (oldest, second)]
        check(noted == [True, True] and len(asked) == len(set(asked)) <= 2, f"{what}: each of the two oldest is sent once, and no other", str((noted, asked)))
        check(k or j or asked and len(taken(SKILLS[1])) == 1, f"{what}: with no stop the second one is in the Trash", str(asked))
    shutil.rmtree(h)
    return r.calls, more.calls if more else [], at


def on_the_way(calls):
    """The numbers of the calls that a removal makes after its turn was kept and its change's folder got its name."""
    first = max(n for n, c in enumerate(calls, 1) if ".making" in c)
    return range(first + 1, len(calls) + 1)


# The checks that are no case of CASES, each with the commands it is about.
EXTRAS = {"filled": {"add"}, "read_later": {"fix", "apply"}, "stuck": {"set", "undo"}, "handed": {"remove", "undo"}, "gone_on": {"set", "undo", "redo"}}


def about(case):
    """The commands a case is about: the one it stops, and for `undo` and `redo` also the one whose change that is, the last one its home was built with."""
    global SETUP
    SETUP = []
    try:
        h, cmd = fresh(case)
    except Exception:
        # A command that builds the home fails in this program: said by `only`, since what the case is about is then not known.
        return {f"not known, as `{' '.join(SETUP[-1:])}` fails while its home is built"}
    finally:
        made, SETUP = [word for word in SETUP if word not in ("undo", "redo")], None
    shutil.rmtree(h)
    return {cmd[0], *(made[-1:] if cmd[0] in ("undo", "redo") else [])}


def only():
    """The names of the cases and of the other checks that CUTS_ONLY asks for, or nothing when it asks for all. A word nobody knows ends the run: a part that checks nothing must not look like one that passed."""
    names = {c.__name__: None for c in CASES} | EXTRAS
    if not QUICK:
        return None
    if all(word in names for word in QUICK):
        return set(QUICK)
    names = {name: of or about(next(c for c in CASES if c.__name__ == name)) for name, of in names.items()}
    words = sorted({word for of in names.values() for word in of})
    unknown = [word for word in QUICK if word not in names and word not in words]
    for word in words:
        if unknown or word.startswith("not known"):
            print(f"{word}: {' '.join(name for name, of in names.items() if word in of)}")
        # Such a case may be one that was asked for. The cases that are known run, and the part then fails.
        if word.startswith("not known") and QUICK != ["list"]:
            failures.append(f"FAILED: {' '.join(name for name, of in names.items() if word in of)}: {word}, so it is not known whether CUTS_ONLY asks for them")
    if unknown and QUICK != ["list"] and any(word.startswith("not known") for word in words):
        # The word may be the command of a case whose home cannot be built: what is known runs, and the part fails.
        failures.append(f"FAILED: CUTS_ONLY names {' and '.join(unknown)}, and no case that is known is about it")
    elif unknown:
        if QUICK == ["list"]:
            sys.exit(0)
        sys.exit(f"FAILED: CUTS_ONLY names {' and '.join(unknown)}, which is no command above and no case. A command that writes and has no word runs the words of the command it writes as, or gets a case of its own")
    return {name for name, of in names.items() if name in QUICK or of & set(QUICK)}


jobs_all = []


def go(pool, *job):
    """Starts one check. Every one is waited for at the end, so a check that broke is a failure, not a silence."""
    jobs_all.append(pool.submit(*job))
    return jobs_all[-1]


def got(job, none):
    """What a check gave back, or `none` when it broke: that is counted as a failure at the end."""
    return none if job.exception() else job.result()


KEEP, KEPT, AGAIN = os.environ.get("CUTS_KEEP"), {}, []


# What a result that was written down holds for: this very program, library and script, as they were when the run began. A script changed while it runs is still the old one.
def mark():
    return hashlib.sha256(b"".join(Path(p).read_bytes() for p in (BIN, LIB, __file__))).hexdigest()


THIS = mark()


def kept_before():
    """With CUTS_KEEP, the cases that a run of the same program and checks passed before, which was cut off or went on to fail elsewhere."""
    if KEEP and Path(KEEP).exists():
        for line in Path(KEEP).read_text().splitlines():
            row = json.loads(line)
            if row["for"] == THIS:
                KEPT[row["name"]] = row


def part(name, start):
    """One case, or one of the other checks, run to its end before the next begins. With CUTS_KEEP it is written down once all of it passed, with what it counted,
    and one that is written down is not run again: its numbers are added, so the whole check is still held to every kind of check."""
    global checked, stops
    if name in KEPT:
        checked, stops = checked + KEPT[name]["checked"], stops + KEPT[name]["stops"]
        for kind, n in KEPT[name]["kinds"].items():
            kinds[kind] += n
        AGAIN.append(name)
        return
    was, first = (checked, stops, dict(kinds), len(failures)), len(jobs_all)
    start()
    concurrent.futures.wait(jobs_all[first:])
    if KEEP and mark() != THIS:
        # A program built again in its place: what ran since is of no one program.
        failures.append(f"FAILED: the program, the library or this script changed while {name} ran, so nothing more is written down")
    if KEEP and len(failures) == was[3] and checked > was[0] and not any(job.exception() for job in jobs_all[first:]):
        with open(KEEP, "a") as f:
            f.write(json.dumps({"for": THIS, "name": name, "checked": checked - was[0], "stops": stops - was[1], "kinds": {kind: n - was[2][kind] for kind, n in kinds.items()}}) + "\n")


def every_stop(pool, case):
    """All that is tried with one case: its command stopped at each of its calls, and what follows each stop."""
    whole = Whole(case)
    n, jobs, hands, seconds = len(whole.calls), [], [], []
    check(n, f"{case.__name__}: the whole command makes no call that changes the disk, so it was stopped nowhere")
    for k in range(1, n + 1):
        jobs.append((go(pool, stop, case, whole, k, "after"), k))
        go(pool, stop, case, whole, k, "fail")
        if whole.calls[k - 1].split()[1] == "write":
            go(pool, stop, case, whole, k, "tear")
        if whole.calls[k - 1].split()[1] in ("flush", "fsync"):
            continue
        for how in ("folder", "file", "bits"):
            hands.append((go(pool, meddle, case, whole, k, how), (meddle, case, whole, k, how)))
        hands.append((go(pool, unrelated, case, whole, k), (unrelated, case, whole, k)))
        hands.append((go(pool, closed, case, whole, k), (closed, case, whole, k)))
        go(pool, raced, case, whole, k)
        if case in TWICE:
            seconds.append((go(pool, twice, case, whole, k), k))
    # The second try is refused at each call it really makes, after the first refusal.
    for job, k in seconds:
        for j in range(1, got(job, 0) + 1):
            go(pool, twice, case, whole, k, j)
    # The command that takes back is stopped at each of its calls: after the kill alone, and after what a person did then. Stops after which it makes the very same calls are tried once.
    tried = set()
    for job, again in [(job, (deep, case, whole, k)) for job, k in jobs] + hands:
        follows = (again[0], again[4:], tuple(got(job, [])))
        if follows in tried:
            continue
        tried.add(follows)
        for j in range(1, len(follows[2]) + 1):
            go(pool, *again, j, "after")
            go(pool, *again, j, "fail")
        # What the stopped run brought is leaned on at each point of the taking back, before the taking back's next exchange.
        for where in WHERE + SHAPES if again[0] is deep else ():
            for j in range(len(follows[2]) + 1):
                go(pool, leaned, case, whole, again[3], where, j, "after")
                if where in WHERE:
                    go(pool, leaned, case, whole, again[3], where, j, "fail")
        # And a link is made just before each call of the taking back, after its look and before its move among them.
        for j in range(1, len(follows[2]) + 1) if again[0] is deep else ():
            go(pool, raced, case, whole, again[3], j)


def ways_out(pool):
    """Each way out of a stuck change, stopped at each of its calls."""
    for way in ([], ["--let-go"]):
        for k in range(1, way_out(way, 0, "after") + 1):
            go(pool, way_out, way, k, "after")
            go(pool, way_out, way, k, "fail")


def on_the_way_out(pool):
    """A removal that sends the oldest one to the Trash, stopped at each call after its turn is kept, and what comes next stopped too."""
    for does in (TAKES, REFUSES):
        calls = handed(does, 0, "after", "")[0]
        first = [(go(pool, handed, does, k, how, then), k, how, then) for k in on_the_way(calls) for how in ("after", "fail", "tear") for then in ("undo", "next") if how != "tear" or " write " in calls[k - 1]]
        # What comes next is stopped too, the undo at each call by which it puts the copies back: once for each place where the first stop left the copies.
        tried = set()
        for job, k, how, then in first:
            calls, more, at = got(job, ([], [], []))
            if more and (tuple(at), len(more), then) not in tried:
                tried.add((tuple(at), len(more), then))
                for j in on_the_way(more) if then == "next" else range(1, next(n for n, c in enumerate(more, 1) if "/record" in c)):
                    go(pool, handed, does, k, how, then, j, "after")
                    go(pool, handed, does, k, how, then, j, "fail")


def gone_on_each(pool):
    """`undo` and `redo` of a skill turned off for every agent, stopped at each of their calls."""
    for redo in (False, True):
        calls, want = gone_on(redo)
        for k in range(1, len(calls) + 1):
            for how in ("after", "fail"):
                go(pool, gone_on, redo, k, how, False, want)
                # A stopped redo may be taken back at once, by the change's ID. `redo` names none, and a stopped undo is not there to redo.
                if redo:
                    go(pool, gone_on, redo, k, how, True, want)


def main():
    started, ONLY = time.time(), only()
    kept_before()
    probe, cmd = fresh(plain_set)
    r = run(probe, cmd, at=1)
    shutil.rmtree(probe)
    if not (r.fired and r.code == -9 and r.calls):
        sys.exit("FAILED: the cut library is not loaded into the program: no call was counted and no stop happened")
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("CUTS_WORKERS", "6"))) as pool:
        for case in [c for c in CASES if ONLY is None or c.__name__ in ONLY]:
            part(case.__name__, lambda: every_stop(pool, case))
        for name, start in (("filled", lambda: go(pool, filled)), ("read_later", lambda: go(pool, read_later)), ("stuck", lambda: ways_out(pool)), ("handed", lambda: on_the_way_out(pool)), ("gone_on", lambda: gone_on_each(pool))):
            if ONLY is None or name in ONLY or ONLY & {"filled": {"plain_add"}, "read_later": {"plain_fix"}}.get(name, set()):
                part(name, start)
    for job in jobs_all:
        if job.exception():
            failures.append(f"FAILED: a check broke: {job.exception()!r}")
    for line in sorted(set(failures))[:60]:
        print(line)
    minutes, seconds = divmod(round(time.time() - started), 60)
    print(f"Took {minutes} min {seconds} s with {os.environ.get('CUTS_WORKERS', '6')} at a time.")
    if AGAIN:
        print(f"Not run again, as a run of this very program and these checks passed them before: {' '.join(AGAIN)}.")
    if ONLY is not None:
        print(f"A part, not the whole check: {' '.join(sorted(ONLY))}.")
    ran = len(CASES) if ONLY is None else f"{len([c for c in CASES if c.__name__ in ONLY])} of {len(CASES)}"
    print(f"{checked} checks after {stops} stops in {ran} commands, with {', '.join(f'{n} {k}' for k, n in kinds.items())}: {len(failures)} failed")
    # The whole check also fails when one kind of check never ran. A part has only the kinds its cases make.
    sys.exit(1 if failures or not checked or (ONLY is None and (not stops or not all(kinds.values()))) else 0)


main()
