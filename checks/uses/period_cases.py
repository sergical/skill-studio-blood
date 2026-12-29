"""Asks the built program for the uses of a period, an agent and a repo, on sample logs in a temporary home.

Usage: period_cases.py [PROGRAM]. It prints a line for each case and exits with 1 when one is wrong. Beside each case stands what to change when it fails.
"""
import datetime, json, os, shutil, subprocess, sys, tempfile, time

program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/skill-studio")
place = tempfile.TemporaryDirectory()
home = os.path.realpath(place.name)
zone = "Europe/Amsterdam"
os.environ["TZ"] = zone; time.tzset()
today = datetime.date.today()
def day(ago): return (today - datetime.timedelta(days=ago)).isoformat()
def noon(ago): return datetime.datetime.combine(today - datetime.timedelta(days=ago), datetime.time(0, 5)).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def write(path, text):
    os.makedirs(os.path.dirname(f"{home}/{path}"), exist_ok=True)
    with open(f"{home}/{path}", "w") as file: file.write(text)
def log(path, *records):
    """A log as an agent leaves it: last changed at the time of its last line."""
    write(path, "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records))
    last = datetime.datetime.fromisoformat(records[-1]["timestamp"].replace("Z", "+00:00")).timestamp()
    os.utime(f"{home}/{path}", (last, last))
def claude(session, cwd, *calls):
    log(f".claude/projects/-p/{session}.jsonl", *({"type": "assistant", "cwd": cwd, "sessionId": session, "timestamp": at, "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": skill}}]}} for at, skill in calls))
def typed(session, cwd, at, *names, loaded=()):
    """Names the person typed after a slash. For those in `loaded` the log says that Claude Code loaded a skill."""
    lines = []
    for name in names:
        lines.append({"type": "user", "uuid": name, "message": {"content": f"<command-name>/{name}</command-name>"}})
        if name in loaded: lines.append({"type": "user", "isMeta": True, "parentUuid": name, "message": {"content": [{"type": "text", "text": f"Base directory for this skill: /gone/{name}\n"}]}})
    log(f".claude/projects/-p/{session}.jsonl", *({"cwd": cwd, "sessionId": session, "timestamp": at, **line} for line in lines))
