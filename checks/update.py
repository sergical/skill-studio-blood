#!/usr/bin/env python3
"""Updates the app that ship/build.sh made, as a person does, from a server on this Mac.

    checks/update.py [CASE...] [--pictures FOLDER]      after ship/build.sh. Windows come up, and the new version comes to the front

Each case is an app of its own: a copy of the build as 0.9.0, with an id made up for this run, in a temporary folder and with a
temporary home, that reads a list of new versions from 127.0.0.1. The lists and archives are signed with the throwaway keys of the build.
The buttons are pressed through the accessibility interface, the one VoiceOver uses, so the terminal has to be allowed to
use it, in System Settings. That is why this runs by hand and not on GitHub.

Sparkle has macOS open the new version, and macOS gives every app it opens the real HOME, whatever the app asks for. So in these copies
both the window and the program inside are guards, which know the temporary home alone, and start the real one, beside them, in that and with
no other environment. The window then also starts the shell, which reads the files of a person, there.

macOS and Sparkle write a few files in the real ~/Library whatever home an app is given. All of them have the made-up id in their name.
The check looks that there is none before it starts, and takes those away at its end, when Sparkle's installer and all apps have ended.

If the app shows something else, change window/Sources/SkillStudio/Update. If a wrong version gets in, change the settings that
ship/build.sh puts into Info.plist.
"""
import argparse, http.server, json, os, plistlib, secrets, shutil, signal, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent.parent
built, tool = root / "out/ship/Skill Studio.app", root / "window/.build/artifacts/sparkle/Sparkle/bin/sign_update"
top = Path(os.path.realpath(tempfile.mkdtemp(prefix="skill-studio-update-")))
run_id = secrets.token_hex(5)
library = Path.home() / "Library"
failed = 0
ENV = {**os.environ, "HOME": str(top / "nobody"), "CFFIXED_USER_HOME": str(top / "nobody")}


def run(*words, **more):
    done = subprocess.run([str(w) for w in words], capture_output=True, text=True, timeout=120, **more)
    return done.returncode, (done.stdout + done.stderr).strip()


def out(*words, **more):
    code, said = run(*words, **more)
    if code:
        raise RuntimeError(f"{' '.join(str(w) for w in words[:4])}: {said}")
    return said


GUARD = """#include <limits.h>
#include <mach-o/dyld.h>
#include <string.h>
#include <unistd.h>
int main(int count, char **words) {
    char *env[] = {"HOME=" HOME_IS, "CFFIXED_USER_HOME=" HOME_IS, "ZDOTDIR=" HOME_IS, "SHELL=/bin/zsh", "PATH=/usr/bin:/bin:/usr/sbin:/sbin", MORE 0};
#ifdef STARTS
    char *real = STARTS;
#else
    char real[PATH_MAX];
    uint32_t size = sizeof real;
    if (_NSGetExecutablePath(real, &size)) return 125;
    strcpy(strrchr(real, '/') + 1, "real");
#endif
    if (chdir(HOME_IS)) return 126;
    execve(real, words, env);
    return 127;
}
"""


def guard(program, home, env, starts=None):
    """Puts a guard in the place of a program, which is then beside it as `real`."""
    real = program.with_name("real")
    program.rename(real)
    out("codesign", "--force", "--preserve-metadata=entitlements,flags", "--sign", "-", real)
    text = lambda words: json.dumps(str(words))
    out("clang", "-x", "c", top / "guard.c", "-o", program, f"-DHOME_IS={text(home)}", "-DMORE=" + "".join(text(f"{name}={at}") + "," for name, at in env.items()),
        *([f"-DSTARTS={text(starts)}"] if starts else []))
    out("codesign", "--force", "--options", "runtime", "--sign", "-", program)


def written():
    """What macOS and Sparkle wrote down about the apps of this run."""
    return [p for folder in ("Preferences", "Preferences/ByHost", "Caches", "HTTPStorages", "Saved Application State", "Application Support", "WebKit", "Logs/DiagnosticReports")
            if (library / folder).is_dir() for p in (library / folder).iterdir() if run_id in p.name]


