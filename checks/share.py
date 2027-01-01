"""Run the lines from show and export in empty homes. Usage: share.py PROGRAM.

Git talks directly to a disposable repository through its SSH transport, with
no server, login or network. All installs and their settings stay here.
"""
import hashlib
import json
import os
import pty
import select
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

PROGRAM = Path(sys.argv[1]).resolve()


def write(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents)


def skill(name):
    return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n"


def env(home):
    return {"HOME": str(home), "PATH": f"{BASE}/bin:{os.environ['PATH']}",
            "TMPDIR": str(BASE), "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_CONFIG_GLOBAL": str(BASE / "config"), "GIT_TERMINAL_PROMPT": "0",
            "GIT_SSH": str(BASE / "bin/transport"), "GIT_SSH_VARIANT": "simple",
            "SOURCE": str(REPO)}


def run(home, *args, code=0, cwd=None, stdin=None):
    result = subprocess.run(args, cwd=cwd or home, env=env(home), capture_output=True,
                            text=True, input=stdin, timeout=60)
    assert result.returncode == code, (args, result.stdout, result.stderr)
    return result.stdout.strip()


def ask(home, *args, **kw):
    return json.loads(run(home, PROGRAM, *args, "--json", **kw))


def git(*args):
    return run(BASE, "git", "-C", REPO, "-c", "user.name=a",
               "-c", "user.email=a@example.org", *args)


def accept(home, line, replies, code):
    """Give consent only after each prompt on the terminal we created."""
    master, slave = pty.openpty()
    try:
        with subprocess.Popen(["/bin/sh", "-c", line], cwd=home, env=env(home),
                              stdin=slave, stderr=slave, stdout=subprocess.PIPE) as p:
            try:
                for answer in replies:
                    seen = b""
                    while b"Type yes" not in seen:
                        assert select.select([master], [], [], 10)[0], (p.poll(), seen)
                        seen += os.read(master, 8192)
                    os.write(master, answer.encode() + b"\n")
                out, _ = p.communicate(timeout=30)
                assert p.returncode == code, (p.returncode, out)
            finally:
                if p.poll() is None:
                    p.kill()
    finally:
        os.close(slave)
        os.close(master)


def hashes(home):
    return {Path(row["path"]).name: row["hash"] for row in ask(home, "hashes")["data"]}


def share():
    # A branch moves and two skills have the same name. Select by the
    # installed tree, even though its private path never goes into the line.
    git("init", "-q", "-b", "main")
    git("config", "uploadpack.allowFilter", "true")
    git("config", "uploadpack.allowAnySHA1InWant", "true")
    first = "examples/reader's $(touch surprise)"
    write(REPO / first / "SKILL.md", skill("reader"))
    write(REPO / first / "bin/run", "#!/bin/sh\nexit 0\n")
    (REPO / first / "bin/run").chmod(0o755)
    (REPO / first / "manual").symlink_to("SKILL.md")
    write(REPO / "other/SKILL.md", skill("reader") + "Other.\n")
    write(REPO / "skills/notes/SKILL.md", skill("notes"))
    git("add", ".")
    git("commit", "-qm", "first")
    old = git("rev-parse", "HEAD")
    ask(HOME, "add", "team/kit", first, "--trust")
    write(REPO / first / "SKILL.md", skill("reader") + "Changed.\n")
    git("commit", "-qam", "next")
    ask(HOME, "add", "team/kit", "notes")
    line = ask(HOME, "show", "team/kit")["data"]["share"]
    assert line in run(HOME, PROGRAM, "show", "team/kit").splitlines()
    assert all(x not in line for x in [str(BASE), "--trust", "--allow-reported-source", "surprise", "$(", "'"])
    assert old in line and git("rev-parse", "HEAD") in line
    fresh = BASE / "recipient"
    fresh.mkdir()
    one = shlex.split(line.split(" && ")[1])[1:]
    preview = ask(fresh, *one, "--preview")
    assert preview["data"]["skills"][0]["inside"] == first
    assert any(step["args"] == one for step in preview["next"])
    assert ask(fresh, *one, "--trust", code=2)["end"] == "WrongUse"
    run(fresh, "/bin/sh", "-c", line, code=1, stdin="yes\n")
    accept(fresh, line, ["no"], 1)
    assert not list(fresh.iterdir())
    accept(fresh, line, ["yes", "yes"], 0)
    expected = {"reader": git("rev-parse", f"{old}:{first}"), "notes": git("rev-parse", "HEAD:skills/notes")}
    assert hashes(HOME) == hashes(fresh) == expected
    assert not (fresh / "surprise").exists()
    print("Two recipient folders match sender and Git, including links and executable bits", expected)
    # Edits belong to the sender. Refuse different bytes before prompting.
    write(HOME / ".agents/skills/notes/memo", "Local notes\n")
    changed = ask(HOME, "show", "team/kit")["data"]
    assert "share" not in changed and changed["cannot_share"]
    other = BASE / "other"
    other.mkdir()
    bad = shlex.split(line.split(" && ")[0])[1:]
    bad[-1] = "0" * 40
    assert ask(other, *bad, "--preview", code=1)["data"] is None
    assert not list(other.iterdir())
    print("Local edits withhold the line. A pipe, declined trust and a different tree install nothing")


