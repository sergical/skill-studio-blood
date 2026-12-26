#!/bin/sh
# Runs the built program through its main flows in a throwaway home folder: look, the agents' own lists, a
# repo's skills, count uses by every agent, set ask and off, the wants file, undo and redo.
# Usage: checks/flow.sh [path to the built program]. Exits non-zero on the first thing that is wrong.
set -eu
bin="$(cd "$(dirname "${1:-out/skill-studio}")" && pwd)/$(basename "${1:-out/skill-studio}")"
home="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$home"' EXIT
# Every command runs from a folder of the throwaway home, so the folder it is started in is never a real one.
run() { ( cd "$home" && HOME="$home" "$bin" "$@" ); }
run_in() { ( cd "$1" && shift && HOME="$home" "$bin" "$@" ); }
fail() { echo "FAILED: $1"; exit 1; }

# pdf lives in the shared folder, Claude Code reaches it through a link, and pi has its own different copy.
mkdir -p "$home/.agents/skills/pdf/scripts" "$home/.agents/skills/notes" "$home/.claude/skills" "$home/.pi/agent/skills/pdf"
printf -- '---\nname: pdf\ndescription: Read PDF files.\n---\nUse pdftotext.\n' > "$home/.agents/skills/pdf/SKILL.md"
printf 'pdftotext "$1" -\n' > "$home/.agents/skills/pdf/scripts/extract.sh"
chmod +x "$home/.agents/skills/pdf/scripts/extract.sh"
printf -- '---\nname: notes\ndescription: Keep notes.\ndisable-model-invocation: true\n---\n' > "$home/.agents/skills/notes/SKILL.md"
printf -- '---\nname: pdf\ndescription: An older way to read PDF files.\n---\n' > "$home/.pi/agent/skills/pdf/SKILL.md"
ln -s ../../.agents/skills/pdf "$home/.claude/skills/pdf"

# Histories of four agents, each in its own format.
# Claude Code: in s1 the agent calls pdf, a helper agent of a workflow calls pdf again and also notes, and the
# person types /compact, which is a command of the agent and not a skill. In s2 the person types /pdf. s3 was
# continued from s1, so it starts with a copy of that call of notes. In s4 the agent opens pdf's SKILL.md, and
# runs commands that only name notes' file or print a copy of it in a source repo: none of those is a use.
now="$(date -u +%Y-%m-%dT%H:%M:%S.000Z)"
work="$home/work"
logs="$home/.claude/projects/-work"
mkdir -p "$work" "$logs/s1/subagents/workflows/wf_1"
tool() { printf '{"type":"assistant","sessionId":"%s","cwd":"%s","timestamp":"%s","message":{"role":"assistant","content":[{"type":"tool_use","id":"t1","name":"%s","input":{"%s":"%s"}}]}}\n' "$1" "$work" "$now" "$2" "$3" "$4"; }
called() { tool "$1" Skill skill "$2"; }
typed() { printf '{"type":"user","sessionId":"%s","timestamp":"%s","message":{"role":"user","content":"<command-message>%s</command-message><command-name>/%s</command-name>"}}\n' "$1" "$now" "$2" "$2"; }
{ called s1 pdf; typed s1 compact; } > "$logs/s1.jsonl"
{ called s1 pdf; called s1 notes; } > "$logs/s1/subagents/workflows/wf_1/agent-a.jsonl"
typed s2 pdf > "$logs/s2.jsonl"
called s3 notes | sed 's/^{/{"forkedFrom":{"sessionId":"s1","messageUuid":"m1"},/' > "$logs/s3.jsonl"
{ tool s4 Read file_path "$home/.agents/skills/pdf/SKILL.md"
  tool s4 Bash command "ls -l $home/.agents/skills/notes/SKILL.md"
  tool s4 Bash command "git diff -- .agents/skills/notes/SKILL.md"
  tool s4 Bash command "cat $home/src/skill-pack/skills/notes/SKILL.md"; } > "$logs/s4.jsonl"
