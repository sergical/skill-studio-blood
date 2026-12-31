"""Turns a real Claude Code's plugin off and on, updates it and takes it away, and each time asks the next session what it has.

Usage: plugins.py PROGRAM. `claude` is taken from PATH. It works in a temporary home, without an account, a model or a network: the marketplace is a git repo made here, which git's own `insteadOf` puts in the place of an
https address, since Claude Code takes no file:// one. A session lists its skills and commands before it asks a model, and nothing listens where it would ask. Beside each check stands what to change in the program when it fails.
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
BASE = Path(tempfile.mkdtemp(prefix="skill-studio-plugins.")).resolve()
HOME, MARKET, REPO, RAN = BASE / "home", BASE / "market", BASE / "repo", BASE / "ran"
ADDRESS = "https://git.example.org/shop.git"
ENV = {"HOME": str(HOME), "PATH": os.environ["PATH"], "TMPDIR": str(BASE), "GIT_CONFIG_GLOBAL": str(BASE / "gitconfig"), "GIT_CONFIG_SYSTEM": "/dev/null", "DISABLE_TELEMETRY": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
SESSION = {"ANTHROPIC_BASE_URL": "http://127.0.0.1:9", "ANTHROPIC_API_KEY": "sk-ant-x", "CLAUDE_CODE_MAX_RETRIES": "0"}
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what, flush=True)
    if not ok: wrong.append(what); print("       ", str(seen)[:2500])


def start(*args, at=HOME, more={}):
    return subprocess.run([str(a) for a in args], cwd=at, env={**ENV, **more}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)


def must(*args, **how):
    done = start(*args, **how)
    if done.returncode: raise SystemExit(f"{args} failed: {done.stdout}{done.stderr}")
    return done.stdout


def session(at=HOME, also=()):
    """What a new session in the folder `at` has of the plugins here: skills and commands, as Claude Code itself lists them."""
    out = start("claude", "-p", "hello", "--output-format", "stream-json", "--verbose", "--model", "claude-haiku-5-5", at=at, more=SESSION).stdout
    first = next(json.loads(line) for line in out.splitlines() if '"subtype":"init"' in line)
    return sorted(c for c in first["slash_commands"] if c.startswith(("tools:", "made:")) or c in also)


def ask(*args, at=HOME):
    done = start(PROGRAM, *args, "--json", at=at); a = json.loads(done.stdout)
    if done.returncode != {"Done": 0, "Failed": 1, "WrongUse": 2, "Busy": 3, "Partial": 4}[a["end"]] or done.stderr: raise SystemExit(f"{args}: exit {done.returncode} {done.stderr} {a}")
    return a


def installs(at=HOME):
    return {(s["name"], s["scope"]): s for s in ask("sources", at=at)["data"]["sources"] if s["installer"] == "claude-plugin"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)


def release(version, *skills, made="1"):
    """The marketplace at its next commit: the plugin `tools` with these skills and two commands, and `made`, which a command on the person's Mac makes."""
    write(MARKET / ".claude-plugin/marketplace.json", json.dumps({"name": "shop", "owner": {"name": "Shop"}, "plugins": [{"name": "tools", "source": "./plugins/tools"}, {"name": "made", "source": {"source": "command", "command": f"{BASE / 'make.sh'} {made}"}}]}))
    write(MARKET / "plugins/tools/.claude-plugin/plugin.json", json.dumps({"name": "tools", "version": version}))
    for name in skills: write(MARKET / f"plugins/tools/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: Helps with {name}.\n---\n{name} in {version}\n")
    for name in ("abc", "sub/deep"): write(MARKET / f"plugins/tools/commands/{name}.md", f"Say {name}.\n")
    must("git", "-C", MARKET, "add", "-A"); must("git", "-C", MARKET, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", version)


for folder in (HOME, MARKET, REPO / "sub"): folder.mkdir(parents=True)
write(BASE / "gitconfig", f'[url "file://{MARKET}"]\n\tinsteadOf = {ADDRESS}\n')
write(BASE / "make.sh", f'#!/bin/sh\necho "$1" >> {RAN}\necho {BASE / "output"}\n'); (BASE / "make.sh").chmod(0o755)
write(BASE / "output/.claude-plugin/plugin.json", '{"name":"made"}'); write(BASE / "output/skills/glue/SKILL.md", "---\nname: glue\ndescription: Glues.\n---\nGlue.\n")
must("git", "init", "-q", MARKET); must("git", "init", "-q", REPO); release("1.0.0", "drill")
must("claude", "plugin", "marketplace", "add", ADDRESS); must("claude", "plugin", "install", "tools@shop")

ALL = ["tools:abc", "tools:drill", "tools:sub:deep"]
SETTINGS = HOME / ".claude/settings.json"

# When these fail: `plugin_commands` or `stands_by` in core/sources/claude_plugins.blood.
s = installs()["tools@shop", "user"]
ours = sorted([f"tools:{k['name']}" for k in s["skills"]] + [f"tools:{c['name']}" for c in s["plugin"]["commands"]])
case("a plugin has its version, is on, and has the skills and commands that a session lists", ours == session() == ALL and (s["at"]["version"], s["plugin"]["state"], s["plugin"]["by"]) == ("1.0.0", "auto", str(SETTINGS)), s)

# When these fail: `set_plugin`, or for undo `again`, `turned` and `add_turned`.
def rows(a): return [(s["name"], s["all"]["state"]) for s in a["data"]["skills"]]
before = SETTINGS.read_text(); shown = ask("set", "tools@shop", "off", "--preview")
case("a preview of off names the key and writes nothing", "enabledPlugins" in shown["said"] and shown["undo"] is None and SETTINGS.read_text() == before, shown)
off = ask("set", "tools@shop", "off"); [t] = off["data"]["plugins"]
case("off takes the whole plugin out of the next session", session() == [] and (t["before"]["plugin"]["state"], t["after"]["plugin"]["state"]) == ("auto", "off") and off["undo"] and rows(off) == [("tools:drill", "off")], off)
past = ask("history", "tools@shop")["data"]["changes"]
case("the history has it, for Claude Code", [(c["id"], c["skills"], c["agents"]) for c in past] == [(off["undo"], ["tools@shop"], ["claude"])], past)
back = ask("undo"); [t] = back["data"]["plugins"]
case("undo brings it back, and the settings byte for byte", session() == ALL and SETTINGS.read_text() == before and t["after"]["plugin"]["state"] == "auto" and rows(back) == rows(ask("list")) == [("tools:drill", "auto")], back)
no = [ask("set", word, "off") for word in ("tools", "tools:drill", "abc")]
case("a plugin's short name, skill or command changes nothing, and the answer has the command for the plugin", all(a["end"] == "Failed" and a["next"][0]["args"] == ["set", "tools@shop", "off"] for a in no) and SETTINGS.read_text() == before, no)
# A plugin's skill is called tools:drill, so one called drill is another. When this fails: `in_vain`.
write(BASE / "drill/SKILL.md", "---\nname: drill\ndescription: Mine.\n---\nMine.\n"); own = ask("add", BASE / "drill"); both = session(also=["drill"])
case("a person's own skill may have the name of a plugin's, and a session lists both", own["end"] == "Done" and both == sorted(["drill", *ALL]) and ask("undo")["end"] == "Done" and session(also=["drill"]) == ALL, (own, both))
write(HOME / ".claude/skills/notes/SKILL.md", "---\nname: notes\ndescription: Notes.\n---\nNotes.\n"); mix = ask("set", "tools@shop", "notes", "off")
case("a plugin together with a skill changes nothing, and the answer has the command for the plugin", mix["end"] == "Failed" and [n["args"] for n in mix["next"]] == [["set", "tools@shop", "off"]] and SETTINGS.read_text() == before and len(ask("history")["data"]["changes"]) == 2, mix)

# One word that Claude Code does not know, for a skill, takes its whole settings file out of the next session. When this fails: `facts.skips`.
seen = []
for word in ("on", "custom"):
    SETTINGS.write_text(text := json.dumps({**json.loads(before), "skillOverrides": {"notes": "off", "other": word}})); each = next(e for e in ask("show", "notes")["data"]["skills"][0]["each"] if e["agent"] == "claude"); s = installs()["tools@shop", "user"]["plugin"]["state"]
    ends = [ask("set", *args, "--preview")["end"] for args in (["tools@shop", "auto"], ["notes", "auto", "--agent", "claude"])]; seen.append((session(also=("notes",)), s, each["state"], ends)); same = SETTINGS.read_text() == text
SETTINGS.write_text(before)
case("a word Claude Code does not know makes it skip all of its settings, and the program says so and writes nothing there", seen == [(ALL, "auto", "off", ["Done", "Done"]), (["notes"], "off", None, ["Failed", "Failed"])] and same, seen)

# When these fail: `overruled`, which `commit`, `again` and `refusal_of` ask, or `redoes`.
TEAM = BASE / "team"; TEAM.mkdir(); must("git", "init", "-q", TEAM); shared = TEAM / ".claude/settings.json"
for says in (True, False):
    ask("set", "tools@shop", "off", at=TEAM); write(shared, json.dumps({"enabledPlugins": {"tools@shop": says}})); offers = [ask("undo", at=TEAM), ask("history", at=TEAM)["data"]["changes"][0]]; no = [ask("redo", *more, at=TEAM) for more in (["--preview"], [])]
    case(f"redo is refused, and not offered, once the repo's own setting decides, {says}: the change was made in the person's own", all(a["end"] == "Failed" and str(shared) in a["said"] for a in no) and [o["next"] for o in offers] == [[], []] and SETTINGS.read_text() == before and session(TEAM) == (ALL if says else []) and session() == ALL, (no, offers))
    shared.unlink()

# What cannot be told of pi is nothing to a plugin of Claude Code. When this fails: `whose` or `touched` in the package `change`.
FILTER = HOME / ".pi/agent/settings.json"; write(FILTER, '{"skills":["~/pack","report*"]}'); (HOME / "pack").mkdir(); write(shared, json.dumps({"enabledPlugins": {"tools@shop": True}})); on = shared.read_text()
did = [ask("set", "tools@shop", "off", "--preview", at=TEAM), ask("set", "tools@shop", "off", at=TEAM)]; off = shared.read_text(); past = [ask("history", at=TEAM)["data"]["changes"][0]]; did.append(ask("undo", at=TEAM)); again = shared.read_text(); past.append(ask("history", at=TEAM)["data"]["changes"][0]); did.append(ask("redo", at=TEAM))
case("a filter of pi that is not known keeps no plugin of a repo from off, undo and redo, and preview and history say the same", [a["end"] for a in did] == ["Done"] * 4 and [[n["args"][0] for n in c["next"]] for c in past] == [["undo"], ["redo"]] and past[0]["agents"] == ["claude"] and again == on and off == shared.read_text() != on, (did, past))
FILTER.unlink(); shared.unlink()

# Nor is a word that Claude Code does not know in the person's own settings, when the repo's turn the plugin on: it goes by those. When this fails: `touched` in the package `change`.
SETTINGS.write_text('{"skillOverrides":{"notes":"custom"}}'); write(shared, on); typo = SETTINGS.read_text(); had = session(TEAM)
did = [ask("set", "tools@shop", "off", "--preview", at=TEAM), ask("set", "tools@shop", "off", at=TEAM)]; has = [session(TEAM)]; past = [ask("history", at=TEAM)["data"]["changes"][0]]; did.append(ask("undo", at=TEAM)); has.append(session(TEAM)); past.append(ask("history", at=TEAM)["data"]["changes"][0]); did.append(ask("redo", at=TEAM)); has.append(session(TEAM))
case("a plugin that a repo turns on goes off, back on and off again though Claude Code skips the person's own settings, and preview and history say the same", had == ALL and [a["end"] for a in did] == ["Done"] * 4 and has == [[], ALL, []] and [[n["args"][0] for n in c["next"]] for c in past] == [["undo"], ["redo"]] and SETTINGS.read_text() == typo, (had, did, has, past))
SETTINGS.write_text(before); shared.unlink()

# From here on Codex has a plugin of the same name, which only Codex can change. When these fail: `update_plugin`, `install_of` or `after`.
write(HOME / ".codex/plugins/cache/shop/tools/1.0.0/.codex-plugin/plugin.json", '{"name":"tools","version":"1.0.0"}'); write(HOME / ".codex/config.toml", '[plugins."tools@shop"]\nenabled = true\n')
must("claude", "plugin", "install", "tools@shop", "--scope", "project", at=REPO); release("1.1.0", "drill", "saw")
which = ask("update", "tools@shop", at=REPO)
case("with two installs update asks which one", which["end"] == "Failed" and [n["args"][-1] for n in which["next"]] == ["user", "project"], which)
new = ask("update", "tools@shop", "--scope", "project", at=REPO); here = installs(REPO)
case("update --scope moves that install alone", new["end"] == "Done" and new["undo"] is None and {k[1]: v["at"]["version"] for k, v in here.items()} == {"user": "1.0.0", "project": "1.1.0"} and [s["name"] for s in new["data"]["skills"]] == ["tools:drill", "tools:saw"] and new["data"]["gone"] == [], (new, here))
said = start(PROGRAM, "update", "tools@shop"); has = session()
case("update brings the newer version to the next session, and says before and after that there is no undo", said.returncode == 0 and "from version 1.0.0 to version 1.1.0" in said.stdout and "no undo" in said.stderr and "no undo" in said.stdout and has == sorted([*ALL, "tools:saw"]), (said, has))
same = ask("update", "tools@shop"); MARKET.rename(BASE / "away"); lost = ask("update", "tools@shop"); (BASE / "away").rename(MARKET)
case("it says up to date only when the marketplace could be asked", "is up to date" in same["said"] and lost["end"] == "Failed" and "not known" in lost["said"] and "Claude Code says: " in lost["said"], (same["said"], lost["said"]))

# When this fails: `claude_plugin` must pass nothing that agrees, and `its_words` shows the command.
must("claude", "plugin", "install", "made@shop", "-y"); release("1.2.0", "drill", made="2"); ran = RAN.read_text(); wants = ask("update", "made@shop")
case("a command that the marketplace changed is shown and not run", wants["end"] == "Failed" and f"{BASE / 'make.sh'} 2" in wants["said"] and RAN.read_text() == ran, (wants, ran, RAN.read_text()))

# When this fails: `after`, `switches` or `not_done`. Claude Code takes the plugin out of its settings first, and cannot write its record here. The remove after it goes on from there.
RECORDS = HOME / ".claude/plugins"; RECORDS.chmod(0o555); half = ask("remove", "tools@shop"); RECORDS.chmod(0o755)
case("a remove that stops halfway is Partial, and says what is otherwise, what is left and how to go on", half["end"] == "Partial" and all(t in half["said"] for t in ("~/.claude/settings.json said true of it", "installed_plugins.json still names it")) and half["next"][0]["args"] == ["remove", "tools@shop", "--scope", "user"] and [t["after"]["plugin"]["state"] for t in half["data"]["plugins"]] == ["off"] and "tools@shop" not in SETTINGS.read_text(), half)

# When these fail: `remove_plugin`, or for redo `overruled`. The stopped remove took the key away and left the plugin, so this `set auto` writes a new one.
ask("set", "tools@shop", "auto"); back = ask("undo")
write(HOME / ".claude/plugins/data/tools-shop/kept", "mine"); gone = start(PROGRAM, "remove", "tools@shop"); left = installs(REPO)
case("remove takes that install away, keeps its data, and says before and after that there is no undo", gone.returncode == 0 and "no undo" in gone.stderr and "no undo" in gone.stdout and (HOME / ".claude/plugins/data/tools-shop/kept").exists() and ("tools@shop", "user") not in left and ("tools@shop", "project") in left, (gone, list(left)))
kept = SETTINGS.read_text(); past = ask("history")["data"]["changes"][0]; no = ask("redo")
case("redo does not bring back a plugin that was taken away since, and is offered only until then", [n["args"] for n in back["next"]] == [["redo", past["id"]]] and past["next"] == [] and no["end"] == "Failed" and "not installed" in no["said"] and SETTINGS.read_text() == kept, (back, past, no))
case("the next session has nothing of it", [c for c in session() if c.startswith("tools:")] == [])

# A project uninstall writes the project's file even when a local override decides
# which plugins run. A local install below the top writes the main repo's file.
project, local = REPO / ".claude/settings.json", REPO / ".claude/settings.local.json"
write(local, '{"enabledPlugins":{"tools@shop":false}}')
for scope, folder, file in (("project", REPO, project), ("local", REPO / "sub", local)):
    if scope == "local": must("claude", "plugin", "install", "tools@shop", "--scope", scope, at=folder)
    must("git", "add", "-f", file, at=REPO)
    original = [p.read_bytes() for p in (project, local)]
    args = ["remove", "tools@shop", "--scope", scope]
    preview, no = ask(*args, "--preview", at=folder), ask(*args, at=folder)
    expected = [{"path": str(file), "tracked": True}]
    case(f"removing the {scope} plugin waits before changing tracked settings or the install",
         preview["end"] == "Done" and no.get("error") == "shared_settings"
         and all(a.get("shared_settings") == expected and a["undo"] is None for a in (preview, no))
         and original == [p.read_bytes() for p in (project, local)] and ("tools@shop", scope) in installs(folder), (preview, no))
    gone = ask(*no["next"][0]["args"], at=folder)
    case(f"consent removes only the {scope} install and its key, without undo",
         gone["end"] == "Done" and gone["undo"] is None and gone.get("shared_settings") == expected
         and ("tools@shop", scope) not in installs(folder) and "tools@shop" not in file.read_text()
         and all(p.read_bytes() == was for p, was in zip((project, local), original) if p != file), gone)

print(f"\n{len(wrong)} wrong" if wrong else "\nall right")
if not wrong: subprocess.run(["rm", "-rf", str(BASE)])
else: print("kept:", BASE)
sys.exit(1 if wrong else 0)
