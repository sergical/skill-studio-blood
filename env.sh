# Source this to use the project's own Blood toolchain: `. ./env.sh`
# The toolchain lives in .toolchain/ (git-ignored). Blood 0.0.26 wants the package cache outside the checkout, so worktrees share one.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export PATH="$ROOT/.toolchain/blood/bin:$PATH"
export BLOOD_PKG_CACHE="$HOME/Library/Caches/skill-studio-blood/pkgs"
export BLOOD_TOOLCHAIN_AUTO=0
