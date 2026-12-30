"""Asks five real agents whether they offer a skill in a repo just when `show --json` says so there.

Usage: repos.py PROGRAM PI GROK FOLDER [CASE...]    the first four are as in e2e.py, whose agents this uses. No agent gets an account or reaches a model.

`zkeep` and `ztest` are global skills, and `zrepo` is the repo's own. The main cases are two repos, each asked at its top and two folders below, in every agent:
  off   the repo's own settings, or for Codex and Grok Build the person's by the skill's path, turn ztest and zrepo off, where the agent goes by them
  on    the person has ztest off everywhere, and the repo's own settings bring it back
`set` for that agent alone must then make it so, seen by asking the agent again, or change nothing and name the file that decides. The other cases are at CASES.
In the cases at ALONE our program writes the settings itself, with `set --here`: off in one repo, on in another, back by `apply` when the lines are gone, and both repos as they were after `undo`.
"""
import sys
from e2e import *

OFF, ON = {"skillOverrides": {"ztest": "off", "zrepo": "off"}}, {"skillOverrides": {"ztest": "on"}}


def rule(effect, *names): return {"permission": {"skill": {n: effect for n in names or ("ztest",)}}}


def trust(where, word="true"): return {".pi/agent/trust.json": f'{{"HOME/{where}": {word}}}', ".grok/trusted_folders.toml": f'[folders."HOME/{where}"]\ntrusted = {word}\ndecided_at = 1798585177\n'}


