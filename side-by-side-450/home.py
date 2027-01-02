"""Makes a made-up home of a heavy user: 450 skills, 90 repos and a few hundred sessions a day, most of them in worktrees of three repos.

Usage: home.py FOLDER PROGRAM PORT. FOLDER must not be there yet. It gets `home`, and `served` with the git repos that the skills come from. Start
`git daemon --listen=127.0.0.1 --port=PORT --base-path=FOLDER/served --export-all` before, and keep it running: the made-up home's own git settings
lead https://github.com/ there, so nothing is asked of the network. The real program adds, sets and counts. Every name and text is made up.
"""
import datetime, json, os, random, subprocess, sys
from pathlib import Path

base, program, port = Path(sys.argv[1]).resolve(), os.path.abspath(sys.argv[2]), sys.argv[3]
home, served = base / "home", base / "served"
home.mkdir(parents=True)
dice = random.Random(450)
CLEAN = {"PATH": "/usr/bin:/bin", "HOME": str(home), "GIT_CONFIG_SYSTEM": "/dev/null"}


def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def lines(path, rows): write(path, "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
def git(at, *args): return subprocess.run(["git", "-C", str(at), "-c", "user.name=a", "-c", "user.email=a@example.org", *args], env=CLEAN, check=True, capture_output=True, text=True).stdout.strip()


def run(*args):
    done = subprocess.run([program, *args], cwd=home, env=CLEAN, capture_output=True, text=True)
    if done.returncode: raise SystemExit(f"{args[:4]}: {done.returncode} {done.stdout[:900]} {done.stderr[:900]}")
    return done.stdout


KNOWN = {
    "accessibility-check": "Finds missing labels, weak contrast and lost keyboard focus on a page.", "api-docs": "Writes reference pages from the types and comments in the code.",
    "bug-report": "Turns a loose complaint into steps, expected result and actual result.", "changelog": "Collects merged work into release notes that people can read.",
    "code-review": "Reads a change and lists what would break, worst first.", "color-palette": "Builds matching colours for light and dark.",
    "commit-message": "Writes a commit message from the staged change.", "csv-cleaner": "Fixes headers, dates and empty rows in a spreadsheet.",
    "database-migration": "Plans a change to a table with a way back.", "email-draft": "Drafts a short email in your voice.", "flaky-tests": "Finds tests that fail at random and says why.",
    "pdf": "Reads, fills, joins and splits PDF files.", "release-notes": "Writes the notes for a version from its commits and closed issues.", "slides": "Makes a slide deck from an outline.",
    "sql-helper": "Explains a slow query and suggests an index.", "image-resize": "Makes every size an app icon needs.",
}
VERBS = {"audit": "Looks through {} and lists what is out of date", "build": "Builds {} from a short description", "check": "Checks {} against the rules of the project", "clean": "Removes what nobody uses from {}",
         "compare": "Compares two versions of {} and says what matters", "convert": "Converts {} from one format to another", "draft": "Drafts {} for you to edit", "explain": "Explains {} to somebody new",
         "export": "Exports {} as files that other tools read", "find": "Finds {} by what they hold", "merge": "Merges {} and keeps what both sides changed", "plan": "Plans {} in small steps", "review": "Reviews {} and ranks what it finds",
         "sort": "Sorts {} by what needs work first", "split": "Splits {} that grew too long", "summarize": "Sums up {} in five lines", "test": "Tests {} with real examples", "translate": "Translates {} and keeps the placeholders",
         "trim": "Shortens {} without losing a fact"}
THINGS = "addresses budgets calendars charts contracts dashboards emails fonts forms icons invoices keys links logs maps meetings photos prices queries reports schemas surveys tickets tutorials".split()
made = {f"{v}-{t}": say.format(t) + "." for v, say in VERBS.items() for t in THINGS}
picked = dice.sample(sorted(made), 450 - len(KNOWN) - 2)
ABOUT = KNOWN | {n: made[n] for n in picked}


def text(name, about, header=None, more=""):
    return f"---\nname: {name}\n{header or f'description: {about}'}\n---\n# {name}\n\n{about} Use it when somebody asks for it by name, or when the work clearly needs it.\n\n## Steps\n\n1. Read the whole request first.\n2. Look at `README.md` for the rules of the project.\n3. Make the smallest change that does the job, then say what you left out.\n{more}"


# Where 160 of them come from: four git repos. 45 have a newer version there.
write(home / ".gitconfig", f'[url "git://127.0.0.1:{port}/"]\n\tinsteadOf = https://github.com/\n')
SOURCES = {"acme/writing": 40, "acme/web": 55, "acme/data": 35, "north/ops": 30}
loose = [n for n in ABOUT if n not in KNOWN]
dice.shuffle(loose)
given = {s: [loose.pop() for _ in range(n)] for s, n in SOURCES.items()}
for at in (".claude", ".codex", ".config/opencode", ".pi/agent", ".cursor", ".grok", ".agents/skills"): (home / at).mkdir(parents=True)
for source, names in given.items():
    repo = served / source
    repo.mkdir(parents=True); git(repo, "init", "-q", "-b", "main"); git(repo, "config", "uploadpack.allowFilter", "true")
    for n in names: write(repo / f"skills/{n}/SKILL.md", text(n, ABOUT[n]))
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "First")
run("agents", "settings", "on")
for source, names in given.items(): run("add", source, *names, "--trust")
newer = dice.sample([(s, n) for s, names in given.items() for n in names], 45)
for source in given:
    for n in [n for s, n in newer if s == source]: write(served / source / f"skills/{n}/SKILL.md", text(n, ABOUT[n], more="4. Say how long it took.\n"))
    git(served / source, "add", "-A"); git(served / source, "commit", "-qm", "Say how long it took")

