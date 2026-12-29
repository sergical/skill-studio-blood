#!/bin/bash
# Tests, builds or opens the trial window. It works in a copy under `out/`, because `explore/ui` is not a member of
# the checkout's workspace: as one, everybody's checks would have to fetch and build the `ui` package.
#   run.sh test                    the headless tests
#   run.sh build                   out/ui/window and out/ui/shot
#   run.sh open [--light|--dark]   opens the window on the skills in $HOME, which it only reads
#   run.sh shot dark|light OUT.png a picture without a window
#   run.sh scroll                  times a moving list
set -eu
from=$(pwd)
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
. ./env.sh
work="$root/out/ui"
mkdir -p "$work/explore"
rsync -a --delete core "$work/"
rsync -a --delete --exclude shots explore/ui "$work/explore/"
echo 'Workspace { members: ["core/*", "explore/ui"] }' > "$work/workspace.blood"
cd "$work"
[ -f package.lock ] || blood pkg lock
what=${1:-test}
[ $# -eq 0 ] || shift
case "$what" in
    test) blood test explore/ui ;;
    build) blood build window.main -o "$work/window" && blood build window.shot.main -o "$work/shot" ;;
    open) blood build window.main -o "$work/window" && exec "$work/window" "$@" ;;
    shot) blood build window.shot.main -o "$work/shot" && cd "$from" && exec "$work/shot" "$@" ;;
    scroll) blood build window.shot.main -o "$work/shot" && exec "$work/shot" scroll ;;
    *) echo "run.sh test, build, open, shot or scroll" >&2; exit 2 ;;
esac
