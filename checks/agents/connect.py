"""Has five real agents add `skill-studio mcp` to themselves by `agents connect`, and asks each what it has then.

Usage: connect.py PROGRAM PI GROK FOLDER, as for e2e.py. No agent opens a session or reaches a model: only its own `mcp` commands run,
in a throwaway home in FOLDER. The desktop app of Grok Build needs a person to press its button, so of that only the address is looked at.
When a case fails, look at `connect` in core/app/connect.blood: the agent may have a new form for its command or its settings.
"""
import base64, json, os, shutil, subprocess, sys, tomllib, urllib.parse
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


# What the person has there already: another server with a setting of its own, and a setting of the agent.
MINE = {"command": "/bin/echo", "args": ["hi"], "env": {"KEEP": "me"}}
TOML = '# My note.\n{}\n\n[mcp_servers.mine]\ncommand = "/bin/echo"\nargs = ["hi"]\n\n[mcp_servers.mine.env]\nKEEP = "me"\n'
FILES = {"claude": (".claude.json", json.dumps({"editorMode": "vim", "mcpServers": {"mine": {"type": "stdio", **MINE}}})), "codex": (".codex/config.toml", TOML.format('model_reasoning_effort = "low"')),
         "opencode": (".config/opencode/opencode.json", json.dumps({"username": "me", "mcp": {"servers": {"mine": {"type": "local", "command": ["/bin/echo", "hi"], "environment": {"KEEP": "me"}}}}})),
         "pi": (".pi/agent/mcp.json", json.dumps({"mcpServers": {"mine": MINE}})), "grok": (".grok/config.toml", TOML.format('[ui]\ntheme = "dark"'))}
for path, text in FILES.values(): (home / path).parent.mkdir(parents=True, exist_ok=True); (home / path).write_text(text)
def read(agent, text): return tomllib.loads(text) if FILES[agent][0].endswith("toml") else json.loads(text)
def holds(now, was): return all(k in now and holds(now[k], v) for k, v in was.items()) if isinstance(was, dict) else now == was
def lost(): return [a for a, (path, text) in FILES.items() if not holds(read(a, (home / path).read_text()), read(a, text))]


case("no agent has it at first", set(states().values()) == {"none"}, states())
ran = run(program, "agents", "connect", *AGENTS)
case("each adds it by its own command", ran.returncode == 0 and all(states()[a] == "here" for a in AGENTS), (ran.stdout, ran.stderr, states()))
case("the answer names the file that each has it in", all(f"~/{path}" in ran.stdout for path, _ in FILES.values()), ran)
case("the person's other server and settings stay", not lost(), lost())
case("Claude Code itself reaches the server", "skill-studio" in (told := run("claude", "mcp", "list").stdout) and "Connected" in told, told)
case("Codex itself has it", str(program) in (told := run("codex", "mcp", "list").stdout), told)
case("pi itself reaches the server", "skill-studio: connected" in (told := run("pi", "mcp", "list").stdout), told)
case("Grok Build itself has it", str(program) in (told := run("grok", "mcp", "list").stdout), told)
# Not `mcp list`: that starts a service for the whole Mac, on a port that the person's own OpenCode may have.
case("OpenCode itself reads it", str(program) in (told := run("opencode", "debug", "config", "--standalone").stdout), told)
case("another copy of this program sees that it is not the one", all(states(other)[a] == "elsewhere" for a in AGENTS), states(other))
ran = run(other, "agents", "connect", *AGENTS)
case("and takes its place", ran.returncode == 0 and all(states(other)[a] == "here" for a in AGENTS), (ran.stdout, ran.stderr, states(other)))
case("... and the other server and settings stay then too", not lost(), lost())
own = '\n[mcp_servers.skill-studio.env]\nKEEP = "me"\n'
for a in ("codex", "grok"): at = home / FILES[a][0]; at.write_text(at.read_text() + own)
for a, *way in (("claude", "mcpServers"), ("pi", "mcpServers"), ("opencode", "mcp", "servers")):
    at = home / FILES[a][0]; all_ = json.loads(at.read_text()); entry = all_
    for key in (*way, "skill-studio"): entry = entry[key]
    entry["environment" if a == "opencode" else "env"] = {"KEEP": "me"}; at.write_text(json.dumps(all_))