# The others were made by hand. 4 have no description, 6 have one that pi cannot read, 2 have a script that may hide its code.
shared, own = home / ".agents/skills", home / ".claude/skills"
own.mkdir(exist_ok=True)
by_hand = [n for n in ABOUT if not (shared / n).exists()]
plain = [n for n in by_hand if n not in KNOWN]
broken, quotes, scripts, twins = plain[:4], plain[4:10], ["image-resize", plain[10]], ["pdf", *plain[11:77]]
for n in by_hand:
    header = f"about: {ABOUT[n]}" if n in broken else f"description: {ABOUT[n].rstrip('.')}: who, what and by when." if n in quotes else None
    write(shared / n / "SKILL.md", text(n, ABOUT[n], header))
for n in scripts: write(shared / n / "scripts/setup.js", 'const text = zlib.inflateRawSync(Buffer.from("AQcA+P8iaGVsbG8i", "base64"))\neval(text.toString())\n')
# 67 have a second copy in Claude Code's own folder. 60 of those are not the same as the first.
for i, n in enumerate(twins): write(own / n / "SKILL.md", text(n, ABOUT[n], more="" if i >= 60 else "4. Ask before you write over a file.\n"))
for n in by_hand:
    if not (own / n).exists(): (own / n).symlink_to(f"../../.agents/skills/{n}")
for n in ("old-notes", "team-rules", "trip-plan"): (shared / n).symlink_to("../../src/gone/" + n)
plugin = home / ".claude/plugins/cache/shop/tools/1.4.0"
write(plugin / ".claude-plugin/plugin.json", '{"name":"tools","version":"1.4.0"}')
for n, about in (("drill", "Drills into a report."), ("lint", "Checks the style of a text.")): write(plugin / f"skills/{n}/SKILL.md", text(n, about))
write(home / ".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(plugin), "version": "1.4.0"}]}}))
settings = home / ".claude/settings.json"
write(settings, json.dumps({**(json.loads(settings.read_text()) if settings.exists() else {}), "enabledPlugins": {"tools@shop": True}}, indent=2) + "\n")

# 90 repos with a skill of their own. Three of them have 45 worktrees each.
busy = ["shop", "website", "phone-app"]
parts = "billing catalog checkout courier delivery email events gateway identity inventory ledger loyalty maps media orders payments pricing profiles reports returns reviews search".split()
repos = busy + [f"{p}-{k}" for p in parts for k in ("api", "web", "jobs", "docs")][:87]
trees = {}
for r in repos:
    at = home / "src" / r
    at.mkdir(parents=True); git(at, "init", "-q", "-b", "main")
    own_name = dice.choice(("house-style", "deploy", "release-steps", "test-data", "local-setup"))
    write(at / f".agents/skills/{own_name}/SKILL.md", text(own_name, f"How {r} does it: {own_name.replace('-', ' ')}.".replace(": ", ", ")))
    if r in busy:
        git(at, "add", "-A"); git(at, "commit", "-qm", "First")
        trees[r] = [home / f".t3/worktrees/{r}/t3-{dice.getrandbits(32):08x}" for _ in range(45)]
        for t in trees[r]: git(at, "worktree", "add", "-q", "--detach", str(t))

# 30 days of sessions. One in ten uses a skill, and 180 skills are used at all.
now = datetime.datetime.now().astimezone()
known = [n for n in KNOWN if n != "image-resize"]
active = known + dice.sample([n for n in ABOUT if n not in KNOWN and n not in broken], 180 - len(known))
heavy = [60 / (i + 1.5) + 0.6 for i in range(len(active))]


def stamp(t): return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def claude(s, folder, at, uses):
    rows = [{"type": "user", "uuid": "u", "sessionId": s, "cwd": str(folder), "timestamp": stamp(at), "message": {"content": "hello"}}]
    for n, u in enumerate(uses): rows.append({"type": "assistant", "sessionId": s, "cwd": str(folder), "timestamp": stamp(at + datetime.timedelta(minutes=n + 1)), "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": "Skill", "input": {"skill": u}}]}})
    lines(home / f".claude/projects/{folder.name}/{s}.jsonl", rows)
