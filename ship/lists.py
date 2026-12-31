#!/usr/bin/env python3
"""Makes the lists that tell people's apps of a new version, and the file for Homebrew, in out/ship beside the app. In five parts,
so that each key is there only for the tool that signs with it, and no key while the app and its program are looked at:

    ship/lists.py fetch LAST                 loads the files that ship/latest.json names, to be looked at. GH_TOKEN if there is one
    ship/lists.py look LAST --team ID        for a release: Apple has checked the app, and team ID signed it
    ship/lists.py look LAST --test           for an app that ship/build.sh made without an account
    ship/lists.py sign-new                   for the new app, with SPARKLE_PRIVATE_KEY
    ship/lists.py sign-old                   for 0.5.7, with TAURI_SIGNING_PRIVATE_KEY and TAURI_SIGNING_PRIVATE_KEY_PASSWORD
    ship/lists.py finish                     checks both signatures, and only then puts the lists into out/ship

LAST is a folder with the lists of the newest release. `look` stops at everything that could offer people a wrong app, and without
it nothing is signed. Sparkle, the updater in the app, does not look at the bundle id or the Apple team when its own signature is
right.

    ship/lists.py newest VERSION < PUBLIC    stops unless VERSION may become the newest. PUBLIC is a JSON list of public versions
"""
import argparse, base64, datetime, hashlib, json, os, plistlib, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as xml
from pathlib import Path
from xml.sax.saxutils import escape

root = Path(__file__).resolve().parent.parent
ID = "com.skillstudio.app"
SPARKLE = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"
ARCHIVE = "Skill-Studio.app.tar.gz"
FOR_SPARKLE = ARCHIVE  # Skill-Studio.dmg after the key of Sparkle was lost: ship/README.md
SIGNER = root / "out/signer/node_modules/.bin/tauri"
# The names in latest.json, and the chip of each. The old updater takes the one with "-app" first when it is there.
OLD_NAMES = {"darwin-aarch64": "arm64", "darwin-aarch64-app": "arm64", "darwin-x86_64": "x86_64", "darwin-x86_64-app": "x86_64"}
OUR_FILES = "https://github.com/sergical/skill-studio/releases/", "https://api.github.com/repos/sergical/skill-studio/releases/"


def stop(why):
    sys.exit(f"STOPPED: {why}")


def run(*words, secrets={}, **more):
    """A program gets to see what it needs to run at all, and of the secrets only those that are named for it."""
    plain = {k: os.environ[k] for k in ("PATH", "HOME", "CFFIXED_USER_HOME", "USER", "TMPDIR", "DEVELOPER_DIR") if k in os.environ}
    return subprocess.run([str(w) for w in words], capture_output=True, text=True, env={**plain, **secrets}, **more)


def must(why, *words, **more):
    """What a command prints. Never for one that gets a key."""
    done = run(*words, **more)
    if done.returncode:
        stop(f"{why}: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout


def sign(name, *words, **more):
    """What a signer prints. When it fails its words are left out, as they can hold the key."""
    done = run(*words, **more)
    if done.returncode:
        stop(f"{name} did not sign, and ended with {done.returncode}. Its words can hold the key, so they are not shown. Is the key whole?")
    return done.stdout.strip()


def key(name):
    return os.environ.get(name) or stop(f"{name} is not set")


def order(version):
    """0.6.0-rc.1 comes before 0.6.0."""
    parts = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?", version) or stop(f"{version} is not a version")
    return *(int(n) for n in parts.group(1, 2, 3)), int(parts[4]) if parts[4] else 10**9


def signed_by(key, signature, file):
    return run("swift", root / "ship/ed25519.swift", "check", key, signature, file).returncode == 0


def appcast_right(key, file):
    """Sparkle's tool puts the signature of a list, and the length of what it signed, in a comment at its end."""
    text, _, tail = file.read_bytes().partition(b"<!-- sparkle-signatures:")
    told = re.search(rb"edSignature: (\S+)\s+length: (\d+)", tail)
    if not told or int(told[2]) != len(text):
        return False
    with tempfile.NamedTemporaryFile() as t:
        t.write(text)
        t.flush()
        return signed_by(key, told[1].decode(), t.name)


def minisign_right(key, signature, file, version):
    """The format of the old updater: https://jedisct1.github.io/minisign. `signature` is what a list holds. It has to name the
    version too: without that, a list could offer an old archive as a new one, and 0.5.7 refuses it."""
    try:
        key, lines = base64.b64decode(key), base64.b64decode(signature).decode().splitlines()
        sig, told, over = base64.b64decode(lines[1]), lines[2].removeprefix("trusted comment: ").encode(), lines[3]
    except (ValueError, IndexError):
        return False
    if sig[:2] != b"ED" or sig[2:10] != key[2:10] or f"version:{version}".encode() not in told.split(b"\t"):
        return False
    key = base64.b64encode(key[10:]).decode()
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "sum").write_bytes(hashlib.blake2b(file.read_bytes()).digest())
        (Path(t) / "told").write_bytes(sig[10:] + told)
        return signed_by(key, base64.b64encode(sig[10:]).decode(), Path(t) / "sum") and signed_by(key, over, Path(t) / "told")