def running(identifier, here):
    """Only our executables and the two jobs Sparkle creates for this app. An argument may name a file someone has open."""
    programs = {here / folder / "Skill Studio.app/Contents" / name for folder in ("Apps", "volume")
                for name in ("MacOS/SkillStudio", "MacOS/real", "Helpers/skill-studio", "Helpers/real")}
    labels = {identifier + "-sparkle-updater", identifier + "-sparkle-progress"}
    lines = [line.split(None, 1) for line in out("ps", "-axww", "-o", "pid=,comm=").splitlines()]
    jobs = [line.split("\t") for line in out("launchctl", "list").splitlines()]
    return {int(pid) for pid, path in (line for line in lines if len(line) == 2) if Path(path) in programs} \
        | {int(pid) for pid, _, label in jobs if pid.isdigit() and label in labels}


class Server(http.server.BaseHTTPRequestHandler):
    """Hands out what a case put into its folder. A file whose name is in `slow` takes half a minute."""
    slow, asked = set(), []

    def do_GET(self):
        file = top / "www" / self.path.lstrip("/")
        self.asked.append(self.path)
        if not file.is_file():
            return self.send_error(404)
        body = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            step = len(body) // 60
            while self.path in self.slow and body:
                self.wfile.write(body[:step])
                self.wfile.flush()
                body = body[step:]
                time.sleep(0.5)
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_):
        pass


