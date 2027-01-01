"""Holds the tools of `skill-studio mcp` against the commands they stand for, as an agent uses them.

Usage: mcp.py PROGRAM. It works in temporary homes, without a network. Beside each check stands what to change in the program when it fails.
"""
import json, os, pty, subprocess, sys, tempfile, time
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
wrong = []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:1500])


class Agent:
    """A client that starts the server as an agent does. `env` is all that the server gets."""
    def __init__(self, folder, env):
        self.last = 0
        self.server = subprocess.Popen([PROGRAM, "mcp"], cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.hello = self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "check", "version": "1"})
        self.send(method="notifications/initialized")

    def send(self, **what): self.server.stdin.write(json.dumps({"jsonrpc": "2.0", **what}) + "\n"); self.server.stdin.flush()

    def ask(self, method, **params):
        self.last += 1; self.send(id=self.last, method=method, params=params)
        return json.loads(self.server.stdout.readline())

    def call(self, tool, **given): return self.ask("tools/call", name=tool, arguments=given)["result"]
    def end(self): self.server.stdin.close(); return self.server.wait(timeout=20)


def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def text_of(name): return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n"


def home_with(base, skills):
    home = Path(tempfile.mkdtemp(dir=base)).resolve()
    for n in skills: write(home / ".agents/skills" / n / "SKILL.md", text_of(n))
    for folder in (".claude", ".codex"): (home / folder).mkdir()
    (home / ".claude/skills").symlink_to(home / ".agents/skills")
    return home, {"HOME": str(home), "PATH": "/usr/bin:/bin", "SHELL": "/bin/zsh"}


def run(home, env, *args): return json.loads(subprocess.run([PROGRAM, *args, "--json"], cwd=home, env=env, capture_output=True, text=True).stdout)


def what_an_agent_does(base):
    home, env = home_with(base, ("pdf", "notes")); agent = Agent(home, env)
    tools = {t["name"]: t for t in agent.ask("tools/list")["result"]["tools"]}
    commands = {c["name"] for c in run(home, env, "help")["data"]} - {"help", "version", "mcp", "open"}
    # When this fails: `as_tools` and `tool_of`.
    case(f"each of the {len(commands)} commands is a tool", set(tools) == commands, set(tools) ^ commands)
    case("a tool that only looks says so", tools["look"]["annotations"]["readOnlyHint"] is True and tools["set"]["annotations"] == {"readOnlyHint": False, "destructiveHint": True}, tools["set"])
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    # When this fails: `as_typed` or `answered`.
    for tool, given, words in (("look", {}, ["look"]), ("list", {"text": "pdf", "agent": "codex", "limit": 1}, ["list", "pdf", "--agent", "codex", "--limit", "1"]), ("show", {"name": "pdf"}, ["show", "pdf"]), ("uses", {"days": 7}, ["uses", "--days", "7"])):
        got, want = agent.call(tool, **given), run(home, env, *words)
        same = lambda a: json.dumps({k: v for k, v in a.items() if k != "data"} | {"data": {k: v for k, v in a["data"].items() if k not in ("watch", "counted", "checked")}})
        case(f"{tool} answers as the command does, as an object and as text", same(got["structuredContent"]) == same(want) and json.loads(got["content"][0]["text"]) == got["structuredContent"] and not got.get("isError"), (got, want))
    off = agent.call("set", names=["pdf", "notes"], state="off")["structuredContent"]
    case("two skills go off in one change that names its undo", off["end"] == "Done" and off["undo"] and all(e["state"] == "off" for n in ("pdf", "notes") for k in run(home, env, "show", n)["data"]["skills"] for e in k["each"]), off)
    back = agent.call("undo", id=off["undo"]); now = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    case("undo with that ID brings every file back", back["structuredContent"]["end"] == "Done" and all(now.get(p) == was for p, was in before.items()), back)
    made = agent.call("new", name="poem", text=text_of("poem") + 'It\'s "quoted" and $HOME stays.\n')
    case("new writes the text as it was given", made["structuredContent"]["end"] == "Done" and (home / ".agents/skills/poem/SKILL.md").read_text().endswith('It\'s "quoted" and $HOME stays.\n'), made)
    no = agent.call("show", name="nothere")
    case("a command that fails is an error with its answer", no["isError"] is True and no["structuredContent"]["end"] == "Failed", no)
    # A tool that ignored what it does not know would do more than was asked for.
    odd = [agent.call("remove", names=["pdf"], only_claude=True), agent.call("set", names=["pdf"]), agent.call("remove", names=["--here"]), agent.call("remove", names=["pdf"], here=None), agent.call("undo", id=None), agent.call("update", names=[])]
    case("an argument that is not known, missing, null or an empty list, and an option in the place of a name, change nothing", all(o["isError"] for o in odd) and all((home / ".agents/skills" / n).exists() for n in ("pdf", "poem")), odd)
    case("the server ends when its agent goes", agent.end() == 0)


