#!/usr/bin/env python3
"""Checks the Mac app, and the lists that tell people of it, as ship/build.sh and ship/lists.py made them.

    checks/app.py                    after ship/build.sh: makes the lists with throwaway keys, and tries what has to stop them
    checks/app.py --release FOLDER   the files of a release, which have their lists. Changes nothing
    checks/app.py ... --open         opens the app too, for five seconds, on a home of its own. A window comes up

Everything is written to a temporary folder and out/ship. A test build is opened under a bundle id of its own, and what macOS
notes down about that one is taken away at the end. If something about the app fails, change ship/build.sh or window/bundle.sh,
and for the lists ship/lists.py.
"""
import argparse, base64, hashlib, json, os, plistlib, re, shutil, signal, subprocess, sys, tarfile, tempfile, time
import xml.etree.ElementTree as xml
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "ship"))
sys.dont_write_bytecode = True
import lists

ask = argparse.ArgumentParser()
ask.add_argument("--release", type=Path)
ask.add_argument("--open", action="store_true")
a = ask.parse_args()
ship = (a.release or root / "out/ship").resolve()
top = Path(os.path.realpath(tempfile.mkdtemp()))
home = top / "home"
home.mkdir()
ENV = {**os.environ, "HOME": str(home), "CFFIXED_USER_HOME": str(home), "npm_config_cache": str(top / "npm"), "npm_config_update_notifier": "false"}
OWN_ID = f"dev.skill-studio.check-app-{os.getpid()}"
failed = 0


def check(name, right, seen=""):
    global failed
    print(("ok      " if right else "FAILED  ") + name + ("" if right else f"\n        {seen}"), flush=True)
    failed += not right


def run(*words, **more):
    done = subprocess.run([str(w) for w in words], capture_output=True, text=True, **{"env": ENV, "timeout": 300, **more})
    return done.returncode, (done.stdout + done.stderr).strip()


def out(*words, **more):
    code, said = run(*words, **more)
    if code:
        raise SystemExit(f"{' '.join(str(w) for w in words[:4])}: {said}")
    return said


