"""Adds a month of made-up sessions of Claude Code, Codex and pi to a home that home.py made, for the pictures and times of Activity.

Usage: history.py HOME USES. USES is about how many a count then finds. The same HOME, day and USES give the same sessions.
"""
import datetime, json, random, sys
from pathlib import Path

home, wanted = Path(sys.argv[1]).resolve(), int(sys.argv[2])
now = datetime.datetime.now().astimezone()
dice = random.Random(30)
shared = sorted(p.name for p in (home / ".agents/skills").iterdir())
# Most uses go to a few skills, as with people.
loved = [n for n in ("code-review", "commit-message", "pdf", "sql-helper", "changelog", "flaky-tests", "release-notes", "bug-report") if n in shared]
repos = [home / "src" / name for name in ("shop", "website", "phone-app", "notes")]
for repo in repos: (repo / ".git").mkdir(parents=True, exist_ok=True)


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))


def claude(session, folder, uses):
    rows = [{"type": "user", "uuid": "u", "sessionId": session, "cwd": str(folder), "timestamp": uses[0][1], "message": {"content": "hello"}}]
    for n, (skill, at, typed) in enumerate(uses):
        if typed: rows.append({"type": "user", "uuid": f"u{n}", "sessionId": session, "cwd": str(folder), "timestamp": at, "message": {"content": f"<command-message>{skill}</command-message>\n<command-name>/{skill}</command-name>"}})
        else: rows.append({"type": "assistant", "sessionId": session, "cwd": str(folder), "timestamp": at, "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": "Skill", "input": {"skill": skill}}]}})
    write(home / f".claude/projects/{folder.name}/{session}.jsonl", rows)


def codex(session, folder, uses):
    rows = [{"type": "session_meta", "timestamp": uses[0][1], "payload": {"id": session, "cwd": str(folder)}}]
    for skill, at, _ in uses:
        rows.append({"type": "response_item", "timestamp": at, "payload": {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat ~/.agents/skills/{skill}/SKILL.md"}), "call_id": "c"}})
    write(home / f".codex/sessions/{session}.jsonl", rows)


def pi(session, folder, uses):
    rows = [{"type": "session", "id": session, "cwd": str(folder), "timestamp": uses[0][1]}]
    for n, (skill, at, _) in enumerate(uses):
        rows.append({"type": "message", "timestamp": at, "message": {"role": "assistant", "content": [{"type": "toolCall", "id": f"t{n}", "name": "read", "arguments": {"path": f"~/.agents/skills/{skill}/SKILL.md"}}]}})
    write(home / f".pi/agent/sessions/{folder.name}/{session}.jsonl", rows)


# Busy and quiet days, and weekends with little.
days = [now - datetime.timedelta(days=n) for n in range(30)]
weights = [(0.15 if day.weekday() > 4 else 1) * dice.choice((0.4, 0.8, 1, 1, 1.3, 2.4)) for day in days]
weights[4] = 0
number = 0
for day, weight in zip(days, weights):
    left = round(wanted * weight / sum(weights))
    while left > 0:
        number += 1
        some = min(left, dice.randint(1, 5))
        left -= some
        start = day.replace(hour=dice.choice((8, 9, 9, 10, 10, 11, 13, 14, 14, 15, 16, 17, 20)), minute=dice.randint(0, 40), second=dice.randint(0, 59), microsecond=0)
        if start > now: start = now - datetime.timedelta(minutes=dice.randint(20, 40))
        picked = dice.sample(shared, some) if dice.random() < 0.3 else dice.sample(loved, min(some, len(loved)))
        uses = [(skill, (start + datetime.timedelta(minutes=2 * n)).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), dice.random() < 0.4) for n, skill in enumerate(picked)]
        dice.choice((claude, claude, codex, codex, pi))(f"made-up-{number}", dice.choice(repos), uses)