def look_at_app(ship, team):
    """Takes the app out of the archive people get, and returns its Info.plist, or stops."""
    with tempfile.TemporaryDirectory() as t:
        must("The archive does not open", "tar", "-xzf", ship / ARCHIVE, "-C", t)
        if [p.name for p in Path(t).iterdir()] != ["Skill Studio.app"]:
            stop("The archive holds something else than Skill Studio.app")
        app = Path(t) / "Skill Studio.app"
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        if info["CFBundleIdentifier"] != ID:
            stop(f"The app has the bundle id {info['CFBundleIdentifier']}, not {ID}")
        must("The signature of the app is broken", "codesign", "--verify", "--deep", "--strict", app)
        if team:
            ours = f'anchor apple generic and certificate leaf[subject.OU] = "{team}"'
            for part, name in (app, ID), (app / "Contents/Helpers/skill-studio", "skill-studio"):
                must(f"{part.name} is not signed by the Apple team of this release", "codesign", "--verify", "--strict", f'-R={ours} and identifier "{name}"', part)
            must("Apple's check is not in the app", "xcrun", "stapler", "validate", app)
            must("macOS would not open the app", "spctl", "--assess", "--type", "execute", app)
            must("Apple's check is not in the disk image", "xcrun", "stapler", "validate", ship / "Skill-Studio.dmg")
        said = must("The program in the app does not run", app / "Contents/Helpers/skill-studio", "--version").split()[-1]
        if said != info["CFBundleShortVersionString"]:
            stop(f"The app says version {info['CFBundleShortVersionString']} and its program {said}")
        return info


def frozen(old_list):
    """What latest.json says. It is kept for good, so it has to offer a last version of the old app, for both chips, from our releases."""
    if not old_list.exists():
        stop(f"{old_list.name} is not in ship/. The last release of the old app has to come first: ship/README.md")
    told = json.loads(old_list.read_text())
    version, offers = str(told.get("version")), told.get("platforms") or {}
    if not re.fullmatch(r"0\.5\.([7-9]|[1-9]\d+)", version):
        stop(f"latest.json offers {version}. It has to be 0.5.7, or a later 0.5")
    if missing := {"darwin-aarch64", "darwin-x86_64"} - set(offers):
        stop(f"latest.json offers nothing for {' and '.join(sorted(missing))}")
    if unknown := set(offers) - set(OLD_NAMES):
        stop(f"latest.json has an entry that no Mac asks for: {min(unknown)}")
    if strange := [one["url"] for one in offers.values() if not one["url"].startswith(OUR_FILES)]:
        stop(f"latest.json names a file that is not of our releases: {strange[0]}")
    return version, offers


def kept(last, url):
    """Where `fetch` puts the file of this address."""
    return last / "files" / hashlib.sha256(url.encode()).hexdigest()[:16]


def fetch(a):
    (a.last / "files").mkdir(exist_ok=True)
    for url in {one["url"] for one in frozen(a.old_list)[1].values()}:
        # curl reads the token from its input, and drops it when GitHub sends it on to where the files are.
        token = os.environ.get("GH_TOKEN") if url.startswith(OUR_FILES[1]) else None
        must(f"latest.json names a file that does not load, {url}", "curl", "-fsSL", "--retry", "3", "-H", "Accept: application/octet-stream", "-H", "@-",
             "-o", kept(a.last, url), url, input=f"Authorization: Bearer {token}" if token else "")
        print(f"Loaded {url}")


