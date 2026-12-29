#!/usr/bin/env python3
"""Installs what ship/build.sh made, the ways a person does, from a stand-in npm registry on this Mac.

    checks/install.py [folder, out/ship if not given]

Everything is written to a temporary home. Uses the `node` that comes first on the PATH and the `npm` beside it, so with an
Intel Node it checks the Intel half. If the download fails, change the archive or its checksum in ship/build.sh. If npx or
npm fails, change ship/npm/package.json or how ship/build.sh packs it.
"""
import http.server, json, os, shutil, subprocess, sys, tarfile, tempfile, threading
from pathlib import Path

ship = Path(sys.argv[1] if len(sys.argv) > 1 else "out/ship").resolve()
top = Path(os.path.realpath(tempfile.mkdtemp()))
home = top / "home"
[package] = ship.glob("*.tgz")
with tarfile.open(package) as tar:
    told = json.load(tar.extractfile("package/package.json"))


class Registry(http.server.BaseHTTPRequestHandler):
    """Answers npm's two questions: which versions there are, and the archive of one."""

    def do_GET(self):
        if self.path == "/skill-studio":
            version = {**told, "dist": {"tarball": f"{URL}/{package.name}"}}
            body = json.dumps({"name": told["name"], "dist-tags": {"latest": told["version"]}, "versions": {told["version"]: version}}).encode()
        else:
            body = package.read_bytes() if self.path == f"/{package.name}" else b""
        self.send_response(200 if body else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def check(name, right, seen=""):
    print(("ok      " if right else "FAILED  ") + name, flush=True)
    if not right:
        sys.exit(str(seen))


def run(*words):
    done = subprocess.run([str(w) for w in words], cwd=home, env=ENV, capture_output=True, text=True, timeout=120)
    return done.returncode, done.stdout, done.stderr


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

    summed = subprocess.run(["shasum", "-a", "256", "-c", "skill-studio-macos.tar.gz.sha256"], cwd=ship, capture_output=True)
    subprocess.run(["tar", "-xzf", ship / "skill-studio-macos.tar.gz", "-C", top], check=True)
    direct = top / "skill-studio"
    version, listed = run(direct, "--version"), run(direct, "list", "--json")
    check("download: the checksum is right and it runs", summed.returncode == 0 and version[0] == listed[0] == 0 and told["version"] in version[1], (version, listed))
    check("list finds the skill in this home", ["pdf"] == [s["name"] for s in json.loads(listed[1])["data"]["skills"]], listed)

    npx = ("npx", "--yes", "skill-studio")
    seen = run(*npx, "--version"), run(*npx, "list", "--json")
    check("npx runs it, with the same answer", seen == (version, listed), seen)

    installed = run("npm", "install", "-g", "--prefix", top / "global", "skill-studio")
    command = top / "global/bin/skill-studio"
    seen = run(command, "--version"), run(command, "list", "--json")
    check("npm install -g puts it on the path, with the same answer", seen == (version, listed), (installed, seen))
    check("npm installs the very file of the download, which is the one Apple checked", command.resolve().read_bytes() == direct.read_bytes())
finally:
    server.shutdown()
    shutil.rmtree(top)
