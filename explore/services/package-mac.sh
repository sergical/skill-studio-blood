#!/usr/bin/env bash
# Makes "Skill Studio Probe.app" for both kinds of Mac, signs it with no identity (ad hoc) and checks it. Uses no Apple account and no key.
#     package-mac.sh ICON.png VERSION BUILD
# A release differs in three lines, marked RELEASE.
set -euo pipefail
cd "$(dirname "$0")"
. ../../env.sh
icon=$1 version=$2 build=$3
export MACOSX_DEPLOYMENT_TARGET=15.0
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
app="$stage/Skill Studio Probe.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Helpers" "$app/Contents/Resources" "$stage/icon.iconset" out

# One build for each processor, joined in one file. The window is the main program, the command line tool a helper beside it.
for pair in "window.main:MacOS/window" "mcpserver.main:Helpers/skill-studio"; do
  entry=${pair%%:*} to="$app/Contents/${pair#*:}"
  for target in macos-arm64 macos-x64; do blood build "$entry" --target "$target" -o "$stage/$target"; done
  lipo -create "$stage/macos-arm64" "$stage/macos-x64" -output "$to"
  strip -x "$to"
done

for size in 16 32 128 256 512; do
  sips -z $size $size "$icon" --out "$stage/icon.iconset/icon_${size}x${size}.png" > /dev/null
  sips -z $((size * 2)) $((size * 2)) "$icon" --out "$stage/icon.iconset/icon_${size}x${size}@2x.png" > /dev/null
done
iconutil -c icns "$stage/icon.iconset" -o "$app/Contents/Resources/AppIcon.icns"

plist="$app/Contents/Info.plist"
plutil -create xml1 "$plist"
set_key() { plutil -insert "$1" "$2" "$3" "$plist"; }
set_key CFBundleIdentifier -string com.skillstudio.probe
set_key CFBundleName -string "Skill Studio Probe"
set_key CFBundleExecutable -string window
set_key CFBundleIconFile -string AppIcon
set_key CFBundlePackageType -string APPL
set_key CFBundleInfoDictionaryVersion -string 6.0
set_key CFBundleShortVersionString -string "$version"
set_key CFBundleVersion -string "$build"
set_key LSMinimumSystemVersion -string "$MACOSX_DEPLOYMENT_TARGET"
set_key LSApplicationCategoryType -string public.app-category.developer-tools
set_key NSHighResolutionCapable -bool true
for folder in Desktop Documents Downloads; do
  set_key "NS${folder}FolderUsageDescription" -string "Skill Studio looks for skills in your projects here, so you can see and manage them."
done

# Inside out: helpers first, then the bundle. RELEASE: --sign "Developer ID Application" --timestamp
codesign --force --options runtime --sign - "$app/Contents/Helpers/skill-studio"
codesign --force --options runtime --sign - "$app"
codesign --verify --deep --strict "$app"
if otool -L "$app/Contents/MacOS/window" "$app/Contents/Helpers/skill-studio" | awk '/^\t/ {print $1}' | grep -vE '^(/usr/lib|/System/Library)/'; then
  echo "links a library that is not part of macOS" >&2; exit 1
fi
# RELEASE: xcrun notarytool submit app.zip --wait ; xcrun stapler staple "$app" ; spctl --assess --type execute "$app"
ditto -c -k --sequesterRsrc --keepParent "$app" "out/Skill-Studio-Probe.zip"
mkdir "$stage/disk"; ditto "$app" "$stage/disk/Skill Studio Probe.app"; ln -s /Applications "$stage/disk/Applications"
hdiutil create -quiet -ov -fs APFS -format UDZO -volname "Skill Studio Probe" -srcfolder "$stage/disk" out/Skill-Studio-Probe.dmg
# RELEASE: codesign, notarize and staple the disk image too.
mkdir -p out/app; ditto "$app" "out/app/Skill Studio Probe.app"
echo "out/app/Skill Studio Probe.app"