def codex(s, folder, at, uses):
    lines(home / f".codex/sessions/{s}.jsonl", [{"type": "session_meta", "timestamp": stamp(at), "payload": {"id": s, "cwd": str(folder)}}] + [{"type": "response_item", "timestamp": stamp(at + datetime.timedelta(minutes=n + 1)), "payload": {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": f"cat ~/.agents/skills/{u}/SKILL.md"}), "call_id": "c"}} for n, u in enumerate(uses)])
def pi(s, folder, at, uses):
    lines(home / f".pi/agent/sessions/{folder.name}/{s}.jsonl", [{"type": "session", "id": s, "cwd": str(folder), "timestamp": stamp(at)}] + [{"type": "message", "timestamp": stamp(at + datetime.timedelta(minutes=n + 1)), "message": {"role": "assistant", "content": [{"type": "toolCall", "id": f"t{n}", "name": "read", "arguments": {"path": f"~/.agents/skills/{u}/SKILL.md"}}]}} for n, u in enumerate(uses)])


number = 0
for back in range(30):
    day = now - datetime.timedelta(days=back)
    for _ in range(round((90 if day.weekday() > 4 else 300) * dice.uniform(0.7, 1.3))):
        number += 1
        at = day.replace(hour=dice.randint(8, 21), minute=dice.randint(0, 50), second=dice.randint(0, 59), microsecond=0)
        if at > now: at = now - datetime.timedelta(minutes=dice.randint(20, 600))
        folder = dice.choice(trees[dice.choices(busy, (5, 3, 1))[0]]) if dice.random() < 0.85 else home / "src" / dice.choice(repos)
        uses = list(dict.fromkeys(dice.choices(active, heavy, k=dice.randint(1, 3)))) if dice.random() < 0.1 else []
        dice.choices((claude, codex, pi), (5, 4, 1))[0](f"made-up-{number}", folder, at, uses)
for i, r in enumerate(repos): codex(f"each-{i}", home / "src" / r, now - datetime.timedelta(days=i % 28 + 1), [])
for i, n in enumerate(active): claude(f"once-{i}", home / "src/shop", now - datetime.timedelta(days=i % 27 + 1), [n])

# Claude Code wrote down the list that it gave: with this many skills the room was not enough for every description.
names = sorted({p.name for p in own.iterdir()})
listed = {"cwd": str(home / "src/shop"), "sessionId": "newest", "timestamp": stamp(now), "version": "2.1.358", "type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": names,
          "content": "\n".join(f"- {n}: {ABOUT[n]}" if i % 3 == 0 and n in ABOUT else f"- {n}" for i, n in enumerate(names))}}
lines(home / ".claude/projects/shop/newest.jsonl", [listed])

for n in (plain[80], plain[81], "slides"): run("set", n, "off")
for n in ("color-palette", plain[82], plain[83], plain[84], "database-migration"): run("set", n, "ask")
run("set", "code-review", "ask", "--agent", "codex")
run("set", plain[85], "off", "--agent", "claude")
run("uses")
# A skill is advised about only after a month here, which nothing on a fresh disk can show but a count from then.
[index] = (home / ".agents/skill-studio-blood/uses").glob("*.json")
count = json.loads(index.read_text())
for s in count["skills"]: s["last"] -= 31 * 86400 * 10**9
index.write_text(json.dumps(count))
write(base / "facts.json", json.dumps({"broken": broken, "twins": twins[:3], "healthy": "commit-message", "newer": [f"{s} {n}" for s, n in newer[:3]], "sessions": number + len(repos) + len(active)}, indent=1))
print("made", len(ABOUT), "skills,", len(repos), "repos,", number + len(repos) + len(active), "sessions")
