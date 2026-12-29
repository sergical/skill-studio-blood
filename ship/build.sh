#!/usr/bin/env bash
# Builds the command for Apple and Intel Macs as one signed file, and packs it for npm and as a plain download.
#     ship/build.sh                                         signed for tests only ("ad hoc"), no account
#     SIGN_AS="Developer ID Application" ship/build.sh      signed for a release
# Everything it makes is in out/ship. The version is VERSION in core/app/app.blood, asked from the built program.
set -euo pipefail
cd "$(dirname "$0")/.."
. ./env.sh
out=out/ship
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
rm -rf "$out"; mkdir -p "$out"

for chip in arm64 x64; do blood build app.main --target "macos-$chip" -o "$stage/$chip"; done
lipo -create "$stage/arm64" "$stage/x64" -output "$out/skill-studio"
strip -x "$out/skill-studio"
sign_as=${SIGN_AS:--}
stamp=--timestamp; [ "$sign_as" != - ] || stamp=--timestamp=none
codesign --force --options runtime "$stamp" --sign "$sign_as" "$out/skill-studio"
codesign --verify --strict "$out/skill-studio"
version=$("$out/skill-studio" --version); version=${version##* }

# tar, because zip as GitHub handles it loses the mark that a file is a program.
COPYFILE_DISABLE=1 tar --no-mac-metadata --uid 0 --gid 0 --uname "" --gname "" -czf "$out/skill-studio-macos.tar.gz" -C "$out" skill-studio
(cd "$out" && shasum -a 256 skill-studio-macos.tar.gz > skill-studio-macos.tar.gz.sha256)

cp -R ship/npm "$stage/npm"
sed -i '' "s/\"0\.0\.0\"/\"$version\"/" "$stage"/npm/*/package.json
mkdir "$stage/npm/cli-darwin-arm64/bin"
cp "$out/skill-studio" "$stage/npm/cli-darwin-arm64/bin/"
npm pack "$stage/npm/skill-studio" "$stage/npm/cli-darwin-arm64" --pack-destination "$out" --cache "$stage/cache" --silent > /dev/null
echo "skill-studio $version"; ls -l "$out"
