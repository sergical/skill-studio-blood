"""Makes a home folder with 200 made-up skills, for the window's tests and pictures.

Usage: home.py FOLDER PROGRAM. FOLDER must not be there yet. The real program makes the choices and counts the uses, so the window reads what it reads on a person's Mac.
"""
import datetime, json, os, subprocess, sys
from pathlib import Path

folder, program = Path(sys.argv[1]), os.path.abspath(sys.argv[2])
folder.mkdir(parents=True)
home = folder.resolve()
shop = home / "src/shop"

BODY = """# {name}

{about} Use it when somebody asks for it **by name**, or when the work clearly needs it. The full rules are in the [skill format](https://agentskills.io/specification), and `README.md` holds those of the project.

## Steps

1. Read the **whole** request first.
2. Look at `README.md` for the rules of the project:
   - names and folders
   - what must *not* change
3. Make the smallest change that does the job, then say what you left out and why it can wait until somebody asks for it again.

## Choosing a way

| Input | What to do | Time |
|---|---|---:|
| One file | Work on it directly | 1 min |
| A folder | List it first, then **ask** | 5 min |
| A link | Open [the page](https://example.com/page) and read it | 2 min |

```sh
git diff --stat
git log -5 --oneline
```

> Never delete the original. Keep it beside the result.

### When it goes wrong

Say what failed, show the message, and stop.
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def skill(at, about, header=None):
    write(at / "SKILL.md", f"---\nname: {at.name}\n{header or f'description: {about}'}\n---\n{BODY.format(name=at.name, about=about)}")


def run(*args): return subprocess.run([program, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)


SHARED = {
    "accessibility-check": "Finds missing labels, weak contrast and lost keyboard focus on a page.",
    "api-docs": "Writes reference pages from the types and comments in the code.",
    "bug-report": "Turns a loose complaint into steps, expected result and actual result.",
    "changelog": "Collects merged work into release notes that people can read.",
    "code-review": "Reads a change and lists what would break, worst first.",
    "color-palette": "Builds matching colours for light and dark.",
    "commit-message": "Writes a commit message from the staged change.",
    "csv-cleaner": "Fixes headers, dates and empty rows in a spreadsheet.",
    "database-migration": "Plans a change to a table with a way back.",
    "email-draft": "Drafts a short email in your voice.",
    "flaky-tests": "Finds tests that fail at random and says why.",
    "pdf": "Reads, fills, joins and splits PDF files.",
    "release-notes": "Writes the notes for a version from its commits and closed issues, grouped by what people will notice first.",
    "slides": "Makes a slide deck from an outline.",
    "sql-helper": "Explains a slow query and suggests an index.",
    "übersetzung": "Übersetzt Texte einer Oberfläche und lässt die Platzhalter stehen. 🌍",
}
VERBS = "audit build check clean compare convert draft explain export find".split()
THINGS = "addresses budgets calendars charts contracts forms fonts icons invoices keys links logs maps photos prices queries surveys tickets".split()

shared = home / ".agents/skills"
for name, about in SHARED.items(): skill(shared / name, about)
for v in VERBS:
    for t in THINGS: skill(shared / f"{v}-{t}", f"Helps to {v} {t}, and says what it left alone.")
# pi alone cannot read this header, and no agent can load the next one.
skill(shared / "meeting-notes", "Turns a transcript into decisions.", "description: Turns a transcript into decisions: who does what, and by when.")
skill(shared / "seo-audit", "Checks a site.", "about: Checks titles, descriptions and broken links of a site.")
# A script with the shape of one that hides its code. It holds the word "hello".
skill(shared / "image-resize", "Makes every size an app icon needs.")
write(shared / "image-resize/scripts/setup.js", 'const text = zlib.inflateRawSync(Buffer.from("AQcA+P8iaGVsbG8i", "base64"))\neval(text.toString())\n')
write(shared / "image-resize/scripts/sizes.py", "print([16, 32, 128, 256, 512])\n")
# As installers set it up: Claude Code gets a link to each shared skill.
(home / ".claude/skills").mkdir(parents=True)
for at in shared.iterdir(): (home / ".claude/skills" / at.name).symlink_to(at)
# A second skill called pdf, which goes before the shared one in Claude Code.
(home / ".claude/skills/pdf").unlink()
skill(home / ".claude/skills/pdf", "Makes invoices as PDF files.")

write(home / ".agents/agents.toml", 'version = 1\n[[skills]]\nname = "changelog"\nsource = "acme/writing"\n')
write(home / ".agents/agents.lock", f'version = 1\n[skills.changelog]\nsource = "acme/writing"\nresolved_url = "https://github.com/acme/writing.git"\nresolved_path = "skills/changelog"\nresolved_commit = "{"a" * 40}"\n')
plugin = home / ".claude/plugins/cache/shop/tools/1.4.0"
write(plugin / ".claude-plugin/plugin.json", '{"name":"tools","version":"1.4.0"}')
skill(plugin / "skills/drill", "Drills into a report.")
skill(plugin / "skills/lint", "Checks the style of a text.")
write(home / ".claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {"tools@shop": [{"scope": "user", "installPath": str(plugin), "version": "1.4.0"}]}}))
write(home / ".claude/settings.json", json.dumps({"enabledPlugins": {"tools@shop": True}}, indent=2) + "\n")
write(home / ".codex/config.toml", '# Made by hand.\nmodel = "gpt-5"\n\n[features]\nweb_search = true\n')
for at in (".config/opencode", ".pi/agent", ".cursor"): (home / at).mkdir(parents=True)

(shop / ".git").mkdir(parents=True)
skill(shop / ".agents/skills/checkout-flow", "Walks through the shop's checkout and notes what breaks.")
skill(shop / ".agents/skills/pdf", "Makes the invoices of the shop as PDF files.")

for day in range(3):
    at = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=day + 1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    read = {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": "cat ~/.agents/skills/code-review/SKILL.md"}), "call_id": "c"}
    write(home / f".codex/sessions/s{day}.jsonl", "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in (
        {"type": "session_meta", "timestamp": at, "payload": {"id": f"s{day}", "cwd": str(shop)}}, {"type": "response_item", "timestamp": at, "payload": read})))

run("set", "slides", "off")
run("set", "color-palette", "ask")
run("set", "code-review", "ask", "--agent", "codex")
run("uses")
