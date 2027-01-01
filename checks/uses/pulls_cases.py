"""Asks the built program which skills ran before a pull request, on sample logs in a temporary home.

Usage: pulls_cases.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong.
"""
import datetime, json, os, subprocess, sys, tempfile

program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
place = tempfile.TemporaryDirectory()
home = os.path.realpath(place.name)
start = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=30)
URL = "https://github.com/acme/secret-shop/pull/{}"
BODY = "$(cat <<'EOF'\n## Why\n\nIt's done with `gh`. See gh pr view.\nEOF\n)"
CREATE = f'gh pr create --title "Add it" --body "{BODY}"'

def at(minute): return (start + datetime.timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def write(path, records):
    os.makedirs(os.path.dirname(f"{home}/{path}"), exist_ok=True)
    with open(f"{home}/{path}", "w") as file: file.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records))

def claude(session, *steps, cwd="shop"):
    """Each step is a skill it calls, or a command or tool with what came back and whether that was an error."""
    lines = []
    for n, step in enumerate(steps):
        call = f"toolu_{session}_{n}"; frame = {"cwd": f"{home}/{cwd}", "sessionId": session, "timestamp": at(n)}
        name, given = ("Skill", {"skill": step}) if isinstance(step, str) else (step[0], {}) if step[0].startswith("mcp__") else ("Bash", {"command": step[0]})
        lines.append({"type": "assistant", **frame, "message": {"content": [{"type": "tool_use", "id": call, "name": name, "input": given}]}})
        if not isinstance(step, str) and len(step) > 1: lines.append({"type": "user", **frame, "message": {"content": [{"type": "tool_result", "tool_use_id": call, "content": step[1], "is_error": len(step) > 2}]}})
    write(f".claude/projects/-shop/{session}.jsonl", lines)
def codex(session, *items):
    def line(n, item): return {"timestamp": at(n), "type": "event_msg", "payload": {"type": "item_completed", "item": {"id": f"{session}_{n}", "status": "completed", "duration": {"secs": 0, "nanos": 9}, **item}}}
    write(f".codex/sessions/{session}.jsonl", [{"type": "session_meta", "timestamp": at(0), "payload": {"id": session, "cwd": f"{home}/shop"}}, *(line(n, i) for n, i in enumerate(items))])
def ran(command, out="", code=0): return {"type": "CommandExecution", "command": ["/bin/zsh", "-lc", command], "cwd": f"{home}/shop", "exit_code": code, "aggregated_output": out}
def tool(name, answer, failed=False): return {"type": "McpToolCall", "server": "t3-code", "tool": name, "result": {"content": [{"type": "text", "text": answer}], "isError": failed}}

