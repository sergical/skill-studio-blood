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
def now(home): return {str(p.relative_to(home)): os.readlink(p) if p.is_symlink() else p.read_bytes() for p in home.rglob("*") if (p.is_symlink() or p.is_file()) and "skill-studio-blood" not in str(p) and ".git/" not in str(p)}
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
NAMES = ("pdf", "csv", "doc")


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


def kept():
    home = new("dot", "dot"); d = home / ".agents"; do(home, "set", "pdf", "ask"); edit(home); was = now(home)
    look = do(home, "own", "pdf", "doc", "--preview"); held = now(home) == was; a = do(home, "own", "pdf", "doc"); after = now(home); state = do(home, "list", "pdf")["data"]["skills"][0]["all"]["state"]
    # When this fails: `owned` in app/own.blood, or `dotagents_says`.
    case("dotagents: own takes two skills out of its row and its lock, writes where they are from, and leaves the files and the choice", held and look["end"] == a["end"] == "Done" and {k for k in after.keys() | was.keys() if after.get(k) != was.get(k)} == {".agents/agents.toml", ".agents/agents.lock", ".agents/wants.toml", ".agents/skills/pdf/guide.txt", ".agents/skills/doc/terms.txt"}
        and 'exclude = ["doc", "pdf"]' in (d / "agents.toml").read_text() and re.findall(r"\[skills.(\w+)", (d / "agents.lock").read_text()) == ["csv"] and f'pdf = {{ all = "ask", from = "acme/kit", path = "skills/pdf", at = "{FIRST}" }}' in (d / "wants.toml").read_text() and state == "ask", [look, a, (d / "wants.toml").read_text(), state])
    # When this fails: `freed`.
    case("... and a link into dotagents' own copy of the source is one within the skill, or a file", after[".agents/skills/pdf/guide.txt"] == "steps.txt" and after[".agents/skills/doc/terms.txt"] == b"Terms.\n", after)
    back = do(home, "undo"); undone = now(home) == was; again = do(home, "redo"); case("... and undo brings back every byte, and redo makes it again", undone and "writes over your edits" in back["said"] and again["end"] == "Done" and now(home) == after, [back, again])
    edit(home, "More.\n"); do(home, "undo"); case("... and an edit made after own is there after its undo", now(home) == was | {".agents/skills/pdf/SKILL.md": was[".agents/skills/pdf/SKILL.md"] + b"More.\n"}, now(home))

    home = new("npx", "npx"); shared = home / ".agents/skills/pdf"; edit(home)
    for at in (".cursor", ".elsewhere"): shutil.copytree(shared, home / at / "skills/pdf")
    was = now(home); a = do(home, "own", "pdf"); links = {at: os.readlink(home / at / "skills/pdf") for at in (".cursor", ".elsewhere")}; lock = json.loads((home / ".agents/.skill-lock.json").read_text()); do(home, "undo")
    # When this fails: `owned`, or `Source.copies`.
    case("npx skills: its record lets go of it, copies that hold the same become links to the shared folder, and undo brings back every byte", a["end"] == "Done" and list(lock["skills"]) == ["csv", "doc"] and set(links.values()) == {"../../.agents/skills/pdf"} and now(home) == was, [a, links])
    write(home / ".cursor/skills/pdf/notes.txt", "Other.\n"); was = now(home); a = do(home, "own", "pdf")
    case("... and with a copy that holds something else nothing is changed, and both are named", a["end"] == "Failed" and now(home) == was and ["remove", "~/.cursor/skills/pdf"] in offers(a), a)

    home = new("alone", "npx"); (home / ".claude/skills").unlink(); (home / ".agents/skills").rename(home / ".claude/skills"); a = do(home, "own", "pdf"); edit_at = home / ".claude/skills/pdf"; b = do(home, "update", "pdf")
    # When this fails: `others` of `Record` in sources/sources.blood, or `spots_of`.
    case("one that npx skills put there for one agent alone stays in that agent's folder, and update finds it", a["end"] == b["end"] == "Done" and "Newer." in (edit_at / "SKILL.md").read_text() and not (home / ".agents/skills").exists(), [a, b])

    home = new("hash", "npx"); file = home / ".agents/.skill-lock.json"; file.write_text(re.sub(r'\s+"commit": "\w+",', "", file.read_text())); edit(home); a = do(home, "own", "pdf", "csv"); told = {k["name"]: k["edited"] for s in do(home, "outdated")["data"]["sources"] for k in s["skills"] if s["installer"] == "skill-studio"}; b = do(home, "update", "csv"); text = (home / ".agents/wants.toml").read_text()
    # When this fails: `tree` of `Came` in wants/wants.blood, or `came_of`.
    case("from a record without a commit the hash of the folder is kept, which tells what was edited, and an update puts the commit in its place", a["end"] == b["end"] == "Done" and told == {"pdf": True, "csv": False} and re.search(r"csv = .*at = ", text) and text.count("tree = ") == 1, [a, told, b, text])


def in_repo():
    home = new("repo", "dot", at="p"); top = home / "p"; edit(top); was = now(home); a = do(home, "own", "pdf", "--here", at=top); ignored = (top / ".agents/.gitignore").read_text(); seen = git(top, "status", "--short", "-uall"); do(home, "undo", at=top)
    # When this fails: `own`, or the lines of `.agents/.gitignore` in `dotagents_says`.
    case("in a repo git sees the skill from then on, and the answer says what the others get", a["end"] == "Done" and "/skills/pdf" not in ignored and ".agents/skills/pdf/SKILL.md" in seen and ".agents/skills/csv" not in seen and "no installer brings pdf for the others" in a["said"] and "commit ~/p/.agents/skills/pdf too" in a["said"] and now(home) == was, [a, seen])