OPENCODE, CLAUDE, GROK_FILE = CONFIG["opencode"], CONFIG["claude"], CONFIG["grok"]
AGENT_FILE = "---\ndescription: mine\nmode: primary\npermission:\n  skill:\n    ztest: allow\n---\nHi\n"
ROW = '[[skills.config]]\npath = "HOME/r/.agents/skills/zrepo/SKILL.md"\nenabled = false\n'
COPY = "---\nname: ztest\ndescription: Zebra helper ztest\n---\nHi\n"
SHARED, LOCAL = "r/.claude/settings.json", "r/.claude/settings.local.json"
ALL, GLOBAL = ["zkeep", "zrepo", "ztest"], ["zkeep", "ztest"]
# Each case: the agent, the folder it starts in, the files, which skills it offers, and then `set` for ztest: the word, and the file that a refusal names, or None when `set` does it. `redo` is off made at home, taken back there and made again in that folder: it is Partial, and names what the agent still offers. A last word is OpenCode's own agent, a dictionary variables.
CASES = {
    "claude-off": ("claude", "r", {LOCAL: OFF}, ["zkeep"], ("auto", LOCAL)),
    "claude-off-below": ("claude", "r/a/b", {LOCAL: OFF}, ["zkeep"], ("auto", LOCAL)),
    "claude-on": ("claude", "r", {CLAUDE: OFF, SHARED: ON}, ["zkeep", "ztest"], ("off", SHARED)),
    "claude-on-below": ("claude", "r/a/b", {CLAUDE: {"skillOverrides": {"ztest": "off"}}, LOCAL: ON}, ALL, ("off", LOCAL)),
    # The file that a repo shares counts at its own folder alone.
    "claude-shared-below": ("claude", "r/a/b", {SHARED: OFF}, ALL, ("off", None)),
    "claude-home": ("claude", ".", {".claude/settings.local.json": {"skillOverrides": {"ztest": "off"}}}, ["zkeep"], ("auto", ".claude/settings.local.json")),
    # A worktree goes by the settings of the repo's main folder.
    "claude-worktree": ("claude", "wt", {LOCAL: {"skillOverrides": {"ztest": "off"}}}, ["zkeep", "zrepo"], ("auto", LOCAL)),
    "codex-off": ("codex", "r", {".codex/config.toml": ROW}, GLOBAL, ("off", None)),
    "codex-off-below": ("codex", "r/a/b", {".codex/config.toml": ROW}, GLOBAL, None),
    # Off by name in the person's own settings reaches a repo's own copy too, in each agent but pi.
    "claude-name": ("claude", "r", {CLAUDE: {"skillOverrides": {"zrepo": "off"}}}, GLOBAL, None),
    "codex-name": ("codex", "r", {".codex/config.toml": '[[skills.config]]\nname = "zrepo"\nenabled = false\n'}, GLOBAL, None),
    "opencode-name": ("opencode", "r", {OPENCODE: rule("deny", "zrepo")}, GLOBAL, None),
    "grok-name": ("grok", "r", {**trust("r"), GROK_FILE: '[skills]\ndisabled = ["zrepo"]\n'}, GLOBAL, None),
    # Codex goes by no list of a repo's, and offers the skills of one that is not trusted.
    "codex-repo": ("codex", "r", {".codex/config.toml": '[projects."HOME/r"]\ntrust_level = "untrusted"\n', "r/.codex/config.toml": ROW}, ALL, None),
    "opencode-off": ("opencode", "r", {"r/opencode.json": rule("deny", "ztest", "zrepo")}, ["zkeep"], ("auto", "r/opencode.json")),
    "opencode-off-below": ("opencode", "r/a/b", {"r/opencode.json": rule("deny", "ztest", "zrepo")}, ["zkeep"], ("auto", "r/opencode.json")),
    "opencode-on": ("opencode", "r", {OPENCODE: rule("deny"), "r/opencode.json": rule("allow")}, ALL, ("off", "r/opencode.json")),
    "opencode-on-below": ("opencode", "r/a/b", {OPENCODE: rule("deny"), "r/.opencode/opencode.jsonc": '{ // mine\n "permission": { "skill": { "zt*": "allow", }, } }', "r/a/b/opencode.json": rule("deny")}, ALL, ("off", "r/.opencode/opencode.jsonc")),
    # Only when asked is a key in the skill, beside the repo's rule that lets it load.
    "opencode-ask": ("opencode", "r", {"r/opencode.json": rule("allow")}, ALL, ("ask", None)),
    # `off` is no word of OpenCode's.
    "opencode-word": ("opencode", "r", {"r/opencode.json": rule("off")}, ALL, ("off", None)),
    # One of its own agents loads the skill that the others do not.
    "opencode-build": ("opencode", "r", {OPENCODE: {**rule("deny"), "agent": {"build": rule("allow")}}}, ALL, ("off", OPENCODE)),
    "opencode-mine": ("opencode", "r", {OPENCODE: rule("deny"), "r/.opencode/agents/team/mine.md": AGENT_FILE}, ALL, ("off", "r/.opencode/agents/team/mine.md"), "team/mine"),
    # Its header as OpenCode reads it: a --- inside a text does not end it, a line that starts with --- does, and a colon needs no quotes.
    "opencode-mine-rule": ("opencode", "r", {OPENCODE: rule("deny"), "r/.opencode/agents/team/mine.md": AGENT_FILE.replace("mine", "|\n  mine\n  ---\n  more").replace("---\nHi", "----\nHi")}, ALL, ("off", "r/.opencode/agents/team/mine.md"), "team/mine"),
    "opencode-mine-colon": ("opencode", "r", {OPENCODE: rule("deny"), "r/.opencode/agents/team/mine.md": AGENT_FILE.replace("mine", "Use when: asked")}, ALL, ("off", "r/.opencode/agents/team/mine.md"), "team/mine"),
    "opencode-gone": ("opencode", "r", {OPENCODE: {**rule("deny"), "agent": {"mine": rule("allow")}}, "r/opencode.json": {"agent": {"mine": {"disable": True}}}}, ["zkeep", "zrepo"], None),
    "pi-off": ("pi", "r", {**trust("r"), "r/.pi/settings.json": {"skills": ["!zrepo", "!ztest"]}}, GLOBAL, ("off", None)),
    "pi-off-below": ("pi", "r/a/b", {**trust("r"), "r/.pi/settings.json": {"skills": ["!zrepo"]}}, ALL, None),
    "pi-on": ("pi", "r", {**trust("r"), CONFIG["pi"]: {"skills": ["!ztest"]}, "r/.pi/settings.json": {"skills": ["../../.agents/skills"]}}, ALL, ("off", "r/.pi/settings.json")),
    "pi-untrusted": ("pi", "r", {"r/.pi/settings.json": {"skills": ["../../.agents/skills"]}}, GLOBAL, ("off", None)),
    "pi-untrusted-below": ("pi", "r/a/b", {".pi/agent/trust.json": '{"HOME/r": true, "HOME/r/a": false}'}, GLOBAL, None),
    # What the person's own list says does not reach the repo's copy, or a folder in the repo that its list names.
    "pi-copy": ("pi", "r", {**trust("r"), "r/.agents/skills/ztest/SKILL.md": COPY}, ALL, ("redo", "~/r/.agents/skills/ztest")),
    "pi-named": ("pi", "r", {**trust("r"), CONFIG["pi"]: {"skills": ["!ztest"]}, "r/.pi/settings.json": {"skills": ["../more"]}, "r/more/ztest/SKILL.md": COPY}, ALL, ("off", 'skills "../more" in ~/r/.pi/settings.json')),
    "pi-parent": ("pi", "r/a/b", trust(""), ALL, None),
    "pi-no-below": ("pi", "r/a/b", {".pi/agent/trust.json": '{"HOME/r": false, "HOME": true}'}, GLOBAL, None),
    "pi-always": ("pi", "r", {CONFIG["pi"]: {"defaultProjectTrust": "always"}}, ALL, None),
    "grok-off": ("grok", "r", {**trust("r"), GROK_FILE: '[skills]\nignore = ["~/r/.agents/skills/zrepo", "HOME/.agents/skills/ztest"]\n'}, ["zkeep"], ("auto", GROK_FILE)),
    "grok-off-below": ("grok", "r/a/b", {**trust("r"), GROK_FILE: '[skills]\nignore = ["~/r/.agents/skills"]\n'}, GLOBAL, ("off", None)),
    "grok-untrusted": ("grok", "r/a/b", trust("r/a/b"), GLOBAL, None),
    # Outside git the entry is the folder's own.
    "grok-nogit-untrusted": ("grok", "n", trust(""), GLOBAL, None),
    "grok-nogit": ("grok", "n", trust("n"), ALL, None),
    "grok-worktree": ("grok", "wt", trust("r"), ALL, None),
    "grok-open": ("grok", "r", {}, ALL, None, {"GROK_FOLDER_TRUST": "0"}),
}


