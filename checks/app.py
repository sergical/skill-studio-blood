#!/usr/bin/env python3
"""Checks the Mac app, and the lists that tell people of it, as ship/build.sh and ship/lists.py made them.

    checks/app.py                    after ship/build.sh: makes the lists with throwaway keys, and tries what has to stop them
    checks/app.py --release FOLDER   the files of a release, which have their lists. Changes nothing
    checks/app.py --trial FOLDER     the files of a version for trying, which is offered to nobody and so has no lists. Changes nothing
    checks/app.py ... --open         opens the app too, on a home of its own, until it has read the skill there. A window comes up

Everything is written to a temporary folder and out/ship, but for one file: macOS keeps where the window was in the real
~/Library/Preferences, whatever home the app is given. So a test build is opened under a bundle id made up for this run. The check
looks for that id in ~/Library before it starts, and at its end deletes there only what was missing then. An app that is signed
for people cannot get another id, so it is opened only on a machine of GitHub.

If something about the app fails, change ship/build.sh or window/bundle.sh, and for the lists ship/lists.py.
"""
import argparse, base64, hashlib, json, os, plistlib, re, secrets, shutil, signal, subprocess, sys, tarfile, tempfile, time
import xml.etree.ElementTree as xml
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "ship"))
sys.dont_write_bytecode = True
import lists