def nothing_to_do():
    home = new("idle", "npx"); do(home, "own", "pdf"); write(home / ".agents/skills/mine/SKILL.md", text_of("mine")); do(home, "add", "acme/kit", "tool", "--trust"); was = now(home); all = [do(home, "own", n) for n in ("pdf", "mine", "tool")]
    # When this fails: `owned`.
    case("own twice, of one made by hand and of one from add says in a sentence that it is so already", all_done(all) and now(home) == was and [("wants.toml says that it is from acme/kit" in a["said"], "made by hand" in a["said"]) for a in all] == [(True, False), (False, True), (True, False)], all)


def all_done(all): return {a["end"] for a in all} == {"Done"}


def elsewhere():
    home = new("chezmoi", "dot"); other = home / ".local/share/chezmoi/private_dot_agents/agents.toml.tmpl"; write(other, "x"); a = do(home, "own", "pdf")
    home = new("link", "dot"); file = home / ".agents/agents.toml"; (home / "dots").mkdir(); file.rename(home / "dots/agents.toml"); file.symlink_to("../dots/agents.toml"); b = do(home, "own", "pdf")
    # When this fails: `kept_by`.
    case("the file from which chezmoi writes agents.toml is named, and so is the one that a link leads to", "from ~/.local/share/chezmoi/private_dot_agents/agents.toml.tmpl" in a["said"] and "is a link to ~/dots/agents.toml" in b["said"] and 'exclude = ["pdf"]' in (home / "dots/agents.toml").read_text() and file.is_symlink(), [a, b])


def original():
    for of in ("npx", "dot"):
        home = new("original-" + of, of); do(home, "set", "pdf", "ask"); edit(home); write(home / ".agents/skills/pdf/extra.txt", "e\n"); was = now(home); shared = home / ".agents/skills/pdf"
        all = do(home, "outdated"), do(home, "update", "pdf"), do(home, "update", "--all", "--preview")
        said = [["own", "pdf"] in offers(a) and any("writes over it" in n["say"] for n in a["next"]) for a in all]
        # When this fails: `can_update` in app/outdated.blood, or `may` in app/update.blood.
        case(f"{of}: outdated and update say that the installer writes over an edit, and offer own", said == [True] * 3 and ["update", "pdf", "--original"] in offers(all[1]) and now(home) == was, all)
        look = do(home, "update", "pdf", "--original", "--preview"); held = now(home) == was; a = do(home, "update", "pdf", "--original"); text = (shared / "SKILL.md").read_text()
        # When this fails: `Shelf.edited` in fetch/compare.blood, or `read_new`.
        case("... --original brings the newest without the edits, its preview names their files, and the choice stays", held and [x["data"]["updates"][0]["given_up"] for x in (look, a)] == [["SKILL.md", "extra.txt"]] * 2 and "would be given up: SKILL.md and extra.txt" in look["said"] and "Newer." in text and "Mine." not in text and "disable-model-invocation: true" in text and not (shared / "extra.txt").exists() and ["undo"] == offers(a)[0][:1], [look, a, text])
        do(home, "undo"); first = now(home) == was; do(home, "own", "pdf"); mine = now(home); do(home, "update", "pdf", "--original"); do(home, "undo"); second = now(home) == mine; do(home, "undo")
        case("... and undo brings back every byte, also of own and --original, the newest first", [first, second, now(home) == was] == [True] * 3, [first, second])
        do(home, "update", "pdf", "--original"); edit(home); a = do(home, "update", "pdf", "--original")
        case("... and with nothing newer it still gives up the edit", a["end"] == "Done" and "Mine." not in (shared / "SKILL.md").read_text(), a)
    home = new("wrong", "npx"); edit(home); was = now(home); codes = [start(home, home, PROGRAM, "update", *w, "--original").returncode for w in (["--all"], ["acme/kit"])]
    case("... and it is never for all, or for a whole source", 0 not in codes and now(home) == was, codes)


def described(top, name="pdf"): at = top / f".agents/skills/{name}/SKILL.md"; at.write_text(at.read_text().replace(f"About {name}.", f"My {name}."))
def lines_of(a): return [(o["path"], o["here"] and (o["here"]["from"], o["here"]["lines"]), o["there"] and (o["there"]["from"], o["there"]["lines"])) for l in a["data"]["left"] for o in l.get("overlaps", [])]


def placed(name, **skills):
    """A home where `add` put each of `skills` at the first commit, by its name and its folder in the source."""
    home = new(name, "npx"); at = home / ".agents/skills"; write(home / ".agents/wants.toml", "form = 1\n\n[skills]\n" + "".join(f'{n} = {{ from = "acme/kit", path = "skills/{p}", at = "{FIRST}" }}\n' for n, p in skills.items()))
    for n, p in skills.items(): shutil.copytree(OLD / "skills" / p, at / n, symlinks=True)
    return home, at