# Each case: the agent, the folder in the repo `r` that `set --here` runs in and the agent starts in, and what it then offers there. A global skill can be off in one repo for Claude Code and OpenCode alone.
ALONE = {
    "claude-here": ("claude", "r/a/b", ["zkeep"]), "claude-here-worktree": ("claude", "wt", ["zkeep"]),
    "opencode-here": ("opencode", "r/a/b", ["zkeep"]), "opencode-here-worktree": ("opencode", "wt", ["zkeep"]),
    "codex-here": ("codex", "r/a/b", GLOBAL), "pi-here": ("pi", "r", GLOBAL), "grok-here": ("grok", "r/a/b", GLOBAL),
}


def make(tag, files):
    h = HOMES / tag
    (h / "r/a/b").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(h / "r")], check=True)
    for at, names in ((h, GLOBAL), (h / "r", ["zrepo"]), (h / "n", ["zrepo"])):
        (at / ".claude/skills").mkdir(parents=True)
        for name in names:
            skill(at / ".agents/skills" / name, name)
            (at / ".claude/skills" / name).symlink_to(f"../../.agents/skills/{name}")
    git = ["git", "-C", str(h / "r"), "-c", "user.name=a", "-c", "user.email=a@example.com"]
    for words in (["add", "-A"], ["commit", "-qm", "x"], ["worktree", "add", "-q", "../wt"]): subprocess.run(git + words, check=True, capture_output=True)
    for file, what in files.items(): put(h / file, (what if isinstance(what, str) else json.dumps(what)).replace("HOME/\"", 'HOME"').replace("HOME", str(h)))
    return h


