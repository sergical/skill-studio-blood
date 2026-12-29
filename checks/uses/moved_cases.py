"""Runs the built program on sample logs of five agents, in their usual folders and where a variable moved them, in temporary homes.

Usage: moved_cases.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong. Beside each case stands what to change when it fails.
The lines of Grok Build have the shape that versions 0.1.220 and 1.0.122 write; grok.py asks the real one.
"""
import glob, json, os, shutil, sqlite3, subprocess, sys, tempfile, time

program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
place = tempfile.TemporaryDirectory()
root = os.path.realpath(place.name)
now = time.time()
wrong = 0
def case(what, ok, seen=""):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what, "" if ok else f"\n        {str(seen)[:900]}")
def day(ago): return time.strftime("%Y-%m-%d", time.localtime(now - ago * 86400))

# Each agent: its own folder, the variable that moves it, and what the variable is set to, below the new place.
AGENTS = {"claude": (".claude", "CLAUDE_CONFIG_DIR", ""), "codex": (".codex", "CODEX_HOME", ""), "pi": (".pi/agent", "PI_CODING_AGENT_DIR", ""), "grok": (".grok", "GROK_HOME", ""),
          "opencode": (".local/share/opencode", "XDG_DATA_HOME", "/.."), "opencode-db": (".local/share/opencode", "OPENCODE_DB", "/opencode.db")}

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file: file.write(text)
def skill(folder, name): write(f"{folder}/{name}/SKILL.md", f"---\nname: {name}\ndescription: A sample.\n---\n")
def log(path, ago, *records):
    write(path, "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records))
    os.utime(path, (now - ago * 86400,) * 2)
def at(ago): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - ago * 86400))

def grok(own, session, repo, ago, *updates, helpers=(), origin=None):
    """A session of Grok Build. With `origin` its lines are copies of that session's, written now."""
    folder = f"{own}/sessions/{repo.replace('/', '%2F')}/{session}"
    write(folder + "/summary.json", json.dumps({"info": {"id": session, "cwd": repo}}))
    write(folder + "/chat_history.jsonl", json.dumps({"type": "user", "content": f'<skill name="user:shared" path="{HOME[own]}/.agents/skills/shared/SKILL.md"/>'}))
    for h in helpers: os.makedirs(f"{folder}/subagents/{h}")
    log(folder + "/updates.jsonl", ago, *({"timestamp": int(now), "method": "session/update", "params": {"sessionId": session, "update": u,
        "_meta": {"eventId": f"{origin or session}-{n}", "agentTimestampMs": int((now - ago * 86400) * 1000) + n}}} for n, u in enumerate(updates)))