def merged():
    home = new("merge", "npx"); shared = home / ".agents/skills/pdf"; do(home, "own", "pdf"); do(home, "set", "pdf", "ask"); described(home); write(shared / "notes.txt", "Mine.\n"); was = now(home); seen = do(home, "outdated", "pdf")
    look = do(home, "update", "pdf", "--preview"); held = now(home) == was; a = do(home, "update", "pdf"); text = (shared / "SKILL.md").read_text(); wants = (home / ".agents/wants.toml").read_text(); state = do(home, "list", "pdf")["data"]["skills"][0]["all"]["state"]
    # When this fails: `merged` in app/merge.blood, or `merges` in `read_new`.
    case("update brings what is new in a skill of the person's own together with their edits, and the choice and the new commit are there", held and ["update", "pdf"] in offers(seen) and look["end"] == a["end"] == "Done" and [x["data"]["updates"][0]["kept"] for x in (look, a)] == [["SKILL.md", "notes.txt"]] * 2 and "My pdf." in text and "Newer." in text and text.count("disable-model-invocation: true") == 1 and state == "ask" and (shared / "notes.txt").read_text() == "Mine.\n" and (shared / "steps.txt").read_text() == "two\n" and f'at = "{LAST}"' in wants, [look, a, text, wants])
    after = now(home); again = do(home, "update", "pdf"); still = now(home) == after; do(home, "undo"); undone = now(home) == was; do(home, "redo")
    case("... then it is the newest, undo brings back every byte, and redo makes it again", "The newest already" in again["said"] and still and undone and now(home) == after, again)

    home = new("overlap", "npx"); shared = home / ".agents/skills/pdf"; do(home, "own", "pdf"); do(home, "set", "pdf", "ask"); described(home); edit(home); was = now(home); look = do(home, "update", "pdf", "--preview"); a = do(home, "update", "pdf")
    # When this fails: `joined`, or what `read_new` does with `overlaps`.
    case("where both changed the same lines nothing is written, and the answer has the file, both sides' lines and three ways on", [x["end"] for x in (look, a)] == ["Failed"] * 2 and now(home) == was and [lines_of(x) for x in (look, a)] == [[("SKILL.md", (7, ["Mine."]), (7, ["Newer."]))]] * 2 and "SKILL.md, line 7 here and line 7 in the new version" in a["said"] and offers(a) == [["update", "pdf", "--mine"], ["update", "pdf", "--original"], ["update", "pdf"]], [look, a])
    b = do(home, "update", "pdf", "--mine"); text = (shared / "SKILL.md").read_text(); wants = (home / ".agents/wants.toml").read_text(); mine = now(home); c = do(home, "update", "pdf"); do(home, "undo")
    case("... --mine keeps the person's lines there and takes all the rest, once, and undo brings back every byte", b["end"] == c["end"] == "Done" and "Mine." in text and "Newer." not in text and "My pdf." in text and (shared / "steps.txt").read_text() == "one\n" and mine[".agents/skills/pdf/steps.txt"] == b"two\n" and f'at = "{LAST}"' in wants and "yours is in its place" in b["said"] and "The newest already" in c["said"] and now(home) == was, [b, text, c])
    at = shared / "SKILL.md"; at.write_text(at.read_text().replace("Mine.\n", "Newer.\nMine.\n")); a = do(home, "update", "pdf"); at.write_text(at.read_text().replace("Newer.\nMine.\n", "Newer.\n")); b = do(home, "update", "pdf")
    case("... and once their lines say the same it goes without --mine", a["end"] == "Failed" and b["end"] == "Done" and "My pdf." in at.read_text(), [a, b])

    home = new("both", "npx"); do(home, "own", "pdf", "csv"); described(home, "csv"); edit(home); was = now(home); a = do(home, "update", "--all"); after = now(home)
    case("update --all merges the skills without an overlap, and names the one that stays", a["end"] == "Partial" and [u["name"] for u in a["data"]["updates"] if u.get("kept")] == ["csv"] and "pdf" in [l["id"].split("/")[-1] for l in a["data"]["left"]] and lines_of(a) and all(after[k] == was[k] for k in was if "/pdf/" in k) and b"My csv." in after[".agents/skills/csv/SKILL.md"] and b"Newer." in after[".agents/skills/csv/SKILL.md"], a)

    # Whole files, each changed by one side or by both.
    home, at = placed("kinds", kinds="kinds"); at /= "kinds"
    (at / "run.sh").chmod(0o755); (at / "mine-gone.txt").unlink(); (at / "their-gone.txt").write_text("Mine.\n"); (at / "their-change.txt").unlink(); (at / "picture").write_bytes(b"\0mine"); (at / "refs/a.txt").rename(at / "refs/b.txt"); (at / "mine-link.txt").unlink(); (at / "mine-link.txt").symlink_to("run.sh"); write(at / "own/new.txt", "Mine.\n"); (at / "same.txt").write_text("New.\n")
    was = now(home); a = do(home, "update", "kinds"); whys = {o["path"]: o["why"] for l in a["data"]["left"] for o in l["overlaps"]}; held = now(home) == was; b = do(home, "update", "kinds", "--mine"); got = {str(p.relative_to(at)): os.readlink(p) if p.is_symlink() else p.read_bytes() for p in at.rglob("*") if p.is_symlink() or p.is_file()}
    # When this fails: `way_of`, or the end of `merged`.
    case("a file that one deleted and the other changed, and one that is no text, are overlaps, in words", held and a["end"] == "Failed" and whys == {"picture": "you changed it, and the new version changed it. It is not text.", "their-change.txt": "you deleted it, and the new version changed it.", "their-gone.txt": "you changed it, and the new version deleted it."}, a)
    case("... and with --mine the person's stands there, and each file that one side alone added, deleted, renamed, linked or made to run is as that side has it", b["end"] == "Done" and got == {"SKILL.md": text_of("kinds", "Newer.\n").encode(), "run.sh": b"new\n", "their-gone.txt": b"Mine.\n", "picture": b"\0mine", "refs/b.txt": b"a\n", "mine-link.txt": "run.sh", "own/new.txt": b"Mine.\n", "same.txt": b"New.\n", "their-new.txt": b"new\n"} and os.access(at / "run.sh", os.X_OK), [b, got])

    # Both sides added these files, and no version came before. On this Mac two of the names are the same.
    home, at = placed("added", fresh="fresh"); at /= "fresh"
    for n, text in {"empty.txt": "", "both.sh": "Same.\n", "run.sh": "Mine.\n", "note.txt": "Mine.\n", "caf\u00e9.txt": "Mine.\n", "alike.txt": "Same.\n"}.items(): write(at / n, text)
    for n in ("both.sh", "run.sh"): (at / n).chmod(0o755)
    was = now(home); a = do(home, "update", "fresh"); held = now(home) == was; b = do(home, "update", "fresh", "--mine"); got = {p.name: p.read_text() for p in at.iterdir()}; seen = {o[0]: o[1:] for o in lines_of(a)}; whys = {o["path"]: o["why"] for l in a["data"]["left"] for o in l["overlaps"] if o["why"]}
    # When this fails: `apart` or `found_at` in app/merge.blood, or `like` in `merged`.
    case("a file that both sides added is an overlap of all of both, also an empty one and one whose name only this Mac takes for the same", held and a["end"] == "Failed" and {p: s for p, s in seen.items() if p not in whys} == {"empty.txt": ((1, []), (1, ["Theirs."])), "run.sh": ((1, ["Mine."]), (1, ["Theirs."]))} and sorted(whys) == ["caf\u00e9.txt", "note.txt"] and "Note.txt, as it is called there," in whys["note.txt"], a)
    case("... --mine keeps the person's text and bit there, and one with the same text is no overlap and keeps their bit too", b["end"] == "Done" and {n.lower(): t for n, t in got.items()} == {"skill.md": text_of("fresh"), "empty.txt": "", "both.sh": "Same.\n", "run.sh": "Mine.\n", "note.txt": "Mine.\n", "caf\u00e9.txt": "Mine.\n", "alike.txt": "Same.\n"} and all(os.access(at / n, os.X_OK) for n in ("both.sh", "run.sh")), [b, got])

    # The source has one skill inside another, and here are both, each by itself.
    for edited, other in (("parent/leaf", "leaf"), ("leaf", "parent/leaf")):
        home, at = placed("inside-" + edited.replace("/", "-"), leaf="parent/leaf", parent="parent")
        write(at / edited / "common.txt", "Mine.\n"); a = do(home, "update", "--all"); texts = [(at / p / "common.txt").read_text() for p in (edited, other)]
        # When this fails: two skills share a folder in `read_new`.
        case(f"what was edited in {edited} stays there, and {other}, which was not edited, gets the new version and no line of it", a["end"] == "Partial" and texts == ["Mine.\n", "new\n"] and [u["name"] for u in a["data"]["updates"] if u["name"] in ("leaf", "parent")] == [other.split("/")[0]], [a, texts])

    home, at = placed("inside-set", leaf="parent/leaf", parent="parent"); (home / ".codex").mkdir(); do(home, "set", "~/.agents/skills/leaf", "ask")
    def held(): return {str(p.relative_to(at)): p.read_text() for n in ("leaf", "parent") for p in (at / n).rglob("*") if p.is_file()}
    was = held(); a = do(home, "update", "leaf", "parent"); after = held()
    # When this fails: the same, for what `kept_in` writes.
    case("... and what set wrote into one of the two is there after an update, and is not written into the other", a["end"] == "Done" and "disable-model-invocation: true" in was["leaf/SKILL.md"] and after == was | {"leaf/common.txt": "new\n", "parent/leaf/common.txt": "new\n"}, [a, was, after])

    # Each of the two headers can be read, and both together have a key twice.
    home, at = placed("header", two="two"); at /= "two"; (home / ".pi/agent").mkdir(parents=True); file = at / "SKILL.md"; file.write_text(file.read_text().replace("---\nname", "---\nlicense: Mine\nname", 1)); was = now(home); a = do(home, "update", "two")
    # When this fails: the look at each agent in `update`.
    case("a merge that an agent could not load any more is not made, and the answer says why", a["end"] == "Failed" and now(home) == was and "pi could not load it with what is new and what you edited together" in a["said"] and ["update", "two", "--original"] in offers(a), a)

    home = new("no-commit", "npx"); file = home / ".agents/.skill-lock.json"; file.write_text(re.sub(r'\s+"commit": "\w+",', "", file.read_text())); do(home, "own", "pdf"); described(home); was = now(home); a = do(home, "update", "pdf")
    # When this fails: `may`.
    case("without a commit in the record nothing is merged, and --original is offered", a["end"] == "Failed" and now(home) == was and "does not say which commit" in a["said"] and offers(a) == [["update", "pdf", "--original"]], a)
    codes = [start(home, home, PROGRAM, "update", *w, "--mine").returncode for w in (["--all"], ["acme/kit"], ["pdf", "--original"])]; case("--mine is for skills by name, and not with --original", codes == [2, 1, 2] and now(home) == was, codes)


