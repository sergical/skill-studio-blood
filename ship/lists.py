#!/usr/bin/env python3
"""Writes the lists that tell people's apps of a new version, and the file for Homebrew, into out/ship beside the app.

    ship/lists.py LAST --team ID        for a release: Apple has checked the app, and team ID signed it
    ship/lists.py LAST --test           for an app that ship/build.sh made without an account

LAST is a folder with the lists of the newest release. Everything that could offer people a wrong app stops it before the first
signature. Sparkle, the updater in the app, does not look at the bundle id or the Apple team when its own signature is right.

The keys come from SPARKLE_PRIVATE_KEY, TAURI_SIGNING_PRIVATE_KEY and TAURI_SIGNING_PRIVATE_KEY_PASSWORD.
"""
import argparse, base64, datetime, hashlib, json, os, plistlib, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from xml.sax.saxutils import escape

root = Path(__file__).resolve().parent.parent
ID = "com.skillstudio.app"
SPARKLE = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"


def stop(why):
    sys.exit(f"STOPPED: {why}")


def run(*words, **more):
    return subprocess.run([str(w) for w in words], capture_output=True, text=True, **more)


def must(why, *words, **more):
    """What a command prints. A failure says why, and never prints a key."""
    done = run(*words, **more)
    if done.returncode:
        stop(f"{why}: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout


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


def minisign_right(key, signature, file):
    """The format of the old updater: https://jedisct1.github.io/minisign. `signature` is what a list holds."""
    key, lines = base64.b64decode(key), base64.b64decode(signature).decode().splitlines()
    sig, told, over = base64.b64decode(lines[1]), lines[2].removeprefix("trusted comment: ").encode(), lines[3]
    if sig[:2] != b"ED" or sig[2:10] != key[2:10]:
        return False
    key = base64.b64encode(key[10:]).decode()
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "sum").write_bytes(hashlib.blake2b(file.read_bytes()).digest())
        (Path(t) / "told").write_bytes(sig[10:] + told)
        return signed_by(key, base64.b64encode(sig[10:]).decode(), Path(t) / "sum") and signed_by(key, over, Path(t) / "told")


def look_at_app(ship, team):
    """Takes the app out of the archive people get, and returns its Info.plist, or stops."""
    with tempfile.TemporaryDirectory() as t:
        must("The archive does not open", "tar", "-xzf", ship / "Skill-Studio.app.tar.gz", "-C", t)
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


def last_version(last, old_list):
    """The newest version people were offered so far. Stops when the list of the old app is not the one it has to stay."""
    if not old_list.exists():
        stop(f"{old_list.name} is not in ship/. The last release of the old app has to come first: ship/README.md")
    if (last / "latest.json").read_bytes() != old_list.read_bytes():
        stop("latest.json of the newest release is not the one in ship/. It must never change: Macs with macOS 13 and 14 read it")
    offered = json.loads((last / "latest-macos15.json").read_text())["version"]
    # Only the last release of the old app has none.
    if not (last / "appcast.xml").exists() and offered != json.loads(old_list.read_text())["version"]:
        stop("The newest release has no appcast.xml")
    return offered


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("last", type=Path)
    who = ask.add_mutually_exclusive_group(required=True)
    who.add_argument("--team")
    who.add_argument("--test", action="store_true")
    ask.add_argument("--ship", type=Path, default=root / "out/ship", help="the folder with the app")
    ask.add_argument("--old-list", type=Path, default=root / "ship/latest.json", help="latest.json as it has to stay")
    ask.add_argument("--old-key", type=Path, default=root / "ship/tauri.pub", help="the key that 0.5.6 and 0.5.7 trust")
    a = ask.parse_args()
    if a.team is not None and not re.fullmatch(r"[A-Z0-9]{10}", a.team):
        stop("The Apple team is not set")  # GitHub gives an empty text for a secret that is not set.
    for name in "SPARKLE_PRIVATE_KEY", "TAURI_SIGNING_PRIVATE_KEY":
        if not os.environ.get(name):
            stop(f"{name} is not set")
    sparkle_key = os.environ.pop("SPARKLE_PRIVATE_KEY")  # Only Sparkle's own tool gets to see it.

    info = look_at_app(a.ship, a.team)
    version, archive = info["CFBundleShortVersionString"], a.ship / "Skill-Studio.app.tar.gz"
    offered = last_version(a.last, a.old_list)
    if order(version) <= order(offered):
        stop(f"{version} is not above {offered}, the newest version so far")
    if (a.last / "appcast.xml").exists() and not appcast_right(info["SUPublicEDKey"], a.last / "appcast.xml"):
        stop("The key in the app is not the one that signed the last appcast.xml. The apps people have trust that one alone")

    # From here on it signs.
    tool = root / "window/.build/artifacts/sparkle/Sparkle/bin/sign_update"
    sparkle = lambda *words: must("Sparkle's tool did not sign", tool, "-f", "-", *words, input=sparkle_key).strip()
    signer = root / "out/signer"
    if not (signer / "node_modules").exists():
        shutil.copytree(root / "ship/signer", signer, dirs_exist_ok=True)
        must("The tool of the old signature did not install", "npm", "ci", "--ignore-scripts", "--prefix", signer)
    must("The old signature was not made", signer / "node_modules/.bin/tauri", "signer", "sign", archive)
    old_signature = Path(f"{archive}.sig").read_text().strip()
    Path(f"{archive}.sig").unlink()
    new_signature = sparkle("-p", archive)
    if not signed_by(info["SUPublicEDKey"], new_signature, archive):
        stop("SPARKLE_PRIVATE_KEY does not belong to the key in the app. Nobody could install the next version")
    if not minisign_right(a.old_key.read_text(), old_signature, archive):
        stop("TAURI_SIGNING_PRIVATE_KEY does not belong to the key that 0.5.6 and 0.5.7 trust")

    url = f"https://github.com/sergical/skill-studio/releases/download/v{version}/{archive.name}"
    now = datetime.datetime.now(datetime.timezone.utc)
    one = {"signature": old_signature, "url": url}
    (a.ship / "latest-macos15.json").write_text(json.dumps(
        {"version": version, "notes": "", "pub_date": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "platforms": {"darwin-aarch64": one, "darwin-x86_64": one}}, indent=2) + "\n")
    shutil.copyfile(a.old_list, a.ship / "latest.json")
    appcast = a.ship / "appcast.xml"
    appcast.write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="{SPARKLE[1:-1]}">
  <channel>
    <title>Skill Studio</title>
    <sparkle:bundleIdentifier>{ID}</sparkle:bundleIdentifier>
    <item>
      <title>{version}</title>
      <pubDate>{now:%a, %d %b %Y %H:%M:%S +0000}</pubDate>
      <sparkle:version>{info["CFBundleVersion"]}</sparkle:version>
      <sparkle:shortVersionString>{version}</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>{info["LSMinimumSystemVersion"]}</sparkle:minimumSystemVersion>
      <enclosure url="{escape(url)}" length="{archive.stat().st_size}" type="application/octet-stream" sparkle:edSignature="{new_signature}"/>
    </item>
  </channel>
</rss>
""")
    sparkle("--disable-signing-warning", appcast)
    image = hashlib.sha256((a.ship / "Skill-Studio.dmg").read_bytes()).hexdigest()
    (a.ship / "skill-studio.rb").write_text((root / "ship/skill-studio.rb").read_text().replace('"0.0.0"', f'"{version}"').replace(f'"{"0" * 64}"', f'"{image}"'))
    print(f"Lists for {version}, after {offered}")


if __name__ == "__main__":
    main()
