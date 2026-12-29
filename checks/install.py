#!/usr/bin/env python3
"""Installs what ship/build.sh made, the ways a person does, from a stand-in npm registry on this Mac.

    checks/install.py [folder, out/ship if not given]

Everything is written to a temporary home. Uses the `node` and `npm` that come first on the PATH, so with an Intel Node it
checks the Intel half. What to change when a part fails:
  download  the archive or its checksum, in ship/build.sh
  npx       `repair` in the starter (ship/npm/skill-studio/bin), or the fields of the two package.json files
  same      `start` in the starter: arguments, output or exit number do not come through
  stop      how the starter passes signals on
"""
import fcntl, http.server, json, os, pty, select, shutil, signal, statistics, subprocess, sys, tarfile, tempfile, threading, time
from pathlib import Path
from urllib.parse import unquote

ship = Path(sys.argv[1] if len(sys.argv) > 1 else "out/ship").resolve()
top = Path(os.path.realpath(tempfile.mkdtemp()))
home, held = top / "home", set()


def packages():
    """The packages in the folder: name -> (package.json, archive)."""
    found = {}
    for file in ship.glob("*.tgz"):
        with tarfile.open(file) as tar:
            told = json.load(tar.extractfile("package/package.json"))
        found[told["name"]] = (told, file)
    return found


class Registry(http.server.BaseHTTPRequestHandler):
    """Answers npm's two questions: what is there of a package, and its archive. A name in `held` is not there yet."""

    def do_GET(self):
        path, body = unquote(self.path)[1:], None
        if path.startswith("file/"):
            body = (ship / Path(path).name).read_bytes()
        elif path in PACKAGES and path not in held:
            told, file = PACKAGES[path]
            told = {**told, "dist": {"tarball": f"{URL}/file/{file.name}"}}
            body = json.dumps({"name": path, "dist-tags": {"latest": told["version"]}, "versions": {told["version"]: told}}).encode()
        self.send_response(200 if body else 404)
        self.send_header("Content-Length", str(len(body or b"")))
        self.end_headers()
        self.wfile.write(body or b"")

    def log_message(self, *_):
        pass


def check(name, right, seen=""):
    print(("ok      " if right else "FAILED  ") + name, flush=True)
    if not right:
        sys.exit(str(seen))


def run(*words):
    done = subprocess.run([str(w) for w in words], cwd=home, env=ENV, capture_output=True, text=True, timeout=120)
    return done.returncode, done.stdout, done.stderr


def ctrl_c(*words):
    """Runs a command in a terminal of its own, presses Ctrl-C, and gives how it ended."""
    pid, terminal = pty.fork()
    if pid == 0:
        os.chdir(home)
        os.execve(words[0], [str(w) for w in words], ENV)
    waiting(pid)
    os.write(terminal, b"\x03")
    # macOS lets a process go only when its terminal has been read to the end.
    until = time.time() + 10
    while select.select([terminal], [], [], max(0, until - time.time()))[0]:
        try:
            if not os.read(terminal, 4096):
                break
        except OSError:
            break
    else:
        os.killpg(pid, signal.SIGKILL)
    ended = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    os.close(terminal)
    return ended


def programs():
    """The running programs that this check started, not their starters."""
    lines = subprocess.run(["ps", "-axo", "pid=,comm="], capture_output=True, text=True).stdout.splitlines()
    return [int(l.split()[0]) for l in lines if str(top) in l and l.endswith("/skill-studio")]


def waiting(pid):
    """Returns when the program itself runs and waits for the lock."""
    until = time.time() + 30
    while not programs() and time.time() < until:
        time.sleep(0.05)
    time.sleep(0.3)


PACKAGES = packages()
PART = next(n for n in PACKAGES if n.startswith("@"))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
URL = f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever, daemon=True).start()
node = Path(subprocess.check_output(["node", "-p", "process.execPath"], text=True).strip()).parent
ENV = {"HOME": str(home), "PATH": f"{node}:/usr/bin:/bin", "npm_config_registry": URL,
       "npm_config_cache": str(top / "cache"), "npm_config_update_notifier": "false"}
try:
    (home / ".agents/skills/pdf").mkdir(parents=True)
    (home / ".agents/skills/pdf/SKILL.md").write_text("---\nname: pdf\ndescription: Read PDF files.\n---\n")
    print(f"node for {run('node', '-p', 'process.arch')[1].strip()}, npm {run('npm', '--version')[1].strip()}")

    # A plain download.
    summed = subprocess.run(["shasum", "-a", "256", "-c", "skill-studio-macos.tar.gz.sha256"], cwd=ship, capture_output=True)
    subprocess.run(["tar", "-xzf", ship / "skill-studio-macos.tar.gz", "-C", top], check=True)
    direct = top / "skill-studio"
    version = run(direct, "--version")
    check("download: the checksum is right and it runs", summed.returncode == 0 and version[0] == 0 and PACKAGES[PART][0]["version"] in version[1], version)

    # npx in the minutes after a release, when the program's package cannot be downloaded yet, and then when it can.
    npx, look = ("npx", "--yes", "skill-studio"), run(direct, "look")
    held.add(PART)
    early = run(*npx, "look")
    check("npx: without the program's package it says so, and only on stderr", early[0] == 69 and not early[1] and early[2], early)
    held.clear()
    late = run(*npx, "look")
    check("npx: the next start repairs it, with only the answer on stdout", late[:2] == look[:2] and PART in late[2], late)
    again = run(*npx, "look")
    check("npx: the start after that has nothing to repair", again == look, again)

    # npm install -g, and the same when the program's package went missing.
    installed = run("npm", "install", "-g", "--prefix", top / "global", "skill-studio")
    starter = top / "global/bin/skill-studio"
    check("npm install -g", run(starter, "--version") == version, installed)
    shutil.rmtree(next(p for p in (top / "global").rglob(PART)))
    mended = run(starter, "--version")
    check("npm install -g: a deleted part is put back", mended[:2] == version[:2] and run(starter, "--version") == version, mended)

    for words in (["look", "--json"], ["loook"], ["loook", "--json"], ["show", "no such skill"]):
        ours, its = run(starter, *words), run(direct, *words)
        check(f"same: {' '.join(words)} (exit {its[0]})", ours == its, (ours, its))

    # `uses` waits as long as another count holds its lock, so it can be stopped while it runs.
    run(direct, "uses")
    with open(home / ".agents/skill-studio-blood/uses/lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for name, words in (("the starter", [starter]), ("npx", [shutil.which("npx", path=ENV["PATH"]), *npx[1:]])):
            ended = ctrl_c(*words, "uses")
            check(f"stop: Ctrl-C through {name} (ended with {ended})", ended in (-signal.SIGINT, 128 + signal.SIGINT) and not programs(), ended)
        asked = subprocess.Popen([starter, "uses"], cwd=home, env=ENV)
        waiting(asked.pid)
        asked.terminate()
        ended = asked.wait(10)
        check("stop: SIGTERM to the starter alone ends the program too", ended == -signal.SIGTERM and not programs(), ended)

    def typical(*words):
        times = []
        for _ in range(15):
            began = time.perf_counter()
            run(*words)
            times.append((time.perf_counter() - began) * 1000)
        return statistics.median(times)

    alone, started, by_npx = typical(direct, "--version"), typical(starter, "--version"), typical(*npx, "--version")
    print(f"time: the program {alone:.0f} ms, through the starter {started:.0f} ms, through npx {by_npx:.0f} ms (middle of 15 runs)")
finally:
    for pid in programs():
        os.kill(pid, signal.SIGKILL)
    server.shutdown()
    shutil.rmtree(top)