def taken_back():
    home = new("back", "dot"); file = home / ".agents/agents.toml"; old = file.read_text(); do(home, "own", "pdf"); edit(home); quiet = do(home, "look"); file.write_text(old); seen = do(home, "look"), do(home, "show", "pdf"), do(home, "outdated", "pdf"); do(home, "own", "pdf"); after = do(home, "look")
    # When this fails: `claimed` in app/own.blood.
    case("when another program brings back the old agents.toml, look, show and outdated say that the next install writes over the skill, and own mends it", all_done(seen) and ["own" in offers(a)[0] and "ask for it too" in a["said"] for a in seen] == [True] * 3 and "for it too" not in quiet["said"] + after["said"] and [[(p["name"], p["next"][0]["args"]) for p in a["data"]["problems"] if p["kind"] == "claimed"] for a in (quiet, seen[0], after)] == [[], [("pdf", ["own", "pdf"])], []] and "Mine." in (home / ".agents/skills/pdf/SKILL.md").read_text(), [quiet, seen, after])


def reviewed():
    """What the first review found."""
    home = new("second", "npx"); (home / ".claude/skills").unlink(); shutil.copytree(home / ".agents/skills/pdf", home / ".claude/skills/backup"); edit(home); was = now(home); a = do(home, "own", "pdf"); held = now(home) == was; do(home, "remove", "~/.claude/skills/backup"); b = do(home, "own", "pdf")
    # When this fails: `foremost` or `held` in `owned`.
    case("a second folder with a skill of that name does not hide the installer's: both are named, and without it own works", a["end"] == "Failed" and held and ["remove", "~/.claude/skills/backup"] in offers(a) and ["remove", "~/.agents/skills/pdf"] in offers(a) and b["end"] == "Done" and "pdf" not in (home / ".agents/.skill-lock.json").read_text(), [a, b])

    home = new("gone", "dot"); do(home, "own", "pdf"); (home / ".agents/skills/pdf/guide.txt").unlink(); a = do(home, "outdated", "pdf"); b = do(home, "update", "pdf")
    # When this fails: `exact` in `changes` in fetch/compare.blood.
    case("a link that a person took out of their skill is an edit, which stays", a["data"]["sources"][0]["skills"][0]["edited"] is True and b["end"] == "Done" and b["data"]["updates"][0]["kept"] == ["guide.txt"] and ".agents/skills/pdf/guide.txt" not in now(home), [a, b])

    home = new("old-lock", "npx", at="p"); top = home / "p"; lock = top / "skills-lock.json"; has = json.loads(lock.read_text()); has["version"] = 1
    for k in has["skills"].values(): del k["commit"], k["skillFolderHash"]
    lock.write_text(json.dumps(has, indent=2)); a = do(home, "own", "pdf", "--here", at=top)
    # When this fails: `Owned.told`.
    case("the command that own names for a repo's skill is about the repo's", a["end"] == "Done" and "skill-studio update pdf --original --here " in a["said"], a)

    home = new("outside", "npx", at="p"); top = home / "p"; (top / ".claude/skills").unlink(); shutil.copytree(top / ".agents/skills/csv", home / "mine/csv"); (top / ".claude/skills").symlink_to("../../mine"); was = now(home); a = do(home, "own", "csv", "--here", at=top)
    # When this fails: `outside` in app/remove.blood.
    case("own --here writes nothing where a link leads out of the repo", a["end"] == "Failed" and "outside this repo" in a["said"] and now(home) == was, a)


