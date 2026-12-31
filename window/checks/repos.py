"""After window/run.sh build, run python3 window/checks/repos.py with Accessibility access."""
import json, subprocess, tempfile
from pathlib import Path

from setup import ax, opened, program, root


def check(home):
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "SKILL_STUDIO_HISTORY": "ask"}

    def ask(folder, *args):
        return json.loads(subprocess.check_output([program, *args, "--json"], cwd=folder, env=env))["data"]

    one, two = home / "First project", home / "Second"
    (home / ".config/opencode").mkdir(parents=True)
    (home / ".codex").mkdir()
    for folder, name in [(one, "invoice"), (two, "receipt"), (home, "paper")]:
        at = folder / ".agents/skills" / name
        at.mkdir(parents=True)
        body = "A paragraph.\n\n" * 150 if folder == home else ""
        (at / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Read {name}.\n---\n{body}")
        if folder != home:
            subprocess.run(["git", "init", "-q"], cwd=folder, env=env, check=True)
            (folder / "opencode.json").write_text("{}\n")
            subprocess.run(["git", "add", "opencode.json"], cwd=folder, env=env, check=True)
    ask(home, "repo", "add", str(one), str(two))

    def state(folder, name):
        skill = ask(folder, "show", name)["skills"][0]
        return next(row["state"] for row in skill["each"] if row["agent"] == "opencode")

    with opened(home) as (wait, use):
        def compare(folder, expected):
            wait(expected)
            answer = home / "expected.json"
            answer.write_text(json.dumps({"data": ask(folder, "list")}))
            print(folder.name, use("names", str(answer)).strip())

        wait("Continue")
        use("button", "Continue")
        wait("Skills, 1")
        use("menu", "~/First project")
        compare(one, "invoice")
        use("open", "paper")
        wait("OpenCode in this repo")
        use("choose", "OpenCode in this repo", "Off")
        wait("opencode.json")
        assert state(one, "paper") == "auto"
        use("button", "Apply")
        assert state(one, "paper") == "off" and state(two, "paper") == "auto"
        before = float(use("page-scroll", "middle"))
        assert 0.45 < before < 0.55
        use("menu", "~/Second")
        compare(two, "receipt")
        use("menu", "Back")
        compare(one, "invoice")
        wait("Global · ~/.agents/skills/paper")
        after = float(use("page-scroll", "read"))
        assert abs(after - before) < 0.02, (before, after)
        print(f"Reading position before leaving {before:.3f}, after Back {after:.3f}")
        use("menu", "Forward")
        compare(two, "receipt")
        use("menu", "Undo")
        assert state(one, "paper") == state(two, "paper") == "auto"
        assert all((repo / "opencode.json").read_text() == "{}\n" for repo in [one, two])
        compare(two, "receipt")
        print("Back restored the selected skill. Undo from the other repo restored the tracked file.")
        use("open", "receipt")
        wait("Codex in this repo")
        use("choose", "Codex in this repo", "Off")
        wait("config.toml")
        use("button", "Apply")
        assert str(two) in (home / ".codex/config.toml").read_text()
        use("menu", "Undo")
        assert not (home / ".codex/config.toml").exists()
        print("The repo skill changed only personal Codex settings and Undo restored them.")
        use("menu", "Manage Repos…")
        wait("Exclude ~/Second")
        use("button", "Exclude ~/Second")
        wait("Include ~/Second")
        assert ask(home, "repo")["hidden"] == [str(two)]
        use("button", "Include ~/Second")
        wait("Exclude ~/Second")
        assert not ask(home, "repo")["hidden"]
        use("button", "Done")
        wait("Skills, 1", gone="receipt")
        assert not (home / ".agents/skill-studio-blood/uses").exists()
        print("Excluding the open repo returned to Home. Including it again kept history off.")


def navigation(home):
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "SKILL_STUDIO_HISTORY": "ask"}
    repo = home / "Shop"
    (home / ".codex").mkdir()
    (home / ".config/opencode").mkdir(parents=True)
    for folder in [home, repo]:
        at = folder / ".agents/skills/paper"
        at.mkdir(parents=True)
        (at / "SKILL.md").write_text("---\nname: paper\ndescription: Read a paper.\n---\n")
    for args in [["agents", "settings", "off"], ["repo", "add", str(repo)], ["set", "paper", "ask"]]:
        subprocess.run([program, *args], cwd=home, env=env, check=True, capture_output=True)
    with opened(home) as (wait, use):
        common = "Global · ~/.agents/skills/paper"
        other = "~/Shop/.agents/skills/paper"
        wait("Skills, 1")
        use("menu", "~/Shop")
        wait(common)
        use("menu", "The whole Mac")
        wait("1 of 2 skills")
        use("button", other)
        wait("Project · " + other)
        use("menu", "Back")
        assert "1 of 2 skills" in wait(common)
        use("menu", "Forward")
        assert "2 skills" in wait("Project · " + other, gone="1 of 2 skills")
        print("Following the other copy cleared the folder filter. Back restored it and Forward reached the repo copy.")

        use("shelf", "Changes")
        wait(common)
        use("button", other)
        wait("Project · " + other)
        use("menu", "Back")
        assert 'AXWindow "Changes' in wait(common)
        use("menu", "Forward")
        assert 'AXWindow "Changes' in wait("Project · " + other)
        print("Back and Forward selected both copies within the same change.")

        use("shelf", "Skills")
        use("menu", "Codex")
        wait("Only: Codex")
        use("shelf", "Home")
        use("menu", "Settings…")
        wait("Save")
        use("toggle", "Codex")
        use("button", "Save")
        wait("Home", gone="Save")
        use("menu", "Back")
        answer = home / "expected.json"
        answer.write_bytes(subprocess.check_output([program, "list", "--json"], cwd=repo, env=env))
        print("After hiding the filtered agent and going Back:", use("names", str(answer)).strip())


if __name__ == "__main__":
    subprocess.run(["swiftc", root / "window/checks/ax.swift", "-o", ax], check=True)
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder).resolve())
    with tempfile.TemporaryDirectory() as folder:
        navigation(Path(folder).resolve())