# Codex: session x1 prints pdf's file with cat, and its helper agent prints it again and also notes'.
codex="$home/.codex/sessions/2026/12/01"
mkdir -p "$codex"
ran() { printf '{"timestamp":"%s","type":"event_msg","payload":{"type":"item_completed","item":{"type":"CommandExecution","command":["/bin/zsh","-lc","%s"]}}}\n' "$now" "$1"; }
{ printf '{"timestamp":"%s","type":"session_meta","payload":{"id":"x1","cwd":"%s","cli_version":"0.180.0"}}\n' "$now" "$work"
  ran "cat $home/.agents/skills/pdf/SKILL.md"; } > "$codex/rollout-2026-12-01T10-00-00-x1.jsonl"
{ printf '{"timestamp":"%s","type":"session_meta","payload":{"id":"x2","session_id":"x1","cwd":"%s","cli_version":"0.180.0"}}\n' "$now" "$work"
  ran "cat $home/.agents/skills/pdf/SKILL.md"; ran "sed -n 1,40p $home/.agents/skills/notes/SKILL.md"; } > "$codex/rollout-2026-12-01T10-05-00-x2.jsonl"
# pi opens notes' file with its read tool. Cursor opens pdf's.
pilogs="$home/.pi/agent/sessions/--$(printf %s "${work#/}" | tr / -)--"
mkdir -p "$pilogs" "$home/.cursor/projects/work/agent-transcripts/u1"
{ printf '{"type":"session","id":"p1","cwd":"%s","timestamp":"%s"}\n' "$work" "$now"
  printf '{"type":"message","timestamp":"%s","message":{"role":"assistant","content":[{"type":"toolCall","name":"read","arguments":{"path":"%s"}}]}}\n' "$now" "$home/.agents/skills/notes/SKILL.md"; } > "$pilogs/2026-12-01_p1.jsonl"
printf '{"role":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"path":"%s"}}]}}\n' "$home/.agents/skills/pdf/SKILL.md" > "$home/.cursor/projects/work/agent-transcripts/u1/u1.jsonl"

# The folder `work` is a repo with two skills of its own: deploy, and its own copy of pdf.
mkdir -p "$work/.claude/skills/deploy" "$work/.agents/skills/pdf"
printf -- '---\nname: deploy\ndescription: Deploy this repo to the test server.\n---\nRun make deploy.\n' > "$work/.claude/skills/deploy/SKILL.md"
printf -- '---\nname: pdf\ndescription: This repo keeps its PDF files in docs.\n---\n' > "$work/.agents/skills/pdf/SKILL.md"
# The repo also keeps a skill in its own shared folder, with a link from where Claude Code looks.
mkdir -p "$work/skills/build"
printf -- '---\nname: build\ndescription: Build this repo.\n---\n' > "$work/skills/build/SKILL.md"
ln -s ../../skills/build "$work/.claude/skills/build"
# The lists three agents wrote down at the start of their newest session in `work`, later than every file here.
# Claude Code's had no room for all of pdf's description, and holds a plugin's skill and a built-in one.
then="2099-01-01T00:00:00.000Z"
lists="$home/.claude/projects/$(printf %s "$work" | sed 's/[^A-Za-z0-9]/-/g')"
mkdir -p "$lists"
printf '{"type":"attachment","sessionId":"l1","cwd":"%s","version":"2.1.358","timestamp":"%s","attachment":{"type":"skill_listing","isInitial":true,"skillCount":5,"names":["pdf","deploy","build","vercel:deploy","init"],"content":"- pdf: Read PDF…\\n- deploy: Deploy this repo to the test server.\\n- build: Build this repo.\\n- vercel:deploy: Deploy the project to Vercel.\\n- init"}}\n' "$work" "$then" > "$lists/l1.jsonl"
# An older session with another list was resumed after that one, so its log changed last. A session that
# started later still has written no list. The list above, the newest by its own time, still counts.
printf '{"type":"attachment","sessionId":"l0","cwd":"%s","version":"2.1.300","timestamp":"2098-01-01T00:00:00.000Z","attachment":{"type":"skill_listing","isInitial":true,"skillCount":1,"names":["old-thing"],"content":"- old-thing"}}\n' "$work" > "$lists/l0.jsonl"
printf '{"type":"user","sessionId":"l2","cwd":"%s","timestamp":"%s","message":{"role":"user","content":"hello"}}\n' "$work" "$then" > "$lists/l2.jsonl"
# A log last changes after the time of the list inside it.
touch -t 209901020000 "$lists/l1.jsonl"; touch -t 209901030000 "$lists/l0.jsonl"; touch -t 209901040000 "$lists/l2.jsonl"
# Codex gives names only, keeps both skills called pdf, and has a built-in skill of its own.
printf '{"timestamp":"%s","type":"response_item","payload":{"type":"message","role":"developer","content":[{"type":"input_text","text":"<skills_instructions>\\n### Skill roots\\n- `r0` = `%s`\\n- `r1` = `%s`\\n### Available skills\\n- pdf (file: r0/pdf/SKILL.md)\\n- pdf (file: r1/pdf/SKILL.md)\\n- notes (file: r0/notes/SKILL.md)\\n- fresh (file: r0/fresh/SKILL.md)\\n- imagegen (file: %s/.codex/skills/.system/imagegen/SKILL.md)\\n</skills_instructions>"}]}}\n' "$then" "$home/.agents/skills" "$work/.agents/skills" "$home" >> "$codex/rollout-2026-12-01T10-05-00-x2.jsonl"
# pi's newest session here was long ago, before the skill `fresh` was made.
mkdir -p "$home/.agents/skills/fresh"
printf -- '---\nname: fresh\ndescription: Made after pi last ran here.\n---\n' > "$home/.agents/skills/fresh/SKILL.md"
printf '{"type":"message","timestamp":"2020-01-01T00:00:00.000Z","message":{"role":"system","sections":{"skills":"<available_skills>\\n<skill>\\n<name>pdf</name>\\n<description>An older way to read PDF files.</description>\\n<location>%s/.pi/agent/skills/pdf/SKILL.md</location>\\n</skill>\\n</available_skills>"}}}\n' "$home" >> "$pilogs/2026-12-01_p1.jsonl"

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

# Uses: one session counts once per skill, with typed, called and read apart.
run | grep -q '^Uses are not counted yet' || fail "before the first count, look should say uses are not counted"
uses="$(run uses)"
echo "$uses" | grep -q '^ *5 *1 *1 *3  pdf (Claude Code, Codex, Cursor)$' || fail "pdf: typed in 1 session, called in 1, read in 3 (Claude Code's Read tool, Codex's cat with its helper, Cursor), 5 sessions"
echo "$uses" | grep -q '^ *3 *0 *1 *2  notes (Claude Code, Codex, pi)$' || fail "notes: called by a helper agent, read by Codex's sed -n and by pi; ls, git diff, a source repo's copy and a continued session's copy are no uses"
echo "$uses" | grep -q 'compact' && fail "/compact is the agent's own command, so it should not be listed"
echo "$uses" | grep -q '^Unknown for Grok Build: it left no history' || fail "an agent with no history should be reported as unknown"
echo "$uses" | grep -q '^Unknown for OpenCode: it left no history' || fail "OpenCode without a database should be reported as unknown"
echo "$uses" | grep -q '^  fresh$' || fail "a skill no session used should be listed as never used"
run | grep -q '^Uses, counted .* 2 skills were used .* pdf 5, notes 3\.' || fail "look should show the counts of the last run without reading the logs"
run show pdf | grep -q '^Used in 5 sessions on this Mac (typed in 1, called in 1, read as a file in 3) by Claude Code, Codex, Cursor' || fail "show should give a skill's uses by kind"
# The index is a record: a log that is gone keeps its uses, and a second run reads nothing again.
rm "$home/.cursor/projects/work/agent-transcripts/u1/u1.jsonl"
run uses | grep -q '^ *5 *1 *1 *3  pdf (Claude Code, Codex, Cursor)$' || fail "uses from a log that is gone should stay counted"
ls "$home/.agents/skill-studio-blood/uses/"*.json >/dev/null || fail "uses should keep its index under ~/.agents/skill-studio-blood/uses"
echo "ok: uses by four agents, read as a file, and the kept index all behave"

# The agents' own lists, seen from the repo `work`.
seen="$(run_in "$work" look)"
echo "$seen" | grep -q 'Its list of 2099-01-01 00:00, version 2.1.358: 5 skills in 144 characters. 1 global (17), 2 this folder (73), 1 built in (7), 1 from plugins (47, of which vercel 47)' || fail "Claude Code's list should be split into global, this folder, built in and plugins, with sizes"
echo "$seen" | grep -q 'Did not fit for Claude Code: 1 descriptions were cut (pdf), .* The list has 144 characters and needs at least 151. Add to ~/.claude/settings.json: "skillListingBudgetFraction": 0\.0' || fail "a full list should name what was cut and the setting line that makes room"
echo "$seen" | grep -q 'Codex gave every skill by name only' || fail "Codex's names-only list should be said once, not as a full list"
echo "$seen" | grep -q "Changed since pi's session: fresh" || fail "a skill made after pi's session should be reported as changed since"
echo "$seen" | grep -q 'Not known what OpenCode, Cursor, Grok Build gave the model' || fail "agents with no list should be said to be unknown"
echo "$seen" | grep -q 'Rule and list disagree' && fail "no rule should disagree with these lists"
[ "$(printf %s "$seen" | wc -c)" -lt 2048 ] || fail "look should answer in under 2 KB"
run_in "$work" show vercel:deploy | grep -q '^Claude Code: known from its list alone (plugin vercel); given with its description' || fail "a plugin's skill should have a row from the list alone"
run_in "$work" show init | grep -q '^Claude Code: known from its list alone (built in); given by name only' || fail "a built-in skill should have a row from the list alone"
run_in "$work" show imagegen | grep -q '^Codex: known from its list alone (built in)' || fail "Codex's built-in skill should have a row from its list alone"
run_in "$work" show pdf | grep -q '^Claude Code: on its own; given with the first 8 characters of its description: the list was full' || fail "show should keep the rule and what was given apart"
run_in "$work" look --json | python3 -c 'import json,sys; v=json.load(sys.stdin)["view"]; assert any(r["rule"] is None and r["given"] is not None for r in v["rows"]); assert v["budgets"]' || fail "look --json should hold list-only rows and the budget"

# A repo's skills: seen only from the repo, each agent with its own order, and Codex keeps both of one name.
[ "$(run_in "$work" show pdf | grep -c '^Codex: on its own')" = 2 ] || fail "Codex should offer both skills called pdf"
run_in "$work" show pdf | grep -q "^OpenCode: on its own.*work/.agents/skills/pdf (this folder's)" || fail "OpenCode should put the repo's pdf first"
run_in "$work" show deploy | grep -q "^Claude Code: on its own; given with its description, at ~/work/.claude/skills/deploy (this folder's)" || fail "a repo's skill should be marked as this folder's"
run show deploy >/dev/null && fail "a repo's skill should not be seen from the home folder"
run_in "$work" set deploy ask | grep -q "only when asked in this folder's copy" || fail "set ask on a repo's skill should edit the repo's copy"
grep -q 'disable-model-invocation: true' "$work/.claude/skills/deploy/SKILL.md" || fail "the repo's SKILL.md should hold the ask setting"
[ ! -e "$home/.agents/wants.toml" ] || fail "a repo's skill must store no wish in ~/.agents/wants.toml"
run_in "$work" set build ask | grep -q "only when asked in this folder's copy" || fail "a skill the repo links to from its own shared folder is the repo's"
[ ! -e "$home/.agents/wants.toml" ] || fail "a repo's linked skill must store no wish in ~/.agents/wants.toml"
run_in "$work" undo >/dev/null
run_in "$work" set deploy off >/dev/null && fail "set off on a repo's skill should be refused: off lives in global settings"
run_in "$work" undo | grep -q '^Took back: set deploy ask (change ' || fail "undo should repeat what it takes back"
grep -q 'disable-model-invocation' "$work/.claude/skills/deploy/SKILL.md" && fail "undo should put the repo's SKILL.md back"

# OpenCode keeps its history and its lists in a database. Its uses stay counted after the database is gone.
db="$home/.local/share/opencode"
mkdir -p "$db"
sqlite3 "$db/opencode.db" "
create table session_v2 (id text, parent_id text, directory text, version text, time_created integer);
create table session_message (session_id text, type text, data text, time_created integer);
create table instruction_state (session_id text, current_values text);
create table instruction_blob (hash text, value text);
insert into session_v2 values ('o1', '', '$work', '2.6.6', 4070908800000);
insert into session_message values ('o1', 'assistant', '{\"content\":[{\"type\":\"tool\",\"name\":\"skill\",\"state\":{\"status\":\"completed\",\"input\":{\"name\":\"fresh\"}}}]}', 4070908800000);
insert into instruction_state values ('o1', '{\"core/skill-guidance\":\"h1\"}');
insert into instruction_blob values ('h1', '[{\"id\":\"fresh\",\"name\":\"fresh\",\"description\":\"Made after pi last ran here.\"}]');"
run uses | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "OpenCode calling a skill should be counted from its database"
run_in "$work" look | grep -A1 '^  OpenCode:' | grep -q 'Its list of 2099-01-01 00:00, version 2.6.6: 1 skills in 38 characters' || fail "OpenCode's list should be read from its database"
rm "$db/opencode.db"
run uses | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "OpenCode's uses should stay counted after its database is gone"
echo "ok: the agents' lists, plugin and built-in rows, and a repo's skills all behave"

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
echo "ok: turn off, undo and redo all behave"

# Off-by-setting: set pdf ask (edits SKILL.md without moving folders), undo, redo, overwrite + apply, set auto
run set pdf ask | grep -q 'only when asked' || fail "set pdf ask should succeed"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf ask must not move the skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf ask must not move the link"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "Claude Code should see pdf as only when asked"
run undo | grep -q '^Took back' || fail "undo of set pdf ask should work"
run show pdf | grep -q '^Claude Code: on its own' || fail "undo should restore pdf to on its own"
run redo | grep -q '^Made again' || fail "redo of set pdf ask should work"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "redo should put disable-model-invocation back"
grep -q '^pdf = "ask"$' "$home/.agents/wants.toml" || fail "set ask on a global skill should store the wish in ~/.agents/wants.toml"
# An installer writes SKILL.md again as its author made it. apply puts the wish back, and a second apply does nothing.
printf -- '---
name: pdf
description: Read PDF files.
---
Use pdftotext.
' > "$home/.agents/skills/pdf/SKILL.md"
run show pdf | grep -q '^Claude Code: on its own' || fail "overwritten SKILL.md should revert to on its own"
run apply | grep -q '^Applied ~/.agents/wants.toml' || fail "apply should put the wish back after an install"
run apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "apply should restore disable-model-invocation"
run set pdf auto | grep -q 'back on its own' || fail "set pdf auto should clear disable-model-invocation"
run show pdf | grep -q '^Claude Code: on its own' || fail "set pdf auto should restore on its own"
grep -q 'pdf' "$home/.agents/wants.toml" && fail "set auto should take the wish out of ~/.agents/wants.toml"

# Three changes, then undo, undo, redo, redo: the last one undone is made again first, and all three end in effect.
run set pdf ask >/dev/null; run set fresh ask >/dev/null; run set fresh off --agent codex >/dev/null
after="$(snapshot)"
run undo | grep -q '^Took back: set fresh off --agent codex (change ' || fail "undo should take back the newest change and say what it was"
run undo | grep -q '^Took back: set fresh ask (change ' || fail "a second undo should take back the change before"
run redo | grep -q '^Made again: set fresh ask (change ' || fail "redo should make again the change undone last"
run redo | grep -q '^Made again: set fresh off --agent codex (change ' || fail "a second redo should make the newer change again"
[ "$(snapshot)" = "$after" ] || fail "undo, undo, redo, redo should end where it began"
run redo >/dev/null && fail "with nothing undone, redo should say no"
ls "$home/.agents/skill-studio-blood/changes" | grep -Evq '^[0-9]{8}T[0-9]{6}-[0-9]{3}(\.undone|\.dropped)?$' && fail "every change should be named by time with three digits of milliseconds"
run undo >/dev/null; run undo >/dev/null; run undo >/dev/null
echo "ok: set ask, the wants file, apply after an install, set auto, and undo and redo in order all behave"

# Each agent's own off setting. set off must not move a skill folder.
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
run_in "$work" show pdf | grep -q "^Codex: on its own.*work/.agents/skills/pdf" || fail "Codex's off setting names the global pdf by its path, so the repo's own pdf should stay on"
run show pdf | grep -q '^OpenCode: off' || fail "show should say OpenCode is off from its own setting"
run show pdf | grep -q '^pi: off' || fail "show should say pi is off from its own setting"
run show pdf | grep -q '^Grok Build: off' || fail "show should say Grok Build is off from its own setting"
run show pdf | grep -q '^Cursor: only when asked' || fail "show should say Cursor is only when asked"
msg="$(run set pdf off)"
echo "$msg" | grep -q "paths moved" && fail "set off must not say paths moved"
run set pdf auto | grep -q 'Nothing was changed' || fail "set auto cannot take the other agents' off settings out yet, so it should say so and change nothing"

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