def as_read():
    """`confirm` of a preview does what was read, and nothing once that would be something else."""
    home = new("read", "npx"); write(home / ".agents/skills/bad/SKILL.md", "---\nname: bad\ndescription: Use when: a colon\n---\nx\n"); (home / ".pi/agent").mkdir(parents=True); edit(home); shared = home / ".agents/skills"
    for args, touched in ((["update", "pdf", "--original"], "pdf/late.txt"), (["own", "pdf"], "../.skill-lock.json"), (["remove", "csv", "doc"], "doc/late.txt"), (["fix", "bad"], "bad/SKILL.md")):
        told = do(home, *args, "--preview")["confirm"]; before = now(home); at = shared / touched; write(at, at.read_text().replace(FIRST, LAST, 1).replace("a colon", "my colon") if at.exists() else "late\n"); was = now(home); no = do(home, *told); same = now(home) == was
        told = do(home, *args, "--preview")["confirm"]; yes = do(home, *told); do(home, "undo"); back = now(home) == was
        # When this fails: `hash_of` or `other_than_read` in app/shared.blood.
        case(f"{args[0]}: what a person wrote after the preview is not taken by its confirm, and a new preview's does it", told[-2] == "--as-previewed" and no["end"] == "Failed" and "preview" in no["said"] and same and yes["end"] == "Done" and yes["undo"] and back, [told, no, yes])
    # The bits of what goes, and what the answer says beside the files, were read too.
    for what, turn in (("a file is no longer private", lambda: (shared / "doc/SKILL.md").chmod(0o640)), ("what is chosen for the skill is another", lambda: do(home, "set", "doc", "off"))):
        told = do(home, "remove", "doc", "--preview")["confirm"]; turn(); was = now(home); no = do(home, *told); case(f"remove: {what} since the preview", no["end"] == "Failed" and "preview" in no["said"] and now(home) == was, no)
    # A hidden agent reads the same folder since. When this fails: `also_hidden` in `hash_of`.
    side = home / ".claude/skills"; side.unlink(); do(home, "agents", "hide", "claude"); told = do(home, "remove", "doc", "--preview")["confirm"]; side.symlink_to("../.agents/skills"); was = now(home); no = do(home, *told)
    case("remove: a hidden agent has the skill too since the preview", no["end"] == "Failed" and "preview" in no["said"] and now(home) == was, no); do(home, "agents", "show", "claude")
    told = do(home, "update", "csv", "--preview")["confirm"]; commit({"skills/csv/unseen.txt": "x\n"}); was = now(home); no = do(home, *told)
    case("update: a version that came after the preview is not taken by its confirm", no["end"] == "Failed" and now(home) == was, no)


