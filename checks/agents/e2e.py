"""Asks five real agents whether `set` does what it says, and whether `undo` brings every byte back.

Usage: e2e.py PROGRAM PI GROK FOLDER [AGENT...]
  PROGRAM  the built skill-studio
  PI       pi's own file `dist/bundle/cli.js`, since its installer's starter looks for pi in the home folder
  GROK     the Grok Build program: https://registry.npmjs.org/@xai-official/grok-darwin-arm64 has it, packed with brotli.
           Take 1.0.122 or later: the one tagged `latest` there (0.1.220) does not know the setting
  FOLDER   a new folder for the throwaway homes, what the agents sent and what they said
`claude`, `codex` and `opencode` are taken from PATH. No agent gets an account or reaches a model: recorder.py stands in for the
model and saves each request, and what counts is what the agent wrote into it. Cursor needs an account, so it is not here.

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
"""
import base64, concurrent.futures, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request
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


def env_of(h, more={}):
    return {**KEEP, "HOME": str(h), "XDG_CONFIG_HOME": str(h / ".config"), "XDG_DATA_HOME": str(h / ".local/share"), "XDG_STATE_HOME": str(h / ".local/state"), "XDG_CACHE_HOME": str(h / ".cache"), **more}


def run(h, cmd, env={}, said="", limit=75):
    try:
        r = subprocess.run(cmd, cwd=h / "w", env=env_of(h, env), input=said, capture_output=True, text=True, timeout=limit)
        return r.stdout + "\n#ERR " + r.stderr
    except subprocess.TimeoutExpired as x:
        return "#TIMEOUT " + str(x.stdout)[-1500:] + str(x.stderr)[-1500:]


class Claude:
    by_hand = "/"

    def ask(self, h, tag, prompt):
        return run(h, ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", "claude-haiku-5-5"],
                   {"ANTHROPIC_BASE_URL": url(tag), "ANTHROPIC_API_KEY": "sk-ant-x", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_MAX_RETRIES": "0"})

    def menu(self, h, out, called):
        for line in out.splitlines():
            if '"subtype":"init"' in line: return called in json.loads(line).get("slash_commands", [])


class Codex:
    by_hand = "$"

    def ask(self, h, tag, prompt):
        provider = f'model_providers.rec={{name="rec",base_url="{url(tag)}",wire_api="responses",env_key="K",request_max_retries=0,stream_max_retries=0}}'
        return run(h, ["codex", "exec", "--skip-git-repo-check", "-c", 'model_provider="rec"', "-c", provider, prompt], {"K": "x", "CODEX_HOME": str(h / ".codex")})

    def menu(self, h, out, called):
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
                if answer.get("id") == 2: return any(k["name"] == called and k.get("enabled", True) for d in answer["result"]["data"] for k in d["skills"])
        finally:
            stop.cancel()
            p.kill()


class Pi:
    by_hand = "/skill:"
    env = {"PI_OFFLINE": "1"}

    def ask(self, h, tag, prompt):
        put(h / ".pi/agent/models.json", {"providers": {"rec": {"baseUrl": url(tag), "api": "openai-completions", "apiKey": "x", "models": [{"id": "m"}]}}})
        return run(h, [NODE, PI, "-p", "--provider", "rec", "--model", "m", prompt], self.env)

    def menu(self, h, out, called):
        answer = run(h, [NODE, PI, "--mode", "rpc", "--provider", "rec", "--model", "m"], self.env, '{"id":"1","type":"get_commands"}\n', 30)
        return f'"skill:{called}"' in answer if "get_commands" in answer else None


class OpenCode:
    def ready(self, h, tag):
        """OpenCode names its model in the file that also holds the setting under test."""
        file = h / CONFIG["opencode"]
        settings = json.loads(file.read_text())
        settings["provider"] = {"rec": {"npm": "@ai-sdk/openai-compatible", "name": "rec", "options": {"baseURL": url(tag), "apiKey": "x"}, "models": {"m": {"name": "m"}}}}
        put(file, settings)

    def ask(self, h, tag, prompt): return run(h, ["opencode", "run", "--standalone", "-m", "rec/m", prompt])

    def serve(self, h, use):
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
                with urllib.request.urlopen(asked, timeout=30) as answer: data = answer.read()
                return json.loads(data) if data else None

            for _ in range(40):
                listed = [k["id"] for k in call("/api/skill")["data"]]
                if "zkeep" in listed: return use(call, listed)
                time.sleep(.2)
        finally:
            p.kill()

    def menu(self, h, out, called): return self.serve(h, lambda call, listed: called in listed)

    def load(self, h, called):
        def use(call, listed):
            session = call("/api/session", {"model": {"providerID": "rec", "id": "m"}})
            try: call(f"/api/experimental/session/{session.get('data', session)['id']}/skill", {"id": called})
            except urllib.error.HTTPError as e: return f"{e.code} {e.read()[:200]}"
            time.sleep(3)
        return str(self.serve(h, use))


class Grok:
    by_hand = "/"

    def ready(self, h, tag):
        put(h / CONFIG["grok"], f'[cli]\nauto_update = false\n[models]\ndefault = "m"\n[model.m]\nmodel = "m"\nname = "m"\nbase_url = "{url(tag)}"\napi_key = "x"\n' + (h / CONFIG["grok"]).read_text())

    def ask(self, h, tag, prompt): return run(h, [GROK, "-p", prompt, "--output-format", "stream-json"], {"GROK_MODELS_BASE_URL": url(tag), "XAI_API_KEY": "x", "GROK_TELEMETRY_TRACE_UPLOAD": "0"})

    def menu(self, h, out, called):
        answer = run(h, [GROK, "inspect"], {"GROK_TELEMETRY_TRACE_UPLOAD": "0"})
        return any(called in line.split() and "[disabled]" not in line for line in answer.splitlines()) if "Skills" in answer else None


AGENTS = {"claude": Claude(), "codex": Codex(), "pi": Pi(), "opencode": OpenCode(), "grok": Grok()}


FOLDER_NAMED = ("claude", "opencode")  # what a person types there is the folder's name


def program(h, *args):
    r = subprocess.run([PROGRAM, *args], cwd=h, env={"HOME": str(h), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=60)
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
    elif re.search(rf"Skill \W*{called}\W* is disabled", typed) or line and f'"{line}"' in got: started = False
    others = [k for k in OTHERS if (h / ".agents/skills" / k).exists()]
    # Codex leaves the descriptions out when they take too much room.
    def lists(skill): return f"Zebra helper {skill}" in told or f"- {skill}: (file:" in told
    return {"other skills listed": all(lists(OTHERS[k]) for k in others), "listed": lists("ztest"), "menu": menu, "by hand": started}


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


try:
    jobs = [(a, k) for a in AGENTS if not sys.argv[5:] or a in sys.argv[5:] for k in ("plain", "copies", "linked", "alone", "ask", "renamed")]
    missed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for tag, wrong, seen in pool.map(lambda job: case(*job), jobs):
            missed += bool(wrong)
            print(f"{'MISS' if wrong else 'ok  '} {tag}", flush=True)
            for line in wrong: print("       " + line.strip())
    print(f"{len(jobs)} cases, {missed} misses")
finally:
    recorder.kill()
sys.exit(1 if missed else 0)
