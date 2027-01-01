"""After window/run.sh build, run python3 window/checks/setup.py with Accessibility access.
The real app starts as from the Dock in a temporary home. No session of a real agent is opened.
"""
import contextlib, datetime, json, os, subprocess, tempfile, time
from pathlib import Path

root = Path(__file__).resolve().parents[2]
app = root / "out/window/Skill Studio.app/Contents"
ax = root / "out/window/ax"
program = app / "Helpers/skill-studio"


@contextlib.contextmanager
def opened(home, cwd="/", flags=()):
    env = dict(HOME=str(home), CFFIXED_USER_HOME=str(home), ZDOTDIR=str(home), SHELL="/bin/zsh",
               PATH="/usr/bin:/bin:/usr/sbin:/sbin", USER=os.environ["USER"], TMPDIR=os.environ["TMPDIR"])
    window = subprocess.Popen([app / "MacOS/SkillStudio", *flags], cwd=cwd, env=env)
    try:
        def press(*args):
            return subprocess.run([ax, str(window.pid), *args], capture_output=True, text=True, timeout=8)

        def wait(for_text, gone=None):
            tree = ""
            until = time.monotonic() + 20
            while window.poll() is None and time.monotonic() < until:
                tree = press("tree").stdout
                if for_text in tree and (not gone or gone not in tree):
                    return tree
                time.sleep(0.1)
            raise AssertionError(f"Missing {for_text}, exit {window.poll()}\n{tree[:6400]}")

        def use(kind, label, *args):
            result = press(kind, label, *args)
            assert result.returncode == 0 and "not pressed" not in result.stdout and "not chosen" not in result.stdout, (label, result.stdout, result.stderr)
            return result.stdout

        use.pid = window.pid
        yield wait, use
    finally:
        window.terminate()
        window.wait(timeout=10)


def choices(home):
    answer = subprocess.check_output([program, "agents", "settings", "--json"], cwd=home,
                                     env={"HOME": str(home), "PATH": "/usr/bin:/bin", "CODEX_HOME": str(home / "moved")})
    data = json.loads(answer)["data"]
    return data["history"], [a["id"] for a in data["agents"] if a["shown"] and a["found"]]


