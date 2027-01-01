"""After window/run.sh build, run python3 window/checks/pictures.py light, and the same with dark, with Accessibility access.
Takes the pictures in window/shots of the real app's main screens, on a home that home.py, history.py and needs.py make up.
"""
import subprocess, sys, tempfile, time
from pathlib import Path

from setup import opened, program, root

look, checks = sys.argv[1], root / "window/checks"
FLAGS = {"light": ["-NSRequiresAquaSystemAppearance", "YES"], "dark": ["-AppleInterfaceStyle", "Dark"]}[look]

with tempfile.TemporaryDirectory() as base:
    home = Path(base).resolve() / "home"
    for name, *more in (("home", home, program), ("history", home, 600), ("needs", home, program)):
        subprocess.run([sys.executable, checks / f"{name}.py", *map(str, more)], check=True, capture_output=True)
    (home / ".grok").mkdir()
    subprocess.run([program, "agents", "settings", "on"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
    with opened(home, flags=FLAGS) as (wait, use):
        def shot(name):
            time.sleep(2.5); subprocess.run(["bash", checks / "shot.sh", str(use.pid), root / f"window/shots/{name}-{look}.png"], check=True)
        wait("Most used in the last 30 days"); shot("home")
        for shelf, name in (("Claude Code", "agent-claude"), ("pi", "agent-pi"), ("Grok Build", "agent-grok"), ("Activity", "activity"), ("Changes", "changes")):
            use("shelf", shelf); shot(name)
        use("shelf", "Skills"); use("open", "pdf"); shot("skill")
        use("menu", "As Grid"); shot("grid")
