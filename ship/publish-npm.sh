#!/usr/bin/env bash
# Publishes the two npm packages that ship/build.sh made. The program goes first, and the starter only when npm serves the
# program: npm leaves out a package it cannot download yet and says nothing. Only ship/release.yml runs this.
#     ship/publish-npm.sh FOLDER
# It can run again: a version npm already has is skipped.
set -euo pipefail
folder=$(cd "$1" && pwd)

told() { tar -xOzf "$1" package/package.json | jq -r "$2"; }

# npm first says that a version is there, and later serves its archive. Only the archive counts.
served() {
  local archive
  archive=$(npm view "$1" dist.tarball --prefer-online 2> /dev/null) && [ -n "$archive" ] && curl -fsSL --max-time 60 -o /dev/null "$archive"
}

publish() {
  local name version tag=latest
  name=$(told "$1" .name) version=$(told "$1" .version)
  case $version in *-*) tag=next ;; esac
  if npm view "$name@$version" version > /dev/null 2>&1; then
    echo "npm already has $name@$version."
  else
    npm publish "$1" --access public --provenance --tag "$tag"
  fi
  for _ in $(seq 80); do
    if served "$name@$version"; then echo "npm serves $name@$version."; return; fi
    echo "Waiting for npm to serve $name@$version."; sleep 15
  done
  echo "npm did not serve $name@$version within 20 minutes. Run this job again later." >&2
  exit 1
}

publish "$(echo "$folder"/skill-studio-cli-darwin-arm64-*.tgz)"
publish "$(echo "$folder"/skill-studio-[0-9]*.tgz)"
