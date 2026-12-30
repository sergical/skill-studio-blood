#!/bin/bash
# Builds, tests or opens the window. Everything it makes is in `out/window` and `window/.build`, which git ignores.
#   run.sh program        the real program, from `core/`, as out/window/skill-studio
#   run.sh build          "out/window/Skill Studio.app" with that program inside, signed for this Mac only
#   run.sh home           a home folder with made-up skills, as out/window/home
#   run.sh open [light|dark]   opens the app on that home. Opened from Finder it shows your own skills
#   run.sh test           the tests, without a window
#   run.sh measure        an app that times itself, as out/window/Measure.app
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
out="$root/out/window"
mkdir -p "$out"

program() {
    (. "$root/env.sh" && cd "$root" && blood build app.main --release -o "$out/skill-studio")
}

home() {
    [ -d "$out/home" ] || python3 "$root/window/checks/home.py" "$out/home" "$out/skill-studio"
}

# app NAME [swift build options]
app() {
    local to="$out/$1.app/Contents"
    shift
    program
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
    program) program ;;
    build) app "Skill Studio" ;;
    home) program; home ;;
    open)
        app "Skill Studio"
        home
        case "${2:-}" in
            light) set -- -NSRequiresAquaSystemAppearance YES ;;
            dark) set -- -AppleInterfaceStyle Dark ;;
            *) set -- ;;
        esac
        # As the Dock opens it: with almost nothing in its environment, and in no folder of its own.
        cd /
        exec env -i HOME="$out/home" CFFIXED_USER_HOME="$out/home" USER="$USER" SHELL="${SHELL:-/bin/zsh}" TMPDIR="$TMPDIR" \
            PATH=/usr/bin:/bin:/usr/sbin:/sbin "$out/Skill Studio.app/Contents/MacOS/SkillStudio" "$@" ;;
    measure) app Measure --scratch-path "$root/window/.build/measure" -Xswiftc -DMEASURE ;;
    test)
        program
        # Four at a time: each test watches a home of its own, for which macOS opens some hundred files, and one process has 10,240.
        REAL_PROGRAM="$out/skill-studio" SWT_EXPERIMENTAL_MAXIMUM_PARALLELIZATION_WIDTH=4 swift test --package-path "$root/window" ;;
    *) echo "run.sh program, build, home, open, test or measure" >&2; exit 2 ;;
esac
