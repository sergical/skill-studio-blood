# Source this to use the project's own Blood toolchain: `. ./env.sh`
# The toolchain and its package cache live in .toolchain/ (git-ignored), so nothing is written to the home folder.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export PATH="$ROOT/.toolchain/blood/bin:$PATH"
export BLOOD_PKG_CACHE="$ROOT/.toolchain/pkgs"
export BLOOD_TOOLCHAIN_AUTO=0
