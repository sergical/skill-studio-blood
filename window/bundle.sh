# Puts "Skill Studio.app" together and signs it. For window/run.sh and ship/build.sh, which source this; both have `set -eu`.
window=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# Without these, `swift build` asks for the passwords of github.com in the keychain, which opens a window of macOS and waits.
swift_quiet=(--disable-keychain --disable-netrc --package-path "$window")

# bundle APP PROGRAM VERSION BUILD [swift build options]   puts APP together, not signed
bundle() {
    local app=$1 program=$2 version=$3 number=$4 products
    shift 4
    swift build "${swift_quiet[@]}" -c release --product SkillStudio "$@"
    products=$(swift build "${swift_quiet[@]}" -c release --show-bin-path "$@")
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Helpers" "$app/Contents/Resources" "$app/Contents/Frameworks"
    cp "$products/SkillStudio" "$app/Contents/MacOS/"
    strip -x "$app/Contents/MacOS/SkillStudio"
    cp "$program" "$app/Contents/Helpers/skill-studio"
    # Sparkle's XPC services are for apps in Apple's sandbox, which this one is not in.
    rsync -a --exclude XPCServices --exclude Headers --exclude PrivateHeaders --exclude Modules \
        "$products/Sparkle.framework" "$app/Contents/Frameworks/"
    cp "$window/.build/checkouts/Sparkle/LICENSE" "$app/Contents/Resources/Sparkle-LICENSE.txt"
    cp "$window/Resources/AppIcon.icns" "$app/Contents/Resources/"
    xcrun actool "$window/Resources/Assets.xcassets" --compile "$app/Contents/Resources" --platform macosx \
        --minimum-deployment-target 15.0 --accent-color AccentColor --output-partial-info-plist "$window/.build/assets.plist" > /dev/null
    cp "$window/Resources/Info.plist" "$app/Contents/"
    plutil -replace CFBundleShortVersionString -string "$version" "$app/Contents/Info.plist"
    plutil -replace CFBundleVersion -string "$number" "$app/Contents/Info.plist"
}

# sign PATH...   as SIGN_AS, or for tests only ("ad hoc") without one. Apple's hardened runtime loads a framework only from the
# same Apple team, and a test signature has none, so a test build goes without it.
sign() {
    local as=${SIGN_AS:--} path
    local how=(--options runtime --timestamp)
    [ "$as" != - ] || how=(--timestamp=none)
    for path in "$@"; do codesign --force "${how[@]}" --sign "$as" "$path"; done
}

# sign_bundle APP   from the inside out. The program keeps the signature it has.
sign_bundle() {
    local sparkle="$1/Contents/Frameworks/Sparkle.framework"
    sign "$sparkle/Versions/B/Autoupdate" "$sparkle/Versions/B/Updater.app" "$sparkle" "$1"
    codesign --verify --deep --strict "$1"
}