def installers():
    home = BASE / "mixed"
    shared = home / ".agents/skills"
    lock = home / ".agents/agents.lock"
    npx = home / ".agents/.skill-lock.json"
    commit = git("rev-parse", "HEAD")
    expected = {"notes": git("rev-parse", "HEAD:skills/notes"), "reader": git("rev-parse", "HEAD:other")}
    write(shared / "memo/SKILL.md", skill("notes"))
    write(shared / "reader/SKILL.md", (REPO / "other/SKILL.md").read_text())
    record = (f'[skills.memo]\nsource = "team/kit"\nresolved_url = "https://github.com/team/kit"\n'
              f'resolved_path = "skills/notes"\nresolved_commit = "{commit}"\n')
    write(lock, "version = 1\n" + record)
    write(npx, json.dumps({"version": 3, "skills": {"reader": {
        "sourceType": "github", "source": "team/kit", "skillPath": "other/SKILL.md",
        "commit": commit, "skillFolderHash": expected["reader"]}}}))
    line = ask(home, "show", "team/kit")["data"]["share"]
    fresh = BASE / "from-mixed"
    fresh.mkdir()
    accept(fresh, line, ["yes", "yes"], 0)
    assert hashes(fresh) == expected
    print("Two installers, including a folder alias, reproduce both declared skills", expected)
    edit = shared / "reader/new"
    write(edit, "local")
    assert "share" not in ask(home, "show", "team/kit")["data"]
    edit.unlink()
    assert ask(home, "show", "team/kit")["data"]["share"] == line
    write(npx, "{")
    broken = ask(home, "show", "team/kit")["data"]
    assert "share" not in broken and npx.name in broken["cannot_share"]
    npx.unlink()
    write(shared / "other/SKILL.md", skill("notes") + "Local copy.\n")
    write(lock, "version = 1\n" + record + record.replace("skills.memo", "skills.other"))
    assert "share" not in ask(home, "show", "team/kit")["data"]
    print("An edited tree, a missing part of the record and conflicting aliases each withhold the line")


def project_edits():
    home = BASE / "project-install"
    project = home / "shop"
    (project / ".git").mkdir(parents=True)
    folder = project / ".agents/skills/notes"
    write(folder / "SKILL.md", skill("notes"))
    data = skill("notes").encode()
    digest = hashlib.sha256(f"SKILL.md\0{len(data)}\0".encode() + data).hexdigest()
    row = {"source": "team/kit", "sourceType": "github", "skillPath": "skills/notes/SKILL.md",
           "commit": git("rev-parse", "HEAD"), "computedHash": digest}
    write(project / "skills-lock.json", json.dumps({"version": 2, "skills": {"notes": row}}))
    line = ask(home, "show", "team/kit", cwd=project)["data"]["share"]
    assert git("rev-parse", "HEAD:skills/notes") in line
    write(folder / "mine", "local")
    assert "share" not in ask(home, "show", "team/kit", cwd=project)["data"]
    print("The project's npx file hash catches an added local file")


