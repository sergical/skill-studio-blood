"""Writes what the command and the MCP server answer: answers.py FOLDER PROGRAM OUT. FOLDER is one that home.py made. It changes that home."""
import json, os, subprocess, sys, time
from pathlib import Path

base, program, out = Path(sys.argv[1]).resolve(), os.path.abspath(sys.argv[2]), Path(sys.argv[3]).resolve()
home = base / "home"
ENV = {"HOME": str(home), "PATH": "/usr/bin:/bin", "GIT_CONFIG_SYSTEM": "/dev/null", "SKILL_STUDIO_TRASH": "/usr/bin/false"}
facts = json.loads((base / "facts.json").read_text())
out.mkdir(parents=True, exist_ok=True)
# A git repo on this Mac with two skills in it, that no source knows yet.
kit = home / "src/skill-kit"
for name, about in (("meeting-minutes", "Writes the minutes of a meeting from its transcript."), ("onboarding-plan", "Plans the first week of somebody new.")):
    (kit / "skills" / name).mkdir(parents=True)
    (kit / "skills" / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {about}\n---\n# {name}\n\n{about}\n")
for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "First"]): subprocess.run(["git", "-C", str(kit), *args], env=ENV, check=True)
one = facts["newer"][0].split()[1]
JOBS = [("what-i-have", ["list"]), ("what-needs-me", []), ("find-broken", ["list", "--problems"]), ("find-unused", ["list", "--not-used"]), ("find-unused-advice", ["advice"]),
        ("off-for-codex-preview", ["set", "pdf", "off", "--agent", "codex", "--preview"]), ("off-for-codex", ["set", "pdf", "off", "--agent", "codex"]), ("only-when-i-ask", ["set", "release-notes", "ask"]),
        ("newer-versions", ["outdated"]), ("update-one", ["update", one]), ("update-all", ["update", "--all"]), ("history", ["history"]), ("undo-update-all", ["undo"]), ("history-after-undo", ["history", "--limit", "3"]),
        ("add-from-local-repo-look", ["add", "~/src/skill-kit"]), ("add-from-local-repo", ["add", "~/src/skill-kit/skills/meeting-minutes"]), ("what-was-added", ["show", "meeting-minutes"]), ("sources", ["sources"]), ("help", ["--help"])]
for number, (name, args) in enumerate(JOBS, 1):
    start = time.monotonic()
    # As in a terminal, where the shell writes the home folder for ~.
    done = subprocess.run([program, *(a.replace("~", str(home), 1) if a.startswith("~/") else a for a in args)], cwd=home, env=ENV, capture_output=True, text=True)
    took = time.monotonic() - start
    (out / f"{number:02}-{name}.txt").write_text(f"$ {' '.join(['skill-studio', *args])}\n{done.stdout}{done.stderr}")
    print(f"{number:02}-{name}: exit {done.returncode}, {took:.1f} s, {len(done.stdout.splitlines())} lines", flush=True)
server = subprocess.Popen([program, "mcp"], cwd=home, env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
def ask(**what): server.stdin.write(json.dumps({"jsonrpc": "2.0", **what}) + "\n"); server.stdin.flush(); return json.loads(server.stdout.readline()) if "id" in what else None
hello = ask(id=1, method="initialize", params={"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pictures", "version": "1"}})
ask(method="notifications/initialized")
tools = ask(id=2, method="tools/list", params={})
server.stdin.close(); server.wait(timeout=20)
(out / "mcp-initialize.json").write_text(json.dumps(hello["result"], indent=2, ensure_ascii=False) + "\n")
(out / "mcp-tools.json").write_text(json.dumps(tools["result"], indent=2, ensure_ascii=False) + "\n")
print(len(tools["result"]["tools"]), "tools")