def look_at_old_app(name, archive, version):
    """An entry that leads to an app of the other chip would give a Mac an app that does not start, and the list is never written again."""
    with tempfile.TemporaryDirectory() as t:
        must(f"The archive of {name} in latest.json does not open", "tar", "-xzf", archive, "-C", t)
        apps = list(Path(t).glob("*.app"))
        if len(apps) != 1:
            stop(f"The archive of {name} in latest.json holds {len(apps)} apps")
        info = plistlib.loads((apps[0] / "Contents/Info.plist").read_bytes())
        chips = must(f"The app of {name} in latest.json has no program", "lipo", "-archs", apps[0] / "Contents/MacOS" / info["CFBundleExecutable"]).split()
        for what, is_so, should in ("chip", " ".join(chips), OLD_NAMES[name]), ("bundle id", info["CFBundleIdentifier"], ID), ("version", info["CFBundleShortVersionString"], version):
            if should not in (chips if what == "chip" else [is_so]):
                stop(f"The app of {name} in latest.json has the {what} {is_so}, not {should}")


def last_version(last, old_list, old_key):
    """The newest version people were offered so far. Stops when the list of the old app is not the one it has to stay, or not a good one."""
    oldest, offers = frozen(old_list)
    if (last / "latest.json").read_bytes() != old_list.read_bytes():
        stop("latest.json of the newest release is not the one in ship/. It must never change: Macs with macOS 13 and 14 read it")
    for name, one in offers.items():
        file = kept(last, one["url"])
        if not file.exists():
            stop(f"latest.json names a file that was not loaded: {one['url']}")
        if not minisign_right(old_key.read_text(), one.get("signature", ""), file, oldest):
            stop(f"latest.json has a wrong signature for {one['url']}")
        look_at_old_app(name, file, oldest)
    offered = json.loads((last / "latest-macos15.json").read_text())["version"]
    # Only the last release of the old app has none.
    if not (last / "appcast.xml").exists() and offered != oldest:
        stop("The newest release has no appcast.xml")
    return offered


def newest(version, public):
    """Why VERSION must not be published now, or nothing. A full version is held against the full ones, which GitHub's and npm's
    "latest" are, and a trial against all, as npm's "next" would go back too."""
    if not public:
        return "Nothing told which versions are public"
    above = [v for v in public if order(v) > order(version) and ("-" in version or "-" not in v)]
    return f"{max(above, key=order)} is public, and {version} would take its place as the newest" if above else None