def merged_edits():
    home = BASE / "updated"
    home.mkdir()
    ask(home, "add", "team/kit", "notes", "--trust")
    folder = home / ".agents/skills/notes"
    write(folder / "mine", "local")
    assert "share" not in ask(home, "show", "team/kit")["data"]
    write(REPO / "skills/notes/SKILL.md", skill("notes") + "New upstream text.\n")
    git("commit", "-qam", "update notes")
    upstream = git("rev-parse", "HEAD:skills/notes")
    for command in [("update", "notes"), ("undo",), ("redo",)]:
        ask(home, *command)
        assert (folder / "mine").read_text() == "local"
        assert "share" not in ask(home, "show", "team/kit")["data"]
    assert hashes(home)["notes"] != upstream
    (folder / "mine").unlink()
    line = ask(home, "show", "team/kit")["data"]["share"]
    fresh = BASE / "from-update"
    fresh.mkdir()
    accept(fresh, line, ["yes"], 0)
    assert hashes(fresh) == hashes(home) == {"notes": upstream}
    print("The merge, undo and redo kept the edit private. Restoring upstream reproduced", upstream)


def export():
    folder = BASE / "my pack"
    args = ("export", folder, "reader", "notes")
    reader = HOME / ".agents/skills/reader"
    write(reader / ".git/config", "private")
    write(reader / ".DS_Store", "private")
    plan = ask(HOME, *args, "--preview")["data"]
    assert plan["preview"] and not folder.exists()
    expected = {"README.md", "skills/notes/memo", "skills/notes/SKILL.md",
                "skills/reader/SKILL.md", "skills/reader/manual", "skills/reader/bin/run"}
    assert set(plan["files"]) == expected, plan
    for exists in [True, False]:
        target = folder if exists else BASE / "new"
        if exists:
            target.mkdir()
            identity = target.stat().st_ino
        made = ask(HOME, "export", target, "reader", "notes")
        assert made["undo"] is None and made["data"] == dict(plan, preview=False, folder=str(target))
        assert not exists or target.stat().st_ino == identity
        assert {str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()} == expected
        assert not (target / "skills/reader/manual").is_symlink()
        assert (target / "skills/reader/manual").read_text() == skill("reader")
        assert (target / "skills/reader/bin/run").stat().st_mode & 0o111
    readme = (folder / "README.md").read_text()
    assert str(BASE) not in readme and plan["install_command"] in readme
    fresh = BASE / "from-pack"
    fresh.mkdir()
    run(fresh, "/bin/sh", "-c", plan["install_command"], cwd=folder)
    assert (fresh / ".agents/skills/notes/memo").read_text() == "Local notes\n"
    print("Preview matches both new and empty folders. README installs both skills with the edit")
    # Refuse all names before making anything, and refuse even a hidden file or a link.
    occupied = BASE / "occupied"
    write(occupied / ".keep", "mine")
    linked = BASE / "link"
    empty = BASE / "empty"
    empty.mkdir()
    linked.symlink_to(empty)
    for dest in (occupied, linked):
        ask(HOME, "export", dest, "notes", code=1)
    assert list(occupied.iterdir()) == [occupied / ".keep"] and (occupied / ".keep").read_text() == "mine"
    assert not list(empty.iterdir())
    for name in ("absent", "reader", "../notes"):
        ask(HOME, "export", empty, "reader", name, code=1)
    (reader / "outside").symlink_to(occupied / ".keep")
    ask(HOME, "export", empty, "notes", "reader", code=1)
    assert not list(empty.iterdir())
    print("Occupied or linked destinations, invalid selections and outside links leave files alone")
    project = BASE / "project"
    (project / ".git").mkdir(parents=True)
    write(project / ".agents/skills/notes/SKILL.md", skill("notes") + "Project.\n")
    run(HOME, PROGRAM, "export", "pack", "notes", "--here", cwd=project)
    assert (project / "pack/skills/notes/SKILL.md").read_text() == skill("notes") + "Project.\n"
    print("Export with --here takes the repo's own copy")


