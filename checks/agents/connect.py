"""Has five real agents add `skill-studio mcp` to themselves by `agents connect`, and asks each what it has then.

Usage: connect.py PROGRAM PI GROK FOLDER, as for e2e.py. No agent opens a session or reaches a model: only its own `mcp` commands run,
in a throwaway home in FOLDER. Cursor needs a person to press its button, so of that only the address is looked at.
When a case fails, look at `connect` in core/app/connect.blood: the agent may have a new form for its command or its settings.
"""
import base64, json, os, shutil, subprocess, sys, urllib.parse
from pathlib import Path

program, pi, grok, folder = (Path(x).resolve() for x in sys.argv[1:5])
home, bin_ = folder / "home", folder / "bin"
for at in (home / ".agents", bin_): at.mkdir(parents=True)
other = bin_ / "other"; shutil.copy(program, other)
node = shutil.which("node")
for name, line in (("pi", f'exec "{node}" "{pi}" "$@"'), ("grok", f'exec "{grok}" "$@"'), *((n, f'exec "{shutil.which(n)}" "$@"') for n in ("claude", "codex", "opencode"))):
    (bin_ / name).write_text(f"#!/bin/sh\n{line}\n"); (bin_ / name).chmod(0o755)
ENV = {"HOME": str(home), "PATH": f"{bin_}:/usr/bin:/bin", "TMPDIR": os.environ["TMPDIR"]}
AGENTS = ["claude", "codex", "opencode", "pi", "grok"]
wrong = 0


def run(*args): return subprocess.run([str(a) for a in args], cwd=home, env=ENV, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
def states(by=program): return {a["id"]: a["server"] for a in json.loads(run(by, "agents", "settings", "--json").stdout)["data"]["agents"]}
def case(what, ok, seen=""):
    global wrong
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong += 1; print("       ", str(seen)[:1500])


case("no agent has it at first", set(states().values()) == {"none"}, states())
ran = run(program, "agents", "connect", *AGENTS)
case("each adds it by its own command", ran.returncode == 0 and all(states()[a] == "here" for a in AGENTS), (ran.stdout, ran.stderr, states()))
case("Claude Code itself reaches the server", "skill-studio" in (told := run("claude", "mcp", "list").stdout) and "Connected" in told, told)
case("Codex itself has it", str(program) in (told := run("codex", "mcp", "list").stdout), told)
case("pi itself reaches the server", (told := run("pi", "mcp", "list")).returncode == 0 and "skill-studio" in told.stdout, told)
case("Grok Build itself has it", str(program) in (told := run("grok", "mcp", "list").stdout), told)
# Not `mcp list`: that starts a service for the whole Mac, on a port that the person's own OpenCode may have.
case("OpenCode itself reads it", str(program) in (told := run("opencode", "debug", "config", "--standalone").stdout), told)
case("another copy of this program sees that it is not the one", all(states(other)[a] == "elsewhere" for a in AGENTS), states(other))
ran = run(other, "agents", "connect", *AGENTS)
case("and takes its place", ran.returncode == 0 and all(states(other)[a] == "here" for a in AGENTS), (ran.stdout, ran.stderr, states(other)))
ran = run(program, "agents", "connect", "cursor", "--preview")
told = ran.stdout.split("config=")[1].split("'")[0].split()[0]
case("the address for Cursor names this program", json.loads(base64.b64decode(urllib.parse.unquote(told))) == {"command": str(program), "args": ["mcp"]}, ran.stdout)
(bin_ / "codex").unlink()
ran = run(program, "agents", "connect", "codex", "pi")
case("one without its program is named, and the other is connected", ran.returncode == 4 and "codex, is in no folder of PATH" in ran.stdout + ran.stderr and states()["pi"] == "here", ran)
print(f"{wrong} wrong"); sys.exit(wrong > 0)