def codex(session, cwd, at, skill):
    log(f".codex/sessions/{session}.jsonl", {"type": "session_meta", "timestamp": at, "payload": {"id": session, "cwd": cwd}},
        {"type": "response_item", "timestamp": at, "payload": {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat ~/.agents/skills/{skill}/SKILL.md"})}})
def skill(folder, name): write(f"{folder}/{name}/SKILL.md", f"---\nname: {name}\ndescription: A sample.\n---\n")

def run(*args, at=home): return subprocess.run([program, "uses", *args], cwd=at, env={"HOME": home, "PATH": "/usr/bin:/bin", "TZ": zone}, capture_output=True, text=True, check=True).stdout
def ask(*args, at=home): return json.loads(run(*args, "--json", at=at))["data"]
def used(answer, name): return next((s["used"] for s in answer["skills"] if s["name"] == name), "not named")
def sessions(answer, name): return (used(answer, name) or {"sessions": None})["sessions"]
def since(answer, agent): return next(a["since"] for a in answer["agents"] if a["id"] == agent)

wrong = 0
def case(what, ok, seen=""):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what, "" if ok else f"\n        {str(seen)[:900]}")

for name in ("pdf", "notes"): skill(".agents/skills", name)
skill(".claude/skills", "slides"); skill(".codex/skills", "tables"); skill(".pi/agent/skills", "maps")
os.symlink("../../.agents/skills/pdf", home + "/.claude/skills/pdf")
for folder in ("shop/web", "shop/.git", "blog/.git", "trees/fix"): os.makedirs(f"{home}/{folder}")
write("trees/fix/.git", f"gitdir: {home}/shop/.git/worktrees/fix\n")

# When this fails: `histories`, `whole_since` in the package `app`, or `known` in `uses.refresh`.
empty = ask()
case("without any history no skill has a number, and every agent says why", {s["name"] for s in empty["skills"]} == {"pdf", "notes", "slides", "tables", "maps"} and all(s["used"] is None for s in empty["skills"]) and all(a["since"] is None and a["why"] for a in empty["agents"]), empty)

claude("c1", home + "/shop/web", (noon(40), "pdf"), (noon(35), "pdf"), (noon(3), "pdf"))
claude("c2", home + "/trees/fix", (noon(2), "pdf"))
claude("c3", home + "/blog", (noon(1), "pdf"))
claude("c4", "/private/tmp/try-out", (noon(1), "pdf"))
# The oldest log Claude Code has left. Another one of that day can be gone already, so its uses are known from the day after.
claude("c0", home + "/blog", (noon(45), "slides"))
codex("x1", home + "/shop", noon(10), "pdf")

month, week, all_time = ask(), ask("--days", "7"), ask("--days", "all")
# When these fail: the period in `count_uses`, or `uses.keep`, which has to keep each time a session used a skill.
case("the last 30 days are counted without an option, and 7 or all on request", [sessions(a, "pdf") for a in (month, week, all_time)] == [4, 3, 4] and (month["from"], month["to"], all_time["from"]) == (day(29), day(0), None) and "in the last 30 days" in run(), [month, week])
case("a session that went on later is still counted in the days between two dates", sessions(ask("--since", day(41), "--until", day(39)), "pdf") == 1 and sessions(ask("--since", day(34), "--until", day(11)), "pdf") == 0)
case("a session has a row for each day it used a skill", sorted(u["at"][:10] for u in all_time["uses"] if u["session"] == "c1") == [day(40), day(35), day(3)], all_time["uses"])
# When these fail: the first day of an agent in `uses.refresh`, or `whole_since`. No agent deletes a log within 30 days, so the last 30 are whole, also with one new log.
longer = ask("--days", "60")
case("an agent with a log is known for the last 30 days, and a longer period says since when", (since(month, "claude"), since(month, "codex")) == (day(44), day(29)) and used(longer, "tables") == {"sessions": 0, "typed": 0, "called": 0, "read": 0, "agents": [], "since": day(29), "last": None} and f"Codex is known only since {day(29)}" in run("--days", "60") and "is known only" not in run(), longer)
case("a skill that only an agent without history can load is not known", used(month, "maps") is None and used(month, "slides")["sessions"] == 0, month)
case("for days whose logs an agent may have deleted its skills are not known", used(ask("--since", day(40), "--until", day(35)), "tables") is None)
# When this fails: `whole_since`. Codex is known for that day, and says nothing of Claude Code, which can load the skill too.
skill(".codex/skills", "both"); skill(".claude/skills", "both")
codex("x0", home + "/shop", noon(50), "pdf")
case("a day is not known for a skill of two agents while one of them has a gap there", used(ask("--since", day(47), "--until", day(47)), "both") is None and used(ask("--since", day(47), "--until", day(47), "--agent", "codex"), "both")["sessions"] == 0)
for gone in (".codex/skills/both", ".claude/skills/both"): shutil.rmtree(f"{home}/{gone}")
# When these fail: `is_here`, or `uses.repo_of`.
here = ask("--here", at=home + "/shop/web")
case("--here counts the repo and its worktrees, not the repo beside it", sessions(here, "pdf") == 3 and here["here"] == home + "/shop" and {u["repo"] for u in here["uses"]} == {home + "/shop"}, here)
case("--agent counts one agent, and leaves out what it cannot load", (sessions(ask("--here", "--agent", "codex", at=home + "/trees/fix"), "pdf"), used(ask("--agent", "codex"), "slides")) == (1, "not named"))
case("also by its name", ask("slides", "--agent", "codex")["skills"] == [] and "Codex cannot load slides from here" in run("slides", "--agent", "codex"), run("slides", "--agent", "codex"))
# When this fails: `uses_text`.
one = run("pdf")
case("uses NAME names the last sessions with their time and project", f"{day(3)} 00:05  Claude Code in ~/shop/web (c1)" in one and one.index("(c3)") < one.index("(c2)") < one.index("(c1)") < one.index("(x1)") and "notes" not in one, one)

# A name is a skill or not where it was typed: one lies only in that worktree, one is gone and the log says it was loaded, one is a command. When this fails: `typed` in `uses.read_log`.
skill("trees/fix/.claude/skills", "branch-only")
typed("c6", home + "/trees/fix", noon(2), "branch-only", "since-gone", "compact", loaded=["since-gone"])
names = ask("--here", at=home + "/shop")
case("a skill typed in a worktree counts from every folder, and a command does not", (sessions(names, "branch-only"), sessions(names, "since-gone"), used(names, "compact")) == (1, 1, "not named"), names)

# Claude Code cleans up its oldest logs, and an agent removes a worktree. When this fails: `known` in `uses.refresh`, or `uses.joined`, which keeps the repo of a use.
os.remove(home + "/.claude/projects/-p/c0.jsonl"); os.remove(home + "/.claude/projects/-p/c1.jsonl"); shutil.rmtree(home + "/trees/fix")
later = ask("--here", at=home + "/shop")
case("the record goes on when logs and worktrees are gone", since(later, "claude") == day(44) and sessions(later, "pdf") == 3, later)
write("trees/fix/.git", f"gitdir: {home}/blog/.git/worktrees/fix\n")
claude("c7", home + "/trees/fix", (noon(1), "slides"))
shop, blog = ask("--here", at=home + "/shop"), ask("--here", at=home + "/blog")
case("a worktree of another repo at the same path moves no older use", (sessions(shop, "pdf"), used(shop, "slides")["sessions"], sessions(blog, "pdf"), sessions(blog, "slides")) == (3, 0, 1, 1), [shop, blog])

# One log cannot be read. When this fails: `histories`.
codex("x2", home + "/shop", noon(1), "notes"); os.chmod(home + "/.codex/sessions/x2.jsonl", 0)
shut = ask()
os.chmod(home + "/.codex/sessions/x2.jsonl", 0o600)
case("while a log is closed, a skill without a use is not known, and one with a use keeps its number", used(shut, "tables") is None and used(shut, "notes") is None and sessions(shut, "pdf") == 4 and len(shut["unread"]) == 1, shut)
case("once it is open, the use is there", sessions(ask(), "notes") == 1)

# When these fail: `known` in `uses.refresh`, where one count goes on in the next.
os.makedirs(home + "/.codex/archived_sessions")
for name in ("x1", "x2"): os.rename(f"{home}/.codex/sessions/{name}.jsonl", f"{home}/.codex/archived_sessions/{name}.jsonl")
archived = ask()
case("a session that Codex moved to its archive is still history", since(archived, "codex") == day(49) and used(archived, "tables")["sessions"] == 0, archived)
shutil.rmtree(home + "/.claude/projects")
before = ask("--since", day(44), "--until", day(41))
case("days that were counted stay known when the last log is gone", since(before, "claude") == day(44) and used(before, "slides")["sessions"] == 0 and sessions(ask(), "pdf") == 4, before)

# When these fail: `known` in `uses.refresh`, which says what a count covers.
def pi(session, *times): log(f".pi/agent/sessions/{session}.jsonl", *({"type": "session", "id": session, "cwd": home, "timestamp": at} for at in times))
def of_day(ago): return used(ask("--since", day(ago), "--until", day(ago)), "maps")
pi("p1", noon(54)); pi("p2", noon(45)); os.chmod(home + "/.pi/agent/sessions/p2.jsonl", 0)
closed = of_day(45)
shutil.rmtree(home + "/.pi/agent/sessions")
case("a day of a log that was never read stays not known when the log is gone", (closed, of_day(45)) == (None, None), of_day(45))
pi("p3", noon(65), noon(3))
case("a session that went on for weeks says nothing of the days before its last change", of_day(45) is None and of_day(2)["sessions"] == 0, [of_day(45), of_day(2)])

# On 25 October 2026 the clock went back an hour in this zone. When this fails: `date_of` or `local_time` in the package `app`.
claude("c5", home + "/blog", ("2026-10-24T21:30:00Z", "slides"), ("2026-10-24T22:30:00Z", "slides"), ("2026-10-25T22:30:00Z", "slides"), ("2026-10-25T23:30:00Z", "slides"))
rows = [u["at"] for u in ask("--days", "all")["uses"] if u["session"] == "c5"]
case("a day is the person's own, also when the clock changes", rows == ["2026-10-26T00:30:00+01:00", "2026-10-25T23:30:00+01:00", "2026-10-24T23:30:00+02:00"] and [u["at"] for u in ask("--since", "2026-10-25", "--until", "2026-10-25")["uses"]] == rows[1:2], rows)
sys.exit(1 if wrong else 0)
