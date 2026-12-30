#!/bin/bash
# The real program, $REAL_PROGRAM, with what it cannot be made to do in a test. So its answers are always those of today.
# Files in ~/standin steer it:
#   delay   how many seconds an answer waits after the work is done. SIGTERM ends the wait. The process number is in `pid`
#   fault   crash, hang, bad (half an answer), exit (a whole answer, then exit 101), newer (a form from the future),
#           null (without data), child (a program it left behind keeps its stdout open), helper (a program it left behind
#           lives for 12 seconds; its number is in `helper`), or deaf (SIGTERM does not end the wait)
at="$HOME/standin"
fault=$(cat "$at/fault" 2> /dev/null)
delay=$(cat "$at/delay" 2> /dev/null)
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
