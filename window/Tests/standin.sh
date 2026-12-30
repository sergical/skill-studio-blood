#!/bin/bash
# The real program, $REAL_PROGRAM, with what it cannot be made to do in a test. So its answers are always those of today.
# Files in ~/standin steer it:
#   only    the one command that `delay` and `fault` are for, and without it they are for all
#   delay   how many seconds an answer waits after the work is done. SIGTERM ends the wait. The process number is in `pid`
#   runs    gets a line with the command of each run
#   fault   crash, hang, bad (half an answer), exit (a whole answer, then exit 101), newer (a form from the future),
#           null (without data), child (a program it left behind keeps its stdout open), helper (a program it left behind
#           lives for 12 seconds; its number is in `helper`), deaf (SIGTERM does not end the wait), privacy (macOS keeps it out of
#           ~/Documents/team), or unwatched (a list of nothing to watch, which macOS refuses), or
#           later (Codex has a known history of the last six days alone)
at="$HOME/standin"
echo "$1" >> "$at/runs"
fault=$(cat "$at/fault" 2> /dev/null)
delay=$(cat "$at/delay" 2> /dev/null)
only=$(cat "$at/only" 2> /dev/null)
if [ -n "$only" ] && [ "$only" != "$1" ]; then fault= delay=; fi
case "$fault" in
    crash) kill -SEGV $$ ;;
    hang) exec sleep 3600 ;;
esac
answer=$("$REAL_PROGRAM" "$@")
code=$?
case "$fault" in
    bad) answer=${answer:0:$((${#answer} / 2))} ;;
    exit) code=101 ;;
    newer) answer=$(jq -c '.form = 2' <<< "$answer") ;;
    null) answer=$(jq -c '.data = null' <<< "$answer") ;;
    privacy) answer=$(jq -c --arg at "$HOME/Documents/team" '.data.unread += [{path: $at, why: "macOS does not let this program read it.", agents: ["codex"], privacy: true}]' <<< "$answer") ;;
    unwatched) answer=$(jq -c 'if .data.watch then .data.watch = [] else . end' <<< "$answer") ;;
    later) answer=$(jq -c '(.data.to | strptime("%Y-%m-%d") | mktime - 5 * 86400 | strftime("%Y-%m-%d")) as $day | (.data.agents[] | select(.id == "codex")).since = $day' <<< "$answer") ;;
    child) sleep 5 & ;;
    helper) sleep 12 > /dev/null 2>&1 & echo $! > "$at/helper" ;;
esac
if [ -n "$delay" ]; then
    if [ "$fault" = deaf ]; then trap '' TERM; else trap : TERM; fi
    echo $$ > "$at/pid"
    sleep "$delay" > /dev/null 2>&1 & wait $!
fi
printf '%s\n' "$answer"
exit $code
