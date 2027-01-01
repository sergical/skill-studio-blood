"""Takes changes back that the earlier Skill Studio app, 0.5.6, recorded: a removal, an update, a mended header, and who may start a skill.

Usage: earlier.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong.
earlier.json holds what 0.5.6 wrote on sample skills in an empty home: the files after each change, its rows and what it saved. `{HOME}` stands for the home folder.
"""
import json, os, pathlib, sqlite3, subprocess, sys, tempfile

PROGRAM = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
SAVED = (pathlib.Path(__file__).parent / "earlier.json").read_text()
COLUMNS = "id ts kind skill harness scope project_path payload inverse backup_dir status reverted_by restorable".split()
wrong = 0
def case(what, ok, seen=""):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what, "" if ok else f"\n        {str(seen)[:900]}")

def put(at, what):
    at.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(what, dict): at.symlink_to(what["link"])
    else: at.write_text(what)
def home_after(top, name):
    """A home folder as 0.5.6 left it after the change `name`."""
    home = pathlib.Path(os.path.realpath(top)) / name
    was = json.loads(SAVED.replace("{HOME}", str(home)))[name]
    for folder in (".claude/skills", ".codex", ".agents/skills"): (home / folder).mkdir(parents=True)
    for path, what in was["files"].items(): put(home / path, what)
    past = home / ".local/share/skill-studio/history"
    for id, files in was["backups"].items():
        for path, what in files.items(): put(past / "backups" / id / path, what)
    db = sqlite3.connect(past / "events.sqlite3")
    db.execute(f"create table events ({', '.join(COLUMNS)})")
    for row in was["rows"]: db.execute(f"insert into events values ({', '.join('?' * len(COLUMNS))})", [row[c] for c in COLUMNS])
    db.commit(); db.close()
    return home, was
def run(home, *args):
    ran = subprocess.run([PROGRAM, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=60)
    return json.loads(ran.stdout)
def files(top):
    return {str(p.relative_to(top)): os.readlink(p) if p.is_symlink() else p.read_bytes() for p in top.rglob("*") if (p.is_symlink() or p.is_file()) and "skill-studio-blood" not in p.parts and p.name != ".skill-studio-blood.lock"}
def rows(home): return {c["id"]: c for c in run(home, "history")["data"]["changes"]}
def records(files): return {k: json.loads(v) if k.endswith(".skill-lock.json") else v for k, v in files.items()}

def expected(home, was):
    """The files of the home folder as each change found them, by what 0.5.6 saved."""
    out = files(home)
    for row in was["rows"]:
        how, kept = json.loads(row["inverse"]), was["backups"][row["id"]]
        for path, entry in json.loads(kept["manifest.json"])["entries"].items():
            at = str(pathlib.Path(path).relative_to(home))
            out = {k: v for k, v in out.items() if k != at and not k.startswith(at + "/")}
            if entry["relative_path"]:
                for k, v in kept.items():
                    if k == entry["relative_path"] or k.startswith(entry["relative_path"] + "/"): out[at + k[len(entry["relative_path"]):]] = v.encode()
        for link in how.get("links", []): out[str(pathlib.Path(link["path"]).relative_to(home))] = link["target"]
        before = how.get("lock_row_undo", {}).get("previous") or how.get("lock_entry", {}).get("value")
        if before:
            lock = json.loads(out[".agents/.skill-lock.json"]); lock["skills"][row["skill"]] = before
            out[".agents/.skill-lock.json"] = json.dumps(lock).encode()
    return out

with tempfile.TemporaryDirectory() as top:
    for name in json.loads(SAVED):
        home, was = home_after(top, name)
        after, before = files(home), expected(home, was)
        ids = [r["id"] for r in was["rows"]]
        told = rows(home)
        case(f"{name}: the history offers to take it back", set(told) == set(ids) and all(c["state"] == "in-effect" and c["next"][0]["args"] == ["undo", i] for i, c in told.items()), told)
        done = [run(home, "undo", i) for i in reversed(ids)]
        case(f"{name}: undo brings the files and the installer's record back", records(files(home)) == records(before) and all(d["end"] == "Done" for d in done), done)
        told = rows(home)
        case(f"{name}: it stands as taken back", all(told[i]["state"] == "taken-back" and not told[i]["next"] for i in ids), told)
        for _ in ids: done = run(home, "undo")
        case(f"{name}: undo of that leaves all as the earlier app had it", files(home) == after, done)
        done = run(home, "redo")
        case(f"{name}: redo takes the newest of them back again", done["end"] == "Done" and sum(c["state"] == "taken-back" for i, c in rows(home).items() if i in ids) == 1 and run(home, "undo")["end"] == "Done" and files(home) == after, done)
        # Something else is there now: that stays, and the history says why.
        edited = next((p for p in (home / ".agents/skills").rglob("SKILL.md")), home / ".agents/skills/delta/SKILL.md")
        edited.parent.mkdir(parents=True, exist_ok=True)
        edited.write_text("---\nname: mine\ndescription: Written since.\n---\n")
        here, id = files(home), next(r["id"] for r in was["rows"] if r["skill"] == edited.parent.name)
        refused, told = run(home, "undo", id), rows(home)[id]
        case(f"{name}: what was written since stays", files(home) == here and refused["end"] == "Failed" and not told["next"] and told["why"], (refused, told))
sys.exit(1 if wrong else 0)