def run(*args, cwd=home): return subprocess.run([program, *args], cwd=cwd, env={"HOME": home, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
def ask(*args, **more): return json.loads(run("pulls", *args, "--json", **more).stdout)
wrong = 0
def case(what, ok, seen=""):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what, "" if ok else f"\n        {str(seen)[:1500]}")
def tries(answer, agent): return [(t["outcome"], t["skills"]) for t in reversed(answer["data"]["tries"]) if t["agent"] == agent]

for name in ("review", "testing", "late"):
    os.makedirs(f"{home}/.agents/skills/{name}"); os.makedirs(f"{home}/.claude/skills", exist_ok=True)
    with open(f"{home}/.agents/skills/{name}/SKILL.md", "w") as file: file.write(f"---\nname: {name}\ndescription: A sample.\n---\n")
    os.symlink(f"../../.agents/skills/{name}", f"{home}/.claude/skills/{name}")
for folder in ("shop", "blog"): os.makedirs(f"{home}/{folder}/.git")

exists = 'a pull request for branch "x" into branch "main" already exists:\n' + URL.format(1)
claude("c1", "review", (f"cd shop && git push -u origin x && {CREATE}", f"branch 'x' set up\n{URL.format(1)}"), "testing", (CREATE, exists, True), "late")
# The old one's address, printed when making a new one failed, proves nothing. A question, or a text that names the command, is no try.
claude("c2", (f"{CREATE} || gh pr view --json url -q .url", URL.format(1)), ("gh pr create --dry-run", "Would have created"), ("rg 'gh pr create' docs", URL.format(7)), (CREATE,), (f"{CREATE} && gh pr checks --watch", f"{URL.format(2)}\nlint  fail", True),
       (f"{CREATE} 2>&1 | tail -1\ngh pr view --json number,state", f"{URL.format(8)}\n{{}}"), (f"{CREATE}; gh pr view --json url -q .url", f"pull request create failed: No commits between main and x\n{URL.format(1)}"), (f"gh pr view --json url -q .url || {CREATE}", URL.format(1)), cwd="blog")
claude("c3", ("mcp__t3-code__pull_request_create", json.dumps({"created": True, "url": URL.format(3)})), ("mcp__t3-code__pull_request_create", json.dumps({"created": False, "url": URL.format(3)})), ("mcp__github__create_pull_request", "422 Validation Failed", True))
codex("x1", ran("cat ~/.agents/skills/review/SKILL.md"), tool("pull_request_create", json.dumps({"created": True, "url": URL.format(4)})), ran(CREATE, "no commits between main and x", 1), ran("gh pr list", URL.format(4)), ran(CREATE, URL.format(5)))
os.makedirs(f"{home}/.claude/projects/-shop", exist_ok=True)

a = ask()
# When these fail: `creates`, `printed_by_gh` and `told_by_tool` in core/uses/pulls.blood, or the order by time in app/pulls.blood.
case("each try has what came of it and the skills used before it, in the order of their first use, for Claude Code",
     sorted(tries(a, "claude")) == sorted([("made", ["review"]), ("failed", ["review", "testing"]), ("unknown", []), ("unknown", []), ("unknown", []), ("made", []), ("made", []), ("made", []), ("failed", []), ("failed", []), ("failed", [])]), tries(a, "claude"))
case("the same for Codex, from the calls it notes when they are done", tries(a, "codex") == [("made", ["review"]), ("failed", ["review"]), ("made", ["review"])], tries(a, "codex"))
case("the numbers are those of the tries, and a skill counts once for each pull request that was made", [a["data"][k] for k in ("made", "failed", "unknown")] == [6, 5, 3] and a["data"]["skills"] == [{"name": "review", "pulls": 3}], a["data"])
text = run("pulls").stdout
case("the text says the same", "6 made, 5 failed, 3 not known" in text and "    3 of 6  review" in text, text)
case("no address, title, command or session ID is in either answer", not any(w in json.dumps(a) + text for w in ("secret-shop", "Add it", "gh pr", '"c1"', "x1_", "toolu_")), text)
here = ask("--here", cwd=f"{home}/blog"); only = ask("--agent", "codex")
case("--here and --agent leave out the others", (len(here["data"]["tries"]), {t["agent"] for t in only["data"]["tries"]}) == (6, {"codex"}), [here, only])
case("a day without a try has none", ask("--until", (start - datetime.timedelta(days=9)).date().isoformat())["data"]["tries"] == [])
no = ask("--agent", "pi"); case("an agent whose logs do not tell is refused", no["end"] in ("WrongUse", "Failed"), no)
# A worktree that is gone since: the count knows its repo.
os.makedirs(f"{home}/trees/fix"); os.makedirs(f"{home}/blog/.git/worktrees/fix")
with open(f"{home}/trees/fix/.git", "w") as file: file.write(f"gitdir: {home}/blog/.git/worktrees/fix\n")
claude("c4", "review", (CREATE, URL.format(9)), cwd="trees/fix"); ask(); subprocess.run(["rm", "-r", f"{home}/trees"], check=True)
here = ask("--here", cwd=f"{home}/blog"); case("--here has those of a worktree that is gone", len(here["data"]["tries"]) == 7, here)
# A log is named after its session, so one that cannot be read is not named.
with open(f"{home}/.codex/sessions/rollout-7c1e-secret.jsonl.zst", "wb") as file: file.write(b"cut")
a, text = ask(), run("pulls").stdout; case("a log that cannot be read shows for its agent, without its name", "7c1e" not in json.dumps(a) + text and "Not all is known for Codex" in text, [a, text])
off = run("agents", "settings", "off"); a = ask()
case("with reading history off nothing is read", off.returncode == 0 and a["data"]["counted"] is None and a["data"]["tries"] == [], [off, a])
sys.exit(1 if wrong else 0)