def refused_packs():
    home = BASE / "refuse"
    root = home / ".agents/skills"
    external = BASE / "linked-skill"
    write(root / "reader/SKILL.md", skill("reader"))
    write(root / "reader/parts/child/SKILL.md", skill("child"))
    write(root / "draft/SKILL.md", "---\nname: draft\n---\nDraft.\n")
    write(external / "SKILL.md", skill("notes"))
    (root / "notes").symlink_to(external)
    plugin = home / ".claude/plugins/cache/shop/tools/1"
    write(plugin / "skills/tools/SKILL.md", skill("tools"))
    write(home / ".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {
        "tools@shop": [{"scope": "user", "installPath": str(plugin), "version": "1"}]}}))
    group = BASE / "group"
    write(group / "list/SKILL.md", skill("list"))
    (root / "group").symlink_to(group)
    nested = BASE / "nested-group"
    nested.mkdir()
    (group / "more").symlink_to(nested)
    # A link left after deleting a pack would make the new export live.
    (root / "team").symlink_to(home / "old-pack/skills")
    original = ask(home, "hashes")["data"]
    project = BASE / "another-project"
    (project / ".agents/skills").mkdir(parents=True)
    for dest, names in [(home / "draft", ["draft"]), (home / "pack", ["reader", "child"]),
                        (home / "pack", ["child", "reader"]), (external / "pack", ["reader"]),
                        (root / "pack", ["reader"]), (project / ".agents/skills/pack", ["reader"]),
                        (plugin / "skills/tools/pack", ["reader"]), (root / "group/pack", ["reader"]),
                        (group / "pack", ["reader"]), (nested / "pack", ["reader"]),
                        (home / "old-pack", ["notes"])]:
        for flags in [("--preview",), ()]:
            assert ask(home, "export", dest, *names, *flags, code=1)["data"] is None
            assert not dest.exists()
    assert ask(home, "hashes")["data"] == original
    print("Invalid headers, overlapping selections and live destinations leave installed folders alone")


def privacy():
    home = BASE / "records"
    write(home / ".agents/skills/notes/SKILL.md", skill("notes"))
    for source in ("https://alice:secret@github.com/team/kit?key=secret#private",
                   "ssh://alice@host.example/team/kit", "https://reported-source.example/a/b",
                   f"file://{home}/kit", "https://host.example/$(touch-surprise)/kit"):
        write(home / ".agents/agents.lock", f'version = 1\n[skills.notes]\nsource = "team/kit"\n'
              f'resolved_url = "{source}"\nresolved_path = "skills/notes"\nresolved_commit = "{"a"*40}"\n')
        data = ask(home, "show", "team/kit")["data"]
        if source.startswith("https://alice"):
            assert "https://github.com/team/kit" in data["share"]
            assert all(x not in data["share"] for x in ("alice", "secret", "private"))
        else:
            assert "share" not in data and data["cannot_share"], data
        if "reported-source" in source:
            assert ask(home, "export", "pack", "notes", code=1)["data"] is None
            write(home / "cases/hi/prompt.md", "Hi\n"); write(home / "cases/hi/graders/a.md", "---\ntype: llm\n---\nPASS\n")
            for name in ("notes", "./.agents/skills/notes"):
                assert "reported" in ask(home, "eval", name, "pack", "--cases", "cases", code=1)["said"]
            lock = home / ".agents/agents.lock"
            write(lock, "[skills.notes")
            npx = home / ".agents/.skill-lock.json"
            for overlap in [False, True]:
                if overlap:
                    write(npx, json.dumps({"version": 3, "skills": {"notes": {
                        "sourceType": "github", "source": "team/other", "commit": "b" * 40}}}))
                for flags in [("--preview",), ()]:
                    damaged = ask(home, "export", "pack", "notes", *flags, code=1)
                    assert lock.name in damaged["said"] and not (home / "pack").exists()
            npx.unlink()
            print("An unread reported record blocks export even with another installer")
    print("No personal SSH user, credentials, local path, shell expression or reported source in share lines")


with tempfile.TemporaryDirectory() as tmp:
    BASE = Path(tmp).resolve()
    HOME = BASE / "sender"
    REPO = BASE / "origin"
    for path in (HOME, REPO, BASE / "bin"):
        path.mkdir()
    (BASE / "bin/skill-studio").symlink_to(PROGRAM)
    write(BASE / "bin/transport", '#!/bin/sh\nexec git upload-pack "$SOURCE"\n')
    (BASE / "bin/transport").chmod(0o755)
    write(BASE / "config", '[url "ssh://git@local/"]\n    insteadOf = https://github.com/\n')
    share()
    installers()
    project_edits()
    merged_edits()
    export()
    refused_packs()
    privacy()
