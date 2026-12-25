#!/bin/sh
# Runs the built program through its main flows in a throwaway home folder: look, count uses, turn a skill
# off, undo, redo.
# Usage: checks/flow.sh [path to the built program]. Exits non-zero on the first thing that is wrong.
set -eu
bin="$(cd "$(dirname "${1:-out/skill-studio}")" && pwd)/$(basename "${1:-out/skill-studio}")"
home="$(mktemp -d)"
trap 'rm -rf "$home"' EXIT
run() { HOME="$home" "$bin" "$@"; }
fail() { echo "FAILED: $1"; exit 1; }

# pdf lives in the shared folder, Claude Code reaches it through a link, and pi has its own different copy.
mkdir -p "$home/.agents/skills/pdf/scripts" "$home/.agents/skills/notes" "$home/.claude/skills" "$home/.pi/agent/skills/pdf"
printf -- '---\nname: pdf\ndescription: Read PDF files.\n---\nUse pdftotext.\n' > "$home/.agents/skills/pdf/SKILL.md"
printf 'pdftotext "$1" -\n' > "$home/.agents/skills/pdf/scripts/extract.sh"
chmod +x "$home/.agents/skills/pdf/scripts/extract.sh"
printf -- '---\nname: notes\ndescription: Keep notes.\ndisable-model-invocation: true\n---\n' > "$home/.agents/skills/notes/SKILL.md"
printf -- '---\nname: pdf\ndescription: An older way to read PDF files.\n---\n' > "$home/.pi/agent/skills/pdf/SKILL.md"
ln -s ../../.agents/skills/pdf "$home/.claude/skills/pdf"

# Three Claude Code sessions. In the first the agent calls pdf, a helper agent of a workflow calls pdf again and
# also notes, and the person types /compact, which is a command of the agent and not a skill. In the second
# the person types /pdf. The third was continued from the first, so it starts with a copy of that call of notes.
now="$(date -u +%Y-%m-%dT%H:%M:%S.000Z)"
logs="$home/.claude/projects/-work"
mkdir -p "$logs/s1/subagents/workflows/wf_1"
called() { printf '{"type":"assistant","sessionId":"%s","timestamp":"%s","message":{"role":"assistant","content":[{"type":"tool_use","id":"t1","name":"Skill","input":{"skill":"%s"}}]}}\n' "$1" "$now" "$2"; }
typed() { printf '{"type":"user","sessionId":"%s","timestamp":"%s","message":{"role":"user","content":"<command-message>%s</command-message><command-name>/%s</command-name>"}}\n' "$1" "$now" "$2" "$2"; }
{ called s1 pdf; typed s1 compact; } > "$logs/s1.jsonl"
{ called s1 pdf; called s1 notes; } > "$logs/s1/subagents/workflows/wf_1/agent-a.jsonl"
typed s2 pdf > "$logs/s2.jsonl"
called s3 notes | sed 's/^{/{"forkedFrom":{"sessionId":"s1","messageUuid":"m1"},/' > "$logs/s3.jsonl"

# Every path under the agents' folders with its type, mode and link target, every file's size and time, and
# every file's hash. A folder's own time is left out: moving something out of a folder and back changes it.
snapshot() {
    ( cd "$home" && find .agents/skills .claude .pi -exec stat -f '%N %HT %Lp %Y' {} + | LC_ALL=C sort
      find .agents/skills .claude .pi -type f -exec stat -f '%N %z %m' {} + | LC_ALL=C sort
      find .agents/skills .claude .pi -type f -exec shasum -a 256 {} + | LC_ALL=C sort )
}
before="$(snapshot)"

run show pdf | grep -q '^Claude Code: on its own' || fail "Claude Code should see pdf through its link"
run show pdf | grep -q '^pi: hidden by' || fail "pi's own pdf should hide the shared one"
run show notes | grep -q '^Codex: on its own' || fail "Codex ignores the header's ask-only setting"
run show notes | grep -q '^Claude Code: broken\|^Claude Code: on' && fail "Claude Code cannot see notes: nothing links it"
run show notes | grep -q '^pi: only when asked' || fail "pi should offer notes only when asked"
run | grep -q 'pdf, different content' || fail "the two pdf folders should be listed as different copies"
run uses | grep -q '^  2  pdf$' || fail "pdf was called in one session, by the agent and its helper, and typed in another: two uses"
run uses | grep -q '^  1  notes$' || fail "notes was called once, by a helper agent, and a continued session only copied that call"
run uses | grep -q 'compact' && fail "/compact is the agent's own command, so it should not be listed"

