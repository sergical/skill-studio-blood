"""Runs the built program on sample logs in a temporary home: one skill for each way of using it that was once counted wrong.

Usage: cases.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong.
"""
import json, os, re, sqlite3, subprocess, sys, tempfile, time

program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
place = tempfile.TemporaryDirectory()
home = os.path.realpath(place.name)
repo = home + "/shop"
now = time.time()
stamp, earlier = (time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - ago)) for ago in (3600, 3 * 86400))

def write(path, text):
    os.makedirs(os.path.dirname(f"{home}/{path}"), exist_ok=True)
    with open(f"{home}/{path}", "w") as file: file.write(text)
def log(path, *records, end="\n"): write(path, "\n".join(json.dumps(r, separators=(",", ":")) for r in records) + end)
def called(skill): return tool("Skill", skill=skill)
def path(skill): return f"~/.agents/skills/{skill}/SKILL.md"

def claude(session, *lines, cwd=repo): log(f".claude/projects/-shop/{session}.jsonl", {"type": "user", "cwd": repo, "sessionId": session, "timestamp": stamp, "message": {"content": "hello"}},
    *({"cwd": cwd, "sessionId": session, "timestamp": stamp, **line} for line in lines))
def tool(name, **given): return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": given}]}}
def codex(session, *payloads, at=stamp, **meta): log(f".codex/sessions/{session}.jsonl", {"type": "session_meta", "timestamp": at, "payload": {"id": session, "cwd": repo, **meta}},
    *({"type": "response_item", "timestamp": at, "payload": p} for p in payloads))

# Each case: what was wrong, the skill it uses, the line that `uses` prints for it (typed, called, read), and the agent. `None`: no use.
CASES = [
    ("a call in an OpenCode message that began before the last count", "growing", (0, 1, 0), "OpenCode"),
    ("OpenCode's database without the two files beside it", "closed", (0, 1, 0), "OpenCode"),
    ("sed with a `;` inside quotes", "sed", (0, 0, 1), "Claude Code"),
    ("bash -c", "inner", (0, 0, 1), "Claude Code"),
    ("a command in a script Codex wrote", "script", (0, 0, 1), "Codex"),
    ("Codex's own skills.read", "own", (0, 1, 0), "Codex"),
    ("pi's arguments written as text", "astext", (0, 0, 1), "pi"),
    ("/name that ran as a command of Claude Code", "usage", None, ""),
    ("cd to the skills first", "after-cd", (0, 0, 1), "Claude Code"),
    ("a path that starts with $HOME", "from-home", (0, 0, 1), "Claude Code"),
    ("a loop over names", "in-loop", (0, 0, 1), "Claude Code"),
    ("names in braces", "in-braces", (0, 0, 1), "Claude Code"),
    ("a second loop over the same variable", "second-loop", (0, 0, 1), "Claude Code"),
    ("/name known as a command only by the line of its result", "status", None, ""),
    ("a log that got shorter after it was counted", "trimmed", (0, 1, 0), "Claude Code"),
    ("a newer count saved while a slower one was still reading", "at-once", (0, 1, 0), "Claude Code"),
    ("a call copied into two forks of a Codex session", "in-forks", (0, 0, 1), "Codex"),
    ("cat SKILL.md in a folder that Codex names", "in-workdir", (0, 0, 1), "Codex"),
    ("a command of Codex written as a list", "as-list", (0, 0, 1), "Codex"),
    ("a script of Codex that only prints a command", "only-text", None, ""),
    ("a log that Codex compressed", "compressed", (0, 0, 1), "Codex"),
    ("a relative path in the desktop app of Grok Build, read by a session and its helper", "by-app", (0, 0, 1), "Grok Build"),
    ("a call by OpenCode and by the helper of its helper", "by-helpers", (0, 1, 0), "OpenCode"),
    ("a call OpenCode keeps in a row of its own", "own-row", (0, 1, 0), "OpenCode"),
    ("a call of a Codex session that a later fork holds a copy of", "forked", (0, 0, 1), "Codex"),
    ("two calls of a plugin's skill without the plugin's name, of which the first loads it", "tools:count", (0, 1, 0), "Claude Code"),
    ("a plugin's skill typed with the plugin's name, and then called without it", "typed:count", (1, 1, 0), "Claude Code"),
    ("a plugin's skill called with the plugin's name, and then without it", "whole:count", (0, 1, 0), "Claude Code"),
    ("another skill called as those", "count", None, ""),
    ("a skill of a plugin that is read where its marketplace is", "live:tidy", (0, 1, 0), "Claude Code"),
]
PLUGINS = {**{f"{name}:count": f".claude/plugins/cache/yard/{name}/1.0.0/skills/count" for name in ("tools", "typed", "whole")}, "live:tidy": "market/live/skills/tidy"}
for _, skill, _, _ in CASES: write(f"{PLUGINS.get(skill, f'.agents/skills/{skill}')}/SKILL.md", f"---\nname: {skill.split(':')[-1]}\ndescription: A sample.\n---\n")
write("market/live/.claude-plugin/plugin.json", '{"name":"live"}')
os.makedirs(home + "/.claude", exist_ok=True); os.symlink("../.agents/skills", home + "/.claude/skills"); os.makedirs(repo + "/web")

