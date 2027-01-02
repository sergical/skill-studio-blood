"""Takes the pictures: pictures.py HOME WIDTHxHEIGHT OUT, after window/run.sh build and home.py, with Accessibility access. The real app opens once."""
import json, subprocess, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "window/checks"))
from setup import opened, root

home, (width, height), out = Path(sys.argv[1]).resolve(), sys.argv[2].split("x"), Path(sys.argv[3]).resolve()
out.mkdir(parents=True, exist_ok=True)
facts = json.loads((home.parent / "facts.json").read_text())
with opened(home, flags=["-AppleInterfaceStyle", "Dark"]) as (wait, use):
    def shot(name, rest=1.3):
        time.sleep(rest); subprocess.run(["bash", root / "window/checks/shot.sh", str(use.pid), out / f"{name}.png"], check=True); print(name, flush=True)
    wait("Needs you")
    print("window", subprocess.run([here.parent / "out/window/size", str(use.pid), width, height], capture_output=True, text=True).stdout.strip())
    shot("home", 3)
    use("shelf", "Skills"); shot("skills")
    for page, name in (("healthy", facts["healthy"]), ("broken", facts["broken"][0]), ("two-copies", facts["twins"][0])):
        try: use("open", name); shot(f"skill-{page}")
        except Exception as e: print("NOT", page, str(e)[:300])
    use("menu", "As Grid"); shot("grid", 2); use("menu", "As List")
    for shelf, name in (("Sources", "sources"), ("Activity", "activity"), ("Changes", "changes"), ("Claude Code", "agent-claude-code"), ("pi", "agent-pi"),
                        ("Automatic", "filter-automatic"), ("Only when I ask", "filter-only-when-i-ask"), ("Off", "filter-off")):
        use("shelf", shelf); shot(name, 9 if shelf == "Claude Code" else 2)
    use("shelf", "Home"); use("menu", "Add Skills…"); shot("add-skills"); use("button", "Cancel")
    time.sleep(1); use("find", "review", "stay"); shot("find-anything")
