"""Asks five real agents whether `set` does what it says, and whether `undo` brings every byte back.

Usage: e2e.py PROGRAM PI GROK FOLDER [AGENT or AGENT-CASE...]
  PROGRAM  the built skill-studio
  PI       pi's own file `dist/bundle/cli.js`, since its installer's starter looks for pi in the home folder
  GROK     the Grok Build program: https://registry.npmjs.org/@xai-official/grok-darwin-arm64 has it, packed with brotli.
           Take 1.0.122 or later: the one tagged `latest` there (0.1.220) does not know the setting
  FOLDER   a new folder for the throwaway homes, what the agents sent and what they said
`claude`, `codex` and `opencode` are taken from PATH. No agent gets an account or reaches a model: recorder.py stands in for the
model and saves each request, and what counts is what the agent wrote into it. The desktop app of Grok Build needs an account, so it is not here.

The skill is `ztest`, and `zkeep` is a second one that nobody touches. For each agent, six cases:
  plain    off for every agent; then the skill is installed again and must stay off
  copies   off for every agent, with a second copy in three agents' own folders, one of them in a folder with another name
  linked   off for every agent, where the skill's folder is a link
  alone    off for this agent alone, and on again; then off for each other agent alone: this agent keeps the skill
  ask      only when asked: not in the list the model gets, still there by hand
  renamed  off for every agent, where the skill's folder is called `paper`; another skill has the name `paper` in its header and must stay
After each the agent must offer the skill as before. `set auto` brings that about in "copies" and in "alone" for this agent, `undo` elsewhere.
Either must bring back the settings and the skills byte for byte, but that `set auto` leaves Codex's key in the skill, saying true.
In each look a person also starts the skill by hand, and the agent must show that it handled that: the model gets the skill's text, or the
agent says the skill is disabled, or the model gets only what the person typed. A run that hangs or shows none of these is a miss.
OpenCode's off hides a skill from the model only: its own list still has it and a person can still load it.

Thirteen more are about what decides in an agent that a person set up another way. In each look, what our program says of every skill there is
compared with what the agent offers, before a change, after it, and after `undo`:
  moved    the agent's own folder is elsewhere, by its variable, and the skill lies only there
  xdg      the same for OpenCode, by the variable for the settings of every program
  jsonc    OpenCode's settings are in opencode.jsonc, with comments and a comma after the last entry
  both     its opencode.json says deny and its opencode.jsonc allow
  pattern  a deny for `zt*`, and `set auto`
  list     its newer list allows every skill, beside an older deny for this one
  comment  its newer list has a rule for this skill with a comment inside, and the person adds another comment after `set`: undo keeps both
  action   its newer list has a deny for this skill, and after it an allow for every action
  glob     pi's list has a pattern our program does not match: it says that the state is not known, and `set` is refused
  app      the skill lies only in ~/.cursor/skills, the folder of the desktop app, which the terminal reads too. Off for Grok Build alone is refused where the app is, so it is off for every agent
  below    the same, with Grok Build started two folders below the top of a repo that has a skill of its own
  synced   the skill lies only where Claude Code keeps skills of its own, `~/.claude/skills/synced`; Claude Code does not offer it
  author   the skill's author wrote `user-invocable: false`, for the two that obey it here, and `set ask`

Four are about `add`, where the agent has another skill already and this one lies in a folder of the person's:
  added    `add` gives it to the agent, to the model and by hand, and `undo` takes it away again without a trace
  added-git   the same from a git repo, served on 127.0.0.1, for Claude Code and Codex, and `update` to a newer version, where a choice of `ask` holds
  added-here  the same with `--here`, for the repo the agent is started in, for Claude Code and Codex
  added-moved  the same for Claude Code with `CLAUDE_CONFIG_DIR` set: the link goes where it looks then

One is about the shipped skill, for each of the five agents:
  skill   the agent lists skill-studio after installation, and drops it again after undo

One is about `remove`, for each of the five agents:
  removed  the agent has the skill, `remove` takes it from the model and from the person, and `undo` gives it back with every byte, bit and link

Five are about a choice for one agent, looked at in all five at once, before it, after it and after `undo`. A choice that an agent can only
have by the header that others read is refused, and changes no byte:
  one-claude, one-codex, one-opencode   only when asked for this agent alone: each other one still picks the skill by itself
  one-auto   only when asked for every agent, then by itself again for Codex and for OpenCode alone; refused for Claude Code, pi and Grok Build
  one-many   the other skill and this one off for Codex, in one command and one `undo`

Five are about what holds when an installer writes the skill again as its author made it, or a newer version of it, and then `apply`:
  kept-author     its author says only when asked, and it is off for Claude Code alone: Codex must not pick it by itself
  kept-opencode   it lies only in OpenCode's own folder: off for every agent, then only when asked for OpenCode
  kept-pi         it lies only in pi's own folder: off for every agent. By itself for pi alone is refused, since the header could say otherwise in the next version, and the off stays
  kept-newer      by itself for pi alone, as it is anyway: nothing is stored, and the next version says only when asked
  kept-hand       its author keeps the person from starting it: only when asked for every agent, and by itself for Codex and OpenCode, each with our comment line in the header; then off and by itself
                  for every agent, and it is as its author made it

One is about the header of a SKILL.md, for each of the five agents:
  headers  skills with every fault of HEADERS, each also with the line that says only when asked. What the agent offers its model and has in its own list is what our program says. Then `fix`
           for each one it accepts: no agent refuses that one any more, one that had it has it under the same name and with the same description, and only a line with a fault is another. A refused `fix` changes no byte, `set ask` works on a mended header, and `undo` brings every byte back

One is about `limit`, for Claude Code and Codex:
  limit    60 skills with long descriptions and a small limit of the person's own: the agent cuts its list. Then a smaller limit, of which no list tells, and `limit AGENT all`: the next session's list has every
           description whole. `undo` twice gives the settings back byte for byte, and the list is cut again

The last ones, `pi-path NAME`, are the ways to name a skill by its path in pi's list, see PATHS. pi must offer the skill, to the model and in its menu, just when our program says so. Where our program cannot tell, it must say that, and never `off`.
"""
import base64, concurrent.futures, contextlib, html, json, os, re, shutil, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

PROGRAM, PI, GROK, S = [str(Path(p).resolve()) for p in sys.argv[1:4]] + [Path(sys.argv[4]).resolve()]
HOMES, SENT, SAID = S / "homes", S / "sent", S / "said"
for folder in (HOMES, SENT, SAID): folder.mkdir(parents=True)
recorder = subprocess.Popen([sys.executable, str(Path(__file__).parent / "recorder.py"), str(SENT)])
while not (SENT / "port").exists() or not (SENT / "port").read_text(): time.sleep(.05)
PORT = (SENT / "port").read_text()
KEEP = {k: os.environ[k] for k in ("PATH", "TERM", "LANG", "TMPDIR", "USER", "SHELL") if k in os.environ}
# The program behind `node`: a version manager's starter would fetch a Node of its own into each throwaway home.
NODE = subprocess.run(["node", "-p", "process.execPath"], capture_output=True, text=True, check=True).stdout.strip()
CONFIG = {"claude": ".claude/settings.json", "codex": ".codex/config.toml", "pi": ".pi/agent/settings.json", "opencode": ".config/opencode/opencode.json", "grok": ".grok/config.toml"}
OTHERS = {"zkeep": "zkeep", "zpaper": "paper"}  # the folder of each other skill, and the name in its header
SKILLS = (".agents/skills", ".claude/skills", ".codex/skills", ".pi/agent/skills")


def put(file, what):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(what if isinstance(what, str) else json.dumps(what, indent=2))


def skill(folder, name, version="1"):
    put(folder / "SKILL.md", f"---\nname: {name}\ndescription: Zebra helper {name}\n---\nZBODY-{name}-v{version}\n")


def new_home(tag):
    h = HOMES / tag
    (h / "w").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(h / "w")], check=True)
    (h / ".claude/skills").mkdir(parents=True)
    for name in ("zkeep", "ztest"):
        skill(h / ".agents/skills" / name, name)
        (h / ".claude/skills" / name).symlink_to(f"../../.agents/skills/{name}")
    return h


def url(tag): return f"http://127.0.0.1:{PORT}/{tag}"


MORE, HERE = {}, {}  # for a home: variables an agent and our program get there, and the folder the agent is started in
VARIABLE = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME", "pi": "PI_CODING_AGENT_DIR", "opencode": "OPENCODE_CONFIG_DIR", "grok": "GROK_HOME"}