def check(home):
    # The login shell alone knows where Codex is. Its one session ought to count only after permission.
    (home / ".zprofile").write_text('export CODEX_HOME="$HOME/moved"\n')
    (home / ".claude").mkdir()
    (home / "moved/sessions").mkdir(parents=True)
    skill = home / ".agents/skills/pdf"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: pdf\ndescription: Read a PDF.\n---\n")
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    call = {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": "cat ~/.agents/skills/pdf/SKILL.md"}), "call_id": "c"}
    repo = home / "Shop"
    own = repo / ".agents/skills/invoice"
    own.mkdir(parents=True)
    (own / "SKILL.md").write_text("---\nname: invoice\ndescription: Process invoices.\n---\n")

    def git(*args):
        subprocess.run(["git", "-c", "user.name=Example", "-c", "user.email=test@example.invalid", *args],
                       cwd=repo, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)

    git("init", "-b", "empty")
    git("commit", "--allow-empty", "-m", "Empty")
    git("switch", "-c", "project")
    git("add", ".agents")
    git("commit", "-m", "Add a skill")
    log = home / "moved/sessions/one.jsonl"
    log.write_text("".join(json.dumps({"type": kind, "timestamp": at, "payload": payload}, separators=(",", ":")) + "\n"
                           for kind, payload in [("session_meta", {"id": "one", "cwd": str(repo)}), ("response_item", call)]))
    uses = home / ".agents/skill-studio-blood/uses"
    with opened(home) as (wait, use):
        wait("Continue")
        assert not uses.exists()
        use("toggle", "Claude Code")
        use("button", "Continue")
        wait("Codex, 1", gone="Claude Code")
        assert choices(home) == (False, ["codex"]) and not uses.exists()
        print("First run found the moved agent. History stayed off.")
        use("menu", "Settings…")
        wait("Save")
        use("toggle", "Claude Code")
        use("toggle", "Read agent history")
        use("button", "Save")
        wait("Activity")
        wait("Claude Code")
        assert choices(home) == (True, ["claude", "codex"])
        assert sum(len(s["hits"]) for file in uses.glob("*.json") for s in json.loads(file.read_text())["seen"]) == 1
        use("menu", "Manage Repos…")
        wait("Exclude ~/Shop")
        use("button", "Done")
        use("menu", "~/Shop")
        wait("invoice")
        git("switch", "empty")
        wait("Skills, 1", gone="invoice")
        use("menu", "Manage Repos…")
        wait("No repos with skills to show.")
        use("button", "Done")
        wait('AXMenuButton "~/Shop"', gone="Done")
        use("menu", "Home folder")
        wait('AXMenuButton "Home folder"')
        git("switch", "project")
        use("menu", "Back")
        wait("invoice")
        print("A branch without skills kept the session repo open. Back found its skill after switching back.")
        use("menu", "Settings…")
        wait("Save")
        use("toggle", "Read agent history")
        use("button", "Save")
        wait("Skills, 1", gone="invoice")
        use("menu", "Settings…")
        wait("Save")
        use("toggle", "Read agent history")
        use("button", "Save")
        wait("Activity")
        print("Settings counted one session. Turning history off closed the repo it found.")
    with opened(home) as (wait, use):
        wait("Activity")
        use("shelf", "Activity")
        use("menu", "Settings…")
        wait("Save")
        use("toggle", "Read agent history")
        use("button", "Save")
        wait('AXWindow "Home"', gone="Activity")
        assert choices(home) == (False, ["claude", "codex"])
        print("Relaunch remembered the choices. Switching history off removed Activity.")


@contextlib.contextmanager
def own_settings():
    """macOS keeps the settings of an app in the real home, also when the app runs in another one, so they are put back."""
    name = "dev.skill-studio.window-trial"
    old = subprocess.run(["defaults", "export", name, "-"], check=True, capture_output=True).stdout
    subprocess.run(["defaults", "delete", name], capture_output=True)
    try: yield
    finally:
        subprocess.run(["defaults", "delete", name], capture_output=True)
        subprocess.run(["defaults", "import", name, "-"], input=old, check=True)


def app_choices(home):
    (home / ".claude").mkdir()
    subprocess.run([program, "agents", "settings", "off"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
    with opened(home) as (wait, use):
        wait("Skills, 0")
        use("menu", "Settings…")
        wait("Save")
        use("popup", "Colors", "Light")
        use("popup", "Open skills in", "TextEdit")
        use("button", "Cancel")
        wait("Skills, 0", gone="Save")
        use("menu", "Settings…")
        wait('"Same as the Mac"')
        use("popup", "Colors", "Dark")
        use("popup", "Open skills in", "TextEdit")
        use("button", "Save")
        wait("Skills, 0", gone="Save")
    with opened(home) as (wait, use):
        wait("Skills, 0")
        use("menu", "Settings…")
        wait('"Colors" "Dark"')
        wait('"Open skills in" "TextEdit"')
        print("Cancel kept nothing. Save kept the colors and the editor for the next start.")


def failure(home):
    # A newer command put choices here while the window was open. Neither Continue nor the next launch may overwrite them.
    wants = home / ".agents/wants.toml"
    wants.parent.mkdir()
    (home / ".codex").mkdir()
    with opened(home) as (wait, use):
        wait("Continue")
        wants.write_text("form = 2\n")
        use("button", "Continue")
        wait("Skills")
        wait("Settings…")
    with opened(home) as (wait, use):
        wait("Continue")
        use("button", "Continue")
        wait("Skills")
        wait("Settings…")
    assert wants.read_text() == "form = 2\n" and not (home / ".agents/skill-studio-blood/uses").exists()
    print("After a refused save and a refused read, Continue still reached Skills without counting or overwriting.")


if __name__ == "__main__":
    subprocess.run(["swiftc", root / "window/checks/ax.swift", "-o", ax], check=True)
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder).resolve())
    with tempfile.TemporaryDirectory() as folder:
        failure(Path(folder).resolve())
    with tempfile.TemporaryDirectory() as folder, own_settings():
        app_choices(Path(folder).resolve())