ask = argparse.ArgumentParser()
ask.add_argument("--release", type=Path)
ask.add_argument("--trial", type=Path)
ask.add_argument("--open", action="store_true")
a = ask.parse_args()
ship = (a.release or a.trial or root / "out/ship").resolve()
top = Path(os.path.realpath(tempfile.mkdtemp()))
home = top / "home"
home.mkdir()
ENV = {**os.environ, "HOME": str(home), "CFFIXED_USER_HOME": str(home), "npm_config_cache": str(top / "npm"), "npm_config_update_notifier": "false"}
OWN_ID = f"dev.skill-studio.check-app-{secrets.token_hex(6)}"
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
    if not lists.SIGNER.exists():
        shutil.copytree(root / "ship/signer", signer, dirs_exist_ok=True)
        out("npm", "ci", "--ignore-scripts", "--prefix", signer)
    for name in "old", "other-old":
        out(lists.SIGNER, "signer", "generate", "--ci", "-p", "x", "-w", top / name)
        (top / f"{name}.pub").write_text(base64.b64decode((top / f"{name}.pub").read_text()).decode().splitlines()[1])
    out("swift", root / "ship/ed25519.swift", "new", top / "other")
    new_key, old_key = (root / "out/test-keys/sparkle.key").read_text(), (top / "old").read_text()
    version = out(ship / "skill-studio", "--version").split()[-1]

    # The last release of the old app, 0.5.7, as `lists.py fetch` leaves it. The newest release here offered 0.0.0, so that the version of this build is above it.
    last = top / "last"
    (last / "files").mkdir(parents=True)
    (top / "six.c").write_text('#include <stdio.h>\nint main(void) { puts("skill-studio 0.6.0"); }\n')

    def old_app(chip):
        app = top / f"old-{chip}/Skill Studio.app"
        (app / "Contents/MacOS").mkdir(parents=True)
        out("clang", "-arch", chip, "-o", app / "Contents/MacOS/old", top / "six.c")
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": lists.ID, "CFBundleShortVersionString": "0.5.7", "CFBundleExecutable": "old"}))
        url = f"{lists.OUR_FILES[0]}download/v0.5.7/old-{chip}.tar.gz"
        file = lists.kept(last, url)
        out("tar", "-czf", file, "-C", app.parent, app.name)
        out(lists.SIGNER, "signer", "sign", "--app-version", "0.5.7", file, env={**ENV, "TAURI_SIGNING_PRIVATE_KEY": old_key, "TAURI_SIGNING_PRIVATE_KEY_PASSWORD": "x"})
        return {"signature": Path(f"{file}.sig").read_text(), "url": url}

    def old_list(name, version="0.5.7", **platforms):
        (top / name).write_text(json.dumps({"version": version, "platforms": platforms}))
        return top / name

    apple, intel = old_app("arm64"), old_app("x86_64")
    both = {"darwin-aarch64": apple, "darwin-x86_64": intel}
    good = old_list("latest.json", **both)
    shutil.copy(good, last / "latest.json")

    def last_with(offered="0.0.0", appcast_key=root / "out/test-keys/sparkle.key", latest=good):
        folder = Path(tempfile.mkdtemp(dir=top, prefix="last-"))
        shutil.copytree(last, folder, dirs_exist_ok=True)
        shutil.copy(latest, folder / "latest.json")
        (folder / "latest-macos15.json").write_text(json.dumps({"version": offered}))
        if appcast_key:
            (folder / "appcast.xml").write_text("<rss></rss>\n")
            out(root / "window/.build/artifacts/sparkle/Sparkle/bin/sign_update", "-f", appcast_key, "--disable-signing-warning", folder / "appcast.xml")
        return folder

    def app_with(name, change):
        folder = top / name
        folder.mkdir()
        app = folder / "Skill Studio.app"
        shutil.copytree(ship / app.name, app, symlinks=True)
        change(app)
        out("tar", "--no-mac-metadata", "-czf", folder / lists.ARCHIVE, "-C", folder, app.name)
        shutil.copy(ship / "Skill-Studio.dmg", folder)
        return folder

    def stamp(key, value, program=None):
        def change(app):
            out("plutil", "-replace", key, "-string", value, app / "Contents/Info.plist")
            if program:
                shutil.copy(program, app / "Contents/Helpers/skill-studio")
            out("codesign", "--force", "--sign", "-", app)
        return change

    def as_built():
        folder = Path(tempfile.mkdtemp(dir=top, prefix="ship-"))
        for name in lists.ARCHIVE, "Skill-Studio.dmg":
            shutil.copy(ship / name, folder)
        return folder

    def attempt(who="--test", team=None, last=None, folder=None, old=good, new_key=new_key, old_key=old_key, only_look=False):
        """The parts of lists.py as a release runs them, each with its own key, until one stops."""
        folder = folder or as_built()
        places = "--ship", folder, "--work", folder / "work", "--old-list", old, "--old-key", top / "old.pub"
        said = ""
        for words, keys in (("look", last or last_with(), who, *([team] if team is not None else [])), {}), (("sign-new",), {"SPARKLE_PRIVATE_KEY": new_key}), (
                ("sign-old",), {"TAURI_SIGNING_PRIVATE_KEY": old_key, "TAURI_SIGNING_PRIVATE_KEY_PASSWORD": "x"}), (("finish",), {}):
            code, more = run(sys.executable, root / "ship/lists.py", *words, *places, env={**ENV, **keys})
            said += more + "\n"
            if code or only_look:
                break
        return code, said, folder

    out("clang", "-o", top / "six", top / "six.c")
    changed = old_list("changed.json", **both, **{"darwin-x86_64-app": intel})
    half, early = old_list("half.json", **{"darwin-aarch64": apple}), old_list("early.json", version="0.5.6", **both)
    wrong = old_list("wrong.json", version="0.5.8", **both)  # The signature is for 0.5.7.
    crossed = old_list("crossed.json", **both, **{"darwin-x86_64-app": apple})
    no_key = "made-up-words-in-the-place-of-a-key"
    stops = {
        "another bundle id": ("bundle id", dict(folder=app_with("id", stamp("CFBundleIdentifier", "com.example.app")))),
        "an app that was changed after it was signed": ("signature of the app", dict(folder=app_with("cut", lambda app: (app / "Contents/Resources/AppIcon.icns").write_bytes(b"x")))),
        "a version in the app that its program does not have": ("its program", dict(folder=app_with("version", stamp("CFBundleShortVersionString", "9.9.9")))),
        "an app that no Apple team signed": ("not signed by the Apple team", dict(who="--team", team="ABCDE12345")),
        "a team that is not set": ("team is not set", dict(who="--team", team="")),
        "the version people have already": ("not above", dict(last=last_with(version))),
        "a version below the last one": ("not above", dict(last=last_with("99.0.0"))),
        "a last release without appcast.xml that is not the old app's": ("no appcast.xml", dict(last=last_with(appcast_key=None))),
        "another key of Sparkle in the app than the last release had": ("trust that one alone", dict(last=last_with(appcast_key=top / "other.key"))),
        "a latest.json that changed": ("must never change", dict(last=last_with(latest=changed))),
        "no latest.json to keep": ("has to come first", dict(old=top / "none.json")),
        "a latest.json without Intel Macs": ("nothing for darwin-x86_64", dict(old=half, last=last_with(latest=half))),
        "a latest.json with an app before 0.5.7": ("has to be 0.5.7", dict(old=early, last=last_with(latest=early))),
        "a latest.json with an older file than it says": ("wrong signature", dict(old=wrong, last=last_with(latest=wrong))),
        "a latest.json that leads Intel Macs to the app for Apple chips": ("darwin-x86_64-app in latest.json has the chip arm64", dict(old=crossed, last=last_with(latest=crossed))),
        "another key of Sparkle than the app knows": ("SPARKLE_PRIVATE_KEY does not belong", dict(new_key=(top / "other.key").read_text())),
        "another key than 0.5.6 knows": ("TAURI_SIGNING_PRIVATE_KEY does not belong", dict(old_key=(top / "other-old").read_text())),
        "a key that is not set": ("is not set", dict(new_key="")),
        "a key of Sparkle that is none, and does not show it": ("Sparkle's tool did not sign", dict(new_key=no_key)),
        "an old key that is none, and does not show it": ("old signature did not sign", dict(old_key=no_key)),
    }
    with ThreadPoolExecutor(4) as pool:
        seen = list(pool.map(lambda case: attempt(**case[1]), stops.values()))
    for (name, (why, _)), (code, said, _) in zip(stops.items(), seen):
        check(f"stops at {name}", code == 1 and "STOPPED" in said and why in said and no_key not in said, said)
    left = [str(p) for *_, folder in seen for p in folder.iterdir() if p.suffix in (".json", ".xml", ".rb", ".sig")]
    check("a stop leaves no list and no signature beside the app", not left, left)

    six = app_with("six-app", stamp("CFBundleShortVersionString", "0.6.0", top / "six"))
    code, said, _ = attempt(folder=six, last=last_with("0.5.7", appcast_key=None), only_look=True)
    check("0.6.0 may follow 0.5.7, the last release of the old app, which had no appcast.xml", code == 0, said)
    code, said, folder = attempt()
    check("goes on after a release with the same key of Sparkle", code == 0, said)
    if code:
        raise SystemExit("Everything after this looks at the lists, and there are none")
    for name in "latest.json", "latest-macos15.json", "appcast.xml", "skill-studio.rb":
        shutil.copy(folder / name, ship)
    return good, (top / "old.pub").read_text()