def config(h, name):
    """Where the settings of agent `name` are in home `h`."""
    moved = MORE.get(h, {}).get(VARIABLE[name])
    return Path(moved) / Path(CONFIG[name]).name if moved else h / CONFIG[name]


def env_of(h, more={}):
    return {**KEEP, "HOME": str(h), "XDG_CONFIG_HOME": str(h / ".config"), "XDG_DATA_HOME": str(h / ".local/share"), "XDG_STATE_HOME": str(h / ".local/state"), "XDG_CACHE_HOME": str(h / ".cache"), **more, **MORE.get(h, {})}


def run(h, cmd, env={}, said="", limit=75):
    try:
        r = subprocess.run(cmd, cwd=HERE.get(h, h / "w"), env=env_of(h, env), input=said, capture_output=True, text=True, timeout=limit)
        return r.stdout + "\n#ERR " + r.stderr
    except subprocess.TimeoutExpired as x:
        return "#TIMEOUT " + str(x.stdout)[-1500:] + str(x.stderr)[-1500:]


class Agent:
    def menu(self, h, out, called):
        names = self.names(h, out)
        return None if names is None else called in names


class Claude(Agent):
    by_hand = "/"

    def ask(self, h, tag, prompt):
        return run(h, ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", "claude-haiku-5-5"],
                   {"ANTHROPIC_BASE_URL": url(tag), "ANTHROPIC_API_KEY": "sk-ant-x", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_MAX_RETRIES": "0"})

    def names(self, h, out):
        for line in out.splitlines():
            if '"subtype":"init"' in line: return json.loads(line).get("slash_commands", [])


class Codex(Agent):
    by_hand = "$"
    about = {}

    def ask(self, h, tag, prompt):
        provider = f'model_providers.rec={{name="rec",base_url="{url(tag)}",wire_api="responses",env_key="K",request_max_retries=0,stream_max_retries=0}}'
        return run(h, ["codex", "exec", "--skip-git-repo-check", "-c", 'model_provider="rec"', "-c", provider, prompt], {"K": "x", "CODEX_HOME": str(h / ".codex")})

    def names(self, h, out):
        messages = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "t", "version": "1"}}}, {"method": "initialized"},
                    {"id": 2, "method": "skills/list", "params": {"cwds": [str(h / "w")], "forceReload": True}}]
        p = subprocess.Popen(["codex", "app-server"], cwd=h / "w", env=env_of(h, {"CODEX_HOME": str(h / ".codex")}), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        stop = threading.Timer(40, p.kill)
        stop.start()
        try:
            p.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
            p.stdin.flush()
            for line in p.stdout:
                answer = json.loads(line)
                if answer.get("id") == 2: self.about.update({k["path"]: (k["name"], k["description"]) for d in answer["result"]["data"] for k in d["skills"]})
                if answer.get("id") == 2: return [k["name"] for d in answer["result"]["data"] for k in d["skills"] if k.get("enabled", True)]
        finally:
            stop.cancel()
            p.kill()


class Pi(Agent):
    by_hand = "/skill:"
    env = {"PI_OFFLINE": "1"}

    def provider(self, h, tag):
        put(config(h, "pi").parent / "models.json", {"providers": {"rec": {"baseUrl": url(tag), "api": "openai-completions", "apiKey": "x", "models": [{"id": "m"}]}}})

    def ask(self, h, tag, prompt):
        self.provider(h, tag)
        return run(h, [NODE, PI, "-p", "--provider", "rec", "--model", "m", prompt], self.env)

    def names(self, h, out):
        answer = run(h, [NODE, PI, "--mode", "rpc", "--provider", "rec", "--model", "m"], self.env, '{"id":"1","type":"get_commands"}\n', 30)
        return re.findall('"skill:([^"]+)"', answer) if "get_commands" in answer else None


# Several servers of OpenCode that start at once hold each other up for longer than a call may take.
SERVING = threading.Lock()


class OpenCode(Agent):
    def ready(self, h, tag):
        """OpenCode names its model in the file that also holds the setting under test."""
        file = h / CONFIG["opencode"]
        settings = json.loads(file.read_text())
        settings["provider"] = {"rec": {"npm": "@ai-sdk/openai-compatible", "name": "rec", "options": {"baseURL": url(tag), "apiKey": "x"}, "models": {"m": {"name": "m"}}}}
        put(file, settings)

    def ask(self, h, tag, prompt): return run(h, ["opencode", "run", "--standalone", "-m", "rec/m", prompt])

    def serve(self, h, use):
        with SERVING: return self.served(h, use)

    def served(self, h, use):
        file = h / "served.log"
        with open(file, "w") as log: p = subprocess.Popen(["opencode", "serve", "--port", "0"], cwd=h / "w", env=env_of(h), stdout=log, stderr=log)
        try:
            at = None
            for _ in range(200):
                if at := re.search(r"listening on (\S+)\nserver password (\S+)", file.read_text()): break
                time.sleep(.1)

            def call(path, body=None):
                head = {"content-type": "application/json", "authorization": "Basic " + base64.b64encode(f"opencode:{at[2]}".encode()).decode()}
                asked = urllib.request.Request(at[1] + path, data=None if body is None else json.dumps(body).encode(), headers=head)
                with urllib.request.urlopen(asked, timeout=120) as answer: data = answer.read()
                return json.loads(data) if data else None

            for _ in range(40):
                listed = [k["id"] for k in call("/api/skill")["data"]]
                if "zkeep" in listed: return use(call, listed)
                time.sleep(.2)
        finally:
            p.kill()

    def names(self, h, out): return self.serve(h, lambda call, listed: listed)

    def load(self, h, called):
        def use(call, listed):
            session = call("/api/session", {"model": {"providerID": "rec", "id": "m"}})
            try: call(f"/api/experimental/session/{session.get('data', session)['id']}/skill", {"id": called})
            except urllib.error.HTTPError as e: return f"{e.code} {e.read()[:200]}"
            time.sleep(3)
        return str(self.serve(h, use))


class Grok(Agent):
    by_hand = "/"

    def ready(self, h, tag):
        put(config(h, "grok"), f'[cli]\nauto_update = false\n[models]\ndefault = "m"\n[model.m]\nmodel = "m"\nname = "m"\nbase_url = "{url(tag)}"\napi_key = "x"\n' + config(h, "grok").read_text())

    def ask(self, h, tag, prompt): return run(h, [GROK, "-p", prompt, "--output-format", "stream-json"], {"GROK_MODELS_BASE_URL": url(tag), "XAI_API_KEY": "x", "GROK_TELEMETRY_TRACE_UPLOAD": "0"})

    def names(self, h, out):
        answer = run(h, [GROK, "inspect"], {"GROK_TELEMETRY_TRACE_UPLOAD": "0"})
        return [word for line in answer.splitlines() if "[disabled]" not in line for word in line.split()] if "Skills" in answer else None


AGENTS = {"claude": Claude(), "codex": Codex(), "pi": Pi(), "opencode": OpenCode(), "grok": Grok()}


FOLDER_NAMED = ("claude", "opencode")  # what a person types there is the folder's name


def program(h, *args, at=None):
    r = subprocess.run([PROGRAM, *args], cwd=at or h, env={"HOME": str(h), "PATH": "/usr/bin:/bin", **MORE.get(h, {})}, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def look(name, h, tag, phase, called):
    """What the agent told the model, what its own list has, and what the model got when a person started the skill."""
    agent = AGENTS[name]

    def sent(part):
        folder = SENT / tag
        text = "\n".join(f.read_text(errors="replace") for f in sorted(folder.glob("*.json"))) if folder.exists() else ""
        if folder.exists(): folder.rename(SENT / f"{tag}.{phase}.{part}")
        return text

    out = agent.ask(h, tag, "hello")
    told = sent("ask")
    menu = agent.menu(h, out, called)
    sent("menu")
    line = None if name == "opencode" else agent.by_hand + called
    typed = agent.ask(h, tag, line) if line else agent.load(h, called)
    got = sent("typed")
    (SAID / f"{tag}.{phase}.txt").write_text(out + "\n=====BY HAND\n" + typed)
    # None is neither: the agent did not show that it handled the command.
    started = None
    if out.startswith("#TIMEOUT") or typed.startswith("#TIMEOUT"): pass
    elif "ZBODY-ztest" in got: started = True
    elif re.search(rf"Skill \W*{called}\W* is disabled|invoked by Claude, not directly by users|can't be run as a slash command", typed) or line and f'"{line}"' in got: started = False
    others = [k for k in OTHERS if (h / ".agents/skills" / k).exists()]
    # Codex leaves the descriptions out when they take too much room.
    def lists(skill): return f"Zebra helper {skill}" in told or f"- {skill}: (file:" in told
    return {"other skills listed": all(lists(OTHERS[k]) for k in others), "listed": lists("ztest"), "menu": menu, "by hand": started}


PROVIDER = lambda tag: {"provider": {"rec": {"npm": "@ai-sdk/openai-compatible", "name": "rec", "options": {"baseURL": url(tag), "apiKey": "x"}, "models": {"m": {"name": "m"}}}}}
DENY = {"permission": {"skill": {"ztest": "deny"}}}
FORMS = {  # what OpenCode's two files hold
    "jsonc": {"opencode.jsonc": '{\n  // mine\n  "permission": {\n    "skill": {\n      "zother": "deny", // too long\n    },\n  },\n}\n'},
    "both": {"opencode.json": DENY, "opencode.jsonc": '{ "permission": { "skill": { "ztest": "allow" } } } // mine\n'},
    "pattern": {"opencode.json": {"permission": {"skill": {"zt*": "deny"}}}},
    "list": {"opencode.json": {**DENY, "permissions": [{"action": "skill", "resource": "*", "effect": "allow"}]}},
    "comment": {"opencode.jsonc": '{\n  "permissions": [\n    { "action": "skill", /* keep */ "resource": "ztest", "effect": "allow" }\n  ]\n}\n'},
    "action": {"opencode.json": {"permissions": [{"action": "skill", "resource": "ztest", "effect": "deny"}, {"action": "*", "resource": "*", "effect": "allow"}]}},
}
SETUPS = {"moved": list(VARIABLE), "xdg": ["opencode"], **{form: ["opencode"] for form in FORMS}, "glob": ["pi"], "config": ["pi"], "app": ["grok"], "below": ["grok"], "synced": ["claude", "opencode", "grok"], "author": ["claude", "grok"]}


def set_up(name, kind):
    tag = f"{name}-{kind}"
    h = new_home(tag)
    MORE[h] = {"OPENCODE_CONFIG_CONTENT": json.dumps(PROVIDER(tag))} if name == "opencode" else {"GROK_FOLDER_TRUST": "0"} if name == "grok" else {}
    if kind == "moved": MORE[h][VARIABLE[name]] = str(h / "moved")
    if kind == "xdg": MORE[h]["XDG_CONFIG_HOME"] = str(h / "conf")
    file = h / "conf/opencode/opencode.json" if kind == "xdg" else config(h, name)
    own = {"moved": h / "moved/skills", "xdg": file.parent / "skills", "app": h / ".cursor/skills", "below": h / ".cursor/skills", "synced": h / ".claude/skills/synced"}.get(kind)
    if own:
        shutil.rmtree(h / ".agents/skills/ztest"); (h / ".claude/skills/ztest").unlink()
        skill(own / "ztest", "ztest")
        if tag == "claude-moved": skill(own / "zkeep", "zkeep")
    # With a pattern our program does not match, no state is known, so there is nothing to compare for the other skill.
    names = ["ztest"] if kind == "glob" else ["ztest", "zkeep"]
    if kind == "below":
        names.append("zrepo")
        HERE[h] = h / "w/a/b"
        HERE[h].mkdir(parents=True)
        skill(h / "w/.cursor/skills/zrepo", "zrepo")
    for part, what in FORMS.get(kind, {file.name: ""}).items(): put(file.with_name(part), what or ("{}\n" if file.suffix == ".json" else "# mine\n"))
    if kind == "glob": put(file, {"skills": ["!**/ztest"]})
    # What pi's own `pi config` writes: a path from the folder above `skills`.
    if kind == "config": put(file, {"skills": ["-skills/ztest/SKILL.md"]})
    if name == "grok": AGENTS[name].ready(h, tag)
    wrong, seen = [], {}

    def expect(phase, state):
        got = seen[phase] = look(name, h, tag, phase, "ztest")
        told = "\n".join(f.read_text(errors="replace") for f in sorted((SENT / f"{tag}.{phase}.ask").glob("*.json")))
        for k in names:
            code, said = program(h, "show", k, "--json", at=HERE.get(h, h / "w"))
            # Of several copies the one that the agent loads.
            ours = next((e["state"] for s in json.loads(said)["data"]["skills"] for e in s["each"] if e["agent"] == name and e["loads"]), None)
            offers = f"Zebra helper {k}" in told or f"- {k}: (file:" in told
            if (ours in ("auto", "agent-only")) != offers: wrong.append(f"{phase}: {k} is {ours} by our program, and the agent {'offers' if offers else 'does not offer'} it")
            if k == "ztest" and ours != state: wrong.append(f"{phase}: ztest is {ours} by our program, not {state}")
        # Only OpenCode's off leaves a person able to start it.
        if got["by hand"] != (state in ("auto", "ask") or name == "opencode"): wrong.append(f"{phase}: by hand is {got['by hand']}")

    # Codex clones its plugins into `.tmp` of its folder by itself, also while this looks.
    def all_of(): return {str(p.relative_to(h)): p.read_bytes() for d in (file.parent, h / ".cursor", h / ".agents/skills", h / ".claude/skills") for p in d.rglob("*") if ".tmp" not in p.relative_to(h).parts and p.is_file() and (p.name == "SKILL.md" or p.stem == file.stem)}

    if kind == "author": put(h / ".agents/skills/ztest/SKILL.md", (h / ".agents/skills/ztest/SKILL.md").read_text().replace("---\n", "---\nuser-invocable: false\n", 1))
    first, turn = (None, None) if tag == "claude-synced" or kind == "glob" else ("agent-only", "ask") if kind == "author" else ("off", "auto") if kind in ("pattern", "config") else ("auto", "off")
    expect("before", first)
    was = all_of()
    if turn:
        steps = [("after", ("set", "ztest", turn, *(() if turn == "ask" or kind in ("app", "below") else ("--agent", name))), turn), ("back", ("undo",), first)]
        if tag in ("claude-moved", "codex-moved", "opencode-moved"): steps += [("asked", ("set", "ztest", "ask", "--agent", name), "ask"), ("back again", ("undo",), first)]
        for phase, command, state in steps:
            code, said = program(h, *command)
            if code: wrong.append(f"{' '.join(command)}: {said}")
            expect(phase, state)
            if kind == "comment" and phase == "after":
                part = file.with_name("opencode.jsonc")
                part.write_text(part.read_text().replace("[", "[ // added", 1).replace("/* keep */", "/* keep */ /* too */"))
                rel = str(part.relative_to(h))
                was[rel] = was[rel].replace(b"[", b"[ // added", 1).replace(b"/* keep */", b"/* keep */ /* too */")
        now = all_of()
        wrong.extend(f"after undo {k} is not as it was" for k in sorted({*was, *now}) if was.get(k) != now.get(k))
    if kind == "glob":
        code, said = program(h, "set", "ztest", "off", "--agent", name)
        if not code or "!**/ztest" not in said or ".pi/agent/settings.json" not in said or all_of() != was: wrong.append(f"set was not refused for the pattern: {said}")
    return tag, wrong, seen


HOME_, OWN = "HOME/.agents/skills/ztest", "HOME/.pi/agent/skills/ztest"
# How pi reaches the skill beside the shared folder, what its list says with HOME for the home folder, and how it then stands by our program.
PATHS = {
    "whole": ("", [f"-{HOME_}"], "off"), "file": ("", [f"-{HOME_}/SKILL.md"], "off"), "home": ("", ["-~/.agents/skills/ztest"], "off"), "relative": ("", ["-./skills/ztest"], "off"), "on again": ("", ["!ztest", "+skills/ztest"], "auto"),
    "slash": ("", ["-skills/ztest/"], "auto"), "whole slash": ("", [f"-{HOME_}/"], "auto"), "up": ("", ["-../../.agents/skills/ztest"], "auto"), "two slashes": ("", ["-~/.agents//skills/ztest"], None), "url": ("", [f"-file://{HOME_}"], None),
    # A folder pi's own list names comes before its usual ones, and a path in the list then starts from the folder of the settings, for its usual folders too.
    "more usual": ("", ["HOME/.agents/skills", "-skills/ztest"], "auto"), "more link": ("more link", ["HOME/more", "!ztest", "+HOME/more/ztest/SKILL.md"], "auto"), "more copy": ("more copy", ["~/more", "-~/more/ztest"], "auto"),
    "more relative": ("more only", ["HOME//more/", "-../../more/ztest"], "off"), "more other": ("more other", ["HOME/more", f"-{HOME_}"], "off"), "more repo": ("repo", ["HOME/w/.agents/skills", "!ztest"], "off"),
    "more picked": ("more only", ["HOME/more", "z*"], None), "more only": ("more only", ["~/more"], "auto"), "more gone": ("more other", ["~/more/SKILL.md"], "auto"), "more first": ("more link", ["~/more", "+skills/ztest"], "auto"), "more kept": ("more copy", ["~/more", "!ztest", "+~/more/ztest"], "auto"), "more one": ("more only", ["../../more/ztest/SKILL.md"], "auto"),
    "link whole": ("link", [f"-{HOME_}"], "auto"), "link home": ("link", ["-~/.agents/skills/ztest/SKILL.md"], "auto"), "link relative": ("link", ["-skills/ztest"], "off"), "link own": ("link", [f"-{OWN}"], "off"), "link name": ("other name", ["!ztest"], "auto"),
    "folder whole": ("folder", [f"-{HOME_}"], "auto"), "folder relative": ("folder", ["-skills/ztest"], "off"),
    "copy own": ("copy", [f"-{OWN}"], "auto"), "copy shared": ("copy", [f"-{HOME_}"], "auto"), "copy relative": ("copy", ["-skills/ztest"], "off"),
    "repo name": ("repo", ["!ztest"], "auto"), "repo whole": ("repo", ["-HOME/w/.agents/skills/ztest"], "auto"),
}


def by_path(name, kind):
    way, listed, state = PATHS[kind]
    tag, wrong = f"{name}-path-{kind.replace(' ', '-')}", []
    h = new_home(tag); own = h / ".pi/agent/skills"; own.mkdir(parents=True)
    if way == "link": (own / "ztest").symlink_to("../../../.agents/skills/ztest")
    if way == "other name": (own / "zother").symlink_to("../../../.agents/skills/ztest")
    if way == "folder": own.rmdir(); own.symlink_to("../../.agents/skills")
    if way == "copy": skill(own / "ztest", "ztest")
    if way == "more link": (h / "more").mkdir(); (h / "more/ztest").symlink_to("../.agents/skills/ztest")
    if way == "more only": shutil.rmtree(h / ".agents/skills/ztest"); (h / ".claude/skills/ztest").unlink()
    if way in ("more copy", "more only"): skill(h / "more/ztest", "ztest")
    if way == "more other": skill(h / "more/zmore", "zmore")
    if way == "repo": (h / "w/.agents/skills").mkdir(parents=True); shutil.move(h / ".agents/skills/ztest", h / "w/.agents/skills/ztest")
    put(config(h, name), {"skills": [x.replace("HOME", str(h)) for x in listed], "defaultProjectTrust": "always"})
    agent = AGENTS[name]; out = agent.ask(h, tag, "hello")
    told = "\n".join(f.read_text(errors="replace") for f in (SENT / tag).glob("*.json")); menu = agent.menu(h, out, "ztest")
    offers = "Zebra helper ztest" in told
    each = [e for s in json.loads(program(h, "show", "ztest", "--json", at=h / "w")[1])["data"]["skills"] for e in s["each"] if e["agent"] == name and e["loads"]]
    ours = [e["state"] for e in each]
    if "Zebra helper zkeep" not in told or menu is None or menu != offers: wrong.append(f"the model gets it: {offers}, the menu has it: {menu}")
    if state is None:
        if set(ours) != {None} or not all("not known" in e["why"].lower() for e in each): wrong.append(f"our program should not know, and says {ours}")
        # Off is never claimed for pi: asked for pi alone it is refused, and asked for every agent pi's list stays and pi is named as left.
        list_, (code, said) = config(h, name).read_bytes(), program(h, "set", "ztest", "off", "--agent", name)
        if not code or not re.search("not known|does not know", said): wrong.append(f"set off for pi alone must be refused: {code} {said}")
        program(h, "set", "ztest", "off")
        if config(h, name).read_bytes() != list_: wrong.append("pi's list was changed")
    elif offers != ("auto" in ours) or (state not in ours) or (state == "off" and set(ours) != {"off"}): wrong.append(f"it is {ours} by our program, not {state}, and pi {'offers' if offers else 'does not offer'} it")
    if state is not None:
        # Every skill the model gets, and no other, is one our list says pi offers.
        found = json.loads(program(h, "list", "--agent", name, "--state", "auto", "--json", at=h / "w")[1])["data"]; ours = {s["name"] for s in found["skills"]}
        if ours != (theirs := set(re.findall(r"Zebra helper (\w+)", told))): wrong.append(f"our program says pi has {sorted(ours)}, and it has {sorted(theirs)}")
    if kind in ("more only", "more one", "more first"):
        # Off, on again and back, for a skill that is only where pi's list says.
        was = config(h, name).read_bytes()
        for turn, command in enumerate((("set", "ztest", "off", "--agent", name), ("set", "ztest", "auto", "--agent", name), ("undo",), ("undo",))):
            code, said = program(h, *command); agent.ask(h, f"{tag}.{turn}", "hello")
            offers = any("Zebra helper ztest" in f.read_text(errors="replace") for f in (SENT / f"{tag}.{turn}").glob("*.json"))
            if code or offers != (turn in (1, 3)): wrong.append(f"after {' '.join(command)} pi {'offers' if offers else 'does not offer'} it: {code} {said}")
        if config(h, name).read_bytes() != was: wrong.append("two undos must leave pi's list as it was")
    if kind == "more kept":
        # Off that could not come about, because the list keeps the second copy on, is refused before anything is written, also when it is made again.
        put(config(h, name), {"skills": ["~/more"]})
        if any(program(h, *command)[0] for command in (("set", "ztest", "off", "--agent", name), ("undo",))): wrong.append("off and undo must work while no entry keeps a copy on")
        put(config(h, name), {"skills": ["~/more", "+~/more/ztest"]}); was = config(h, name).read_bytes()
        for command in (("set", "ztest", "off", "--agent", name), ("redo",)):
            code, said = program(h, *command)
            if not code or '"+~/more/ztest"' not in said or config(h, name).read_bytes() != was: wrong.append(f"{command[0]} must be refused, with the entry that decides: {code} {said}")
    return tag, wrong, {}


def settings(h): return {k: (h / v).read_bytes() if (h / v).exists() else None for k, v in CONFIG.items()}


def skills(h):
    return {str(p.relative_to(h)): os.readlink(p) if p.is_symlink() else p.read_bytes()
            for d in SKILLS for p in sorted((h / d).rglob("*")) if (p.is_symlink() or p.is_file()) and "/.system/" not in str(p)}


def case(name, kind):
    tag = f"{name}-{kind}"
    h = new_home(tag)
    folder = h / ".agents/skills/ztest"
    wrong, seen = [], {}
    # Every settings file has something of the person's own in it, with a comment where the format has them.
    put(h / CONFIG["claude"], '{\n  "model": "claude-haiku-5-5",\n  "skillOverrides": { "zother": "off" }\n}\n')
    put(h / CONFIG["codex"], "# mine\n[tui]\nnotifications = false # keep\n")
    put(h / CONFIG["pi"], '{ "skills": ["-/tmp/zother"] }\n')
    put(h / CONFIG["opencode"], {"permission": {"skill": {"zother": "deny"}}})
    put(h / CONFIG["grok"], '[skills]\ndisabled = ["zother"] # mine\n')
    if hasattr(AGENTS[name], "ready"): AGENTS[name].ready(h, tag)
    if kind == "copies":
        for copy in (".codex/skills/ztest", ".pi/agent/skills/ztest", ".claude/skills/zz-other-folder"): skill(h / copy, "ztest")
    if kind == "linked":
        shutil.move(folder, h / "src-ztest")
        folder.symlink_to("../../src-ztest")

    called = "ztest"
    if kind == "renamed":
        if name in FOLDER_NAMED: called = "paper"
        shutil.move(folder, folder.with_name("paper"))
        (h / ".claude/skills/ztest").unlink()
        skill(h / ".agents/skills/zpaper", "paper")
        for k in ("paper", "zpaper"): (h / ".claude/skills" / k).symlink_to(f"../../.agents/skills/{k}")

    def expect(phase, want):
        seen[phase] = got = look(name, h, tag, phase, called)
        if got["by hand"] is None: wrong.append(f"{phase}: the agent did not show that it handled the command a person typed")
        for key, value in want.items():
            if got[key] != value: wrong.append(f"{phase}: {key} is {got[key]}, not {value}")

    def do(*command):
        code, said = program(h, *command)
        if code: wrong.append(f"{' '.join(command)}: {said}")

    def same(after, was, had):
        """Every file is as it was. Codex's key in the skill, once `set auto` turned it, is this program's to leave."""
        now, have = settings(h), skills(h)
        if after == "auto": have = {k: v for k, v in have.items() if k in had or v != b"policy:\n  allow_implicit_invocation: true\n"}
        wrong.extend(f"after {after} {CONFIG[k]} is not as it was" for k in was if was[k] != now[k])
        wrong.extend(f"after {after} {k} is not as it was" for k in sorted({*had, *have}) if had.get(k) != have.get(k))

    shown = {"other skills listed": True, "listed": True, "menu": True}
    # With two copies of one name Codex does not know which one a person means, also before.
    if tag != "codex-copies": shown["by hand"] = True
    off = {"other skills listed": True, "listed": False, "menu": name == "opencode", "by hand": name == "opencode"}
    expect("before", shown)
    was, had = settings(h), skills(h)
    if kind == "alone":
        do("set", "ztest", "off", "--agent", name)
        expect("off alone", off)
        do("set", "ztest", "auto", "--agent", name)
        expect("on alone", seen["before"])
        same("auto", was, had)
        was, had = settings(h), skills(h)
        others = [k for k in AGENTS if k != name]
        for k in others: do("set", "ztest", "off", "--agent", k)
        expect("others off", seen["before"])
        for _ in others: do("undo")
    else:
        do("set", "ztest", "ask" if kind == "ask" else "off")
        expect("after", {**shown, "listed": False} if kind == "ask" else off)
        if kind == "plain":
            # An installer writes the folder as its author made it. That stays through the undo.
            shutil.rmtree(folder)
            skill(folder, "ztest", "2")
            had = skills(h)
            expect("installed again", off)
        do(*(("set", "ztest", "auto") if kind == "copies" else ("undo",)))
    same("auto" if kind == "copies" else "undo", was, had)
    expect("back", seen["before"])
    return tag, wrong, seen


@contextlib.contextmanager
def served(folder):
    """Makes `folder` a git repo, has git's own server give it out for a while, and gives the settings by which git finds it there as x/src on GitHub."""
    for args in ("init -q", "add -A", "-c user.name=a -c user.email=a@example.org commit -qm x"): subprocess.run(["git", "-C", str(folder), *args.split()], check=True)
    with socket.create_server(("127.0.0.1", 0)) as s: port = s.getsockname()[1]
    server = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={port}", f"--base-path={folder.parent}", "--export-all", "--reuseaddr"], stderr=subprocess.DEVNULL)
    time.sleep(1)
    try: yield f'[url "git://127.0.0.1:{port}/"]\n\tinsteadOf = https://github.com/x/\n'
    finally: server.terminate(); server.wait()


def added(name, kind):
    tag, wrong, seen = f"{name}-{kind}", [], {}
    h = new_home(tag)
    (h / "src").mkdir(); shutil.move(h / ".agents/skills/ztest", h / "src/ztest-main"); (h / ".claude/skills/ztest").unlink()
    # An agent is on this Mac when the folder of its settings is there.
    if name != "claude": put(h / CONFIG[name], "{}\n" if CONFIG[name].endswith(".json") else "# mine\n")
    if name == "grok": MORE[h] = {"GROK_FOLDER_TRUST": "0"}
    if kind == "added-moved": MORE[h] = {VARIABLE[name]: str(h / "moved")}; skill(h / "moved/skills/zkeep", "zkeep")
    if hasattr(AGENTS[name], "ready"): AGENTS[name].ready(h, tag)
    def all_of(): return settings(h), skills(h), sorted(os.listdir(h / "moved/skills")) if kind == "added-moved" else [], sorted(str(p.relative_to(h)) for p in (h / "w").rglob("*") if ".git" not in p.parts)
    def expect(phase, there):
        got = seen[phase] = look(name, h, tag, phase, "ztest")
        if not got["other skills listed"] or (got["listed"], got["menu"]) != (there, there) or there and not got["by hand"]: wrong.append(f"{phase}: {got}")
    def do(*command):
        code, said = program(h, *command, at=h / "w")
        if code: wrong.append(f"{' '.join(command)}: {said}")
    expect("before", False)
    was = all_of()
    if kind == "added-git":
        with served(h / "src") as settings_of_git:
            put(h / ".gitconfig", settings_of_git)
            do("add", "x/src", "ztest", "--trust")
            if "from = " not in (h / ".agents/wants.toml").read_text(): wrong.append("no line says where it is from")
            # A newer version comes, and the agent is still to start it only when asked.
            expect("added", True); do("set", "ztest", "ask"); page = h / "src/ztest-main/SKILL.md"; page.write_text(page.read_text() + "Newer.\n")
            subprocess.run(["git", "-C", str(h / "src"), "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qam", "y"], check=True); do("update", "ztest")
            got = seen["updated"] = look(name, h, tag, "updated", "ztest")
            if not got["other skills listed"] or got["listed"] or not got["menu"] or not got["by hand"] or "Newer." not in (h / ".agents/skills/ztest/SKILL.md").read_text(): wrong.append(f"updated: {got}")
            do("undo"); do("undo")
    else: do("add", "../src/ztest-main", *(["--here"] if kind == "added-here" else []))
    expect("after", True)
    do("undo")
    if all_of() != was: wrong.append("after undo something is not as it was")
    expect("back", False)
    return tag, wrong, seen


def installed(name, kind):
    tag, wrong, seen = f"{name}-{kind}", [], {}
    h = new_home(tag)
    agent = AGENTS[name]
    put(h / CONFIG[name], {} if CONFIG[name].endswith(".json") else "")
    if name == "grok": MORE[h] = {"GROK_FOLDER_TRUST": "0"}
    if name == "pi": agent.provider(h, tag)
    if hasattr(agent, "ready"): agent.ready(h, tag)

    def expect(phase, present):
        # Claude Code prints the menu when a session starts. Its only endpoint is the local recorder.
        out = agent.ask(h, tag, "hello") if name == "claude" else ""
        names = seen[phase] = agent.names(h, out)
        if not names or "zkeep" not in names or ("skill-studio" in names) != present:
            wrong.append(f"{phase}: {names}")

    expect("before", False)
    was = skills(h)
    code, said = program(h, "skill", "--json")
    if code: return tag, [said], seen
    expect("installed", True)
    code, said = program(h, "undo", json.loads(said)["undo"])
    if code or skills(h) != was: wrong.append(f"undo did not restore the skills: {said}")
    expect("after undo", False)
    return tag, wrong, seen


def removed(name, kind):
    tag, wrong, seen = f"{name}-{kind}", [], {}
    h = new_home(tag)
    if name != "claude": put(h / CONFIG[name], "{}\n" if CONFIG[name].endswith(".json") else "# mine\n")
    if name == "grok": MORE[h] = {"GROK_FOLDER_TRUST": "0"}
    if hasattr(AGENTS[name], "ready"): AGENTS[name].ready(h, tag)
    def expect(phase, there):
        got = seen[phase] = look(name, h, tag, phase, "ztest")
        if not got["other skills listed"] or (got["listed"], got["menu"]) != (there, there) or there and not got["by hand"]: wrong.append(f"{phase}: {got}")
    expect("before", True)
    was = settings(h), skills(h)
    for command, there in (("remove", "ztest"), False), (("undo",), True):
        code, said = program(h, *command, at=h / "w")
        if code: wrong.append(f"{' '.join(command)}: {said}")
        expect(command[0], there)
    if (settings(h), skills(h)) != was: wrong.append("after undo something is not as it was")
    return tag, wrong, seen


# Below each header is a line that looks like a key at fault, and a `---` that is a rule on the page: `fix` leaves both alone.
def head(*lines, open="---\n", close="\n---\n"): return open + "\n".join(lines) + close + "ZBODY\n\nNote: a: b\n\n---\n\nmore\n"
def about(text): return lambda n, more: head(f"name: {n}", f"description: {text.replace('TEXT', 'Zebra helper ' + n)}", *more)
def also(*lines, open="---\n", close="\n---\n"): return lambda n, more: head(f"name: {n}", f"description: Zebra helper {n}", *lines, *more, open=open, close=close)
def bare(*lines): return lambda n, more: head(f"name: {n}", *lines, *more)


# Every fault people make in a header, by a name for it: what the file holds for the skill `n`, with the lines `more` in its header. Those of UNSAID have no description our program could keep.
HEADERS = {
    "good": also(), "no-header": lambda n, more: f"Zebra helper {n}\n", "late": also(open="\n---\n"), "space-open": also(open=" ---\n"), "space-close": also(close="\n ---\n"), "space-after": also(open="--- \n", close="\n--- \n"),
    "no-end": lambda n, more: head(f"name: {n}", f"description: Zebra helper {n}", *more, close="").partition("ZBODY")[0] + "\nZBODY\n", "no-end-rule": also(close="\n\n"), "end-longer": also(close="\n----\n"), "end-text": also(close="\n--- x\n"),
    "comment": about("TEXT: a\n# note"), "comment-inside": about("TEXT: a\n  # note"), "hash": about("TEXT: a # note"),
    "bullet": about("- TEXT"), "question": about("? TEXT"), "pipe": about("| TEXT"), "and": about("& TEXT"), "single": about("TEXT: \"it's\""), "number-hash": bare("description: 42 # note"), "mark": also(open="\ufeff---\n"), "windows": lambda n, more: about("TEXT: a")(n, more).replace("\n", "\r\n"),
    "colon": about("TEXT. Use when: asked"), "colon-blanks": about("  TEXT. Use when: asked  "), "colon-tab": lambda n, more: head(f"name: {n}", f"description:\tZebra helper {n}. Use when: asked\t", *more), "colon-star": about("**TEXT**: a"), "colon-last": about("TEXT, use when:"), "colon-wrap": about("TEXT. Use when: a\n  and more"), "colon-below": about("TEXT\n  Use when: a"), "colon-below-sign": about("@TEXT\n  Use when: a"), "colon-key": also("compatibility: needs: node"), "colon-hyphen": also("allowed-tools: Bash(git: *)"),
    "bracket": about("[TEXT] more"), "brace": about("{x} TEXT"), "bracket-colon": about("[x] TEXT: a"), "bracket-hyphen": also("argument-hint: [a] [b]"), "bracket-whole": about("[TEXT]"), "bracket-open": about("[TEXT"), "bracket-inner": about("[a: b] TEXT"), "bracket-in-bracket": also("argument-hint: [foo [bar] baz"), "bracket-in-brace": also("argument-hint: {foo [bar] baz} x"), "hint-pair": also("argument-hint: [file] (default: all)"), "hint-question": also("argument-hint: ? a"), "hint-question-colon": also("argument-hint: ? a: b"), "inner-pair": also("metadata:", "  note: [option] (default: all)"), "at": about("@TEXT"), "tick": about("`TEXT` more"),
    "star": about("*TEXT* more"), "percent": about("%TEXT"), "greater": about("> TEXT"), "tag": about("!x TEXT"), "anchor": about("&x TEXT"),
    "quote": about('"TEXT'), "quote-single": about("'TEXT"), "quote-early": about('"TEXT" more'), "quote-inside": about("'TEXT, it's more'"), "backslash": about('"TEXT \\d"'),
    "tab": also("metadata:", "\tauthor: me"), "indented": lambda n, more: head(f"name: {n}", f"  description: Zebra helper {n}", *more), "no-space": lambda n, more: head(f"name: {n}", f"description:Zebra helper {n}", *more), "junk": also("some words"),
    "twice": lambda n, more: head(f"name: {n}", "description: a", f"description: Zebra helper {n}", *more), "twice-other": also("license: a", "license: b"),
    "none": bare("license: MIT"), "empty": bare("description:"), "blank": bare('description: ""'), "list": bare("description:", "  - a"), "number": bare("description: 42"),
    "no-name": lambda n, more: head(f"description: Zebra helper {n}", *more), "name-empty": lambda n, more: head("name:", f"description: Zebra helper {n}", *more), "name-number": lambda n, more: head(f"name: {len(n)}", f"description: Zebra helper {n}", *more), "name-hash": lambda n, more: head("name: # TODO", f"description: Zebra helper {n}", *more), "name-other": lambda n, more: head(f"name: {n}-other", f"description: Zebra helper {n}", *more),
    "alias": lambda n, more: head(f"name: {n}", f"x: &s Zebra helper {n}", "description: *s", *more), "alias-far": also("license: &s MIT", "compatibility: *s", "argument-hint: a: b"), "alias-none": also("compatibility: *s"), "tag-own": about("!!str TEXT"),
    "folded": lambda n, more: head(f"name: {n}", "description: >-", f"  Zebra helper {n}", "  more", "argument-hint: [a] [b]", *more), "wrapped": lambda n, more: head(f"name: {n}", f"description: Zebra helper {n}", "  more", "argument-hint: [a] [b]", *more), "tab-hash": about("TEXT: a\t# note"),
    "question-colon": about("? TEXT: a"), "pipe-colon": about("| TEXT: a"), "bullet-colon": about("- TEXT: a"), "at-colon": about("@TEXT: a"), "inner-colon": also("metadata:", "  author: me", "  note: when: needed"), "inner-bracket": also("metadata:", "  a-b: [x] y"), "inner-star": also("metadata:", "  note: *x y"),
    "beside-inner": lambda n, more: about("TEXT: a")(n, ["metadata:", "  author: me", '  version: "1.0"', *more]), "beside-quotes": also('license: "a \\"b\\" c"', "compatibility: needs: it's"),
    "label-wrap": about("[CLI] TEXT\n  Use when: a patch is ready"), "label-colon": about("[beta]: TEXT"), "label-dash": about("[draft] - TEXT, use when: changing docs"), "label-pair": about("[CLI] TEXT: for a team"), "quote-pair": about('"TEXT" skill: for a team'), "tools-colon": also("allowed-tools: [Read, Bash(git: *)]"), "inner-bracket-pair": also("metadata:", "  note: [file] [mode: safe]"), "meta-author": also("metadata: author: Jane"),
    "emoji": about("🎉 TEXT: a party"), "important": about("IMPORTANT: TEXT. Use when the user says: go"), "triggers": about('TEXT. Triggers: "a b", "c d"'), "quote-middle": about('TEXT, a "smart" search'), "link": about("TEXT, see [docs](https://example.com/a#b)"), "below-plain": lambda n, more: head(f"name: {n}", "description:", f"  Zebra helper {n}: a", *more), "block-colon": lambda n, more: head(f"name: {n}", "description: |", f"  Zebra helper {n}: a", "  Use when: b # c", *more), "rule-inside": about("TEXT --- and more"), "comment-between": also("# note: mine", "license: MIT # see: LICENSE"), "label-hash": about("[CLI] TEXT # note"), "tools-list": also("allowed-tools:", "  - Bash(git: *)", "  - Read"), "list-open": also("tags: [a, b"),
    "emoji-line": also("📚 Read the files."), "emoji-no-end": lambda n, more: "\n".join(["---", f"name: {n}", f"description: Zebra helper {n}", *more, "📚 Read the files.", ""]), "no-end-no-text": lambda n, more: "\n".join(["---", f"name: {n}", f"description: Zebra helper {n}", *more, ""]),
    "no-end-colon": lambda n, more: "\n".join(["---", f"name: {n}", f"description: Zebra helper {n}: more", *more, ""]), "no-end-bracket": lambda n, more: "\n".join(["---", f"name: {n}", f"description: [beta] Zebra helper {n}", *more, ""]),
    "rule-block": lambda n, more: head(f"name: {n}", "description: |-", f"  Zebra helper {n}", "  ---", "  more", *more), "rule-between": lambda n, more: head(f"name: {n}", "disable-model-invocation: True", f"description: Zebra helper {n} --- lines", "user-invocable: false"),
    **{f"word-{k}": (lambda line: lambda n, more: head(f"name: {n}", f"description: Zebra helper {n}", line))(line) for k, line in {"quoted": 'disable-model-invocation: "True"', "text": 'disable-model-invocation: "true"', "yes": "disable-model-invocation: yes", "mixed": "disable-model-invocation: tRuE", "hand": "user-invocable: False", "hand-quoted": 'user-invocable: "False"', "hand-no": "user-invocable: no"}.items()},
    "tools": also("allowed-tools:", "  - Bash", "  - Read"), "meta": also("metadata:", "  n: 3", "  l: [1, {a: b}]"), "meta-text": also("metadata: hello"),
}
UNSAID = ("no-header", "none", "empty", "blank", "list", "number", "number-hash", "bracket-whole")
# Where an agent tells its model the name and the description of the skill in the folder {n}. Codex leaves descriptions out of a long list, and gives them in its answer to a program.
HEARD = {"claude": r"^- ({n}(?: \(.*?\))?: .*)$", "pi": r"<name>([^<]*</name>\s*<description>[^<]*)</description>\s*<location>\S*/{n}/SKILL.md", "opencode": r"<id>{n}</id>\s*<name>([^<]*</name>\s*<description>[^<]*)</desc", "grok": r"^- (.*(?:\n  (?!Absolute).*)*)\n  Absolute path: \S*/{n}/SKILL.md"}


def headers(name, kind):
    tag, wrong = f"{name}-{kind}", []
    h = new_home(tag)
    MORE[h] = {"GROK_FOLDER_TRUST": "0"} if name == "grok" else {}
    put(h / CONFIG[name], {"skillListingBudgetFraction": .5} if name == "claude" else {} if CONFIG[name].endswith(".json") else "")
    if hasattr(AGENTS[name], "ready"): AGENTS[name].ready(h, tag)
    files = {f"zh-{asks}-{k}": h / (".claude/skills" if name == "claude" else ".agents/skills") / f"zh-{asks}-{k}/SKILL.md" for asks in ("auto", "ask") for k in HEADERS}
    for n, file in files.items(): file.parent.mkdir(); file.write_bytes(HEADERS[n.split("-", 2)[2]](n, ["disable-model-invocation: true"] if "-ask-" in n else []).encode())
    was = {n: file.read_bytes() for n, file in files.items()}

    def expect(phase, whole=()):
        """Compares each skill, and gives what our program says of it."""
        ours = {Path(s["path"]).name: s for s in json.loads(program(h, "list", "--json", at=h / "w")[1])["data"]["skills"]}
        out = AGENTS[name].ask(h, tag, "hello")
        told, menu = html.unescape("\n".join(f.read_text(errors="replace") for f in (SENT / tag).glob("*.json"))), AGENTS[name].names(h, out)
        (SENT / tag).rename(SENT / f"{tag}.{phase}")
        # Codex leaves out every description when they take too much room, and Grok Build cuts them.
        described = name != "grok" and "Zebra helper zh-auto-good" in told
        for n, s in ours.items():
            if n not in files: continue
            each = next(e for e in s["each"] if e["agent"] == name)
            # pi goes by the folder where the name is no text.
            called = n if name in FOLDER_NAMED or (name == "pi" and n.endswith("name-number")) else s["name"]
            if name == "codex": heard[phase, n] = AGENTS[name].about.get(str(files[n]))
            elif m := re.search(HEARD[name].replace("{n}", n), told.replace("\\n", "\n"), re.M): heard[phase, n] = m[1]
            got = bool(re.search(rf"{n}(?![\w-])", told)), called in menu
            # Claude Code leaves a skill that the person cannot start out of the person's list. Grok Build does not.
            if got != (each["state"] in ("auto", "agent-only"), each["loads"] and not (name == "claude" and each["state"] in ("agent-only", "off"))) or (each["refuses"] and name not in [a for x in s["header"]["faults"] for a in x["agents"]]): wrong.append(f"{phase}: {n} is {each['state']} by our program{', which says it is refused' if each['refuses'] else ''}, and the agent has it for its model, and in its list: {got}")
            text = json.dumps(s["about"])[1:-1]
            if n in whole and (s["header"] or n.split("-", 2)[2] not in UNSAID and (f"Zebra helper {n}" not in s["about"] or described and "-auto-" in n and s["about"] not in told and text not in told and json.dumps(text)[1:-1] not in told)): wrong.append(f"{phase}: {n} is not whole: {s['about']} {s['header']}")
        return ours

    heard = {}
    before = expect("before")
    can = [n for n in files if before[n]["header"] and before[n]["header"]["can_fix"]]
    # Of those only when asked three are mended and the others previewed, which goes by the same plan and takes less time.
    fixes = [n for n in can if "-ask-" not in n or n.split("-", 2)[2] in ("colon", "star", "at")]
    for n in files:
        code, said = program(h, "fix", str(files[n].parent), *(["--preview"] if n in can and n not in fixes else []))
        if bool(code) != bool(before[n]["header"] and n not in can) or (n not in fixes and files[n].read_bytes() != was[n]): wrong.append(f"fix {n}: {code} {said}")
        # Only lines with a fault are otherwise, and no line was added or taken.
        old, new = was[n].split(b"\n"), files[n].read_bytes().split(b"\n")
        if n in fixes and (len(old) != len(new) or not {i + 1 for i in range(len(old)) if old[i] != new[i]} <= {x["line"] for x in before[n]["header"]["faults"]}): wrong.append(f"fix {n} changed another line: {new}")
    expect("mended", fixes)
    for n in fixes:
        each = next(e for e in before[n]["each"] if e["agent"] == name)
        if each["state"] == "auto" and (not heard.get(("before", n)) or heard["before", n] != heard.get(("mended", n))): wrong.append(f"fix {n}: the agent had {heard.get(('before', n))}, and has {heard.get(('mended', n))}")
    # The one that was mended, and each that says yes or no in a word of its own.
    chosen = fixes[:1] + [n for n in files if n.startswith("zh-auto-word-")]
    for to in ("ask", "auto"):
        for n in chosen:
            code, said = program(h, "set", before[n]["name"], to)
            if code: wrong.append(f"set {n} {to}: {said}")
        for n, s in expect(to).items():
            each = next((e["state"] for e in s["each"] if e["agent"] == name), None)
            if n in chosen and each != to and not (name != "codex" and to == "auto" and each == "agent-only" and "hand" in n): wrong.append(f"set {n} {to}: it is {each}")
    for _ in range(2 * len(chosen)): program(h, "undo")
    for _ in fixes:
        code, said = program(h, "undo")
        if code: wrong.append(f"undo: {said}")
    wrong.extend(f"after undo {n} is not as it was" for n in files if files[n].read_bytes() != was[n])
    if not any(line.startswith("before") for line in wrong): print(f"     {tag}: {sum(e['refuses'] for n in files for e in before[n]['each'] if e['agent'] == name)} of {len(files)} refused, {len(can)} can be mended")
    return tag, wrong, {}


def stand(h, tag, wrong, seen, phase, want, also={}, whom=()):
    """`want` is the state of the skill in the agents `whom`, or in all five, and `also` where another one holds."""
    whom = whom or list(AGENTS)
    with concurrent.futures.ThreadPoolExecutor(5) as pool: got = dict(zip(whom, pool.map(lambda name: look(name, h, f"{tag}.{name}", phase, "ztest"), whom)))
    ours = {e["agent"]: e["state"] for e in json.loads(program(h, "show", "ztest", "--json")[1])["data"]["skills"][0]["each"]}
    for name in whom:
        state = also.get(name, want)
        seen[f"{phase} {name}"] = got[name]
        # Only OpenCode's off leaves a person able to start it.
        if (got[name]["listed"], got[name]["by hand"]) != (state in ("auto", "agent-only"), state in ("auto", "ask") or name == "opencode"): wrong.append(f"{phase}: {name} should be {state}, and is {got[name]}")
        if ours[name] != state: wrong.append(f"{phase}: {name} is {ours[name]} by our program, not {state}")


def home_of_five(tag):
    h = new_home(tag)
    put(h / CONFIG["claude"], '{\n  "model": "claude-haiku-5-5"\n}\n'); put(h / CONFIG["codex"], "# mine\n"); put(h / CONFIG["pi"], "{}\n"); put(h / CONFIG["opencode"], "{}\n"); put(h / CONFIG["grok"], "")
    for name in ("opencode", "grok"): AGENTS[name].ready(h, f"{tag}.{name}")
    return h


def kept(kind):
    """What a person chose, after the skill is installed again and `apply`."""
    tag = f"kept-{kind}"
    h = home_of_five(tag)
    wrong, seen = [], {}
    folder, whom = {"opencode": (h / ".config/opencode/skills/ztest", ["opencode"]), "pi": (h / ".pi/agent/skills/ztest", ["pi"])}.get(kind, (h / ".agents/skills/ztest", []))
    if whom:
        shutil.rmtree(h / ".agents/skills/ztest"); (h / ".claude/skills/ztest").unlink()

    def install(more=""):
        if folder.exists(): shutil.rmtree(folder)
        skill(folder, "ztest"); put(folder / "SKILL.md", (folder / "SKILL.md").read_text().replace("---\n", "---\n" + more, 1))

    def do(*command, refused=False):
        code, said = program(h, *command)
        if bool(code) != refused: wrong.append(f"{' '.join(command)}: {said}")

    asks, hand = "disable-model-invocation: true\n", "user-invocable: false\n"
    # What the author wrote, the commands, what the next version says, and how the skill then stands.
    author, commands, newer, want, also = {
        "author": (asks, [("apply",), ("set", "ztest", "off", "--agent", "claude")], asks, "ask", {"claude": "off"}),
        "opencode": ("", [("set", "ztest", "off"), ("set", "ztest", "ask", "--agent", "opencode")], "", "ask", {}),
        "pi": ("", [("set", "ztest", "off")], "", "off", {}),
        "newer": ("", [("set", "ztest", "auto", "--agent", "pi")], asks, "ask", {}),
        "hand": (hand, [("set", "ztest", "off"), ("set", "ztest", "auto")], hand, "auto", {"claude": "agent-only", "grok": "agent-only"}),
    }[kind]
    install(author)
    if kind == "hand":
        do("set", "ztest", "ask")
        if "# Before Skill Studio, user-invocable was false\nuser-invocable: true\n" not in (folder / "SKILL.md").read_text(): wrong.append("the header does not say what user-invocable was")
        stand(h, tag, wrong, seen, "marked", "ask", {}, whom)
        for name in ("codex", "opencode"): do("set", "ztest", "auto", "--agent", name)
        stand(h, tag, wrong, seen, "marked-two", "ask", {"codex": "auto", "opencode": "auto"}, whom)
    for command in commands: do(*command)
    if kind == "pi": do("set", "ztest", "auto", "--agent", "pi", refused=True)
    if kind != "newer": stand(h, tag, wrong, seen, "chosen", want, also, whom)
    install(newer)
    do("apply")
    stand(h, tag, wrong, seen, "applied", want, also, whom)
    if "already matches" not in program(h, "apply")[1]: wrong.append("a second apply changes something")
    return tag, wrong, seen


def one(kind):
    """A choice for one agent, as all five agents take it."""
    tag = f"one-{kind}"
    h = home_of_five(tag)
    wrong, seen = [], {}

    def expect(phase, want, also={}): stand(h, tag, wrong, seen, phase, want, also)

    def do(*command, refused=False):
        was = settings(h), skills(h)
        code, said = program(h, *command)
        if bool(code) != refused: wrong.append(f"{' '.join(command)}: {said}")
        if refused and ((settings(h), skills(h)) != was or f"set ztest {command[2]}" not in said): wrong.append(f"{' '.join(command)} was refused, and changed something or did not say how to do it for every agent: {said}")

    expect("before", "auto")
    was = settings(h), skills(h)
    if kind == "auto":
        do("set", "ztest", "ask")
        for name in ("codex", "opencode"): do("set", "ztest", "auto", "--agent", name)
        for name in ("claude", "pi", "grok"): do("set", "ztest", "auto", "--agent", name, refused=True)
        expect("after", "ask", {"codex": "auto", "opencode": "auto"})
        for _ in range(3): do("undo")
    elif kind == "many":
        do("set", "zkeep", "ztest", "off", "--agent", "codex")
        expect("after", "auto", {"codex": "off"})
        if seen["after codex"]["other skills listed"]: wrong.append("after: codex still lists the other skill")
        do("undo")
    else:
        for name in ("pi", "grok"): do("set", "ztest", "ask", "--agent", name, refused=True)
        do("set", "ztest", "ask", "--agent", kind)
        expect("after", "auto", {kind: "ask"})
        do("undo")
    if (settings(h), skills(h)) != was: wrong.append("after undo something is not as it was")
    expect("back", "auto")
    return tag, wrong, seen


def limited(name, kind):
    """Whether `limit AGENT all` really holds every description, whatever the last list was written under."""
    tag = f"{name}-{kind}"
    h, agent = new_home(tag), AGENTS[name]
    whole = {f"zl{i:02}": f"Zebra helper {i:02} " + "long words " * 35 + "end" for i in range(60)}
    for n, text in whole.items(): put(h / (".claude/skills" if name == "claude" else ".agents/skills") / n / "SKILL.md", f"---\nname: {n}\ndescription: {text}\n---\nZBODY\n")
    mine = '{\n  "skillListingBudgetFraction": 0.0050,\n  "cleanupPeriodDays": 30\n}\n' if name == "claude" else "# mine\n[skills]\nmax_context_tokens = 900 # small\n"
    put(config(h, name), mine)
    wrong, seen = [], {}

    def given(phase):
        agent.ask(h, f"{tag}-{phase}", "hi")
        sent = "".join(f.read_text(errors="replace") for f in (SENT / f"{tag}-{phase}").glob("*.json"))
        seen[phase] = sum(text in sent for text in whole.values())
        return seen[phase]

    if given("before") == 60: wrong.append(f"the list was not cut before: {seen}")
    was = config(h, name).read_bytes()
    code, said = program(h, "limit", name, "--json", at=h / "w")
    told = json.loads(said)
    seen["value"] = told["data"]["all"]
    if config(h, name).read_bytes() != was or ["limit", name, "all"] not in [n["args"] for n in told["next"]]: wrong.append(f"limit {name} changed something, or did not offer all: {said}")
    program(h, "limit", name, "0.0001" if name == "claude" else "30", at=h / "w")
    code, said = program(h, "limit", name, "all", at=h / "w")
    if code: wrong.append(f"limit {name} all: {said}")
    if given("after") != 60: wrong.append(f"{60 - seen['after']} descriptions are still cut after `all`: {said}")
    code, said = program(h, "limit", name, at=h / "w")
    if "Every description was whole" not in said: wrong.append(f"the new list is not said to be whole: {said}")
    for _ in range(2): program(h, "undo", at=h / "w")
    if config(h, name).read_bytes() != was: wrong.append("undo did not give the settings back as they were")
    if given("back") != seen["before"]: wrong.append(f"after undo the list is not cut as before: {seen}")
    return tag, wrong, seen


def tried(job):
    """A case that breaks off is a miss, and the others go on."""
    try: return job[0](*job[1:])
    except Exception as e: return "-".join([job[0].__name__, *map(str, job[1:])]), [f"the case broke off: {e!r}"], {}


if __name__ == "__main__":
    try:
        jobs = [(one, k) for k in ("claude", "codex", "opencode", "auto", "many")] + [(kept, k) for k in ("author", "opencode", "pi", "newer", "hand")] + [(case, a, k) for a in AGENTS for k in ("plain", "copies", "linked", "alone", "ask", "renamed")] + [(set_up, a, k) for k, whom in SETUPS.items() for a in whom] + [(limited, a, "limit") for a in ("claude", "codex")] + [(by_path, "pi", k) for k in PATHS] + [(added, a, "added") for a in AGENTS] + [(added, a, "added-here") for a in ("claude", "codex")] + [(added, a, "added-git") for a in ("claude", "codex")] + [(added, "claude", "added-moved")] + [(installed, a, "skill") for a in AGENTS] + [(removed, a, "removed") for a in AGENTS] + [(headers, a, "headers") for a in AGENTS]
        jobs = [job for job in jobs if not sys.argv[5:] or job[1] in sys.argv[5:] or "-".join([job[0].__name__] * (len(job) == 2) + list(job[1:])) in sys.argv[5:] or (job[0] is by_path and f"{job[1]}-path" in sys.argv[5:])]
        missed = 0
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for tag, wrong, seen in pool.map(tried, jobs):
                missed += bool(wrong)
                print(f"{'MISS' if wrong else 'ok  '} {tag}", flush=True)
                for line in wrong: print("       " + line.strip())
        print(f"{len(jobs)} cases, {missed} misses")
    finally:
        recorder.kill()
    sys.exit(1 if missed else 0)
