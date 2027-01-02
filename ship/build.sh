#!/usr/bin/env bash
# Builds everything a release holds, for Apple and Intel Macs. It is all in out/ship then.
#     ship/build.sh              for tests: signed without an account ("ad hoc"), with throwaway update keys in out/test-keys
# A release does it in two parts, as Apple checks the app in between, and its answer goes into the app:
#     SIGN_AS="Developer ID Application" ship/build.sh build     the command, packed, and "Skill Studio.app"
#     SIGN_AS="Developer ID Application" ship/build.sh pack      the disk image and the archive for the updaters
# The version is VERSION in core/app/app.blood, asked from the built program.
set -euo pipefail
cd "$(dirname "$0")/.."
. ./env.sh
. window/bundle.sh
out=out/ship
app="$out/Skill Studio.app"
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT

command_line() {
    for chip in arm64 x64; do blood build app.main --symbols --target "macos-$chip" -o "$stage/$chip"; done
    lipo -create "$stage/arm64" "$stage/x64" -output "$out/skill-studio"
    mkdir "$out/symbols"; cp "$out/skill-studio" "$out/symbols/" # with the names of its functions, for crash reports
    strip -x "$out/skill-studio"
    sign "$out/skill-studio"
    codesign --verify --strict "$out/skill-studio"
    version=$("$out/skill-studio" --version); version=${version##* }

    # tar, because zip as GitHub handles it loses the mark that a file is a program.
    COPYFILE_DISABLE=1 tar --no-mac-metadata --uid 0 --gid 0 --uname "" --gname "" -czf "$out/skill-studio-macos.tar.gz" -C "$out" skill-studio
    (cd "$out" && shasum -a 256 skill-studio-macos.tar.gz > skill-studio-macos.tar.gz.sha256)

    cp -R ship/npm "$stage/npm"
    sed -i '' "s/\"0\.0\.0\"/\"$version\"/" "$stage/npm/package.json"
    mkdir "$stage/npm/bin"; cp "$out/skill-studio" "$stage/npm/bin/"
    npm pack "$stage/npm" --pack-destination "$out" --cache "$stage/cache" --silent > /dev/null
}

# The number by which Sparkle tells versions apart. It takes 0.6.0-rc.1 and 0.6.0 for the same, so 0.6.0 is 6000 and its first
# trial is 5999.1.
number() {
    [[ $1 =~ ^([0-9]+)\.([0-9]{1,3})\.([0-9]{1,3})(-rc\.([1-9][0-9]*))?$ ]] || { echo "Version $1 is not like 0.6.0 or 0.6.0-rc.1." >&2; return 1; }
    local whole=$((BASH_REMATCH[1] * 1000000 + 10#${BASH_REMATCH[2]} * 1000 + 10#${BASH_REMATCH[3]}))
    if [ -n "${BASH_REMATCH[5]:-}" ]; then echo "$((whole - 1)).${BASH_REMATCH[5]}"; else echo "$whole"; fi
}

mac_app() {
    local key=ship/sparkle.pub plist="$app/Contents/Info.plist" build
    if [ "${SIGN_AS:--}" = - ]; then
        rm -rf out/test-keys; mkdir -p out/test-keys
        swift ship/ed25519.swift new out/test-keys/sparkle
        key=out/test-keys/sparkle.pub
    fi
    [ -s "$key" ] || { echo "$key is missing. See ship/README.md, Before the first release." >&2; exit 1; }

    build=$(number "$version")
    bundle "$app" "$out/skill-studio" "$version" "$build" "$window/.build" --arch arm64 --arch x86_64
    dsymutil "$(swift build "${swift_quiet[@]}" --scratch-path "$window/.build" -c release --show-bin-path --arch arm64 --arch x86_64)/SkillStudio" -o "$out/symbols/SkillStudio.dSYM"

    put() { plutil -replace "$@" "$plist"; }
    put CFBundleIdentifier -string com.skillstudio.app
    put SUFeedURL -string https://github.com/sergical/skill-studio/releases/latest/download/appcast.xml
    put SUPublicEDKey -string "$(tr -d '\n' < "$key")"
    # The list has to be signed and to name this app, and the archive is checked before anything in it is opened.
    put SURequireSignedFeed -bool true
    put SURequireFeedBundleIdentifier -bool true
    put SUVerifyUpdateBeforeExtraction -bool true
    # Only an app takes the place of this one, never an installer, and only after a click.
    put SUAllowsPackageUpdates -bool false
    put SUAllowsAutomaticUpdates -bool false
    put SUEnableAutomaticChecks -bool true
    put SUScheduledCheckInterval -integer 14400
    # Where crash reports go, when a person has switched them on. A test build has no address and no switch. The key in it is a public one.
    [ "${SIGN_AS:--}" = - ] || put CrashReportAddress -string https://e33870286a3a816b6b0301baf4e554b7@o4505994951065600.ingest.us.sentry.io/4512705212579840
    sign_bundle "$app"
}

pack() {
    COPYFILE_DISABLE=1 tar --no-mac-metadata --uid 0 --gid 0 --uname "" --gname "" -czf "$out/Skill-Studio.app.tar.gz" -C "$out" "Skill Studio.app"
    mkdir "$stage/disk"; ditto "$app" "$stage/disk/Skill Studio.app"; ln -s /Applications "$stage/disk/Applications"
    hdiutil create -quiet -ov -fs APFS -format UDZO -volname "Skill Studio" -srcfolder "$stage/disk" "$out/Skill-Studio.dmg"
    sign "$out/Skill-Studio.dmg"
}

case "${1:-all}" in
    all | build)
        rm -rf "$out"; mkdir -p "$out"
        command_line
        mac_app
        [ "${1:-all}" = build ] || pack
        echo "skill-studio $version" ;;
    pack) pack ;;
    number) number "$2"; exit ;; # what checks/app.py asks
    *) echo "build.sh, build.sh build or build.sh pack" >&2; exit 2 ;;
esac
ls -l "$out"