claude("c1", tool("Bash", command=f"sed -n '1,9p;20,30p' {path('sed')}"), tool("Bash", command=f'bash -c "cd /tmp && cat {path("inner")}"'),
    tool("Bash", command="cd ~/.agents/skills && cat after-cd/SKILL.md"), tool("Bash", command='cat "$HOME/.agents/skills/from-home/SKILL.md"'),
    tool("Bash", command='for s in in-loop none; do echo "== $s"; cat ~/.agents/skills/$s/SKILL.md; done'), tool("Bash", command="head -5 ~/.agents/skills/{in-braces,none}/SKILL.md"),
    tool("Bash", command=f"for s in none; do cat {path('$s')}; done; for s in second-loop; do cat {path('$s')}; done"), cwd=repo + "/web")
claude("c2", {"type": "user", "uuid": "u1", "message": {"content": "<command-name>/usage</command-name>"}},
    {"type": "system", "subtype": "local_command", "parentUuid": "u1", "content": "<local-command-stdout>You used 3%</local-command-stdout>"},
    {"type": "user", "uuid": "u2", "message": {"content": "<command-name>/status</command-name>"}},
    {"type": "system", "subtype": "local_command", "parentUuid": "u2", "commandRun": {"command": "status"}, "content": ""})
claude("c4", called("trimmed"), called("none"))
# As Claude Code 2.1.358 writes it: only the first call of a skill in a session is followed by its text, with its folder.
def call_of(id, name, at=stamp): return {"type": "assistant", "timestamp": at, "message": {"content": [{"type": "tool_use", "id": id, "name": "Skill", "input": {"skill": name}}]}}
def loads(id, skill): return {"type": "user", "isMeta": True, "sourceToolUseID": id, "message": {"content": [{"type": "text", "text": f"Base directory for this skill: {home}/{PLUGINS[skill]}\n\nA sample."}]}}
claude("c6", call_of("t1", "count", earlier), loads("t1", "tools:count"), call_of("t2", "count"), call_of("t3", "tidy"), loads("t3", "live:tidy"))
claude("c7", {"type": "user", "uuid": "u7", "message": {"content": "<command-name>/typed:count</command-name>"}}, {**loads("", "typed:count"), "parentUuid": "u7"}, call_of("t4", "count"))
claude("c8", call_of("t5", "whole:count", earlier), loads("t5", "whole:count"), call_of("t6", "count"))
# The agent is writing the last line of this log right now.
log(".claude/projects/-shop/c3.jsonl", {"type": "user", "cwd": repo, "message": {"content": "hello"}}, end='\n{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","inp')
codex("x1", {"type": "custom_tool_call", "name": "exec", "input": f'const r = await tools.exec_command({{cmd: "cat {path("script")}"}}); text(r.output);'})
codex("x2", {"type": "function_call", "namespace": "skills", "name": "read", "arguments": json.dumps({"package": f"{home}/.agents/skills/own/SKILL.md"})})
codex("x3", {"type": "custom_tool_call", "name": "exec", "input": f'text(await tools.exec_command({{cmd: "cat SKILL.md", workdir: "{home}/.agents/skills/in-workdir"}})); text("cat {path("only-text")}")'})
codex("x4", {"type": "function_call", "name": "shell", "arguments": json.dumps({"command": ["cat", f"{home}/.agents/skills/as-list/SKILL.md"]})})
for fork in ("x6", "x7"): codex(fork, {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat {path('in-forks')}"})}, forked_from_id="x5", subagent_history_start_ordinal=2)
call = {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat {path('forked')}"})}
codex("x9", call, at=earlier)
codex("x10", call, forked_from_id="x9", subagent_history_start_ordinal=2)
codex("x8", {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat {path('compressed')}"})})
# Compressed with zstd: one frame with one block, stored as it is.
with open(home + "/.codex/sessions/x8.jsonl", "rb") as file: plain = file.read()
os.remove(home + "/.codex/sessions/x8.jsonl")
with open(home + "/.codex/sessions/x8.jsonl.zst", "wb") as file: file.write(b"\x28\xb5\x2f\xfd\xa0" + len(plain).to_bytes(4, "little") + (len(plain) << 3 | 1).to_bytes(3, "little") + plain)
# The desktop app of Grok Build writes no folder. This project is gone, and only its own record of it still says where it was.
gone = home + "/old app"
write("Library/Application Support/Cursor/User/workspaceStorage/w1/workspace.json", json.dumps({"folder": "file://" + gone.replace(" ", "%20")}))
for name in ("s1/s1", "s1/subagents/h1"): log(f".cursor/projects/{re.sub('[^A-Za-z0-9]+', '-', gone).strip('-')}/agent-transcripts/{name}.jsonl",
    {"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"path": ".cursor/skills/by-app/SKILL.md"}}]}})
log(".pi/agent/sessions/shop/p1.jsonl", {"type": "session", "id": "p1", "cwd": repo, "timestamp": stamp},
    {"type": "message", "timestamp": stamp, "message": {"role": "assistant", "content": [{"type": "toolCall", "name": "read", "arguments": json.dumps({"path": path("astext")})}]}})

SETTING = dict(cwd=home, env={"HOME": home, "PATH": "/usr/bin:/bin", "TZ": "UTC"}, text=True)
def run(): return subprocess.run([program, "uses"], capture_output=True, check=True, **SETTING).stdout
def record():
    folder = home + "/.agents/skill-studio-blood/uses"
    return next(os.path.join(folder, name) for name in os.listdir(folder) if name.endswith(".json"))

os.makedirs(home + "/.local/share/opencode")
db = sqlite3.connect(home + "/.local/share/opencode/opencode.db", isolation_level=None)
db.executescript("""pragma journal_mode = wal;
create table session_v2 (id text, parent_id text, directory text, version text, time_created integer, time_updated integer);
create table session_message (id text, session_id text, type text, time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);""")
for id, parent in (("o1", None), ("o2", "o1"), ("o3", "o2")): db.execute("insert into session_v2 values (?, ?, ?, '2.6.7', 0, 0)", [id, parent, repo])
def part(skill): return {"type": "tool", "name": "skill", "state": {"status": "completed", "input": {"name": skill}}, "time": {"created": int(now - 3600) * 1000}}
def message(id, changed, *skills, session="o1"):
    data = {"content": [part(s) for s in skills]}
    db.execute("delete from session_message where id = ?", [id])
    db.execute("insert into session_message values (?, ?, 'assistant', ?, ?, ?)", [id, session, int(now - 3600) * 1000, int(changed * 1000), json.dumps(data, separators=(",", ":"))])

message("m1", now - 3600)
message("m3", now - 3600, "by-helpers"); message("m4", now - 3600, "by-helpers", session="o3")
db.execute("insert into session_part values ('m1', 'o1', 0, 'tool', 'c1', ?, ?, ?)", [int(now - 3600) * 1000] * 2 + [json.dumps(part("own-row"), separators=(",", ":"))])
run()
claude("c4", called("none"))
# While OpenCode runs, the newest rows are only in the files beside its database. When it ends, they go.
message("m1", time.time(), "growing")
run()
message("m2", time.time(), "closed")
db.close()
run()
# Two counts at once, as the app's window and the command make them. The first has read the logs and waits for a slow database when the second starts and finds a new log.
write("slow/sqlite3", '#!/bin/sh\ntouch "$HOME/slow/waits"\nsleep 1\nexec /usr/bin/sqlite3 "$@"\n')
os.chmod(home + "/slow/sqlite3", 0o755)
first = subprocess.Popen([program, "uses"], stdout=subprocess.DEVNULL, **{**SETTING, "env": {"HOME": home, "PATH": home + "/slow:/usr/bin:/bin"}})
while not os.path.exists(home + "/slow/waits") and first.poll() is None: time.sleep(0.01)
claude("c5", called("at-once"))
run()
first.wait()
os.remove(home + "/.claude/projects/-shop/c5.jsonl")
# The count of an older version, which had saved the name as the model wrote it.
with open(record()) as file: old = json.load(file)
old["reader"] = 20
for hit in (h for s in old["seen"] for h in s["hits"]): hit["skill"] = {"tools:count": "count", "live:tidy": "tidy"}.get(hit["skill"], hit["skill"])
with open(record(), "w") as file: json.dump(old, file)
printed = run()

folders = {h["skill"]: h["folder"] for s in json.load(open(record()))["seen"] for h in s["hits"]}
wrong = 0
def case(what, ok):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what)
for what, skill, want, agent in CASES:
    line = re.search(rf"^ *(\d+) +(\d+) +(\d+) +(\d+)  {skill} \((.*)\)$", printed, re.M)
    case(what, not line if want is None else bool(line) and tuple(map(int, line.groups()[1:4])) == want and line.group(5) == agent)
shown = subprocess.run([program, "show", "forked"], capture_output=True, **SETTING).stdout
case("a copy in a fork does not move the day a skill was last used", f"last on {earlier[:10]}" in shown)
case("a log whose last line is still being written", "Could not decode" not in printed)
case("every use has the folder its session was started in", folders.pop("by-app", "") == gone and set(folders.values()) == {repo})
sys.exit(1 if wrong else 0)