def same_name():
    """A row for every skill, whose source now has one called as the person's own. `dotagents install` would write over that."""
    home = new("same", "dot"); d = home / ".agents"; write(d / "skills/late/SKILL.md", text_of("late", "Mine.\n")); write(d / "agents.toml", (d / "agents.toml").read_text() + 'exclude = ["old", "tool"]\n'); commit({"skills/late/SKILL.md": text_of("late", "Theirs.\n"), "skills/another/SKILL.md": text_of("another")}); a = do(home, "update", "csv")
    warns = lambda a: "writes over a skill of yours" in a["said"] and "late" in a["said"] and "npx" not in json.dumps(a)
    # When this fails: `say_offered` in app/update.blood.
    case("update leaves a skill of the person's own that a source has a namesake of, names it as one that an install writes over, and offers none", a["end"] == "Done" and "Mine." in (d / "skills/late/SKILL.md").read_text() and warns(a) and "late" not in (d / "agents.lock").read_text(), a)
    commit({"skills/csv/more.txt": "x\n"}); b = do(home, "update", "csv"); case("... also at the next update, which finds no new name", b["end"] == "Done" and warns(b), b)
    shutil.rmtree(d / "skills/csv"); commit({"skills/fourth/SKILL.md": text_of("fourth")}); c = do(home, "update", "csv"); back = do(home, *c["next"][0]["args"])
    case("... and when nothing could be updated, where what is offered brings the lost skill back and leaves the person's own", c["end"] == "Failed" and warns(c) and back["end"] == "Done" and (d / "skills/csv/SKILL.md").is_file() and "Mine." in (d / "skills/late/SKILL.md").read_text(), [c, back])