class Case:
    def __init__(self, name):
        self.name, self.id, self.seen, self.first = name, f"dev.skill-studio.check-update-{run_id}-{name}", [], None
        self.here, self.www = top / name, top / "www" / name
        self.home, self.app = self.here / "home", self.here / "Apps/Skill Studio.app"
        self.www.mkdir(parents=True)
        self.app.parent.mkdir(parents=True)
        self.url = f"http://127.0.0.1:{server.server_port}/{name}"
        # The window holds this folder open once it has read a list that names the skill: see checks/app.py.
        self.skill = self.home / "made-up/pdf"
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("---\nname: pdf\ndescription: Read PDF files.\n---\n")
        (self.home / ".agents/skills").mkdir(parents=True)
        (self.home / ".agents/skills/pdf").symlink_to(self.skill)
        (self.home / ".agents/wants.toml").write_text("[options]\nread_agent_history = false\n")
        (self.home / ".codex").mkdir()
        # Says for each shell of the window where it ran.
        (self.home / ".zshrc").write_text('print -r -- "$HOME $PWD" >> "$ZDOTDIR/shells"\n')

    def make(self, app, version, number, feed=None, env={}, starts=None):
        """`starts` is what the window asks in the place of the real program."""
        out("cp", "-Rc", built, app)
        guard(app / "Contents/Helpers/skill-studio", self.home, {"REAL_PROGRAM": self.app / "Contents/Helpers/real"}, starts)
        guard(app / "Contents/MacOS/SkillStudio", self.home, env)
        plist = app / "Contents/Info.plist"
        info = plistlib.loads(plist.read_bytes())
        info.update({"CFBundleIdentifier": self.id, "CFBundleShortVersionString": version, "CFBundleVersion": number, "SUFeedURL": feed or f"{self.url}/appcast.xml",
                     "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})
        plist.write_bytes(plistlib.dumps(info))
        out("codesign", "--force", "--options", "runtime", "--sign", "-", app)

    def offer(self, version="0.9.1", number="9001", inside=None, macos="15.0", list_key="sparkle", starts=None):
        """A list that offers this version, and its archive. `inside` is what the archive really holds."""
        new = self.here / f"new-{version}/Skill Studio.app"
        new.parent.mkdir()
        self.make(new, *(inside or (version, number)), starts=starts)
        archive = self.www / "app.tar.gz"
        out("tar", "--no-mac-metadata", "--options", "gzip:compression-level=1", "-czf", archive, "-C", new.parent, new.name)
        signature = out(tool, "-f", root / "out/test-keys/sparkle.key", "-p", archive, env=ENV)
        (self.www / "appcast.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle"><channel><title>Skill Studio</title><sparkle:bundleIdentifier>{self.id}</sparkle:bundleIdentifier>
<item><title>{version}</title><sparkle:version>{number}</sparkle:version><sparkle:shortVersionString>{version}</sparkle:shortVersionString><sparkle:minimumSystemVersion>{macos}</sparkle:minimumSystemVersion>
<enclosure url="{self.url}/app.tar.gz" length="{archive.stat().st_size}" type="application/octet-stream" sparkle:edSignature="{signature}"/></item></channel></rss>
""")
        out(tool, "-f", top / "other.key" if list_key == "other" else root / "out/test-keys/sparkle.key", "--disable-signing-warning", self.www / "appcast.xml", env=ENV)

    def open(self, app=None):
        """Not with `open`: it would bring each window to the front, or with -g make none."""
        app = app or self.app
        self.first = subprocess.Popen([app / "Contents/MacOS/SkillStudio"], cwd="/", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
        self.until("the window is there", lambda: self.pid() and self.tree())

    def pid(self):
        """Of the app of this case, wherever it was opened."""
        self.first.poll()  # Else one that ended stays in the list.
        for line in out("ps", "-axo", "pid=,args=").splitlines():
            number, _, words = line.strip().partition(" ")
            if words.startswith(str(self.here)) and words.endswith("/Contents/MacOS/SkillStudio"):
                return int(number)

    def tree(self):
        code, said = run(top / "ax", self.pid() or 0, "tree")
        return "" if code else said

    def press(self, *words):
        self.until(f"{words} can be pressed", lambda: run(top / "ax", self.pid() or 0, *words)[0] == 0)

    def until(self, what, right, seconds=40):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if got := right():
                return got
            time.sleep(0.2)
        raise RuntimeError(f"waited {seconds} s, and it never came: {what}\n{self.tree()[-1500:]}")

    def shows(self, words, picture=None, **more):
        self.until(words, lambda: words in self.tree(), **more)
        if picture and a.pictures:
            time.sleep(0.7)
            out(root / "window/checks/shot.sh", self.pid(), a.pictures / f"{picture}.png")

    def has_list(self):
        return self.pid() and f"n{self.skill}\n" in run("/usr/sbin/lsof", "-a", "-p", self.pid(), "-Fn")[1] + "\n"

    def version(self):
        return plistlib.loads((self.app / "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]

    def check(self, what, right, seen=""):
        self.seen.append((f"{self.name}: {what}", right, seen))

    def stays(self):
        """It is still 0.9.0, whole and open, with its list."""
        self.check("the app stays 0.9.0, whole and open, with its skills", self.version() == "0.9.0" and run("codesign", "--verify", "--deep", "--strict", self.app)[0] == 0 and self.has_list(),
                   (self.version(), self.pid()))

    def close(self):
        """Ends all that runs of this case, by PID. Where a case broke off, Sparkle's installer may be about to open the new version, so
        this is over only when nothing came for a second."""
        end, calm = time.monotonic() + 30, 0
        while calm < 5:
            left = running(self.id, self.here)
            for pid in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            if left and time.monotonic() > end:
                return self.check("everything it started has ended", False, left)
            calm = 0 if left else calm + 1
            if self.first:
                self.first.poll()  # Else one that ended stays in the list.
            time.sleep(0.2)


NEW, UPDATE = "Skill Studio 0.9.1 is here", ("button", "Update and Restart")


def good(c):
    c.offer()
    c.make(c.app, "0.9.0", "9000")
    c.open()
    c.shows(NEW, "found")
    c.check("at start it tells of the new version, and nothing is loaded before a press", not any(p.endswith("good/app.tar.gz") for p in Server.asked))
    old = c.pid()
    c.press(*UPDATE)
    c.until("another app runs", lambda: c.pid() not in (None, old), 60)
    c.until("it has the list", c.has_list)
    c.check("both apps asked a shell in the temporary home alone", (c.home / "shells").read_text().splitlines() == [f"{c.home} {c.home}"] * 2, (c.home / "shells").read_text())
    c.check("one press, and it opens again as 0.9.1 with its skills, signature whole", c.version() == "0.9.1" and run("codesign", "--verify", "--deep", "--strict", c.app)[0] == 0, c.version())
    c.press("menu", "Check for Updates…")
    c.shows("Skill Studio 0.9.1 is the newest version", "newest")
    c.check("then a pressed check says that this is the newest", True)


def between(c):
    """A newer version comes out after the line told of one, and before the press."""
    c.offer()
    c.make(c.app, "0.9.0", "9000")
    c.open()
    c.shows(NEW)
    c.offer("0.9.2", "9002")
    c.press(*UPDATE)
    c.shows("A newer version came in between, so nothing was installed yet. Skill Studio 0.9.2 is here", "came-between")
    c.check("a press for 0.9.1 does not load 0.9.2, but tells of it", "/between/app.tar.gz" not in Server.asked)
    c.stays()
    old = c.pid()
    c.press(*UPDATE)
    c.until("another app runs", lambda: c.pid() not in (None, old), 60)
    c.until("it has the list", c.has_list)
    c.check("the next press installs that one", c.version() == "0.9.2", c.version())


def refused(words, picture, **offer):
    """Offered, pressed, and not installed."""
    def case(c):
        c.offer(**offer)
        if c.name == "changed":
            archive = bytearray((c.www / "app.tar.gz").read_bytes())
            archive[len(archive) // 2] ^= 1
            (c.www / "app.tar.gz").write_bytes(archive)
        c.make(c.app, "0.9.0", "9000")
        c.open()
        c.shows(NEW)
        c.press(*UPDATE)
        c.shows(words, picture, seconds=60)
        c.check(f"it says: {words}", True)
        c.stays()
    return case


def silent(words, picture, prepare):
    """A check at start that finds nothing says nothing, and a pressed one says why."""
    def case(c):
        c.make(c.app, "0.9.0", "9000", feed=prepare(c))
        c.open()
        c.until("the list of skills", c.has_list)
        time.sleep(2)
        c.check("at start it says nothing", "Skill Studio 0.9" not in c.tree() and "GitHub" not in c.tree(), c.tree()[-600:])
        c.press("menu", "Check for Updates…")
        c.shows(words, picture)
        c.check(f"a pressed check says: {words}", True)
        c.stays()
    return case


def slow(c):
    c.offer()
    Server.slow.add("/slow/app.tar.gz")
    c.make(c.app, "0.9.0", "9000")
    c.open()
    c.shows(NEW)
    c.press(*UPDATE)
    share = lambda: next((float(line.split('"')[3]) for line in c.tree().splitlines() if "AXProgressIndicator" in line and '"0.' in line), 0)
    c.until("a tenth of it is here", lambda: share() > 0.1)
    c.shows("Loading Skill Studio 0.9.1", "loading")
    c.check("it says how much of it is here", 0.1 < share() < 1, share())
    c.press("shelf", "Skills")
    c.until("the skills", lambda: "pdf" in c.tree())
    c.check("while it loads, the window goes on to another page", "Loading Skill Studio 0.9.1" in c.tree())
    c.press("button", "Cancel")
    c.shows(NEW)
    Server.slow.add("/slow/appcast.xml")
    c.press("menu", "Check for Updates…")
    c.shows("Looking for a newer version", "looking")
    c.press("button", "Cancel")
    c.until("the line is gone", lambda: "Looking for a newer version" not in c.tree())
    c.check("both can be cancelled", True)
    # And it is not stuck: the next press goes through.
    Server.slow.clear()
    c.press("menu", "Check for Updates…")
    c.shows(NEW)
    c.check("a press after that finds the new version", True)
    c.stays()


def busy(c):
    """A change to a skill still runs when the app has to end."""
    standin = root / "window/Tests/standin.sh"
    (c.home / "standin").mkdir()
    (c.home / "standin/only").write_text("set")
    (c.home / "standin/delay").write_text("6")
    c.offer(starts=standin)
    c.make(c.app, "0.9.0", "9000", starts=standin)
    c.open()
    c.shows(NEW)
    c.press("shelf", "Skills")
    c.until("the page of the skill", lambda: 'AXRadioGroup "Codex"' in c.tree())
    old = c.pid()
    subprocess.Popen([top / "ax", str(old), "press", "Codex", "Off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    c.until("the change runs", lambda: "set" in (c.home / "standin/runs").read_text().split())
    began = time.monotonic()
    c.press(*UPDATE)
    c.until("another app runs", lambda: c.pid() not in (None, old), 60)
    took = time.monotonic() - began
    c.until("it has the list", c.has_list)
    past = json.loads(out(c.app / "Contents/Helpers/skill-studio", "history", "--json"))["data"]["changes"]
    c.check("the app waits for the change that runs, and then opens as 0.9.1", c.version() == "0.9.1" and "enabled = false" in (c.home / ".codex/config.toml").read_text() and len(past) == 1 and took > 4, (took, past))


def off(c):
    c.offer()
    (c.home / ".agents/skill-studio.json").write_text('{"automatic_app_updates_disabled": true}')
    c.make(c.app, "0.9.0", "9000")
    c.open()
    c.until("the list of skills", c.has_list)
    time.sleep(3)
    c.check("who turned updates off in the old app is not told, and nothing is asked", not any(p.startswith("/off/") for p in Server.asked) and NEW not in c.tree())
    c.press("menu", "Check for Updates…")
    c.shows(NEW)
    c.check("a pressed check finds it all the same", True)


def homebrew(c):
    casks = c.here / "brew/Caskroom/skill-studio/0.9.0"
    casks.mkdir(parents=True)
    (casks / "Named otherwise.app").symlink_to(c.app)
    c.offer()
    c.make(c.app, "0.9.0", "9000", env={"HOMEBREW_PREFIX": str(c.here / "brew")})
    c.open()
    c.shows("Homebrew installed this app", "homebrew")
    c.check("a copy from Homebrew says how to update it, and has no button for it", "Update and Restart" not in c.tree() and "Copy Command" in c.tree())


def locked(c):
    """Goes only as far as the words: after a press macOS asks for a password."""
    c.offer()
    c.make(c.app, "0.9.0", "9000")
    c.app.parent.chmod(0o555)
    try:
        c.open()
        c.shows("Only an administrator can change the folder Apps", "locked")
        c.check("in a folder that it may not change it says so", True)
    finally:
        c.app.parent.chmod(0o755)


def disk(c):
    c.offer()
    c.make(c.app, "0.9.0", "9000")
    volume = c.here / "volume"
    out("hdiutil", "create", "-quiet", "-fs", "APFS", "-format", "UDZO", "-volname", "check", "-srcfolder", c.app.parent, c.here / "a.dmg")
    out("hdiutil", "attach", "-quiet", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", volume, c.here / "a.dmg")
    try:
        c.open(volume / c.app.name)
        c.shows("Skill Studio is not installed yet", "disk-image")
        c.press("button", "Close")
        c.until("the line is gone", lambda: "not installed yet" not in c.tree())
        c.press("menu", "Check for Updates…")
        c.shows("Skill Studio is not installed yet")
        c.check("from the disk image it says to move it, at start and after a press", not any(p.startswith("/disk/") for p in Server.asked))
    finally:
        c.close()
        c.until("the image is free", lambda: run("hdiutil", "detach", "-quiet", volume)[0] == 0)


def offered(**offer):
    def prepare(c):
        c.offer(**offer)
    return prepare


CASES = {
    "good": good, "between": between, "slow": slow, "busy": busy,
    "changed": refused("The new version is damaged", "changed-archive"),
    "older": refused("What was offered as a new version is an older one", "older-archive", inside=("0.8.0", "8000")),
    "back": silent("Skill Studio 0.9.0 is the newest version", None, offered(version="0.8.0", number="8000")),
    "otherkey": silent("The list of new versions is damaged", "list-of-another-key", offered(list_key="other")),
    "gone": silent("GitHub, where new versions come from, cannot be reached", "server-gone", lambda c: "http://127.0.0.1:9/appcast.xml"),
    "macos": silent("Skill Studio 0.9.1 needs macOS 99.0", "needs-newer-macos", offered(macos="99.0")),
    "off": off, "homebrew": homebrew, "locked": locked, "disk": disk,
}


def attempt(name):
    c = Case(name)
    try:
        CASES[name](c)
    except Exception as why:
        c.check("goes to its end", False, why)
    finally:
        c.close()
    return c.seen


ask = argparse.ArgumentParser()
ask.add_argument("cases", nargs="*", choices=[[], *CASES])
ask.add_argument("--pictures", type=Path)
a = ask.parse_args()
if a.pictures:
    a.pictures = a.pictures.resolve()
    a.pictures.mkdir(parents=True, exist_ok=True)
signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
if written():
    sys.exit(f"There are files of {run_id} already")
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    (top / "nobody").mkdir()
    (top / "guard.c").write_text(GUARD)
    out("swift", root / "ship/ed25519.swift", "new", top / "other")
    out("swiftc", "-o", top / "ax", root / "window/checks/ax.swift")
    with ThreadPoolExecutor(4) as pool:
        for seen in pool.map(attempt, a.cases or CASES):
            for what, right, saw in seen:
                print(("ok      " if right else "FAILED  ") + what + ("" if right else f"\n        {saw}"), flush=True)
                failed += not right
finally:
    server.shutdown()
    time.sleep(1)
    for place in written():
        if place.suffix == ".plist":
            run("defaults", "delete", place.stem)  # Else macOS writes it again from memory.
            place.unlink(missing_ok=True)
        else:
            shutil.rmtree(place, ignore_errors=True) if place.is_dir() else place.unlink(missing_ok=True)
    shutil.rmtree(top)
sys.exit(f"{failed} failed" if failed else 0)