was = {a: read(a, (home / FILES[a][0]).read_text()) for a in AGENTS}
ran = run(program, "agents", "connect", *AGENTS)
case("an entry of ours with settings of the person's is not replaced by any agent", ran.returncode != 0 and ran.stderr.count("settings of its own") == 5 and [a for a in AGENTS if not holds(read(a, (home / FILES[a][0]).read_text()), was[a])] == [], ran)
run(program, "agents", "hide", "grok"); at = home / FILES["grok"][0]; at.write_text(FILES["grok"][1]); had = at.read_text()
ran = run(program, "agents", "connect", "grok", "--json")
case("a hidden agent is not written to, and the answer offers to show it", at.read_text() == had and [n["args"] for n in json.loads(ran.stdout)["next"]] == [["agents", "show", "grok"]], ran)
run(program, "agents", "show", "grok")
# With the desktop app here too, each of the two programs of Grok Build gets the server.
(home / ".cursor").mkdir(); ran = run(program, "agents", "connect", "grok", "--preview")
told = ran.stdout.split("config=")[1].split("'")[0].split()[0]
case("the address for the desktop app of Grok Build names this program", json.loads(base64.b64decode(urllib.parse.unquote(told))) == {"command": str(program), "args": ["mcp"]} and "grok mcp add" in ran.stdout, ran.stdout)
# A number in a form that this program does not read. The entry has a setting of the person's all the same.
at = home / FILES["codex"][0]; at.write_text(had := FILES["codex"][1] + f'\n[mcp_servers.skill-studio]\ncommand = "{other}"\nargs = ["mcp"]\nstartup_timeout_sec = 0x1e\n')
ran = run(program, "agents", "connect", "codex"); case("an entry that cannot be read whole is not replaced", ran.returncode != 0 and "cannot be read" in ran.stderr and at.read_text() == had, ran)
at = home / FILES["opencode"][0]; at.write_text("{ no"); ran = run(program, "agents", "connect", "opencode"); case("a settings file that cannot be read is named", ran.returncode != 0 and f"~/{FILES['opencode'][0]} cannot be read" in ran.stderr and at.read_text() == "{ no", ran); at.write_text(FILES["opencode"][1])
# Claude Code that takes its old entry away, and then adds nothing any more.
at = home / FILES["claude"][0]; at.write_text(json.dumps({"mcpServers": {"skill-studio": {"command": "/bin/echo", "args": ["--token", "s3cret"]}}})); real = (bin_ / "claude").read_text()
(bin_ / "claude").write_text(real.replace("exec", '[ "$2" = add ] && { echo "No room." >&2; exit 1; }\nexec', 1)); ran = run(program, "agents", "connect", "claude", "--json"); (bin_ / "claude").write_text(real)
case("when the old entry cannot be put back, that is said without what its command was given", "could not be put back" in ran.stdout and "s3cret" not in ran.stdout + ran.stderr, ran)
# `open` is kept from starting, or it would ask the app on this Mac.
ran = run("/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny process-exec (literal "/usr/bin/open"))', program, "agents", "connect", "grok")
case("when the address cannot be opened for the desktop app it says so, and the terminal is connected", ran.returncode == 4 and "Grok Build (desktop app) was not connected." in ran.stdout + ran.stderr and "Connected Grok Build (terminal)." in ran.stdout + ran.stderr and states()["grok"] != "here", ran)
(bin_ / "codex").unlink()
for a in ("codex", "pi"): (home / FILES[a][0]).write_text(FILES[a][1])
ran = run(program, "agents", "connect", "codex", "pi")
case("one without its program is named, and the other is connected", ran.returncode == 4 and "codex, is in no folder of PATH" in ran.stdout + ran.stderr and states()["pi"] == "here", ran)
print(f"{wrong} wrong"); sys.exit(wrong > 0)
