#!/usr/bin/env bash
# Puts the Blood that this program is built with into .toolchain, on a machine that has none. env.sh finds it there.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .toolchain/blood/default .toolchain/blood/bin
file=$(mktemp)
trap 'rm "$file"' EXIT
curl -fsSL --retry 3 -o "$file" https://github.com/anomalyco/blood/releases/download/v0.0.26/blood-0.0.26-macos-arm64.tar.gz
echo "d057a989731a975d68da322a5cee546b72dff5a0553ae9a7df0bf3cdbe2bf028  $file" | shasum -a 256 -c -
tar -xzf "$file" -C .toolchain/blood/default
ln -sf ../default/blood .toolchain/blood/bin/blood