def a_long_list(base):
    home, env = home_with(base, [f"skill-{i}" for i in range(60)]); agent = Agent(home, env)
    got = agent.call("list")["structuredContent"]
    # When this fails: `shortened`.
    case("a list too long for an agent has its words and says how to ask for less", got["data"] is None and "skill-59" in got["said"] and "limit" in got["cut"] and len(json.dumps(got)) < 40000, str(got)[:300])
    agent.end()
    # Three that are too long in words as well: many names, many offers, and a text of quotes, each two characters in JSON.
    names = [f"{'long-' * 11}{i}" for i in range(600)]; home, env = home_with(base, [*names, "table"]); repo = home / "shop"
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    write(repo / ".agents/skills/table/SKILL.md", text_of("table") + "".join(json.dumps({"id": f"{i}", "name": f"row {i}", "of": "table"}) + "\n" for i in range(1800)))
    agent = Agent(repo, env)
    for tool, given in (("list", {}), ("set", {"names": names, "state": "off", "agent": "codex", "here": True, "preview": True}), ("show", {"name": "table", "diff": True})):
        got = agent.call(tool, **given)["structuredContent"]; size = len(json.dumps(got, ensure_ascii=False, separators=(",", ":")))
        case(f"{tool}: an answer too long in words as well keeps the beginning of them, and says so", len(got["said"]) > 5000 and "beginning" in got["cut"] and 38000 < size <= 40000, (size, len(got["said"]), len(got["next"]), got["cut"]))
    agent.end()


def from_the_dock(base):
    """The app of an agent starts the server in / and without the variables that the person's shell sets."""
    home, env = home_with(base, ("pdf",)); moved = home / "moved"
    write(home / ".zshrc", f'echo hello\nexport CODEX_HOME="{moved}" CLAUDE_CONFIG_DIR="{home}/other"\n'); moved.mkdir()
    agent = Agent("/", env | {"CLAUDE_CONFIG_DIR": str(home / ".claude")})
    done = agent.call("set", names=["pdf"], state="off")["structuredContent"]
    # When this fails: `from_shell` and `shell_variables`.
    case("a change goes to the folder that the person's shell names, and what the agent was started with stays", done["end"] == "Done" and (moved / "config.toml").exists() and not (home / ".codex/config.toml").exists() and (home / ".claude/settings.json").exists() and not (home / "other").exists(), done)
    agent.end()


def a_shell_that_does_not_tell(base):
    """Its files take longer than the server waits, here by ending it before it says a word."""
    home, env = home_with(base, ("pdf",)); write(home / ".zshrc", "exit 0\n"); agent = Agent(home, env)
    no = agent.call("set", names=["pdf"], state="off"); untouched = not (home / ".codex/config.toml").exists()
    write(home / ".zshrc", ""); yes = agent.call("set", names=["pdf"], state="off")
    # When this fails: `serve`.
    case("while the person's shell does not say where the folders are nothing changes, and the next call asks it again", no["isError"] and untouched and yes["structuredContent"]["end"] == "Done", (no, yes))
    agent.end()


def in_a_terminal(base):
    """The person types to the agent in a terminal, which their interactive shell would take, and be stopped for."""
    home, env = home_with(base, ("pdf",)); child, _ = pty.fork()
    if child == 0:
        start, mine = time.time(), os.tcgetpgrp(0); done = Agent(home, env).call("look")["structuredContent"]["end"]
        os._exit(0 if done == "Done" and time.time() - start < 8 and os.tcgetpgrp(0) == mine else 1)
    # When this fails: `in_own_session`.
    case("in a terminal the first answer does not wait for the shell, and the terminal stays the agent's", os.waitpid(child, 0)[1] == 0)


with tempfile.TemporaryDirectory() as BASE:
    for part in (what_an_agent_does, a_long_list, from_the_dock, a_shell_that_does_not_tell, in_a_terminal): part(os.path.realpath(BASE))
print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