def make_lists():
    """The lists with throwaway keys, after everything that has to stop them."""
    signer = root / "out/signer"
    if not (signer / "node_modules").exists():
        shutil.copytree(root / "ship/signer", signer, dirs_exist_ok=True)
        out("npm", "ci", "--ignore-scripts", "--prefix", signer)
    for name in "old", "other-old":
        out(signer / "node_modules/.bin/tauri", "signer", "generate", "--ci", "-p", "x", "-w", top / name)
        (top / f"{name}.pub").write_text(base64.b64decode((top / f"{name}.pub").read_text()).decode().splitlines()[1])
    out("swift", root / "ship/ed25519.swift", "new", top / "other")
    keys = {"SPARKLE_PRIVATE_KEY": (root / "out/test-keys/sparkle.key").read_text(), "TAURI_SIGNING_PRIVATE_KEY": (top / "old").read_text(),
            "TAURI_SIGNING_PRIVATE_KEY_PASSWORD": "x"}

    last = top / "last"
    last.mkdir()
    (last / "latest.json").write_text('{"version": "0.0.0", "platforms": {}}\n')
    shutil.copy(last / "latest.json", top / "latest.json")
    (last / "latest-macos15.json").write_text('{"version": "0.0.0"}')

    def attempt(*words, last=last, folder=ship, old_list=top / "latest.json", old_key=top / "old.pub", **other):
        return run(sys.executable, root / "ship/lists.py", last, *(words or ["--test"]), "--ship", folder, "--old-list", old_list, "--old-key", old_key,
                   env={**ENV, **keys, **other})

    def last_with(name, text, also=("appcast.xml",)):
        folder = Path(tempfile.mkdtemp(dir=top, prefix="last-"))
        shutil.copytree(last, folder, dirs_exist_ok=True)
        (folder / name).write_text(text)
        for other in also:
            (folder / other).write_text("a list")
        return folder

    def last_signed_with(key):
        folder = last_with("appcast.xml", "<rss></rss>\n", also=())
        out(root / "window/.build/artifacts/sparkle/Sparkle/bin/sign_update", "-f", key, "--disable-signing-warning", folder / "appcast.xml")
        return folder

    def app_with(name, change):
        folder = top / name
        folder.mkdir()
        app = folder / "Skill Studio.app"
        shutil.copytree(ship / app.name, app, symlinks=True)
        change(app)
        out("tar", "--no-mac-metadata", "-czf", folder / "Skill-Studio.app.tar.gz", "-C", folder, app.name)
        shutil.copy(ship / "Skill-Studio.dmg", folder)
        return folder

    def stamp(key, value):
        def change(app):
            out("plutil", "-replace", key, "-string", value, app / "Contents/Info.plist")
            out("codesign", "--force", "--sign", "-", app)
        return change

    version = out(ship / "skill-studio", "--version").split()[-1]

    def as_built():
        folder = Path(tempfile.mkdtemp(dir=top))
        for name in "Skill-Studio.app.tar.gz", "Skill-Studio.dmg":
            shutil.copy(ship / name, folder)
        return folder

    stops = {
        "another bundle id": ("bundle id", dict(folder=app_with("id", stamp("CFBundleIdentifier", "com.example.app")))),
        "an app that was changed after it was signed": ("signature of the app", dict(folder=app_with("cut", lambda app: (app / "Contents/Resources/AppIcon.icns").write_bytes(b"x")))),
        "a version in the app that its program does not have": ("its program", dict(folder=app_with("version", stamp("CFBundleShortVersionString", "9.9.9")))),
        "the version people have already": ("not above", dict(last=last_with("latest-macos15.json", json.dumps({"version": version})))),
        "a version below the last one": ("not above", dict(last=last_with("latest-macos15.json", '{"version": "99.0.0"}'))),
        "a last release without appcast.xml that is not the old app's": ("no appcast.xml", dict(last=last_with("latest-macos15.json", '{"version": "0.0.0-rc.1"}', also=()))),
        "another key of Sparkle in the app than the last release had": ("trust that one alone", dict(last=last_signed_with(top / "other.key"))),
        "a latest.json that changed": ("must never change", dict(last=last_with("latest.json", '{"version": "0.0.0", "platforms": {} }\n'))),
        "no latest.json to keep": ("has to come first", dict(old_list=top / "none.json")),
        "another key of Sparkle than the app knows": ("SPARKLE_PRIVATE_KEY does not belong", dict(SPARKLE_PRIVATE_KEY=(top / "other.key").read_text())),
        "another key than 0.5.6 knows": ("TAURI_SIGNING_PRIVATE_KEY does not belong", dict(old_key=top / "other-old.pub")),
        "a key that is not set": ("is not set", dict(SPARKLE_PRIVATE_KEY="")),
    }
    with ThreadPoolExecutor(4) as pool:
        seen = pool.map(lambda case: attempt(**{"folder": as_built(), **case[1]}), stops.values())
        for (name, (why, _)), (code, said) in zip(stops.items(), seen):
            check(f"stops at {name}", code == 1 and "STOPPED" in said and why in said, said)
    for name, team, why in ("an app that no Apple team signed", "ABCDE12345", "not signed by the Apple team"), ("a team that is not set", "", "team is not set"):
        code, said = attempt("--team", team, folder=as_built())
        check(f"stops at {name}", code == 1 and why in said, said)
    made = [p.name for folder in top.iterdir() for p in folder.glob("*") if p.name in ("latest-macos15.json", "appcast.xml", "skill-studio.rb") and not folder.name.startswith("last") or p.suffix == ".sig"]
    check("a stop leaves no list and no signature behind", not made, made)

    code, said = attempt(folder=as_built())
    check("goes on after the last release of the old app, which had no appcast.xml", code == 0, said)
    code, said = attempt(last=last_signed_with(root / "out/test-keys/sparkle.key"))
    check("goes on after a release with the same key of Sparkle", code == 0, said)
    if code:
        raise SystemExit(said)
    return last / "latest.json", (top / "old.pub").read_text()


