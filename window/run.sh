#!/bin/bash
# Builds, tests or opens the window. Everything it makes is in `out/window` and `window/.build`, which git ignores.
#   run.sh standin        the stand-in program, from `window/standin`, as out/window/skill-studio
#   run.sh build          "out/window/Skill Studio.app" with that program inside, signed for this Mac only
#   run.sh open [light|dark]   opens it on made-up skills
#   run.sh test           the tests, without a window
#   run.sh measure        an app that times itself, as out/window/Measure.app
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
out="$root/out/window"
mkdir -p "$out/standin"

standin() {
    # In a copy, because the stand-in is not a member of the checkout's workspace.
    . "$root/env.sh"
    rsync -a --delete "$root/window/standin/" "$out/standin/"
    echo 'Workspace { members: ["standin"] }' > "$out/workspace.blood"
    (cd "$out" && blood build standin.main -o skill-studio)
}

# app NAME [swift build options]
app() {
    local to="$out/$1.app/Contents"
    shift
    standin
    swift build --package-path "$root/window" -c release --product SkillStudio "$@"
    rm -rf "$to"
    mkdir -p "$to/MacOS" "$to/Helpers" "$to/Resources"
    cp "$(swift build --package-path "$root/window" -c release --show-bin-path "$@")/SkillStudio" "$to/MacOS/"
    strip -x "$to/MacOS/SkillStudio"
    cp "$out/skill-studio" "$to/Helpers/"
    cp "$root/window/Resources/Info.plist" "$to/"
    cp "$root/window/Resources/AppIcon.icns" "$to/Resources/"
    xcrun actool "$root/window/Resources/Assets.xcassets" --compile "$to/Resources" --platform macosx \
        --minimum-deployment-target 15.0 --accent-color AccentColor --output-partial-info-plist "$out/assets.plist" > /dev/null
    codesign --force --sign - "$to/Helpers/skill-studio"
    codesign --force --sign - "$(dirname "$to")"
}

case "${1:-build}" in
    standin) standin ;;
    build) app "Skill Studio" ;;
    open)
        app "Skill Studio"
        case "${2:-}" in
            light) set -- -NSRequiresAquaSystemAppearance YES ;;
            dark) set -- -AppleInterfaceStyle Dark ;;
            *) set -- ;;
        esac
        exec "$out/Skill Studio.app/Contents/MacOS/SkillStudio" "$@" ;;
    measure) app Measure --scratch-path "$root/window/.build/measure" -Xswiftc -DMEASURE ;;
    test)
        standin
        STANDIN_PROGRAM="$out/skill-studio" swift test --package-path "$root/window" ;;
    *) echo "run.sh standin, build, open, test or measure" >&2; exit 2 ;;
esac
