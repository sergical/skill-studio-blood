"""Usage: python3 checks/skill.py PROGRAM [OLDER_PROGRAM]

Give a build with a different guide as OLDER_PROGRAM to also exercise an upgrade.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

program = Path(sys.argv[1]).resolve()


def run(home, *args, binary=program, end="Done"):
    result = subprocess.run([binary, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
                            capture_output=True, text=True, timeout=30)
    answer = json.loads(result.stdout)
    assert (result.returncode, answer["command"], answer["end"]) == (0 if end == "Done" else 1, args[0], end), answer
    return answer


def guide(home, page, binary):
    commands = run(home, "help", binary=binary)["data"]
    expected = [" ".join([c["name"], *c["words"]]) for c in commands]
    text = page.read_text()
    assert set(expected) <= set(text.splitlines()), text
    print(f"Guide matches all {len(commands)} public command forms")
    return text


with tempfile.TemporaryDirectory() as folder:
    home = Path(folder).resolve()
    (home / ".codex").mkdir()
    (home / ".claude").mkdir()
    page = home / ".agents/skills/skill-studio/SKILL.md"
    link = home / ".claude/skills/skill-studio"
    before = set(home.rglob("*"))
    assert not run(home, "skill", "--preview")["undo"] and set(home.rglob("*")) == before
    installed = run(home, "skill")
    first = installed["undo"]
    assert first and link.is_symlink() and link.resolve() == page.parent
    current = guide(home, page, program)
    assert not run(home, "skill")["undo"]
    assert run(home, "undo", first)["data"]["gone"] == [installed["data"]["skills"][0]["id"]]
    assert not page.parent.exists() and not link.is_symlink()
    run(home, "redo", first)
    assert page.read_text() == current and link.resolve() == page.parent
    print("Preview, install, repeat, undo and redo passed")

    choice = run(home, "set", "skill-studio", "ask")["undo"]
    policy = page.parent / "agents/openai.yaml"
    asking = page.read_text(), policy.read_bytes()
    assert not run(home, "skill")["undo"]
    assert (page.read_text(), policy.read_bytes()) == asking
    (policy.parent / ".DS_Store").write_bytes(b"Finder")
    run(home, "undo", choice)
    assert not policy.parent.exists()
    run(home, "redo", choice)
    assert (page.read_text(), policy.read_bytes()) == asking
    (policy.parent / ".DS_Store").write_bytes(b"Another visit")
    run(home, "undo", choice)
    assert page.read_text() == current and not policy.parent.exists()
    assert not run(home, "skill", "--preview")["undo"]
    print("Repeat kept the choice and its original Undo")

    mine = current + "\nMy own instructions.\n"
    page.write_text(mine)
    for args in (("skill", "--preview"), ("skill",), ("undo", first)):
        assert not run(home, *args, end="Failed")["undo"]
        assert page.read_text() == mine and link.resolve() == page.parent
    print("Local edits survived preview, reinstall and undo")

if len(sys.argv) == 3:
    older = Path(sys.argv[2]).resolve()
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        (home / ".codex").mkdir()
        (home / ".claude").mkdir()
        page = home / ".agents/skills/skill-studio/SKILL.md"
        run(home, "skill", binary=older)
        previous = guide(home, page, older)
        assert previous != current, "Use a build with a different guide"
        (page.parent / ".DS_Store").write_bytes(b"Finder")
        assert not run(home, "skill", "--preview")["undo"] and page.read_text() == previous
        refresh = run(home, "skill")
        assert refresh["undo"] and page.read_text() == current
        run(home, "undo", refresh["undo"])
        assert page.read_text() == previous
        print("Finder metadata allowed refresh and undo")

        choice = run(home, "set", "skill-studio", "ask")["undo"]
        policy = page.parent / "agents/openai.yaml"
        was = page.read_text(), policy.read_bytes()
        mine = was[1] + b"# Keep my notes.\n"
        policy.write_bytes(mine)
        run(home, "skill", end="Failed")
        assert policy.read_bytes() == mine and page.read_text() == was[0]
        policy.write_bytes(was[1])
        assert not run(home, "skill", "--preview")["undo"] and (page.read_text(), policy.read_bytes()) == was
        refresh = run(home, "skill")["undo"]
        assert refresh and (page.read_text(), policy.read_bytes()) == asking
        assert not run(home, "skill")["undo"]
        run(home, "undo", refresh)
        assert (page.read_text(), policy.read_bytes()) == was
        run(home, "undo", choice)
        assert page.read_text() == previous and not policy.exists()
        print("Refresh kept the choice and both changes were reversible")