run set pdf off | grep -q 'No folder or link moved' || fail "set pdf off should say that no folder or link moved"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf off must not move the shared skill folder"
[ -f "$home/.agents/skills/pdf/SKILL.md" ] || fail "set pdf off must leave SKILL.md in the skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf off must not move the Claude Code link"
[ -d "$home/.pi/agent/skills/pdf" ] || fail "set pdf off must not move pi's own copy"
[ ! -e "$home/.agents/skills-parked/pdf" ] || fail "set pdf off must not park the skill folder"
grep -q 'disable-model-invocation: true' "$home/.agents/skills/pdf/SKILL.md" || fail "set pdf off should set only-when-asked in SKILL.md"
grep -q '"pdf": "off"' "$home/.claude/settings.json" || fail "set pdf off should set Claude Code skillOverrides to off"
run show pdf | grep -q '^Claude Code: off (skillOverrides in .claude/settings.json)' || fail "Claude Code should see pdf as off"
run set pdf off | grep -q 'already off' || fail "turning off a skill that is already off should say so"

run undo >/dev/null || fail "undo should work"
[ "$(snapshot)" = "$before" ] || fail "undo should put back every file, link, mode and time"
run redo >/dev/null || fail "redo should work"
run show pdf | grep -q '^Claude Code: off (skillOverrides in .claude/settings.json)' || fail "redo should turn pdf off again"
[ -d "$home/.agents/skills/pdf" ] || fail "redo of set pdf off must not move the skill folder"
[ ! -e "$home/.agents/skills-parked/pdf" ] || fail "redo of set pdf off must not park the skill folder"
run undo >/dev/null
[ "$(snapshot)" = "$before" ] || fail "the second undo should also put everything back"
run set nothing-by-this-name off >/dev/null && fail "an unknown skill should say no"
echo "ok: look, uses, turn off, undo and redo all behave"

# Off-by-setting: set pdf ask (edits SKILL.md without moving folders), undo, redo, overwrite + apply, set auto
run set pdf ask | grep -q 'only when asked' || fail "set pdf ask should succeed"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf ask must not move the skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf ask must not move the link"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "Claude Code should see pdf as only when asked"
run undo | grep -q '^Took back' || fail "undo of set pdf ask should work"
run show pdf | grep -q '^Claude Code: on its own' || fail "undo should restore pdf to on its own"
run redo | grep -q '^Made again' || fail "redo of set pdf ask should work"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "redo should put disable-model-invocation back"
# Simulate an installer overwriting SKILL.md back to default; apply restores desired.json
printf -- '---
name: pdf
description: Read PDF files.
---
Use pdftotext.
' > "$home/.agents/skills/pdf/SKILL.md"
run show pdf | grep -q '^Claude Code: on its own' || fail "overwritten SKILL.md should revert to on its own"
run apply | grep -q '^Applied desired settings' || fail "apply should restore desired settings after overwrite"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "apply should restore disable-model-invocation"
run set pdf auto | grep -q 'back on its own' || fail "set pdf auto should clear disable-model-invocation"
run show pdf | grep -q '^Claude Code: on its own' || fail "set pdf auto should restore on its own"
echo "ok: set ask, undo, redo, apply after overwrite, and set auto all behave"

# Each agent's own off setting. set off must not move a skill folder.
run set pdf auto >/dev/null || true
run set pdf off | grep -q 'No folder or link moved' || fail "set pdf off should say that no folder or link moved"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf off moved the shared skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf off moved the Claude Code link"
[ -d "$home/.pi/agent/skills/pdf" ] || fail "set pdf off moved pi's own copy"
[ ! -e "$home/.agents/skills-parked/pdf" ] || fail "set pdf off parked the skill folder"
grep -q '"pdf": "off"' "$home/.claude/settings.json" || fail "set pdf off should write Claude Code skillOverrides off"
grep -q 'enabled = false' "$home/.codex/config.toml" || fail "set pdf off should write Codex [[skills.config]] enabled = false"
grep -q 'SKILL.md' "$home/.codex/config.toml" || fail "Codex off setting should name the SKILL.md path"
grep -q '"pdf": "deny"' "$home/.config/opencode/opencode.json" || fail "set pdf off should write OpenCode permission.skill deny"
grep -q '"-' "$home/.pi/agent/settings.json" || fail "set pdf off should write pi -<path> in settings.json skills"
grep -q 'disabled = \["pdf"\]' "$home/.grok/config.toml" || fail "set pdf off should write Grok Build [skills].disabled"
grep -q 'disable-model-invocation: true' "$home/.agents/skills/pdf/SKILL.md" || fail "Cursor has no off setting, so set pdf off should use ask in SKILL.md"