def sha256(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def look(a):
    if a.team is not None and not re.fullmatch(r"[A-Z0-9]{10}", a.team):
        stop("The Apple team is not set")  # GitHub gives an empty text for a secret that is not set.
    a.work.mkdir(parents=True, exist_ok=True)
    for name in "looked.json", "appcast.xml", "old-signature":
        (a.work / name).unlink(missing_ok=True)
    info = look_at_app(a.ship, a.team)
    version, offered = info["CFBundleShortVersionString"], last_version(a.last, a.old_list, a.old_key)
    if order(version) <= order(offered):
        stop(f"{version} is not above {offered}, the newest version so far")
    if (a.last / "appcast.xml").exists() and not appcast_right(info["SUPublicEDKey"], a.last / "appcast.xml"):
        stop("The key in the app is not the one that signed the last appcast.xml. The apps people have trust that one alone")
    (a.work / "looked.json").write_text(json.dumps({
        "version": version, "number": info["CFBundleVersion"], "macos": info["LSMinimumSystemVersion"], "key": info["SUPublicEDKey"], "offered": offered,
        "files": {name: sha256(a.ship / name) for name in (ARCHIVE, "Skill-Studio.dmg")}}))
    print(f"{version} may be offered, after {offered}")


def looked(a):
    """What `look` found, as long as the files are still the ones it saw."""
    if not (a.work / "looked.json").exists():
        stop("Nothing is signed that `lists.py look` has not let pass")
    seen = json.loads((a.work / "looked.json").read_text())
    if changed := [name for name, sum in seen["files"].items() if sha256(a.ship / name) != sum]:
        stop(f"{changed[0]} changed after `lists.py look`")
    return seen


def address(version, name):
    return f"https://github.com/sergical/skill-studio/releases/download/v{version}/{name}"


def sign_new(a):
    secret, seen, file = key("SPARKLE_PRIVATE_KEY"), looked(a), a.ship / FOR_SPARKLE
    tool = root / "window/.build/artifacts/sparkle/Sparkle/bin/sign_update"
    signature = sign("Sparkle's tool", tool, "-f", "-", "-p", file, input=secret)
    appcast = a.work / "appcast.xml"
    appcast.write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="{SPARKLE[1:-1]}">
  <channel>
    <title>Skill Studio</title>
    <sparkle:bundleIdentifier>{ID}</sparkle:bundleIdentifier>
    <item>
      <title>{seen["version"]}</title>
      <pubDate>{datetime.datetime.now(datetime.timezone.utc):%a, %d %b %Y %H:%M:%S +0000}</pubDate>
      <sparkle:version>{seen["number"]}</sparkle:version>
      <sparkle:shortVersionString>{seen["version"]}</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>{seen["macos"]}</sparkle:minimumSystemVersion>
      <enclosure url="{escape(address(seen["version"], file.name))}" length="{file.stat().st_size}" type="application/octet-stream" sparkle:edSignature="{signature}"/>
    </item>
  </channel>
</rss>
""")
    sign("Sparkle's tool", tool, "-f", "-", "--disable-signing-warning", appcast, input=secret)


def sign_old(a):
    if not SIGNER.exists():
        stop(f"The tool of the old signature is not there. Copy ship/signer to out/signer, then: npm ci --ignore-scripts --prefix out/signer")
    names = "TAURI_SIGNING_PRIVATE_KEY", "TAURI_SIGNING_PRIVATE_KEY_PASSWORD"
    secrets, seen, archive = {name: key(name) for name in names}, looked(a), a.ship / ARCHIVE
    sign("The tool of the old signature", SIGNER, "signer", "sign", "--app-version", seen["version"], archive, secrets=secrets)
    shutil.move(f"{archive}.sig", a.work / "old-signature")


def finish(a):
    seen, appcast, old = looked(a), a.work / "appcast.xml", a.work / "old-signature"
    version, archive = seen["version"], a.ship / ARCHIVE
    if not appcast.exists() or not old.exists():
        stop("`lists.py sign-new` and `lists.py sign-old` come first")
    if not appcast_right(seen["key"], appcast) or not signed_by(
            seen["key"], xml.parse(appcast).find("channel/item/enclosure").attrib[f"{SPARKLE}edSignature"], a.ship / FOR_SPARKLE):
        stop("SPARKLE_PRIVATE_KEY does not belong to the key in the app. Nobody could install the next version")
    signature = old.read_text().strip()
    if not minisign_right(a.old_key.read_text(), signature, archive, version):
        stop("TAURI_SIGNING_PRIVATE_KEY does not belong to the key that 0.5.6 and 0.5.7 trust")

    one = {"signature": signature, "url": address(version, archive.name)}
    (a.ship / "latest-macos15.json").write_text(json.dumps(
        {"version": version, "notes": "", "pub_date": f"{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%dT%H:%M:%SZ}",
         "platforms": {"darwin-aarch64": one, "darwin-x86_64": one}}, indent=2) + "\n")
    shutil.copyfile(a.old_list, a.ship / "latest.json")
    shutil.copyfile(appcast, a.ship / "appcast.xml")
    (a.ship / "skill-studio.rb").write_text((root / "ship/skill-studio.rb").read_text().replace('"0.0.0"', f'"{version}"')
                                            .replace(f'"{"0" * 64}"', f'"{seen["files"]["Skill-Studio.dmg"]}"'))
    print(f"Lists for {version}, after {seen['offered']}")


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    parts = ask.add_subparsers(dest="part", required=True)
    for name, does in ("fetch", fetch), ("look", look), ("sign-new", sign_new), ("sign-old", sign_old), ("finish", finish):
        part = parts.add_parser(name)
        part.set_defaults(does=does)
        if name in ("fetch", "look"):
            part.add_argument("last", type=Path)
        part.add_argument("--ship", type=Path, default=root / "out/ship", help="the folder with the app")
        part.add_argument("--work", type=Path, default=root / "out/lists", help="where the parts leave things for each other")
        part.add_argument("--old-list", type=Path, default=root / "ship/latest.json", help="latest.json as it has to stay")
        part.add_argument("--old-key", type=Path, default=root / "ship/tauri.pub", help="the key that 0.5.6 and 0.5.7 trust")
    who = parts.choices["look"].add_mutually_exclusive_group(required=True)
    who.add_argument("--team")
    who.add_argument("--test", action="store_true")
    parts.add_parser("newest").add_argument("version")
    a = ask.parse_args()
    if a.part == "newest":
        if why := newest(a.version, json.load(sys.stdin)):
            stop(why)
    else:
        a.does(a)


if __name__ == "__main__":
    main()
