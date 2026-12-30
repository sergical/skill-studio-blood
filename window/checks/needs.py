"""Adds what Home has to tell to a home that home.py made: a dead link, more headers that pi refuses, skills that nobody used, and a list of Claude Code that had no room for all. Run it after history.py.

Usage: needs.py HOME PROGRAM.
"""
import datetime, json, os, subprocess, sys
from pathlib import Path

home, program = Path(sys.argv[1]).resolve(), os.path.abspath(sys.argv[2])
own = home / ".claude/skills"
UNUSED = {
    "expense-report": "Fills in the travel expense form from a folder of receipts, and marks each one that has no date or no amount.",
    "slack-digest": "Sums up the unread messages of the channels you name.",
}
for name, about in UNUSED.items():
    (own / name).mkdir()
    (own / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {about}\n---\n# {name}\n\n{about}\n")
# Two more that pi cannot load, for the reason that it has for meeting-notes.
for name in ("call-notes", "trip-notes"):
    (home / ".agents/skills" / name).mkdir()
    (home / ".agents/skills" / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Keeps notes: where, when and who.\n---\n# {name}\n")
(home / ".agents/skills/old-notes").symlink_to(home / "src/notes-skill")

settings = home / ".claude/settings.json"
settings.write_text(json.dumps({**json.loads(settings.read_text()), "skillListingBudgetFraction": 0.001}, indent=2) + "\n")
names = sorted(p.name for p in own.iterdir())
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
listed = {"cwd": str(home / "src/shop"), "sessionId": "newest", "timestamp": now, "version": "2.1.358", "type": "attachment", "attachment": {
    "type": "skill_listing", "isInitial": True, "names": names, "content": "\n".join(f"- {n}: {UNUSED[n]}" if n in UNUSED else f"- {n}" for n in names)}}
log = home / ".claude/projects/shop/newest.jsonl"
log.parent.mkdir(parents=True, exist_ok=True)
log.write_text(json.dumps(listed, separators=(",", ":")) + "\n")

# A skill is advised about only when it was here for a month, which nothing on a fresh disk can show but a count from then.
subprocess.run([program, "uses", "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
[index] = (home / ".agents/skill-studio-blood/uses").glob("*.json")
count = json.loads(index.read_text())
for s in count["skills"]: s["last"] -= 31 * 86400 * 10**9
index.write_text(json.dumps(count))
