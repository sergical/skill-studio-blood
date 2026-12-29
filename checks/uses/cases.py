"""Runs the built program on sample logs in a temporary home: one skill for each way of using it that was once counted wrong.

Usage: cases.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong.
"""
import json, os, re, sqlite3, subprocess, sys, tempfile, time

program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
place = tempfile.TemporaryDirectory()
home = os.path.realpath(place.name)
repo = home + "/shop"
now = time.time()
stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - 3600))

def write(path, text):
    os.makedirs(os.path.dirname(f"{home}/{path}"), exist_ok=True)
    with open(f"{home}/{path}", "w") as file: file.write(text)
def log(path, *records, end="\n"): write(path, "\n".join(json.dumps(r, separators=(",", ":")) for r in records) + end)
def path(skill): return f"~/.agents/skills/{skill}/SKILL.md"

def claude(session, *lines, cwd=repo): log(f".claude/projects/-shop/{session}.jsonl", {"type": "user", "cwd": repo, "sessionId": session, "timestamp": stamp, "message": {"content": "hello"}},
    *({"cwd": cwd, "sessionId": session, "timestamp": stamp, **line} for line in lines))
def tool(name, **given): return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": given}]}}
def codex(session, *payloads): log(f".codex/sessions/{session}.jsonl", {"type": "session_meta", "timestamp": stamp, "payload": {"id": session, "cwd": repo}},
    *({"type": "response_item", "timestamp": stamp, "payload": p} for p in payloads))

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
    ("a use an older version recorded, whose log is gone", "gone", (0, 1, 0), "Claude Code"),
]
for _, skill, _, _ in CASES: write(f".agents/skills/{skill}/SKILL.md", f"---\nname: {skill}\ndescription: A sample.\n---\n")
os.makedirs(home + "/.claude"); os.symlink("../.agents/skills", home + "/.claude/skills"); os.makedirs(repo + "/web")

claude("c1", tool("Bash", command=f"sed -n '1,9p;20,30p' {path('sed')}"), tool("Bash", command=f'bash -c "cd /tmp && cat {path("inner")}"'),
    tool("Bash", command="cd ~/.agents/skills && cat after-cd/SKILL.md"), tool("Bash", command='cat "$HOME/.agents/skills/from-home/SKILL.md"'),
    tool("Bash", command='for s in in-loop none; do echo "== $s"; cat ~/.agents/skills/$s/SKILL.md; done'), tool("Bash", command="head -5 ~/.agents/skills/{in-braces,none}/SKILL.md"),
    cwd=repo + "/web")
claude("c2", {"type": "user", "uuid": "u1", "message": {"content": "<command-name>/usage</command-name>"}},
    {"type": "system", "subtype": "local_command", "parentUuid": "u1", "content": "<local-command-stdout>You used 3%</local-command-stdout>"})
# The agent is writing the last line of this log right now.
log(".claude/projects/-shop/c3.jsonl", {"type": "user", "cwd": repo, "message": {"content": "hello"}}, end='\n{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","inp')
codex("x1", {"type": "custom_tool_call", "name": "exec", "input": f'const r = await tools.exec_command({{cmd: "cat {path("script")}"}}); text(r.output);'})
codex("x2", {"type": "function_call", "namespace": "skills", "name": "read", "arguments": json.dumps({"package": f"{home}/.agents/skills/own/SKILL.md"})})
log(".pi/agent/sessions/shop/p1.jsonl", {"type": "session", "id": "p1", "cwd": repo, "timestamp": stamp},
    {"type": "message", "timestamp": stamp, "message": {"role": "assistant", "content": [{"type": "toolCall", "name": "read", "arguments": json.dumps({"path": path("astext")})}]}})

def run():
    return subprocess.run([program, "uses"], cwd=home, env={"HOME": home, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, check=True).stdout
def record():
    folder = home + "/.agents/skill-studio-blood/uses"
    return next(os.path.join(folder, name) for name in os.listdir(folder))

os.makedirs(home + "/.local/share/opencode")
db = sqlite3.connect(home + "/.local/share/opencode/opencode.db", isolation_level=None)
db.executescript("""pragma journal_mode = wal;
create table session_v2 (id text, parent_id text, directory text, version text, time_created integer, time_updated integer);
create table session_message (id text, session_id text, type text, time_created integer, time_updated integer, data text);""")
db.execute("insert into session_v2 values ('o1', null, ?, '2.6.6', 0, 0)", [repo])
def message(id, changed, *skills):
    data = {"content": [{"type": "tool", "name": "skill", "state": {"status": "completed", "input": {"name": s}}} for s in skills]}
    db.execute("delete from session_message where id = ?", [id])
    db.execute("insert into session_message values (?, 'o1', 'assistant', ?, ?, ?)", [id, int(now - 3600) * 1000, int(changed * 1000), json.dumps(data, separators=(",", ":"))])

message("m1", now - 3600)
run()
# The record as the version before this one wrote it: without folders, and with a use whose log Claude Code has deleted since.
old = json.load(open(record()))
old["seen"].append({"agent": "Claude Code", "path": home + "/.claude/projects/-shop/c0.jsonl", "len": 9, "modified": 9, "undecoded": 0,
    "hits": [{"skill": "gone", "session": "c0", "at": int(now - 7200) * 10**9, "kind": "Called"}]})
json.dump(old, open(record(), "w"))
# While OpenCode runs, the newest rows are only in the files beside its database. When it ends, they go.
message("m1", time.time(), "growing")
run()
message("m2", time.time(), "closed")
db.close()
printed = run()

folders = {h["skill"]: h.get("folder") for s in json.load(open(record()))["seen"] for h in s["hits"]}
wrong = 0
def case(what, ok):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what)
for what, skill, want, agent in CASES:
    line = re.search(rf"^ *(\d+) +(\d+) +(\d+) +(\d+)  {skill} \((.*)\)$", printed, re.M)
    case(what, not line if want is None else bool(line) and tuple(map(int, line.groups()[1:4])) == want and line.group(5) == agent)
case("a log whose last line is still being written", "Could not decode" not in printed)
case("every use has the folder its session was started in", {f for s, f in folders.items() if s != "gone"} == {repo})
sys.exit(1 if wrong else 0)
