"""Takes pictures of the first moments: loading.py HOME WIDTHxHEIGHT OUT [Skills]. The uses are not counted yet, as on the day of the install. With Skills it goes to the list as soon as it can."""
import subprocess, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "window/checks"))
from setup import opened, root

home, (width, height), out = Path(sys.argv[1]).resolve(), sys.argv[2].split("x"), Path(sys.argv[3]).resolve()
out.mkdir(parents=True, exist_ok=True)
for index in (home / ".agents/skill-studio-blood/uses").glob("*.json"): index.unlink()
NUMBER = Path("/private/tmp/ss450/window-number")
if not NUMBER.exists():
    source = (root / "window/checks/shot.sh").read_text().split("<<'S'\n")[1].split("\nS\n")[0]
    NUMBER.with_suffix(".swift").write_text(source); subprocess.run(["swiftc", NUMBER.with_suffix(".swift"), "-o", NUMBER], check=True, capture_output=True)
start = time.monotonic()
with opened(home, flags=["-AppleInterfaceStyle", "Dark"]) as (wait, use):
    number, last = "", b""
    sized = gone = False
    while time.monotonic() - start < 9:
        if not number:
            number = subprocess.run([NUMBER, str(use.pid)], capture_output=True, text=True).stdout.strip(); continue
        if not sized: sized = bool(subprocess.run([here.parent / "out/window/size", str(use.pid), width, height], capture_output=True, text=True).stdout)
        if sized and not gone and len(sys.argv) > 4:
            try: use("shelf", sys.argv[4]); gone = True
            except Exception: pass
        at = time.monotonic() - start
        name = out / f"{at:04.1f}s.png"
        subprocess.run(["screencapture", "-x", "-o", "-l", number, name])
        if name.exists():
            if name.read_bytes() == last: name.unlink()
            else: last = name.read_bytes()