def real():
    """What the installers themselves do next. `npm` puts them into a folder of their own, and they get the source from the daemon."""
    tools = BASE / "tools"; tools.mkdir(); start(tools, BASE, "npm", "install", "--prefix", tools, "--cache", BASE / "npm", "--no-audit", "--no-fund", "skills@1.13.1", "@sentry/dotagents@3.5.0"); bins = tools / "node_modules/.bin"
    dot, npx = ([str(bins / "dotagents")], [str(bins / "skills")])
    # A repo of a teammate has the skill from git alone.
    home = new("real-dot", "dot"); d = home / ".agents"; start(home, home, *dot, "install"); edit(home); a = do(home, "own", "pdf"); runs = [start(home, home, *dot, w) for w in ("install", "sync", "install")]; text = (d / "skills/pdf/SKILL.md").read_text()
    # When this fails: the installer does something new. See what it wrote, and then `dotagents_says` or `without`.
    case("dotagents: install, sync and install leave the edited skill alone, and bring the newest of the others", a["end"] == "Done" and [r.returncode for r in runs] == [0] * 3 and "Mine." in text and "Newer." in (d / "skills/csv/SKILL.md").read_text(), [a, [r.stdout + r.stderr for r in runs], text])
    b = do(home, "outdated", "pdf"), do(home, "look"); case("... and pdf is still ours alone after sync", [s["installer"] for s in b[0]["data"]["sources"]] == ["skill-studio"] and "for it too" not in b[1]["said"], b)
    home = new("real-merge", "dot"); d = home / ".agents"; start(home, home, *dot, "install"); do(home, "own", "pdf"); described(home); newest = commit({"skills/pdf/more.txt": "again\n"}); a = do(home, "update", "pdf"); runs = [start(home, home, *dot, w) for w in ("install", "sync")]; text = (d / "skills/pdf/SKILL.md").read_text()
    case("... and after an update has merged what is new, install and sync leave that alone too", a["end"] == "Done" and a["data"]["updates"][0]["kept"] and [r.returncode for r in runs] == [0] * 2 and "My pdf." in text and "Newer." in text and (d / "skills/pdf/more.txt").read_text() == "again\n" and newest in (d / "wants.toml").read_text(), [a, [r.stdout + r.stderr for r in runs], text])
    home = new("real-none", "dot"); edit(home); start(home, home, *dot, "install"); case("... and without own it writes over the edit", "Mine." not in (home / ".agents/skills/pdf/SKILL.md").read_text())

    # When one of these three fails: `dotagents_says`, `held_still` or `other_own`.
    home = new("real-back", "dot"); d = home / ".agents"; start(home, home, *dot, "install"); old = (d / "agents.toml").read_text(); edit(home); do(home, "own", "pdf"); start(home, home, *dot, "sync"); (d / "agents.toml").write_text(old); a = do(home, "own", "pdf"); run = start(home, home, *dot, "install")
    case("when the old agents.toml comes back after sync, own again keeps the edit from the next install", a["end"] == "Done" and run.returncode == 0 and "Mine." in (d / "skills/pdf/SKILL.md").read_text(), [a, run.stdout + run.stderr])
    home = new("real-remove", "dot"); d = home / ".agents"; start(home, home, *dot, "install"); old = (d / "agents.toml").read_text(); do(home, "own", "pdf"); (d / "agents.toml").write_text(old); a = do(home, "remove", "pdf"); run = start(home, home, *dot, "install"); case("... and remove keeps the next install from bringing the skill back", a["end"] == "Done" and run.returncode == 0 and not (d / "skills/pdf").exists(), [a, run.stdout + run.stderr])

    home = new("real-redo", "dot"); d = home / ".agents"; start(home, home, *dot, "install"); do(home, "own", "pdf"); do(home, "undo")
    with open(d / "skills/pdf/guide.txt", "a") as f: f.write("Mine.\n")
    was = now(home); a = do(home, "redo"); held = now(home) == was; b = do(home, "own", "pdf"); start(home, home, *dot, "install")
    case("redo of own does not put the old text over an edit made after undo, and the own that it offers keeps it", a["end"] == "Failed" and held and ["own", "pdf"] in offers(a) and b["end"] == "Done" and "Mine." in (d / "skills/pdf/guide.txt").read_text(), [a, b])

    home = new("real-row", "dot"); d = home / ".agents"; row = '[[skills]]\nname = "*"\nsource = "acme/kit"\n'; (d / "agents.toml").write_text((d / "agents.toml").read_text().replace('"*"', '"csv"')); start(home, home, *dot, "install"); do(home, "own", "csv"); do(home, "undo"); write(d / "agents.toml", (d / "agents.toml").read_text() + "\n" + row)
    a = do(home, "redo"); b = do(home, "own", "csv"); at = d / "skills/csv/SKILL.md"; at.write_text(at.read_text() + "Mine.\n"); start(home, home, *dot, "install")
    case("redo of own sees a row that came since, and the own that it offers keeps the edit", a["end"] == "Failed" and ["own", "csv"] in offers(a) and b["end"] == "Done" and "Mine." in at.read_text(), [a, b])

    # Another source has a skill of the same name, and `*` asks for all of it.
    other = BASE / "srv/acme/other"; other.mkdir(); (other.parent / "other.git").symlink_to("other"); git(other, "init", "-q")
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"): git(other, "config", key, "true")
    write(other / "skills/csv/SKILL.md", text_of("csv", "Other.\n")); write(other / "skills/odd/SKILL.md", text_of("odd")); git(other, "add", "-A"); git(other, "commit", "-qm", "x"); more = '\n[[skills]]\nname = "*"\nsource = "acme/other"\n'
    home = new("real-other", "dot"); d = home / ".agents"; list_at = d / "agents.toml"; list_at.write_text(list_at.read_text().replace('"*"', '"csv"')); start(home, home, *dot, "install"); alone = list_at.read_text(); do(home, "own", "csv"); do(home, "undo"); list_at.write_text(alone + more); again = do(home, "redo")
    a = do(home, "own", "csv"); at = d / "skills/csv/SKILL.md"; at.write_text(at.read_text() + "Mine.\n"); runs = [start(home, home, *dot, w) for w in ("install", "sync", "install")]
    # When this fails: `may_bring` in sources/dotagents.blood, or `letting_go`.
    case("own keeps a skill also from the row for all of another source, which redo sees too, and that source's others come", again["end"] == "Failed" and ["own", "csv"] in offers(again) and a["end"] == "Done" and [r.returncode for r in runs] == [0] * 3 and "Mine." in at.read_text() and (d / "skills/odd").exists() and 'exclude = ["csv"]' in list_at.read_text(), [again, a, [r.stdout + r.stderr for r in runs], list_at.read_text()])

    # A row `*` that is no danger: dotagents brings no skill of such a name, and a row of the skill's own counts before it.
    write(other / "skills/_private/SKILL.md", text_of("_private")); git(other, "add", "-A"); git(other, "commit", "-qm", "y")
    home = new("real-names", "dot"); list_at = home / ".agents/agents.toml"; start(home, home, *npx, "add", "acme/other", "--global", "--yes", "--agent", "cursor", "--skill", "_private", "csv"); a = do(home, "own", "_private"); at = home / ".agents/skills/_private/SKILL.md"; at.write_text(at.read_text() + "Mine.\n"); runs = [start(home, home, *dot, w) for w in ("install", "sync")]
    b = do(home, "add", "acme/other", "odd", "--trust"); runs.append(start(home, home, *dot, "sync")); was = now(home); c = do(home, "own", "odd")
    # When this fails: `leaves_open` or `may_bring` in sources/dotagents.blood.
    case("own leaves the row for all alone where it brings no skill of that name, so dotagents can still read its list", a["end"] == b["end"] == c["end"] == "Done" and [r.returncode for r in runs] == [0] * 3 and "exclude" not in list_at.read_text() and "Mine." in at.read_text() and 'name = "odd"' in list_at.read_text() and "yours already" in c["said"] and now(home) == was, [a, b, c, [r.stdout + r.stderr for r in runs], list_at.read_text()])

    home = new("real-two", "dot", at="p"); top = home / "p"; (top / "agents.toml").write_text((top / "agents.toml").read_text() + '\n[[skills]]\nname = "table"\nsource = "acme/kit"\npath = "skills/csv"\n'); start(top, home, *dot, "--project", "install"); was = now(home); a = do(home, "own", "table", "csv", "--here", at=top); do(home, "undo", at=top); back = now(home) == was; b = do(home, "own", "csv", "--here", at=top); wants = (home / ".agents/wants.toml").read_text(); files = [top / ".agents/skills" / n / "SKILL.md" for n in ("table", "csv")]
    for file in files: file.write_text(file.read_text() + "Mine.\n")
    run = start(top, home, *dot, "--project", "install")
    # When this fails: `held` in `owned`.
    case("a skill that an installer put under two folder names becomes the person's in both, by either name", a["end"] == b["end"] == "Done" and back and all(f"~/p/.agents/skills/{n})" in x["said"] and f"{n} = {{ from" in wants for n in ("table", "csv") for x in (a, b)) and run.returncode == 0 and all("Mine." in file.read_text() for file in files), [a, b, wants, run.stdout + run.stderr])

    home = BASE / "homes/real-npx"; (home / ".claude").mkdir(parents=True); start(home, home, *npx, "add", "acme/kit", "--global", "--yes", "--agent", "claude-code", "cursor", "--skill", "pdf", "csv"); lock = home / ".agents/.skill-lock.json"; there = lock.exists() and set(json.loads(lock.read_text())["skills"])
    commit({"skills/pdf/steps.txt": "three\n", "skills/csv/SKILL.md": text_of("csv", "Third.\n")}); edit(home); a = do(home, "own", "pdf"); run = start(home, home, *npx, "update", "--global", "--yes")
    case("npx skills: update leaves the edited skill alone, and brings the newest of the other", there == {"pdf", "csv"} and a["end"] == "Done" and run.returncode == 0 and "Mine." in (home / ".agents/skills/pdf/SKILL.md").read_text() and "two" in (home / ".agents/skills/pdf/steps.txt").read_text() and "Third." in (home / ".agents/skills/csv/SKILL.md").read_text(), [there, a, run.stdout + run.stderr])

    home = new("real-repo", "dot", at="p"); top = home / "p"; edit(top); do(home, "own", "pdf", "--here", at=top); git(top, "add", "-A"); git(top, "commit", "-qm", "own"); mate = home / "mate"; git(home, "clone", "-q", str(top), str(mate)); run = start(mate, home, *dot, "--project", "install")
    case("in a repo a teammate gets the edited skill through git, and their next install leaves it and brings the others", run.returncode == 0 and "Mine." in (mate / ".agents/skills/pdf/SKILL.md").read_text() and (mate / ".agents/skills/csv/SKILL.md").exists(), run.stdout + run.stderr)


