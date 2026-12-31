# Puts "Skill Studio.app" together and signs it. For window/run.sh and ship/build.sh, which source this; both have `set -eu`.
window=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# Without these, `swift build` asks for the passwords of github.com in the keychain, which opens a window of macOS and waits.
swift_quiet=(--disable-keychain --disable-netrc --package-path "$window")

# bundle APP PROGRAM VERSION BUILD FOLDER [swift build options]   puts APP together, not signed. Swift builds it in FOLDER
bundle() {
    local app=$1 program=$2 version=$3 number=$4 folder=$5 products from
    shift 5
    set -- --scratch-path "$folder" "$@"
    swift build "${swift_quiet[@]}" -c release --product SkillStudio "$@"
    products=$(swift build "${swift_quiet[@]}" -c release --show-bin-path "$@")
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Helpers" "$app/Contents/Resources/Licenses" "$app/Contents/Frameworks"
    cp "$products/SkillStudio" "$app/Contents/MacOS/"
    strip -x "$app/Contents/MacOS/SkillStudio"
    cp "$program" "$app/Contents/Helpers/skill-studio"
    # Sparkle's XPC services are for apps in Apple's sandbox, which this one is not in.
    rsync -a --exclude XPCServices --exclude Headers --exclude PrivateHeaders --exclude Modules \
        "$products/Sparkle.framework" "$app/Contents/Frameworks/"
    for from in "$folder"/checkouts/*; do cp "$from"/LICENSE* "$app/Contents/Resources/Licenses/$(basename "$from").txt"; done
    cp "$window/Resources/AppIcon.icns" "$app/Contents/Resources/"
    xcrun actool "$window/Resources/Assets.xcassets" --compile "$app/Contents/Resources" --platform macosx \
        --minimum-deployment-target 15.0 --accent-color AccentColor --output-partial-info-plist "$folder/assets.plist" > /dev/null
    cp "$window/Resources/Info.plist" "$app/Contents/"
    plutil -replace CFBundleShortVersionString -string "$version" "$app/Contents/Info.plist"
    plutil -replace CFBundleVersion -string "$number" "$app/Contents/Info.plist"
}

# sign PATH [codesign options]   as SIGN_AS, or for tests only ("ad hoc") without one. Both with Apple's hardened runtime
sign() {
    local as=${SIGN_AS:--} path=$1 stamp=--timestamp
    shift
    [ "$as" != - ] || stamp=--timestamp=none
    codesign --force --options runtime "$stamp" "$@" --sign "$as" "$path"
}

# sign_bundle APP   from the inside out. The program keeps the signature it has. The hardened runtime loads Sparkle only when it is
# of the same Apple team as the app. A test signature has no team, so a test build, and only that, is allowed to load any.
sign_bundle() {
    local sparkle="$1/Contents/Frameworks/Sparkle.framework" part
    for part in "$sparkle/Versions/B/Autoupdate" "$sparkle/Versions/B/Updater.app" "$sparkle"; do sign "$part"; done
    if [ "${SIGN_AS:--}" = - ]; then sign "$1" --entitlements "$window/ad-hoc.entitlements"; else sign "$1"; fi
    codesign --verify --deep --strict "$1"
}