def machine_code(app):
    """Every file of the app that holds a program or a library."""
    return [p for p in sorted(app.rglob("*")) if p.is_file() and not p.is_symlink() and p.read_bytes()[:4] in (b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe")]


def look(old_list, old_key):
    with tarfile.open(ship / "Skill-Studio.app.tar.gz") as tar:
        tar.extractall(top / "app", filter="tar")
    app = top / "app/Skill Studio.app"
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    program = app / "Contents/Helpers/skill-studio"
    parts = machine_code(app)

    chips = {p.name: set(out("lipo", "-archs", p).split()) for p in parts}
    check("window, program and updater are each for Apple and Intel chips",
          {"SkillStudio", "skill-studio", "Sparkle", "Autoupdate", "Updater"} == set(chips) and all(c == {"arm64", "x86_64"} for c in chips.values()), chips)
    needs = {p.name: re.findall(r"minos ([\d.]+)", out("vtool", "-show-build", p)) + re.findall(r"LC_VERSION_MIN_MACOSX\n.*\n\s+version ([\d.]+)", out("vtool", "-show-build", p)) for p in parts}
    check("none of them needs more than macOS 15.0, nor does the app",
          info["LSMinimumSystemVersion"] == "15.0" and all(len(v) == 2 and all(tuple(map(int, n.split("."))) <= (15, 0) for n in v) for v in needs.values()), needs)
    libraries = {line.split()[0] for p in parts for line in out("otool", "-L", p).splitlines() if line.startswith("\t")}
    foreign = {lib for lib in libraries if not lib.startswith(("/usr/lib/", "/System/Library/"))}
    check("the only library that is not of macOS is Sparkle", foreign == {"@rpath/Sparkle.framework/Versions/B/Sparkle"}, foreign)

    version = re.search(r'^const VERSION: str = "(.+)"', (root / "core/app/app.blood").read_text(), re.M)[1]
    number = out(root / "ship/build.sh", "number", version)
    new, cast, cask = json.loads((ship / "latest-macos15.json").read_text()), ship / "appcast.xml", (ship / "skill-studio.rb").read_text()
    item = xml.parse(cast).find("channel/item")
    enclosure = item.find("enclosure").attrib
    url = f"https://github.com/sergical/skill-studio/releases/download/v{version}/Skill-Studio.app.tar.gz"
    places = {
        "app": info["CFBundleShortVersionString"], "latest-macos15.json": new["version"], "appcast.xml": item.findtext(f"{lists.SPARKLE}shortVersionString"),
        "Homebrew": re.search(r'version "(.+)"', cask)[1],
        **{f"program, {chip}": out("arch", f"-{chip}", program, "--version").split()[-1] for chip in (["arm64"] if os.uname().machine == "arm64" else []) + ["x86_64"]}}
    check(f"version {version} in every place", set(places.values()) == {version}, places)
    check(f"number {number} in the app and in its list", info["CFBundleVersion"] == item.findtext(f"{lists.SPARKLE}version") == number, info["CFBundleVersion"])
    numbers = [out(root / "ship/build.sh", "number", v) for v in ("0.6.0-rc.1", "0.6.0-rc.12", "0.6.0", "0.6.1-rc.1", "0.6.1", "0.10.0", "1.0.0")]
    check("numbers grow with the version", numbers == ["5999.1", "5999.12", "6000", "6000.1", "6001", "10000", "1000000"], numbers)
    odd = [v for v in ("0.6", "0.6.0-beta", "0.6.1000", "v0.6.0") if run(root / "ship/build.sh", "number", v)[0] == 0]
    check("a version of another form is refused", not odd, odd)

    loose = {k: info.get(k) for k, v in {"SURequireSignedFeed": True, "SURequireFeedBundleIdentifier": True, "SUVerifyUpdateBeforeExtraction": True, "SUAllowsPackageUpdates": False,
             "SUAllowsAutomaticUpdates": False, "SUScheduledCheckInterval": 14400}.items() if info.get(k) != v}
    check("Sparkle's strict settings are on", not loose and not info.get("SUEnableSystemProfiling") and "NSAppTransportSecurity" not in info, loose)
    check("the app reads its list from the newest release", info["SUFeedURL"] == "https://github.com/sergical/skill-studio/releases/latest/download/appcast.xml", info["SUFeedURL"])

    archive = ship / "Skill-Studio.app.tar.gz"
    changed = top / "changed.xml"
    changed.write_bytes(cast.read_bytes().replace(b"<title>", b"<title>x", 1))
    check("appcast.xml is signed with the key that the app knows, and not after a change",
          lists.appcast_right(info["SUPublicEDKey"], cast) and not lists.appcast_right(info["SUPublicEDKey"], changed))
    check("appcast.xml has the right signature, size and address of the archive, and names the app and macOS 15",
          lists.signed_by(info["SUPublicEDKey"], enclosure[f"{lists.SPARKLE}edSignature"], archive) and int(enclosure["length"]) == archive.stat().st_size and enclosure["url"] == url
          and xml.parse(cast).findtext(f"channel/{lists.SPARKLE}bundleIdentifier") == info["CFBundleIdentifier"] == lists.ID
          and item.findtext(f"{lists.SPARKLE}minimumSystemVersion") == "15.0", enclosure)
    check("latest-macos15.json has the right signature and address, for both chips",
          set(new["platforms"]) == {"darwin-aarch64", "darwin-x86_64"} and all(p["url"] == url and lists.minisign_right(old_key, p["signature"], archive) for p in new["platforms"].values()), new)
    cut = top / "cut.tar.gz"
    cut.write_bytes(archive.read_bytes()[:-1] + b"x")
    check("both signatures are wrong for a changed archive", not lists.signed_by(info["SUPublicEDKey"], enclosure[f"{lists.SPARKLE}edSignature"], cut)
          and not lists.minisign_right(old_key, new["platforms"]["darwin-aarch64"]["signature"], cut))
    check("latest.json is the one of the last release of the old app, to the byte", (ship / "latest.json").read_bytes() == old_list.read_bytes())

    check("the checksum for Homebrew is that of the disk image", re.search(r'sha256 "(.+)"', cask)[1] == hashlib.sha256((ship / "Skill-Studio.dmg").read_bytes()).hexdigest())
    links = re.search(r'binary "#\{appdir\}/(.+)"', cask)[1]
    check("Homebrew links the command to the program in the app", top / "app" / links == program, links)
    disk = top / "disk"
    out("hdiutil", "attach", "-quiet", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", disk, ship / "Skill-Studio.dmg")
    try:
        same = run("diff", "-r", "--no-dereference", app, disk / "Skill Studio.app")
        check("the disk image holds the app of the archive, and the way to Applications", same == (0, "") and os.readlink(disk / "Applications") == "/Applications", same)
        check("its signature is whole after both ways", all(run("codesign", "--verify", "--deep", "--strict", p)[0] == 0 for p in (app, disk / "Skill Studio.app")))
    finally:
        out("hdiutil", "detach", "-quiet", disk)

    with tarfile.open(ship / "skill-studio-macos.tar.gz") as tar:
        alone = tar.extractfile("skill-studio").read()
    check("the program in the app is the one of the plain download", program.read_bytes() == alone)
    return app


def opens(app):
    """Starts the app as it is, or a test build under an id of its own, so that nothing is noted down for the real one."""
    library = Path.home() / "Library"
    ad_hoc = "Signature=adhoc" in out("codesign", "-dvv", app)
    if ad_hoc:
        out("plutil", "-replace", "CFBundleIdentifier", "-string", OWN_ID, app / "Contents/Info.plist")
        out("codesign", "--force", "--sign", "-", app)
    try:
        for chip in ["arm64", "x86_64"] if os.uname().machine == "arm64" else ["x86_64"]:
            with open(top / f"said-{chip}", "w") as said:
                it = subprocess.Popen(["arch", f"-{chip}", app / "Contents/MacOS/SkillStudio"], stdout=said, stderr=said, cwd="/",
                                      env={"HOME": str(home), "CFFIXED_USER_HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "SHELL": "/bin/zsh", "TMPDIR": os.environ["TMPDIR"], "USER": os.environ["USER"]})
            try:
                time.sleep(5)
                check(f"the app opens and stays open, {chip}", it.poll() is None, (top / f"said-{chip}").read_text()[-600:])
            finally:
                it.kill()
                it.wait()
    finally:
        if ad_hoc:
            run("defaults", "delete", OWN_ID, env=os.environ)
            (library / f"Preferences/{OWN_ID}.plist").unlink(missing_ok=True)
            for place in f"Caches/{OWN_ID}", f"HTTPStorages/{OWN_ID}", f"Saved Application State/{OWN_ID}.savedState":
                shutil.rmtree(library / place, ignore_errors=True)


signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))  # so that what it made is taken away then too
try:
    if a.release:
        app = look(root / "ship/latest.json", (root / "ship/tauri.pub").read_text())
    else:
        app = look(*make_lists())
    if a.open:
        opens(app)
finally:
    shutil.rmtree(top)
sys.exit(f"{failed} failed" if failed else 0)