if __name__ == "__main__":
    for d in (ROOM, KIT): d.mkdir(parents=True)
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    write(BASE / "gitconfig", f'[url "git://127.0.0.1:{port}/"]\n insteadOf = https://github.com/\n[user]\n name = a\n email = a@example.org\n[init]\n defaultBranch = main\n')
    git(KIT, "init", "-q"); git(KIT, "config", "uploadpack.allowFilter", "true"); git(KIT, "config", "uploadpack.allowAnySHA1InWant", "true"); git(KIT, "config", "core.precomposeunicode", "false"); (KIT.parent / "kit.git").symlink_to("kit")
    write(KIT / "shared/terms.txt", "Terms.\n"); (KIT / "skills/pdf").mkdir(parents=True); (KIT / "skills/pdf/guide.txt").symlink_to("steps.txt"); (KIT / "skills/doc").mkdir(); (KIT / "skills/doc/terms.txt").symlink_to("../../shared/terms.txt")
    FIRST = commit({f"skills/{n}/SKILL.md": text_of(n) for n in NAMES} | {"skills/pdf/steps.txt": "one\n", "skills/tool/SKILL.md": text_of("tool"), "skills/two/SKILL.md": text_of("two"), "skills/kinds/SKILL.md": text_of("kinds"), "skills/kinds/refs/a.txt": "a\n", "skills/kinds/picture": "\0one", "skills/fresh/SKILL.md": text_of("fresh"), "skills/parent/SKILL.md": text_of("parent"), "skills/parent/leaf/SKILL.md": text_of("leaf"), "skills/parent/leaf/common.txt": "one\n"} | {f"skills/kinds/{n}": "one\n" for n in ("run.sh", "mine-gone.txt", "their-gone.txt", "their-change.txt", "mine-link.txt", "same.txt")})
    OLD = BASE / "old"; git(BASE, "clone", "-q", str(KIT), str(OLD)); (KIT / "skills/kinds/their-gone.txt").unlink(); LAST = commit({f"skills/{n}/SKILL.md": text_of(n, "Newer.\n") for n in (*NAMES, "kinds")} | {"skills/pdf/steps.txt": "two\n", "skills/two/SKILL.md": text_of("two").replace("\n---\nUse", "\nlicense: Theirs\n---\nUse"), "skills/kinds/picture": "\0two", "skills/kinds/same.txt": "New.\n", "skills/parent/leaf/common.txt": "new\n", "skills/fresh/both.sh": "Same.\n", "skills/fresh/alike.txt": "Same.\n"} | {f"skills/fresh/{n}": "Theirs.\n" for n in ("empty.txt", "run.sh", "Note.txt", "cafe\u0301.txt")} | {f"skills/kinds/{n}": "new\n" for n in ("run.sh", "their-change.txt", "their-new.txt")})
    daemon = subprocess.Popen(["git", "daemon", "--export-all", "--reuseaddr", "--listen=127.0.0.1", f"--port={port}", f"--base-path={BASE / 'srv'}"], env=env(BASE), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(0.5)
    try:
        if "--real" in sys.argv: real()
        else: taken_up(); kept(); in_repo(); nothing_to_do(); elsewhere(); original(); merged(); taken_back(); reviewed(); as_read(); same_name()
    finally: daemon.terminate(); daemon.wait(); shutil.rmtree(BASE)
    print(f"{len(wrong)} wrong"); sys.exit(1 if wrong else 0)