run show pdf | grep -q '^Codex: off' || fail "show should say Codex is off from its own setting"
run show pdf | grep -q '^OpenCode: off' || fail "show should say OpenCode is off from its own setting"
run show pdf | grep -q '^pi: off' || fail "show should say pi is off from its own setting"
run show pdf | grep -q '^Grok Build: off' || fail "show should say Grok Build is off from its own setting"
run show pdf | grep -q '^Cursor: only when asked' || fail "show should say Cursor is only when asked"
msg="$(run set pdf off)"
echo "$msg" | grep -q "paths moved" && fail "set off must not say paths moved"

run undo >/dev/null || fail "undo of set pdf off should work"
run set pdf off --agent codex | grep -q 'off for codex' || fail "set pdf off --agent codex should succeed"
grep -q 'enabled = false' "$home/.codex/config.toml" || fail "--agent codex should write Codex skills.config"
[ ! -e "$home/.config/opencode/opencode.json" ] || ! grep -q '"pdf": "deny"' "$home/.config/opencode/opencode.json" || fail "--agent codex should not write OpenCode"
[ -d "$home/.agents/skills/pdf" ] || fail "--agent codex moved the skill folder"
run undo >/dev/null

run set pdf off --agent opencode >/dev/null || fail "set pdf off --agent opencode should succeed"
grep -q '"pdf": "deny"' "$home/.config/opencode/opencode.json" || fail "--agent opencode should write permission.skill deny"
run undo >/dev/null

run set pdf off --agent pi >/dev/null || fail "set pdf off --agent pi should succeed"
grep -q '"-' "$home/.pi/agent/settings.json" || fail "--agent pi should write -<path>"
run undo >/dev/null

run set pdf off --agent grok >/dev/null || fail "set pdf off --agent grok should succeed"
grep -q 'disabled' "$home/.grok/config.toml" || fail "--agent grok should write [skills].disabled"
run undo >/dev/null

run set pdf off --agent cursor | grep -q 'only when asked for Cursor' || fail "Cursor has no off setting, so --agent cursor should use ask"
grep -q 'disable-model-invocation: true' "$home/.agents/skills/pdf/SKILL.md" || fail "--agent cursor should set ask in SKILL.md"
[ -d "$home/.agents/skills/pdf" ] || fail "--agent cursor moved the skill folder"
run undo >/dev/null

# away puts aside a dead link or a second copy, and refuses the only copy of a skill.
mkdir -p "$home/.cursor/skills"
ln -s /no/such/skill "$home/.cursor/skills/gone"
run away "$home/.cursor/skills/gone" | grep -q 'Put ' || fail "away should put a dead link aside"
[ ! -L "$home/.cursor/skills/gone" ] || fail "away should remove the dead link from where agents look"
run undo >/dev/null || fail "undo of away should work"
[ -L "$home/.cursor/skills/gone" ] || fail "undo should restore the dead link"

run away "$home/.pi/agent/skills/pdf" | grep -q 'Put ' || fail "away should put a second copy aside"
[ ! -d "$home/.pi/agent/skills/pdf" ] || fail "away should move the second copy aside"
[ -d "$home/.agents/skills/pdf" ] || fail "away of a second copy must leave the other copy"
run undo >/dev/null
[ -d "$home/.pi/agent/skills/pdf" ] || fail "undo should restore the second copy"

mkdir -p "$home/.agents/skills/notes"
printf -- '---\nname: notes\ndescription: Keep notes.\n---\n' > "$home/.agents/skills/notes/SKILL.md"
run away "$home/.agents/skills/notes" >/dev/null && fail "away must not turn off the only copy of a skill"
[ -d "$home/.agents/skills/notes" ] || fail "refused away must leave the only copy"
echo "ok: each agent's off setting, --agent, and away all behave"
