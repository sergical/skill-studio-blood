#!/usr/bin/env bash
# Has Apple check these files, and waits for its answer: ship/ask-apple.sh FILE...
# With APPLE_ID, APPLE_PASSWORD and APPLE_TEAM_ID. Only notarytool, Apple's own tool, gets them.
set -euo pipefail
who=(--apple-id "$APPLE_ID" --password "$APPLE_PASSWORD" --team-id "$APPLE_TEAM_ID")
unset APPLE_ID APPLE_PASSWORD APPLE_TEAM_ID
for file in "$@"; do
    # The answer counts, not the exit number, which is 0 for a refusal too.
    answer=$(xcrun notarytool submit "$file" "${who[@]}" --wait --output-format json) || true
    if [ "$(jq -r .status <<< "$answer")" != Accepted ]; then
        echo "::error::Apple did not accept $file: $answer"
        xcrun notarytool log "$(jq -r .id <<< "$answer")" "${who[@]}" || true
        exit 1
    fi
done