def said(text, **meta): return {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": text}, "_meta": meta}
def call(id, **given):
    """The three lines of one call. Only the second has its whole input."""
    return [{"sessionUpdate": "tool_call", "toolCallId": id, "rawInput": {k: v for k, v in given.items() if k != "variant"}}, {"sessionUpdate": "tool_call_update", "toolCallId": id, "rawInput": given},
            {"sessionUpdate": "tool_call_update", "toolCallId": id, "status": "completed"}]
HOME = {}

def sessions(name, home, own, ago=1, mark=""):
    """Sessions of agent `name` that keeps its own folder at `own`: each uses `shared` once, and the skill `own-...` that lies in that folder."""
    HOME[own] = home
    repo, shared, mine = home + "/shop", home + "/.agents/skills/shared/SKILL.md", f"{own}/skills/own-{name}/SKILL.md"
    if name != "opencode": skill(own + "/skills", "own-" + name)
    if name == "claude":
        def used(session, path): return {"type": "assistant", "cwd": repo, "sessionId": session, "timestamp": at(ago), "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": path}}, {"type": "tool_use", "name": "Skill", "input": {"skill": "shared"}}]}}
        # Two helpers of two sessions can have one name.
        for s in ("c1", "c2"):
            log(f"{own}/projects/-shop/{mark}{s}.jsonl", ago, {"type": "user", "cwd": repo, "sessionId": mark + s, "timestamp": at(ago), "message": {"content": "hello"}})
            log(f"{own}/projects/-shop/{mark}{s}/subagents/agent-a.jsonl", ago, used(mark + s, mine))
    if name == "codex":
        def ran(path): return {"type": "response_item", "timestamp": at(ago), "payload": {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat {path}"})}}
        for folder, s in (("sessions", "x1"), ("archived_sessions", "x2")): log(f"{own}/{folder}/{mark}{s}.jsonl", ago, {"type": "session_meta", "timestamp": at(ago), "payload": {"id": mark + s, "cwd": repo}}, ran(shared), ran(mine))
    if name == "pi":
        log(f"{own}/sessions/shop/{mark}p1.jsonl", ago, {"type": "session", "id": mark + "p1", "cwd": repo, "timestamp": at(ago)},
            *({"type": "message", "timestamp": at(ago), "message": {"role": "assistant", "content": [{"type": "toolCall", "name": "read", "arguments": {"path": p}}]}} for p in (shared, mine)))
    if name == "grok":
        typed = said("/user:shared /none and /tmp/x", promptIndex=0)
        grok(own, mark + "g1", repo, ago, typed, said("/shared", hostTurn=True), said("see /shared"), *call("t1", variant="ReadFile", target_file=mine), helpers=[mark + "g3"])
        # A fork holds the lines it was made from. Its own first line can be of the same second.
        grok(own, mark + "g2", repo, ago, typed, origin=mark + "g1")
        grok(own, mark + "g3", repo, ago, said("/shared"), *call("t2", variant="Bash", command=f"cat {shared}"), *call("t3", variant="Skill", skill="shared"))
    if name == "opencode":
        os.makedirs(own, exist_ok=True)
        db = sqlite3.connect(own + "/opencode.db", isolation_level=None)
        db.executescript("""create table session_v2 (id text, parent_id text, directory text, time_created integer); create table session_message (id text, session_id text, type text, time_created integer, time_updated integer, data text);""")
        db.execute("insert into session_v2 values (?, null, ?, ?)", [mark + "o1", repo, int((now - ago * 86400) * 1000)])
        db.execute("insert into session_message values (?, ?, 'assistant', ?, ?, ?)", [mark + "m1", mark + "o1", *[int((now - ago * 86400) * 1000)] * 2, json.dumps({"content": [{"type": "tool", "name": "skill", "state": {"status": "completed", "input": {"name": "shared"}}}]}, separators=(",", ":"))])
        db.close()

def new_home(name):
    home = f"{root}/{name}"
    skill(home + "/.agents/skills", "shared"); os.makedirs(home + "/.claude/skills"); os.makedirs(home + "/shop")
    os.symlink("../../.agents/skills/shared", home + "/.claude/skills/shared")
    return home
def ask(home, *args, **variables):
    out = subprocess.run([program, "uses", *(args or ("--days", "all")), "--json"], cwd=home, env={"HOME": home, "PATH": "/usr/bin:/bin", **variables}, capture_output=True, text=True, check=True).stdout
    return json.loads(out)["data"]
def counts(answer): return sorted((s["name"], *(s["used"][k] for k in ("sessions", "typed", "called", "read"))) for s in answer["skills"] if s["used"] and s["used"]["sessions"])
def since(answer, agent): return next(a["since"] for a in answer["agents"] if a["id"] == agent)

WANT = {"claude": [("own-claude", 2, 0, 0, 2), ("shared", 2, 0, 2, 0)], "codex": [("own-codex", 2, 0, 0, 2), ("shared", 2, 0, 0, 2)], "pi": [("own-pi", 1, 0, 0, 1), ("shared", 1, 0, 0, 1)],
        # Typed, called and read in one session: the fork and the helper are no sessions of their own here.
        "grok": [("own-grok", 1, 0, 0, 1), ("shared", 1, 1, 1, 1)], "opencode": [("shared", 1, 0, 1, 0)]}
for key, (usual, variable, more) in AGENTS.items():
    name = key.split("-")[0]
    home = new_home(key)
    sessions(name, home, f"{home}/{usual}")
    # When this fails for Grok Build: `grok_line`, `add_typed_in_grok` or `grok_logs`; else the reader of that agent.
    got = ask(home)
    case(f"{key}: the usual folder", counts(got) == WANT[name], counts(got))
    # The person moves the folder and sets the variable. The logs name the skills by the old folder. When this fails: `agents.here`, `uses.sites`, `usual` in `uses.Roots`, `uses.log_name`.
    home = new_home(key + "-moved")
    to = f"{home}/projects/else/{name}"
    sessions(name, home, f"{home}/{usual}")
    shutil.move(f"{home}/{usual}", to)
    set_to = {variable: os.path.normpath(to + more)}
    got = ask(home, **set_to)
    case(f"{key}: moved by {variable}", counts(got) == WANT[name], counts(got))
    # New sessions there, and others in the old folder, of a time from which the new folder may have lost its logs. When this fails: `uses.sites`, or `since` in `uses.refresh`.
    if key == "opencode-db": continue
    if name != "opencode": sessions(name, home, to, mark="new-")
    sessions(name, home, f"{home}/{usual}", ago=90, mark="old-")
    both, all_of = ask(home, **set_to), [(n, *((2 if name == "opencode" else 3) * c for c in rest)) for n, *rest in WANT[name]]
    case(f"{key}: sessions from before the move count too, and make no older day whole", counts(both) == all_of and since(both, name) == day(29), [counts(both), since(both, name)])
    # The app can be started without the variable. When this fails: `places` in the index.
    case(f"{key}: a later count without the variable reads both places again", counts(ask(home)) == all_of, counts(ask(home)))
    # What `beta` saved before this version has no places in it. When this fails: `Index`, or `joined`.
    if name == "codex":
        record = glob.glob(f"{home}/.agents/skill-studio-blood/uses/*.json")[0]
        saved = json.load(open(record))
        del saved["places"]; saved["reader"] = 19
        json.dump(saved, open(record, "w"))
        shutil.rmtree(f"{home}/{usual}/archived_sessions")
        after = counts(ask(home))
        case("codex: a record of the version before keeps its uses, also of a log that is gone, and none is counted twice", after == all_of and json.load(open(record))["reader"] > 19, after)
    # A copy of the folder holds the same sessions. When this fails: `uses.log_name`, or `uses.one`.
    if name == "codex":
        shutil.copytree(f"{home}/{usual}", f"{home}/copy")
        case("codex: a copy of the folder adds nothing", counts(ask(home, CODEX_HOME=home + "/copy")) == all_of)

# When this fails: `daemon/run` in `uses.refresh`.
home = f"{root}/grok"
os.makedirs(home + "/.grok/daemon/run/x")
got = ask(home)
case("grok: sessions its background service keeps are named, not left out silently", next(a for a in got["agents"] if a["id"] == "grok")["why"] is not None and counts(got) == WANT["grok"], got["agents"])
sys.exit(1 if wrong else 0)