def start(tag, name, cwd, files, own="build", more={}):
    """A home for `tag`, and what compares agent `name` in it with our program: which skills it offers in a folder, and what `show` says there."""
    h, wrong = make(tag, files), []
    HERE[h], MORE[h] = h / cwd, more
    if name == "opencode": MORE[h] = {"OPENCODE_CONFIG_CONTENT": json.dumps(PROVIDER(tag))}
    if not config(h, name).exists(): put(config(h, name), "{}" if name in ("pi", "opencode", "claude") else "")
    if name == "grok": AGENTS[name].ready(h, tag)

    def compare(phase, want, at=cwd):
        HERE[h] = h / at
        out = run(h, ["opencode", "run", "--standalone", "--agent", own, "-m", "rec/m", "hello"]) if name == "opencode" else AGENTS[name].ask(h, tag, "hello")
        (SAID / f"{tag}.{phase}.txt").write_text(out)
        sent = SENT / tag
        if not sent.exists(): wrong.append(f"{phase}: the agent asked the model nothing"); return
        told = "\n".join(f.read_text(errors="replace") for f in sent.glob("*.json"))
        sent.rename(SENT / f"{tag}.{phase}")
        has = [k for k in ALL if f"Zebra helper {k}" in told or f"- {k}: (file:" in told]
        if has != want: wrong.append(f"{phase}: the agent offers {has}, not {want}")
        for k in ALL:
            if k == "zrepo" and at == ".": continue
            each = [e for s in json.loads(program(h, "show", k, "--json", at=HERE[h])[1])["data"]["skills"] for e in s["each"] if e["agent"] == name]
            ours = [e["state"] for e in each if e["loads"]]
            if ("auto" in ours) != (k in has): wrong.append(f"{phase}: {k} is {ours} by our program, and the agent {'offers' if k in has else 'does not offer'} it: {each}")
            if "untrusted" in tag and k == "zrepo" and "until you trust" not in str(each): wrong.append(f"{phase}: nothing is said of trust: {each}")
    return h, wrong, compare