def may_be_newest():
    """The question before a release goes public, with made-up answers of GitHub and npm."""
    public = ["0.5.6", "0.6.0", "0.6.1", "0.7.0-rc.1"]
    seen = {v: lists.newest(v, public) is None for v in ("0.6.0", "0.6.1", "0.6.2", "0.7.0-rc.1", "0.7.0-rc.2", "0.6.2-rc.1", "0.7.0")}
    check("a version goes public only above those that are, and a full one also below a trial",
          [v for v, may in seen.items() if may] == ["0.6.1", "0.6.2", "0.7.0-rc.1", "0.7.0-rc.2", "0.7.0"] and lists.newest("0.6.2", []), seen)


def machine_code(app):
    """Every file of the app that holds a program or a library."""
    return [p for p in sorted(app.rglob("*")) if p.is_file() and not p.is_symlink() and p.read_bytes()[:4] in (b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe")]


def look_at_lists(info, version, number, program, old_list, old_key):
    new, cast, cask = json.loads((ship / "latest-macos15.json").read_text()), ship / "appcast.xml", (ship / "skill-studio.rb").read_text()
    item = xml.parse(cast).find("channel/item")
    enclosure = item.find("enclosure").attrib
    at = f"https://github.com/sergical/skill-studio/releases/download/v{version}/"
    places = {"latest-macos15.json": new["version"], "appcast.xml": item.findtext(f"{lists.SPARKLE}shortVersionString"), "Homebrew": re.search(r'version "(.+)"', cask)[1]}
    check("the lists name that version and number", set(places.values()) == {version} and item.findtext(f"{lists.SPARKLE}version") == number, places)
    archive, for_sparkle = ship / lists.ARCHIVE, ship / lists.FOR_SPARKLE
    changed = top / "changed.xml"
    changed.write_bytes(cast.read_bytes().replace(b"<title>", b"<title>x", 1))
    check("appcast.xml is signed with the key that the app knows, and not after a change",
          lists.appcast_right(info["SUPublicEDKey"], cast) and not lists.appcast_right(info["SUPublicEDKey"], changed))
    check("appcast.xml has the right signature, size and address of its file, and names the app and macOS 15",
          lists.signed_by(info["SUPublicEDKey"], enclosure[f"{lists.SPARKLE}edSignature"], for_sparkle) and int(enclosure["length"]) == for_sparkle.stat().st_size and enclosure["url"] == at + for_sparkle.name
          and xml.parse(cast).findtext(f"channel/{lists.SPARKLE}bundleIdentifier") == info["CFBundleIdentifier"] == lists.ID
          and item.findtext(f"{lists.SPARKLE}minimumSystemVersion") == "15.0", enclosure)
    check("latest-macos15.json has the right signature and address, for both chips",
          set(new["platforms"]) == {"darwin-aarch64", "darwin-x86_64"} and all(p["url"] == at + archive.name and lists.minisign_right(old_key, p["signature"], archive, version) for p in new["platforms"].values()), new)
    check("that signature holds the version, and is wrong for another one", not lists.minisign_right(old_key, new["platforms"]["darwin-aarch64"]["signature"], archive, "99.0.0"))
    cut = top / "cut.tar.gz"
    cut.write_bytes(archive.read_bytes()[:-1] + b"x")
    check("both signatures are wrong for a changed archive", not lists.signed_by(info["SUPublicEDKey"], enclosure[f"{lists.SPARKLE}edSignature"], cut)
          and not lists.minisign_right(old_key, new["platforms"]["darwin-aarch64"]["signature"], cut, version))
    check("latest.json is the one of the last release of the old app, to the byte", (ship / "latest.json").read_bytes() == old_list.read_bytes())

    check("the checksum for Homebrew is that of the disk image", re.search(r'sha256 "(.+)"', cask)[1] == hashlib.sha256((ship / "Skill-Studio.dmg").read_bytes()).hexdigest())
    links = re.search(r'binary "#\{appdir\}/(.+)"', cask)[1]
    check("Homebrew links the command to the program in the app", top / "app" / links == program, links)


def look(old_list=None, old_key=None):
    """The app and, with `old_list`, the lists beside it."""
    with tarfile.open(ship / lists.ARCHIVE) as tar:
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
    signed = {p.name: out("codesign", "-d", "--entitlements", "-", "--verbose=2", p) for p in parts}
    loads_any = {name for name, said in signed.items() if "disable-library-validation" in said}
    check("all have Apple's hardened runtime, and only the window of a test build may load a library that no Apple team signed",
          all(re.search(r"flags=\S*runtime", said) for said in signed.values()) and loads_any == ({"SkillStudio"} if "Signature=adhoc" in signed["SkillStudio"] else set()), signed)
    libraries = {line.split()[0] for p in parts for line in out("otool", "-L", p).splitlines() if line.startswith("\t")}
    foreign = {lib for lib in libraries if not lib.startswith(("/usr/lib/", "/System/Library/"))}
    check("the only library that is not of macOS is Sparkle", foreign == {"@rpath/Sparkle.framework/Versions/B/Sparkle"}, foreign)

    version = re.search(r'^const VERSION: str = "(.+)"', (root / "core/app/app.blood").read_text(), re.M)[1]
    number = out(root / "ship/build.sh", "number", version)
    places = {
        "app": info["CFBundleShortVersionString"],
        **{f"program, {chip}": out("arch", f"-{chip}", program, "--version").split()[-1] for chip in (["arm64"] if os.uname().machine == "arm64" else []) + ["x86_64"]}}
    check(f"version {version} in the app and its program, and number {number}", set(places.values()) == {version} and info["CFBundleVersion"] == number, (places, info["CFBundleVersion"]))
    numbers = [out(root / "ship/build.sh", "number", v) for v in ("0.6.0-rc.1", "0.6.0-rc.12", "0.6.0", "0.6.1-rc.1", "0.6.1", "0.10.0", "1.0.0")]
    check("numbers grow with the version", numbers == ["5999.1", "5999.12", "6000", "6000.1", "6001", "10000", "1000000"], numbers)
    odd = [v for v in ("0.6", "0.6.0-beta", "0.6.1000", "v0.6.0") if run(root / "ship/build.sh", "number", v)[0] == 0]
    check("a version of another form is refused", not odd, odd)

    loose = {k: info.get(k) for k, v in {"SURequireSignedFeed": True, "SURequireFeedBundleIdentifier": True, "SUVerifyUpdateBeforeExtraction": True, "SUAllowsPackageUpdates": False,
             "SUAllowsAutomaticUpdates": False, "SUScheduledCheckInterval": 14400}.items() if info.get(k) != v}
    check("Sparkle's strict settings are on", not loose and not info.get("SUEnableSystemProfiling") and "NSAppTransportSecurity" not in info, loose)
    check("the app reads its list from the newest release", info["SUFeedURL"] == "https://github.com/sergical/skill-studio/releases/latest/download/appcast.xml", info["SUFeedURL"])

    if old_list:
        look_at_lists(info, version, number, program, old_list, old_key)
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
    """Starts the app until its window has read the list of the skills in its home."""
    ad_hoc = "Signature=adhoc" in out("codesign", "-dvv", app)
    if ad_hoc:
        out("plutil", "-replace", "CFBundleIdentifier", "-string", OWN_ID, app / "Contents/Info.plist")
        out("codesign", "--force", "--preserve-metadata=entitlements,flags", "--sign", "-", app)
    elif "GITHUB_ACTIONS" not in os.environ:
        raise SystemExit("This app is signed for people. Opened here, it would write into the preferences of the one you use")
    # The skill lies elsewhere, and only a link leads there. The window watches the folders that the list names, so once it has that one open, the
    # program was asked, it found the skill, and the window has read its answer.
    skill = home / "made-up/pdf"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: pdf\ndescription: Read PDF files.\n---\n")
    (home / ".agents/skills").mkdir(parents=True)
    (home / ".agents/skills/pdf").symlink_to(skill)
    (home / ".agents/wants.toml").write_text("[options]\nread_agent_history = false\n")
    library = Path.home() / "Library"
    missing = [p for p in (library / f"Preferences/{OWN_ID}.plist", library / f"Caches/{OWN_ID}", library / f"HTTPStorages/{OWN_ID}",
                           library / f"Saved Application State/{OWN_ID}.savedState") if ad_hoc and not p.exists()]
    try:
        for chip in ["arm64", "x86_64"] if os.uname().machine == "arm64" else ["x86_64"]:
            with open(top / f"said-{chip}", "w") as said:
                it = subprocess.Popen(["arch", f"-{chip}", app / "Contents/MacOS/SkillStudio"], stdout=said, stderr=said, cwd="/",
                                      env={"HOME": str(home), "CFFIXED_USER_HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "SHELL": "/bin/zsh", "TMPDIR": os.environ["TMPDIR"], "USER": os.environ["USER"]})
            try:
                end, read = time.monotonic() + 60, False
                while not read and it.poll() is None and time.monotonic() < end:
                    time.sleep(0.3)
                    read = f"n{skill}\n" in run("/usr/sbin/lsof", "-a", "-p", it.pid, "-Fn")[1] + "\n"
                time.sleep(3)
                check(f"the app opens, reads the list with the skill of its home, and still runs three seconds later, {chip}", read and it.poll() is None, f"ended with {it.poll()}: {(top / f'said-{chip}').read_text()[-600:]}")
            finally:
                it.kill()
                it.wait()
    finally:
        for place in missing:
            if place.suffix == ".plist":
                run("defaults", "delete", OWN_ID, env=os.environ)  # Else macOS writes it again from memory.
                place.unlink(missing_ok=True)
            else:
                shutil.rmtree(place, ignore_errors=True)


signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))  # so that what it made is taken away then too
try:
    if a.release:
        app = look(root / "ship/latest.json", (root / "ship/tauri.pub").read_text())
    elif a.trial:
        app = look()
    else:
        may_be_newest()
        app = look(*make_lists())
    if a.open:
        opens(app)
finally:
    shutil.rmtree(top)
sys.exit(f"{failed} failed" if failed else 0)