def alone(tag):
    name, cwd, offered = ALONE[tag]
    h, wrong, compare = start(tag, name, cwd, {"q/a": "", **{k: v.replace("HOME/r", "HOME/q") + v for k, v in trust("r").items() if k.startswith(".grok")}, ".pi/agent/trust.json": '{"HOME/r": true, "HOME/q": true}'})
    # The other repo has the same skill of its own.
    skill(h / "q/.agents/skills/zrepo", "zrepo"); (h / "q/.claude/skills").mkdir(parents=True); (h / "q/.claude/skills/zrepo").symlink_to("../../.agents/skills/zrepo"); subprocess.run(["git", "init", "-q", str(h / "q")], check=True)
    def files(): return {str(p.relative_to(h)): p.read_bytes() for at in ("r", "q", "wt", ".claude", ".codex/config.toml", ".pi/agent/settings.json", ".grok/config.toml", ".config") for p in ([h / at] if (h / at).is_file() else (h / at).rglob("*")) if p.is_file() and (p.suffix in (".json", ".jsonc", ".toml", ".md")) and "projects" not in p.parts}
    was = files()
    for k in ("zrepo", "ztest"):
        code, said = program(h, "set", k, "off", "--here", "--agent", name, "--json", at=h / cwd); end = json.loads(said)["end"]
        if end != ("Failed" if k in offered else "Done"): wrong.append(f"set {k} off --here: {said}")
    chosen = files()
    compare("off", offered); compare("other", ALL, "q")
    for path in chosen:
        if path not in was: (h / path).unlink()
        elif chosen[path] != was[path]: (h / path).write_bytes(was[path])
    compare("gone", ALL)
    code, said = program(h, "apply", "--json")
    if json.loads(said)["end"] != "Done": wrong.append(f"apply: {said}")
    # In its own settings and folders an agent may have written since.
    def in_repos(found): return {k: json.loads(v) if k.endswith("json") else v for k, v in found.items() if k[0] != "."}
    if in_repos(files()) != in_repos(chosen): wrong.append(f"apply did not write what set wrote: {in_repos(files())} {in_repos(chosen)}")
    compare("again", offered)
    while json.loads(program(h, "undo", "--json")[1])["end"] == "Done": pass
    if in_repos(files()) != in_repos(was): wrong.append("undo did not leave the repos as they were")
    compare("undone", ALL)
    if tag == "claude-here-worktree":
        # Both checkouts write the one file that Claude Code goes by, so the older choice is not taken back under the newer.
        first = [json.loads(program(h, "set", "ztest", word, "--here", "--agent", name, "--json", at=h / at)[1])["undo"] for at, word in (("r", "off"), (cwd, "ask"), (cwd, "off"))][0]
        if json.loads(program(h, "undo", first, "--json")[1])["end"] != "Failed": wrong.append("the older choice was taken back")
        compare("both", ["zkeep", "zrepo"])
    return tag, wrong


def one(tag):
    if tag in ALONE: return alone(tag)
    name, cwd, files, offered, turn, *more = CASES[tag]
    h, wrong, compare = start(tag, name, cwd, files, more[0] if more and isinstance(more[0], str) else "build", more[0] if more and isinstance(more[0], dict) else {})
    compare("before", offered)
    if turn:
        word, by = turn
        was = {p: p.read_bytes() for p in h.rglob("*") if p.name in ("settings.json", "settings.local.json", "opencode.json", "opencode.jsonc", "config.toml")}
        if word == "redo":
            for args in (("set", "ztest", "off", "--agent", name), ("undo",)): program(h, *args, at=h)
        code, said = program(h, *(["redo"] if word == "redo" else ["set", "ztest", word, "--agent", name]), "--json", at=HERE[h])
        answer = json.loads(said)
        if word == "redo":
            if answer["end"] != "Partial" or by not in answer["said"]: wrong.append(f"redo is not Partial with {by}: {answer['end']} {answer['said']}")
            compare("after", offered)
        elif by:
            if answer["end"] != "Failed" or by not in answer["said"]: wrong.append(f"set {word} does not name {by}: {answer['end']} {answer['said']}")
            if any(p.read_bytes() != b for p, b in was.items()): wrong.append("a refused set wrote something")
            can = next(e["can"] for s in json.loads(program(h, "show", "ztest", "--json", at=HERE[h])[1])["data"]["skills"] for e in s["each"] if e["agent"] == name)
            if word in can: wrong.append(f"{word} is offered in `can`, and refused")
        else:
            if answer["end"] != "Done": wrong.append(f"set {word}: {answer['end']} {answer['said']}")
            compare("after", [k for k in offered if k != "ztest"])
    return tag, wrong


if __name__ == "__main__":
    asked = sys.argv[5:] or [*CASES, *ALONE]
    try:
        # One OpenCode at a time, beside the others.
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            slow = pool.submit(lambda: [one(t) for t in asked if t.startswith("opencode")])
            results = list(pool.map(one, [t for t in asked if not t.startswith("opencode")])) + slow.result()
    finally:
        recorder.kill()
    for tag, wrong in results: print(f"{'ok    ' if not wrong else 'WRONG '} {tag}{''.join(chr(10) + '        ' + w for w in wrong)}")
    print(f"{sum(not w for _, w in results)} of {len(results)}")
    sys.exit(any(w for _, w in results))
