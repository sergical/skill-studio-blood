#!/bin/sh
# Runs the built program through its main flows in a throwaway home folder: look, the agents' own lists, a
# repo's skills also from a folder below, count uses by every agent, set ask, auto and off with every agent's
# own setting, the wants file, a preview, the history, undo and redo.
# Usage: checks/flow.sh [path to the built program]. Exits non-zero on the first thing that is wrong.
set -eu
bin="$(cd "$(dirname "${1:-out/skill-studio}")" && pwd)/$(basename "${1:-out/skill-studio}")"
home="$(cd "$(mktemp -d)" && pwd -P)"
[ -n "${KEEP:-}" ] || trap 'chmod -R u+rwx "$home"; rm -rf "$home"' EXIT; [ -z "${KEEP:-}" ] || echo "home: $home"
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
# lint lies one folder deeper, in a folder that groups skills. pionly is a skill only pi can load.
mkdir -p "$home/.agents/skills/team/lint" "$home/.pi/agent/skills/pionly"
printf -- '---\nname: lint\ndescription: Lint the code.\n---\n' > "$home/.agents/skills/team/lint/SKILL.md"
printf -- '---\nname: pionly\ndescription: Only pi has this.\n---\n' > "$home/.pi/agent/skills/pionly/SKILL.md"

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
# pi opens notes' file with its read tool. Cursor opens pdf's, the file of its project's skill deploy, and
# the file of a skill that only pi can load, which is no use by Cursor.
pilogs="$home/.pi/agent/sessions/--$(printf %s "${work#/}" | tr / -)--"
cursorlogs="$home/.cursor/projects/$(printf %s "${work#/}" | sed -E 's/[^A-Za-z0-9]+/-/g')/agent-transcripts/u1"
mkdir -p "$pilogs" "$cursorlogs"
{ printf '{"type":"session","id":"p1","cwd":"%s","timestamp":"%s"}\n' "$work" "$now"
  printf '{"type":"message","timestamp":"%s","message":{"role":"assistant","content":[{"type":"toolCall","name":"read","arguments":{"path":"%s"}}]}}\n' "$now" "$home/.agents/skills/notes/SKILL.md"; } > "$pilogs/2026-12-01_p1.jsonl"
for file in "$home/.agents/skills/pdf/SKILL.md" "$work/.claude/skills/deploy/SKILL.md" "$home/.pi/agent/skills/pionly/SKILL.md"; do
    printf '{"role":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"path":"%s"}}]}}\n' "$file"
done > "$cursorlogs/u1.jsonl"

# The folder `work` is a repo with two skills of its own: deploy, and its own copy of pdf.
mkdir -p "$work/.git" "$work/packages/web" "$work/.claude/skills/deploy" "$work/.agents/skills/pdf"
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
printf '{"timestamp":"%s","type":"response_item","payload":{"type":"message","role":"developer","content":[{"type":"input_text","text":"<skills_instructions>\\n### Skill roots\\n- `r0` = `%s`\\n- `r1` = `%s`\\n### Available skills\\n- pdf (file: r0/pdf/SKILL.md)\\n- pdf (file: r1/pdf/SKILL.md)\\n- notes (file: r0/notes/SKILL.md)\\n- fresh (file: r0/fresh/SKILL.md)\\n- lint (file: r0/team/lint/SKILL.md)\\n- imagegen (file: %s/.codex/skills/.system/imagegen/SKILL.md)\\n</skills_instructions>"}]}}\n' "$then" "$home/.agents/skills" "$work/.agents/skills" "$home" >> "$codex/rollout-2026-12-01T10-05-00-x2.jsonl"
# pi's newest session here was long ago, before the skill `fresh` was made.
mkdir -p "$home/.agents/skills/fresh"
printf -- '---\nname: fresh\ndescription: Made after pi last ran here.\n---\n' > "$home/.agents/skills/fresh/SKILL.md"
printf '{"type":"message","timestamp":"2020-01-01T00:00:00.000Z","message":{"role":"system","sections":{"skills":"<available_skills>\\n<skill>\\n<name>pdf</name>\\n<description>An older way to read PDF files.</description>\\n<location>%s/.pi/agent/skills/pdf/SKILL.md</location>\\n</skill>\\n</available_skills>"}}}\n' "$home" >> "$pilogs/2026-12-01_p1.jsonl"

# Every path under the agents' folders, the wants file and every agent's settings, with its type, mode and
# link target, every file's size and time, and every file's hash. An empty folder counts as nothing: undo
# leaves the folder it made for an agent's first settings file. A folder's own time is left out: moving something out of a folder and back changes it.
snapshot() {
    ( cd "$home" && set --
      for path in .agents/skills .agents/wants.toml .claude .pi .codex/config.toml .config/opencode .grok; do [ ! -e "$path" ] || set -- "$@" "$path"; done
      find "$@" ! \( -type d -empty \) -exec stat -f '%N %HT %Lp %Y' {} + | LC_ALL=C sort
      find "$@" -type f -exec stat -f '%N %z %m' {} + | LC_ALL=C sort
      find "$@" -type f -exec shasum -a 256 {} + | LC_ALL=C sort )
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
echo "$uses" | grep -q '^ *1 *0 *0 *1  deploy (Cursor)$' || fail "Cursor opening the file of its project's skill should count as a use"
echo "$uses" | grep -q 'pionly (' && fail "Cursor opening a skill only pi can load is not a use of it"
echo "$uses" | grep -q 'compact' && fail "/compact is the agent's own command, so it should not be listed"
echo "$uses" | grep -q '^Unknown for Grok Build: it left no history' || fail "an agent with no history should be reported as unknown"
echo "$uses" | grep -q '^Unknown for OpenCode: it left no history' || fail "OpenCode without a database should be reported as unknown"
echo "$uses" | grep -q '^  fresh$' || fail "a skill no session used should be listed as never used"
run | grep -q '^Uses, counted .* 3 skills were used, the first on .* pdf 5, notes 3, deploy 1\.' || fail "look should show the counts of the last run without reading the logs"
run show pdf | grep -q '^Used in 5 sessions on this Mac (typed in 1, called in 1, read as a file in 3) by Claude Code, Codex, Cursor' || fail "show should give a skill's uses by kind"
# The index is a record: a log that is gone keeps its uses, and a second run reads nothing again.
rm "$cursorlogs/u1.jsonl"
run uses | grep -q '^ *5 *1 *1 *3  pdf (Claude Code, Codex, Cursor)$' || fail "uses from a log that is gone should stay counted"
ls "$home/.agents/skill-studio-blood/uses/"*.json >/dev/null || fail "uses should keep its index under ~/.agents/skill-studio-blood/uses"
echo "ok: uses by four agents, read as a file, and the kept index all behave"

# The agents' own lists, seen from the repo `work`.
seen="$(run_in "$work" look)"
echo "$seen" | grep -q 'Its list of 2099-01-01 00:00, version 2.1.358: 5 skills in 144 characters. 1 global (17), 2 this folder (73), 1 built in (7), 1 from plugins (47, of which vercel 47)' || fail "Claude Code's list should be split into global, this folder, built in and plugins, with sizes"
echo "$seen" | grep -q 'Did not fit for Claude Code: 1 descriptions were cut (pdf), .* The list has 144 characters and needs at least 151. Add to ~/.claude/settings.json: "skillListingBudgetFraction": 0\.0' || fail "a full list should name what was cut and the setting line that makes room"
echo "$seen" | grep -q 'Codex gave every skill by name only' || fail "Codex's names-only list should be said once, not as a full list"
echo "$seen" | grep -q "Changed since pi's session: pdf, pionly, fresh, lint" || fail "a skill made after pi's session should be reported as changed since"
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
# From a folder below the repo's root, the agents that look in the folders above still see the repo's skills.
web="$work/packages/web"
run_in "$web" show deploy | grep -q "^Claude Code: on its own.*work/.claude/skills/deploy (this folder's)" || fail "Claude Code reads .claude/skills in every folder up to the repo's root"
run_in "$web" show deploy | grep -q '^Cursor' && fail "Cursor is not known to look in the folders above"
[ "$(run_in "$web" show pdf | grep -c '^Codex: on its own')" = 2 ] || fail "Codex reads .agents/skills in every folder up to the repo's root"
# A skill one folder deeper is seen by the agents that look inside grouping folders.
run show lint | grep -q '^Codex: on its own' || fail "Codex finds a skill inside a folder that groups skills"
run show lint | grep -q '^Cursor' && fail "Cursor is not known to find a skill one folder deeper"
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
# OpenCode deletes old sessions from its database. A newer version of this program reads every log again
# with its new reader: the uses of the sessions that are gone stay counted.
sqlite3 "$db/opencode.db" "delete from session_message; delete from session_v2;"
index="$(ls "$home/.agents/skill-studio-blood/uses/"*.json)"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["reader"]=1; json.dump(d,open(p,"w"))' "$index"
run uses | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "uses of OpenCode sessions that left its database should stay counted after a change to the reader"
rm "$db/opencode.db"
run uses | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "OpenCode's uses should stay counted after its database is gone"
echo "ok: the agents' lists, plugin and built-in rows, a repo's skills also from a folder below, and nested skills all behave"

run set pdf off | grep -q 'No folder or link moved' || fail "set pdf off should say that no folder or link moved"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf off must not move the shared skill folder"
[ -f "$home/.agents/skills/pdf/SKILL.md" ] || fail "set pdf off must leave SKILL.md in the skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf off must not move the Claude Code link"
[ -d "$home/.pi/agent/skills/pdf" ] || fail "set pdf off must not move pi's own copy"
[ ! -e "$home/.agents/skills-parked/pdf" ] || fail "set pdf off must not park the skill folder"
grep -q 'disable-model-invocation: true' "$home/.agents/skills/pdf/SKILL.md" || fail "set pdf off should set only-when-asked in SKILL.md"
grep -q '"pdf": "off"' "$home/.claude/settings.json" || fail "set pdf off should set Claude Code skillOverrides to off"
run show pdf | grep -q '^Claude Code: off (skillOverrides in .claude/settings.json)' || fail "Claude Code should see pdf as off"
run set pdf off | grep -q 'pdf already stands as asked' || fail "turning off a skill that is already off should say so"
[ "$(stat -f %Lp "$home/.claude/settings.json")" = 644 ] || fail "a new settings file should be readable as usual"
# Claude Code's list in `work` gave pdf with a cut description. Turned off, it is still named as cut.
run_in "$work" look | grep -q 'Did not fit for Claude Code: 1 descriptions were cut (pdf)' || fail "a skill whose description was cut should still be named after it was turned off"
run_in "$work" show pdf | grep -q '^Claude Code: off (skillOverrides in .claude/settings.json); given with the first 8 characters of its description' || fail "show should give the new rule beside what the old list gave"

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
run set pdf ask --preview | grep -q '^set pdf ask would change 4 files. Nothing was changed.' || fail "--preview should name the four files set ask would change: two copies, Codex's file and the wants file"
[ "$(snapshot)" = "$before" ] || fail "--preview must change nothing"
run set pdf ask | grep -q 'only when asked' || fail "set pdf ask should succeed"
grep -q '^  allow_implicit_invocation: false$' "$home/.agents/skills/pdf/agents/openai.yaml" || fail "set ask should write Codex's key into agents/openai.yaml"
run show pdf | grep -q '^Codex: only when asked (allow_implicit_invocation in its agents/openai.yaml)' || fail "Codex should see pdf as only when asked"
[ -d "$home/.agents/skills/pdf" ] || fail "set pdf ask must not move the skill folder"
[ -L "$home/.claude/skills/pdf" ] || fail "set pdf ask must not move the link"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "Claude Code should see pdf as only when asked"
run undo | grep -q '^Took back' || fail "undo of set pdf ask should work"
[ "$(snapshot)" = "$before" ] || fail "undo of set ask should take Codex's new file and its folder away again"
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
run | grep -q 'Not what you wanted: pdf\. .* Run: skill-studio apply' || fail "look should say that the disk no longer has what the wants file asks"
# The person writes comments into the wants file. They stay when the program writes it.
printf '# my wishes\n[skills]\npdf = "ask" # quiet\n' > "$home/.agents/wants.toml"
run apply | grep -q '^Applied ~/.agents/wants.toml. Told Codex about 1 skills whose author made them only when asked' || fail "apply should put the wish back after an install, and carry the author's ask of notes to Codex"
run | grep -q 'Not what you wanted' && fail "after apply the disk has what the wants file asks"
run show notes | grep -q '^Codex: only when asked (allow_implicit_invocation' || fail "apply should tell Codex that notes is only when asked"
run set fresh ask >/dev/null; run set fresh auto >/dev/null
[ "$(cat "$home/.agents/wants.toml")" = "$(printf '# my wishes\n[skills]\npdf = "ask" # quiet')" ] || fail "the person's comments in the wants file should stay when the program writes it"
run apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "apply should restore disable-model-invocation"
run set pdf auto | grep -q 'back on its own' || fail "set pdf auto should clear disable-model-invocation"
run show pdf | grep -q '^Claude Code: on its own' || fail "set pdf auto should restore on its own"
grep -q 'pdf' "$home/.agents/wants.toml" && fail "set auto should take the wish out of ~/.agents/wants.toml"
[ ! -e "$home/.agents/skills/pdf/agents/openai.yaml" ] || grep -q 'allow_implicit_invocation: true' "$home/.agents/skills/pdf/agents/openai.yaml" || fail "set auto should set Codex's key back"
run show pdf | grep -q '^Codex: on its own' || fail "set auto should give pdf back to Codex"
run history | grep -q '^[0-9T-]*  set pdf auto  (in effect)$' || fail "history should list each change with whether it is in effect"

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
echo "ok: set ask with Codex's key, a preview, the wants file and its comments, apply after an install, set auto, history, and undo and redo in order all behave"

# Each agent's own off setting. set off must not move a skill folder.
before2="$(snapshot)"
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
# A settings file that only its owner may read stays so when the program writes it again.
chmod 600 "$home/.codex/config.toml"
# From off for every agent to only when asked: the off settings go, and Codex gets its key instead.
run set pdf ask >/dev/null
run show pdf | grep -q '^Codex: only when asked' || fail "set ask after set off should leave Codex with only when asked, not off"
run show pdf | grep -q '^OpenCode: only when asked' || fail "set ask after set off should take OpenCode's off setting out"
[ "$(stat -f %Lp "$home/.codex/config.toml")" = 600 ] || fail "a private settings file should stay private after the program writes it"
run undo >/dev/null
# set auto turns the skill back on for every agent: it takes each agent's off setting out again.
run set pdf auto | grep -q 'pdf is back on its own for every agent' || fail "set auto should turn pdf back on for every agent"
for file in .claude/settings.json .codex/config.toml .config/opencode/opencode.json .pi/agent/settings.json .grok/config.toml .agents/wants.toml; do
    grep -q 'pdf' "$home/$file" && fail "set auto should take pdf out of ~/$file"
done
for agent in 'Claude Code' Codex OpenCode Cursor 'Grok Build'; do
    run show pdf | grep -q "^$agent: on its own" || fail "after set auto, $agent should offer pdf on its own"
done
run show pdf | grep -q '^pi: on its own.*\.pi/agent/skills/pdf' || fail "after set auto, pi should offer its own pdf"
run undo | grep -q '^Took back: set pdf auto' || fail "undo of set auto should work"
run show pdf | grep -q '^Codex: off' || fail "undo of set auto should turn pdf off again for Codex"
run undo >/dev/null || fail "undo of set pdf off should work"
[ "$(snapshot)" = "$before2" ] || fail "undo of set auto and of set off should put everything back"
# An off setting the person wrote names pdf through Claude Code's link. It counts, set off adds no second
# one, and set auto takes it out.
printf '[[skills.config]]\npath = "%s/.claude/skills/pdf/SKILL.md"\nenabled = false\n' "$home" > "$home/.codex/config.toml"
run show pdf | grep -q '^Codex: off' || fail "an off setting that names the skill through a link should count"
run set pdf off --agent codex >/dev/null
[ "$(grep -c 'skills.config' "$home/.codex/config.toml")" = 1 ] || fail "set off should not add a second setting beside one that names the skill through a link"
grep -q '^pdf = { codex = "off" }$' "$home/.agents/wants.toml" || fail "set off for one agent should store the wish for that agent"
run set pdf auto >/dev/null
grep -q 'pdf' "$home/.codex/config.toml" "$home/.agents/wants.toml" && fail "set auto should take out an off setting that names the skill through a link, and the wish for one agent"
run show pdf | grep -q '^Codex: on its own' || fail "after set auto, Codex should offer pdf"
run undo >/dev/null; run undo >/dev/null; rm "$home/.codex/config.toml"
run set pdf off --agent codex | grep -q 'off for Codex' || fail "set pdf off --agent codex should succeed"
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
echo "ok: each agent's off setting, set auto taking them out, a setting through a link, --agent, and away all behave"

# What a review found. Each case has a small home of its own inside the throwaway home.
h=""
new_home() { h="$home/case-$1"; mkdir -p "$h"; }
r() { ( cd "$h" && HOME="$h" "$bin" "$@" ); }
skill() { mkdir -p "$h/$1"; printf -- '---\nname: %s\ndescription: About %s.\n---\n' "$2" "$2" > "$h/$1/SKILL.md"; }

# Two lines in the wants file that ask different things of one skill, under its folder's name and its
# header's: apply refuses, every time, and changes nothing. Two lines that ask the same are one wish.
new_home wishes; skill .agents/skills/manual pdf
printf '[skills]\nmanual = "off"\npdf = "ask"\n' > "$h/.agents/wants.toml"
for n in 1 2; do
    r apply | grep -q 'manual and pdf ask different things of one skill' || fail "apply should refuse two different wishes for one skill"
    [ ! -e "$h/.claude/settings.json" ] || fail "a refused apply must change nothing"
done
r | grep -q 'ask different things of one skill' || fail "look should name two different wishes for one skill"
printf '[skills]\nmanual = "ask"\npdf = "ask"\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied' || fail "two lines that ask the same of one skill should apply"
r apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
# A line with a value the program does not know is replaced, not doubled.
printf '[skills]\npdf = "auto"\n' > "$h/.agents/wants.toml"
r set pdf ask >/dev/null
[ "$(grep -c '^pdf' "$h/.agents/wants.toml")" = 1 ] || fail "the wants file should hold one line for pdf"

# Each agent's setting goes under the name that agent calls the skill by. Claude Code reaches pdf through
# a link called short, and a nested skill through a link called z. OpenCode reaches pdf by its folder.
new_home names; skill .agents/skills/pdf pdf; skill .claude/skills/group/inner inner; mkdir -p "$h/work"
ln -s ../../.agents/skills/pdf "$h/.claude/skills/short"; ln -s group/inner "$h/.claude/skills/z"
r set pdf off --agent opencode >/dev/null
grep -q '"pdf": "deny"' "$h/.config/opencode/opencode.json" || fail "OpenCode's setting should name pdf, not Claude Code's link"
r show pdf | grep -q '^OpenCode: off' || fail "OpenCode should have pdf off"
r set pdf off --agent claude >/dev/null
grep -q '"short": "off"' "$h/.claude/settings.json" || fail "Claude Code's setting should name the link it reaches pdf through"
r set inner off --agent claude >/dev/null
grep -q '"z": "off"' "$h/.claude/settings.json" || fail "Claude Code's setting for a nested skill should name the top link"
r show z | grep -q '^Claude Code: off' || fail "Claude Code should have the nested skill off under its link's name"
# A use of the real folder counts for the link's name too.
mkdir -p "$h/.claude/projects/-w"
printf '{"type":"assistant","sessionId":"n1","cwd":"%s","timestamp":"2026-12-01T12:00:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"t","name":"Read","input":{"file_path":"%s"}}]}}\n' "$h/work" "$h/.agents/skills/pdf/SKILL.md" > "$h/.claude/projects/-w/n1.jsonl"
printf '{"type":"assistant","sessionId":"n1","cwd":"%s","timestamp":"2026-12-01T15:00:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"t","name":"Read","input":{"file_path":"%s"}}]}}\n' "$h/work" "$h/.agents/skills/pdf/SKILL.md" >> "$h/.claude/projects/-w/n1.jsonl"
r uses | grep -q '^  short$' && fail "a skill read under its real folder's name is not unused under its link's name"
r show short | grep -q '^Used in 1 sessions .* last on 2026-12-01 15:00' || fail "show should give the uses under the link's name, with the time of the last one"
# A log that cannot be read for a while keeps what was counted in it.
echo >> "$h/.claude/projects/-w/n1.jsonl"; chmod 000 "$h/.claude/projects/-w/n1.jsonl"
r uses | grep -q '^ *1 *0 *0 *1  pdf ' || fail "a log that cannot be read should keep its counted uses"
chmod 600 "$h/.claude/projects/-w/n1.jsonl"; rm "$h/.claude/projects/-w/n1.jsonl"
r uses | grep -q '^ *1 *0 *0 *1  pdf ' || fail "uses counted before a log could not be read should stay after it is gone"

# A change for one agent stays with the skills that agent reads.
new_home reach; skill .codex/skills/pdf convert; skill .claude/skills/pdf pdf; skill .pi/agent/skills/solo solo
r set convert off --agent claude | grep -q 'Claude Code does not load convert' || fail "off for an agent that does not read the skill should be refused"
[ ! -e "$h/.claude/settings.json" ] || fail "Claude Code's other skill in a folder of the same name must stay on"
r set solo off --agent cursor >/dev/null && fail "Cursor cannot load a skill only pi reads"
grep -q 'disable-model-invocation' "$h/.pi/agent/skills/solo/SKILL.md" && fail "a skill Cursor cannot load must not be edited for Cursor"
# A name in a header comes before the same name on another skill's folder.
r set pdf ask >/dev/null
grep -q 'disable-model-invocation' "$h/.codex/skills/pdf/SKILL.md" && fail "a command for pdf must not reach the skill convert in a folder called pdf"
# Two folders with one header name are copies of one skill: a command by either name is for both.
skill .agents/skills/first dup; skill .claude/skills/second dup
r set first ask >/dev/null
grep -q 'disable-model-invocation' "$h/.claude/skills/second/SKILL.md" || fail "set ask by a folder's name should reach every copy of the skill"
r apply | grep -q '^Everything already matches' || fail "apply after set ask by a folder's name should find nothing to do"

# Linked and private files. A header that is a link out of its skill's folder is not this skill's alone to
# edit: the command is refused, and the link, the file and its mode stay. Permission bits stay as they are,
# and a file that cannot be read or written is left alone.
new_home modes; skill .agents/skills/priv priv; skill .agents/skills/pdf pdf; mkdir -p "$h/src" "$h/.codex" "$h/.claude/skills" "$h/.grok"
ln -s ../../.agents/skills/pdf "$h/.claude/skills/pdf"
mv "$h/.agents/skills/priv/SKILL.md" "$h/src/priv.md"; chmod 600 "$h/src/priv.md"; ln -s ../../../src/priv.md "$h/.agents/skills/priv/SKILL.md"
r set priv ask | grep -q "outside the skill's own folder" || fail "set ask through a header that links out of its skill's folder should be refused"
[ -L "$h/.agents/skills/priv/SKILL.md" ] || fail "a header that is a link should stay a link"
grep -q 'disable-model-invocation' "$h/src/priv.md" && fail "the file behind a link out of the skill's folder must not be edited"
[ "$(stat -f %Lp "$h/src/priv.md")" = 600 ] || fail "the file behind the link should stay private"
printf 'model = "x"\n' > "$h/.codex/config.toml"; chmod 000 "$h/.codex/config.toml"
r set pdf off --agent codex >/dev/null && fail "a settings file that cannot be read should stop the command"
[ "$(stat -f %Lp "$h/.codex/config.toml")" = 0 ] || fail "a settings file that cannot be read must keep its mode"
chmod 644 "$h/.codex/config.toml"; [ "$(cat "$h/.codex/config.toml")" = 'model = "x"' ] || fail "a settings file that cannot be read must keep its content"
printf '{}\n' > "$h/.claude/settings.json"; chmod 660 "$h/.claude/settings.json"
( umask 022; r set pdf off --agent claude >/dev/null ) || fail "set off should work on a group-writable settings file"
[ "$(stat -f %Lp "$h/.claude/settings.json")" = 660 ] || fail "every permission bit of a settings file should stay"
printf '[skills]\n' > "$h/.grok/config.toml"; chmod 400 "$h/.grok/config.toml"
r set pdf off --agent grok >/dev/null && fail "a settings file its owner may not write should be refused"
[ "$(cat "$h/.grok/config.toml")" = '[skills]' ] || fail "a read-only settings file must keep its content"
# A command that fails on the way leaves nothing half done, and the next command is not held up by it.
chmod 644 "$h/.grok/config.toml"; r set pdf auto >/dev/null; chmod 500 "$h/.codex"; kept="$(cat "$h/.claude/settings.json")"
r set pdf off >/dev/null && fail "set off should fail when Codex's folder cannot be written"
[ "$(cat "$h/.claude/settings.json")" = "$kept" ] || fail "a command that failed must leave Claude Code's settings as they were"
chmod 700 "$h/.codex"
r set priv auto >/dev/null || fail "after a failed command the next one should work"
# A change that was only being written down when the command stopped was never made.
mkdir "$h/.agents/skill-studio-blood/changes/20990101T000000-000.draft"
r history | grep -q '^20990101' && fail "history should not list a change that was never made"
r redo --preview | grep -q '20990101' && fail "redo should not offer a change that was never made"

# Undo after something else wrote into the same file: the change is taken back, and the rest stays.
new_home merge; skill .agents/skills/pdf pdf
r set pdf off --agent codex >/dev/null
printf '\n[projects."/x"]\ntrust_level = "trusted"\n' >> "$h/.codex/config.toml"; chmod 600 "$h/.codex/config.toml"
r undo | grep -q '^Took back' || fail "undo should work after another setting was added to the file"
grep -q 'skills.config' "$h/.codex/config.toml" && fail "undo should take the skill's row out"
grep -q 'trust_level = "trusted"' "$h/.codex/config.toml" || fail "undo must keep what was added to the file since"
[ "$(stat -f %Lp "$h/.codex/config.toml")" = 600 ] || fail "undo must keep permission bits that were tightened since"

# The change is checked against the disk afterwards. A skill without a header cannot be made only when asked,
# and settings the program cannot edit stay as they are: both are said, and nothing is changed.
new_home truth; mkdir -p "$h/.claude/skills/raw"; echo 'Just text.' > "$h/.claude/skills/raw/SKILL.md"; skill .claude/skills/pdf pdf
r set raw ask | grep -q '^Nothing was changed, because .*raw/SKILL.md is not written in a way this program can change safely' || fail "set ask on a skill without a header should say it did not work"
[ ! -e "$h/.agents/wants.toml" ] || fail "a change that did not work must leave no wish"
printf '{"skillOverrides": null}\n' > "$h/.claude/settings.json"
r set pdf off --agent claude >/dev/null && fail "set off should say no when the settings cannot be edited"
[ "$(cat "$h/.claude/settings.json")" = '{"skillOverrides": null}' ] || fail "settings the program cannot edit must stay as they are"
# With no history of any agent, nothing is known about uses, and no date is made up.
r uses | grep -q '1970' && fail "without any history there is no first day"
r uses | grep -q 'No agent left a history' || fail "without any history, uses should say that nothing is known"

# Settings a person wrote in other spellings are read as the agent reads them, and set auto takes them out.
new_home spell; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex" "$h/.config/opencode" "$h/.pi/agent" "$h/.grok"
printf '[[skills.config]] # mine\r\npath\t=\t"%s/.agents/skills/pdf/SKILL.md"\r\nenabled\t=\tfalse\r\n' "$h" > "$h/.codex/config.toml"
printf '{"permission":{"skill":"deny"}}\n' > "$h/.config/opencode/opencode.json"
printf '{"skills": ["-%s/.agents/skills/pdf/SKILL.md"]}\n' "$h" > "$h/.pi/agent/settings.json"
printf '[skills]\n\n[tools]\ndisabled = ["pdf"]\n' > "$h/.grok/config.toml"
for agent in Codex OpenCode pi; do r show pdf | grep -q "^$agent: off" || fail "$agent should read its off setting in this spelling"; done
r show pdf | grep -q '^Grok Build: on its own' || fail "a list of another section is not Grok Build's list of skills"
r set pdf auto >/dev/null || fail "set auto should take out every off setting, however it is spelled"
for agent in Codex OpenCode pi; do r show pdf | grep -q "^$agent: on its own" || fail "after set auto, $agent should offer pdf"; done
# OpenCode's own key in the header's metadata comes before the header's key.
mkdir -p "$h/.agents/skills/meta"; rm "$h/.config/opencode/opencode.json"
printf -- '---\nname: meta\ndescription: About meta.\ndisable-model-invocation: true\nmetadata:\n  opencode/autoinvoke: true\n---\n' > "$h/.agents/skills/meta/SKILL.md"
r show meta | grep -q '^OpenCode: on its own' || fail "OpenCode's own key should come before the header's"
r show meta | grep -q '^pi: only when asked' || fail "the header's key should still count for the other agents"

# away takes only a path an agent reads, and puts it back where it was, wherever undo is run.
new_home away; skill .agents/skills/pdf pdf; skill .pi/agent/skills/pdf pdf; skill .claude/skills/only only; mkdir -p "$h/work/pdf" "$h/.cursor/skills"
ln -s ../../.claude/skills/only "$h/.cursor/skills/only"
r away work/pdf >/dev/null && fail "away must refuse a folder no agent reads"
r away .cursor/skills/only >/dev/null && fail "away must refuse the link to a skill's only copy"
[ -d "$h/work/pdf" ] && [ -L "$h/.cursor/skills/only" ] || fail "a refused away must move nothing"
r away .pi/agent/skills/pdf >/dev/null || fail "away should take a path given from the current folder"
( cd "$h/work" && HOME="$h" "$bin" undo >/dev/null ) || fail "undo of away should work from another folder"
[ -d "$h/.pi/agent/skills/pdf" ] && [ ! -e "$h/work/.pi" ] || fail "undo of away should put the copy back where it was"
echo "ok: what the review found stays fixed: wishes that clash, names per agent, reach, private and linked files, failed commands, undo after other writes, the look after a change, spellings, and away"

# What the second review found. One rule decides where a setting is, for reading it and for changing it.
claude_read() { printf '{"type":"assistant","sessionId":"%s","cwd":"%s","timestamp":"2026-12-01T12:00:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"t","name":"Read","input":{"file_path":"%s"}}]}}\n' "$1" "$h" "$2"; }

# The skill's name in another section of a settings file is not the setting, in a change or in its undo.
new_home section; skill .agents/skills/pdf pdf; mkdir -p "$h/.grok"
printf '[skills]\ndisabled = []\n\n[tools]\ndisabled = ["pdf"]\n' > "$h/.grok/config.toml"; cp "$h/.grok/config.toml" "$h/grok.was"
r set pdf off --agent grok | grep -q 'pdf is off for Grok Build' || fail "set off for Grok Build should work beside a tools list that names pdf"
[ "$(grep -c '"pdf"' "$h/.grok/config.toml")" = 2 ] || fail "the tools list must keep pdf, and the skills list gets it"
r undo >/dev/null; cmp -s "$h/.grok/config.toml" "$h/grok.was" || fail "undo must leave the tools list alone"

# Redo sets its keys in whatever the file holds by then, and the file stays valid.
new_home redo; skill .agents/skills/pdf pdf; mkdir -p "$h/.claude/skills"; ln -s ../../.agents/skills/pdf "$h/.claude/skills/pdf"
r set pdf off --agent claude >/dev/null; r undo >/dev/null
[ ! -e "$h/.claude/settings.json" ] || fail "undo should take away the settings file the change made"
printf '{"model":"new"}' > "$h/.claude/settings.json"; printf '[skills]\nlint = "off"\n' > "$h/.agents/wants.toml"
r redo | grep -q '^Made again' || fail "redo should work in a settings file written since"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["model"] == "new" and d["skillOverrides"]["pdf"] == "off"' "$h/.claude/settings.json" || fail "redo must leave one valid JSON object"
python3 -c 'import tomllib,sys; d=tomllib.load(open(sys.argv[1],"rb")); assert d["skills"]["lint"] == "off" and d["skills"]["pdf"] == {"claude": "off"}' "$h/.agents/wants.toml" || fail "redo must leave one [skills] section"
# A comment added to the setting does not hide it from undo.
r set pdf off --agent codex >/dev/null; sed -i '' 's/enabled = false/enabled = false # mine/' "$h/.codex/config.toml"
r undo | grep -q '^Took back' || fail "undo should work after a comment was added to the setting"
r show pdf | grep -q '^Codex: off' && fail "after undo, Codex must not have pdf off"
# Another line of the same file changed since: undo still works.
printf 'model = "x"\n' > "$h/.codex/config.toml"; r set pdf off --agent codex >/dev/null; sed -i '' 's/"x"/"y"/' "$h/.codex/config.toml"
r undo | grep -q '^Took back' || fail "undo should work after the line beside the setting changed"
[ "$(cat "$h/.codex/config.toml")" = 'model = "y"' ] || fail "undo must keep the changed line and take the setting out"

# A private settings file: what else it holds is in no file that others can read.
new_home private; skill .claude/skills/pdf pdf
printf '{\n  "env": { "API_KEY": "dummy-s3cret" }\n}\n' > "$h/.claude/settings.json"; chmod 600 "$h/.claude/settings.json"
( umask 022; r set pdf off --agent claude >/dev/null ) || fail "set off should work on a private settings file"
[ "$(stat -f %Lp "$h/.claude/settings.json")" = 600 ] && grep -q 'dummy-s3cret' "$h/.claude/settings.json" || fail "the private settings file should stay private and whole"
grep -rl 'dummy-s3cret' "$h/.agents" | while read -r f; do [ "$(stat -f %Lp "$f")" = 600 ] || fail "a copy of a private file must be private: $f"; done || exit 1
grep -q 'dummy-s3cret' "$h"/.agents/skill-studio-blood/changes/*/change.json && fail "the record of a change must not hold other lines of the file"
[ "$(stat -f %Lp "$h/.agents/skill-studio-blood/changes")" = 700 ] || fail "the folder of changes should be private"

# A skill only Cursor reads, a home folder and a skill with letters beyond ASCII: no crash.
new_home cursor-only; skill .cursor/skills/pdf pdf
r set pdf off | grep -q '^  Cursor: only when asked' || fail "set off for a skill only Cursor reads should answer how Cursor stands"
new_home 'hôme'; skill .agents/skills/français français
r set français off --agent codex | grep -q 'off for Codex' || fail "set off should work in a home folder with a letter beyond ASCII"
r >/dev/null || fail "look should work after that"
r apply | grep -q '^Everything already matches' || fail "apply should work for a skill with a letter beyond ASCII"

# Codex's folder cannot be flushed: the command fails, and nothing of it stays.
new_home flush; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex" "$h/.claude/skills"; ln -s ../../.agents/skills/pdf "$h/.claude/skills/pdf"
printf 'model = "x"\n' > "$h/.codex/config.toml"; chmod 300 "$h/.codex"
r set pdf off > "$h/out.txt" && fail "set off should fail when Codex's folder cannot be flushed"
chmod 700 "$h/.codex"
grep -q '^Nothing was changed, because this could not be written' "$h/out.txt" || fail "the failed command should say what could not be written"
[ "$(cat "$h/.codex/config.toml")" = 'model = "x"' ] || fail "Codex's settings must be as they were after the failed command"
[ ! -e "$h/.agents/wants.toml" ] && ! grep -qs pdf "$h/.claude/settings.json" || fail "the failed command must leave no wish and no setting"
r history | grep -q 'set pdf off  (taken back)' || fail "history should say the failed change was taken back"

# An agent that has the skill hidden behind another gets no setting, and a wish stays with its own skill.
new_home hidden; skill .config/opencode/skills/manual notes; skill .agents/skills/manual pdf
r set pdf off --agent opencode | grep -q 'OpenCode does not load pdf from here: it is hidden by' || fail "off for an agent that has the skill hidden should be refused"
[ ! -e "$h/.config/opencode/opencode.json" ] || fail "a hidden skill must not turn the visible one off"
new_home twonames; skill .codex/skills/pdf convert; skill .claude/skills/pdf pdf
r set pdf off --agent claude >/dev/null; r set convert ask >/dev/null
grep -q '^pdf = { claude = "off" }$' "$h/.agents/wants.toml" && grep -q '^convert = "ask"$' "$h/.agents/wants.toml" || fail "a wish for one skill must not move to another skill in a folder of the same name"
rm "$h/.claude/settings.json"; r apply | grep -q '^Applied' || fail "apply should put Claude Code's setting back"
r show pdf | grep -q '^Claude Code: off' || fail "after apply, Claude Code should have pdf off again"
# A folder's name that leads to two different skills is not guessed at.
new_home folder; skill .claude/skills/manual one; skill .codex/skills/manual two
r set manual ask | grep -q 'manual is the folder of more than one skill: one, two' || fail "a folder's name for two different skills should be refused"
grep -q 'disable-model-invocation' "$h/.claude/skills/manual/SKILL.md" && fail "a refused command must change nothing"

# A repo's skill whose header is a link out of the repo is not changed from the repo.
new_home outside; skill .agents/skills/pdf pdf; mkdir -p "$h/work/.git" "$h/work/.claude/skills/pdf"
ln -s "$h/.agents/skills/pdf/SKILL.md" "$h/work/.claude/skills/pdf/SKILL.md"
( cd "$h/work" && HOME="$h" "$bin" set pdf ask ) | grep -q 'outside this repo' || fail "a header that links out of the repo should be refused"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "the global skill must not change from inside a repo"

# away refuses a copy when an agent would be left without the skill, or without a skill inside it.
new_home lastcopy; skill .pi/agent/skills/pdf pdf; skill .cursor/skills/team/pdf pdf; skill .codex/skills/outer outer; skill .codex/skills/outer/child child; skill .agents/skills/outer outer
r away .pi/agent/skills/pdf | grep -q 'no copy is left for pi:pdf' || fail "away must refuse the only copy an agent can load"
r away .codex/skills/outer | grep -q 'no copy is left for Codex:child' || fail "away must refuse a copy with a skill inside that has no other copy"
[ -d "$h/.pi/agent/skills/pdf" ] && [ -d "$h/.codex/skills/outer/child" ] || fail "a refused away must move nothing"
r show pdf | grep -q '^pi: on its own' || fail "after a refused away, pi should still have pdf"

# Quotes: a wish under a single-quoted name is the same wish, and a path with a quote in it is written so it reads back.
new_home quoted; skill .agents/skills/pdf pdf; skill '.agents/skills/a "b"' quote
printf "[skills]\n'pdf' = \"off\"\n" > "$h/.agents/wants.toml"
r set pdf ask >/dev/null; [ "$(grep -c 'pdf' "$h/.agents/wants.toml")" = 1 ] || fail "a single-quoted name in the wants file should not get a second line"
r set quote off --agent codex >/dev/null; r show quote | grep -q '^Codex: off' || fail "a path with a quote in it should be read back as off"
python3 -c 'import tomllib,sys; tomllib.load(open(sys.argv[1],"rb"))' "$h/.codex/config.toml" || fail "Codex's settings must stay valid TOML"

# The key is the key only at its place: not in a prompt's text, and not inside the header's metadata.
new_home place; mkdir -p "$h/.agents/skills/pdf/agents"
printf -- '---\nname: pdf\ndescription: About pdf.\nmetadata:\n  disable-model-invocation: true\n---\n' > "$h/.agents/skills/pdf/SKILL.md"
printf 'interface:\n  default_prompt: |\n    allow_implicit_invocation: true\npolicy:\n  allow_implicit_invocation: true\n' > "$h/.agents/skills/pdf/agents/openai.yaml"
chmod 700 "$h/.agents/skills/pdf/agents"
r set pdf ask >/dev/null || fail "set ask should work beside a prompt that holds the key's words"
[ "$(grep -c 'allow_implicit_invocation: true' "$h/.agents/skills/pdf/agents/openai.yaml")" = 1 ] && grep -q '^  allow_implicit_invocation: false$' "$h/.agents/skills/pdf/agents/openai.yaml" || fail "the prompt's text must stay and the policy must change"
r set pdf auto >/dev/null
grep -q '^  disable-model-invocation: true$' "$h/.agents/skills/pdf/SKILL.md" || fail "set auto must leave the key inside metadata alone"
[ "$(stat -f %Lp "$h/.agents/skills/pdf/agents")" = 700 ] || fail "a folder that was there must keep its mode"

# What the look says is what holds: pi's off by name is taken out, and one agent's own key does not undo the rest.
new_home held; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.pi/agent" "$h/.agents/skills/meta"
printf '{"skills":["-pdf"]}' > "$h/.pi/agent/settings.json"
r show pdf | grep -q '^pi: off' || fail "pi's off setting by name should count"
r set pdf ask >/dev/null || fail "set ask should take pi's off setting out"
r show pdf | grep -q '^pi: only when asked' || fail "after set ask, pi should have pdf only when asked"
printf -- '---\nname: meta\ndescription: About meta.\ndisable-model-invocation: true\nmetadata:\n  opencode/autoinvoke: true\n---\n' > "$h/.agents/skills/meta/SKILL.md"
printf '[skills]\nnotes = "ask"\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied' || fail "apply should carry an author's ask to Codex beside OpenCode's own key"
grep -q 'disable-model-invocation' "$h/.agents/skills/notes/SKILL.md" && grep -q 'false' "$h/.agents/skills/meta/agents/openai.yaml" || fail "apply should make both changes"
r apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
# Off for Cursor is the header's key: the answer names every agent it reaches. A policy of an agent that
# does not read the skill is left alone.
r set notes off --agent cursor | grep -q '^  OpenCode: only when asked' || fail "off for Cursor should say how the other agents stand"
new_home policy; skill .claude/skills/pdf pdf; mkdir -p "$h/.claude/skills/pdf/agents"
printf 'policy:\n  allow_implicit_invocation: false\n' > "$h/.claude/skills/pdf/agents/openai.yaml"
r set pdf auto >/dev/null; grep -q 'false' "$h/.claude/skills/pdf/agents/openai.yaml" || fail "Codex's policy in a skill Codex does not read must stay"

# The wants file: a line that cannot be read is named, never a crash, and "auto" is a wish.
new_home wants; skill .agents/skills/pdf pdf; printf 'disable-model-invocation: true\n---\n' > "$h/tail"
sed -i '' '$d' "$h/.agents/skills/pdf/SKILL.md"; cat "$h/tail" >> "$h/.agents/skills/pdf/SKILL.md"
printf '[skills]\npdf = "later"\n' > "$h/.agents/wants.toml"
r | grep -q 'has a line this program cannot read, for: pdf' || fail "look should name a line of the wants file it cannot read"
r apply | grep -q 'cannot read, for: pdf.* Nothing was changed' || fail "apply should refuse a wants file with a line it cannot read"
# A file that is not TOML is refused whole: a table that does not close, and a word without quotes. So is
# a line for an agent nobody knows.
for text in 'pdf = {' 'pdf = off'; do
    printf '[skills]\n%s\n' "$text" > "$h/.agents/wants.toml"
    r | grep -q 'is not TOML this program can read' || fail "look should say that the wants file is not TOML: $text"
    r apply > "$h/out.txt" && fail "apply should refuse a wants file that is not TOML: $text"
    grep -q 'is not TOML this program can read.* Nothing was changed' "$h/out.txt" || fail "apply should say why it refused: $text"
done
printf '[skills]\npdf = { codxe = "off" }\n' > "$h/.agents/wants.toml"
r apply | grep -q 'cannot read, for: pdf.* Nothing was changed' || fail "apply should refuse a wish for an agent it does not know"
[ ! -e "$h/.claude/settings.json" ] && [ ! -e "$h/.codex/config.toml" ] || fail "a refused apply must change nothing"
printf '[skills]\npdf = "auto"\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied' || fail "apply should honour an explicit auto"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "an explicit auto should take the author's ask out"
[ ! -e "$h/.agents/skills/pdf/agents/openai.yaml" ] || fail "an explicit auto must not carry the author's ask to Codex"
r apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"

# Settings in more spellings: a list over several lines, a single-quoted path, a header with Windows line ends.
new_home lists; mkdir -p "$h/.grok" "$h/.codex" "$h/.agents/skills/pdf"
printf -- '---\r\nname: pdf\r\ndescription: About pdf.\r\n---\r\nText\r\n' > "$h/.agents/skills/pdf/SKILL.md"
printf '[skills]\ndisabled = [\n  "pdf",\n]\n' > "$h/.grok/config.toml"
printf "[[skills.config]]\npath = '%s/.agents/skills/pdf/SKILL.md'\nenabled = false\n" "$h" > "$h/.codex/config.toml"
r show pdf | grep -q 'broken' && fail "a header with Windows line ends is a good header"
for agent in 'Grok Build' Codex; do r show pdf | grep -q "^$agent: off" || fail "$agent should read its off setting in this spelling"; done
r set pdf off --agent codex | grep -q 'pdf is off for Codex' || fail "off for Codex should find the single-quoted path and store the wish"
[ "$(grep -c 'skills.config' "$h/.codex/config.toml")" = 1 ] || fail "a single-quoted path must not get a second row"
r set pdf ask | grep -q 'now only when asked' || fail "set ask should work on a header with Windows line ends"
r show pdf | grep -q '^Grok Build: only when asked' || fail "after set ask, Grok Build's multi-line off list should be without pdf"
r show pdf | grep -q '^Codex: off' || fail "an off wished for one agent stays under set ask"
[ "$(grep -c "$(printf '\r')" "$h/.agents/skills/pdf/SKILL.md")" = 6 ] || fail "the header's new line should end as the others do"

# Uses: one skill under every name it goes by, its first day, and a record that outlives what cannot be read.
new_home alias; skill .agents/skills/manual pdf; mkdir -p "$h/.claude/skills" "$h/.claude/projects/-w"; ln -s ../../.agents/skills/manual "$h/.claude/skills/short"
claude_read n1 "$h/.agents/skills/manual/SKILL.md" > "$h/.claude/projects/-w/n1.jsonl"
claude_read n2 "$h/.claude/skills/short/SKILL.md" > "$h/.claude/projects/-w/n2.jsonl"
r uses > "$h/out.txt"
grep -q '^ *2 *0 *0 *2  pdf ' "$h/out.txt" || fail "reads through the folder and through a link should count as two sessions of one skill"
grep -q 'the first on 2026-12-01' "$h/out.txt" || fail "the date given is that of the first use, not of a log's last change"
r show pdf | grep -q '^Used in 2 sessions' || fail "show should give the uses under the skill's own name"
r show pdf | grep -q '^OpenCode: ' || fail "show should list an agent that calls the skill by its folder"
index="$(ls "$h"/.agents/skill-studio-blood/uses/*.json)"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["reader"] -= 1; json.dump(d, open(p,"w"))' "$index"
chmod 000 "$h/.claude/projects/-w/n1.jsonl"
r uses | grep -q '^ *2 *0 *0 *2  pdf ' || fail "a newer reader should keep what an older one counted in a log it cannot read"
chmod 600 "$h/.claude/projects/-w/n1.jsonl"; rm "$h/.claude/projects/-w/n1.jsonl"
r uses | grep -q '^ *2 *0 *0 *2  pdf ' || fail "that record should stay after the log is gone"
cp "$index" "$h/index.was"; chmod 000 "$index"
r uses >/dev/null && fail "an index that cannot be read should stop the count"
chmod 600 "$index"; cmp -s "$index" "$h/index.was" || fail "an index that cannot be read must not be replaced"
echo "ok: what the second review found stays fixed: a setting only at its place, redo into a changed file, private files, letters beyond ASCII, a failed flush, hidden skills, two names, links out of a repo, away, quotes, the look after a change, the wants file, spellings, and uses"

# What the third review found. An outside reader, Python's tomllib and json, says what each file holds afterwards.
toml() { f="$1"; shift; python3 -c 'import tomllib,sys; d=tomllib.load(open(sys.argv[1],"rb")); sys.exit(0 if eval(sys.argv[2]) else 1)' "$f" "$@"; }
changes() { echo "$h/.agents/skill-studio-blood/changes"; }
# Leaves the change in folder $1 as a run that stopped in a turn leaves it: its newest record has no ending
# again, and its folder gets the turn's name, $2.
unfinish() { d="$(changes)/$1"; rec="$(ls "$d" | grep '^turn\.[0-9]*\.kept$' | sort -t. -k2 -n | tail -1)"; mv "$d/$rec" "$d/${rec%.kept}"; mv "$d" "$(changes)/${1%.undone}$2"; }

# A table whose name is in quotes is another table, and a row written inside a string is text.
new_home tables; skill .agents/skills/pdf pdf; mkdir -p "$h/.grok" "$h/.codex"; file="$h/.agents/skills/pdf/SKILL.md"
printf '[skills]\n\n[tools."local"]\ndisabled = ["x"]\n' > "$h/.grok/config.toml"
r set pdf off --agent grok >/dev/null || fail "off for Grok Build should work beside a table with a quoted name"
toml "$h/.grok/config.toml" 'd == {"skills": {"disabled": ["pdf"]}, "tools": {"local": {"disabled": ["x"]}}}' || fail "Grok Build's off list must be the one under [skills], and the other table's list must stay"
printf 'notes = """\n[[skills.config]]\npath = "%s"\nenabled = true\n"""\n' "$file" > "$h/.codex/config.toml"
r set pdf off --agent codex >/dev/null || fail "off for Codex should work beside a string that holds a row's text"
toml "$h/.codex/config.toml" '"enabled = true" in d["notes"] and d["skills"]["config"] == [{"path": sys.argv[3], "enabled": False}]' "$file" || fail "the string must stay as it is and the row must be a real one"
# The row gets a comment and another key. Codex refuses a row without `enabled`, so undo makes it say true.
printf '# why\nother = 9\n' >> "$h/.codex/config.toml"
r undo >/dev/null || fail "undo should work after the row got a comment and a key"
toml "$h/.codex/config.toml" 'd["skills"]["config"] == [{"path": sys.argv[3], "enabled": True, "other": 9}]' "$file" && grep -q '^# why$' "$h/.codex/config.toml" || fail "undo must leave what else the row holds"
# A row that says enabled, with comments, is not this program's to remove. Of two rows for one file, Codex goes by the last.
new_home rows; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex"; file="$h/.agents/skills/pdf/SKILL.md"
printf '[[skills.config]]\npath = "%s"\nenabled = false\n\n[[skills.config]]\npath = "%s"\nenabled = true # keep\n# mine\n' "$file" "$file" > "$h/.codex/config.toml"
cp "$h/.codex/config.toml" "$h/config.was"
r show pdf | grep -q '^Codex: on its own' || fail "of two rows for one file the last one counts"
r set pdf ask >/dev/null || fail "set ask should work beside rows that leave the skill on"
cmp -s "$h/.codex/config.toml" "$h/config.was" || fail "set ask must leave rows that say enabled, with their comments"

# Names in quotes, in TOML and in YAML, and a prompt that keeps the blanks at its end.
new_home quotedkeys; mkdir -p "$h/.agents/skills/pdf/agents"
printf -- '---\nname: pdf\ndescription: About pdf.\n"disable-model-invocation": false\n---\n' > "$h/.agents/skills/pdf/SKILL.md"
printf 'interface:\n  default_prompt: |+\n    Say hello.  \n\n\n' > "$h/.agents/skills/pdf/agents/openai.yaml"; cp "$h/.agents/skills/pdf/agents/openai.yaml" "$h/prompt.was"
printf '[ "skills" ]\npdf = "off"\n' > "$h/.agents/wants.toml"
r set pdf ask >/dev/null || fail "set ask should work with names in quotes"
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' || fail "a table named in quotes must not get a second table beside it"
[ "$(grep -c 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md")" = 1 ] && grep -q '^"disable-model-invocation": true$' "$h/.agents/skills/pdf/SKILL.md" || fail "a header key in quotes must be changed where it stands"
head -c "$(wc -c < "$h/prompt.was" | tr -d ' ')" "$h/.agents/skills/pdf/agents/openai.yaml" | cmp -s - "$h/prompt.was" || fail "a prompt must keep every byte when a policy is added after it"
grep -q '^  allow_implicit_invocation: false$' "$h/.agents/skills/pdf/agents/openai.yaml" || fail "the policy should be added"

# A repo's skill whose Codex file is behind a link out of the repo is not changed from the repo.
new_home boundary; skill .agents/skills/pdf pdf; skill work/.agents/skills/pdf pdf; mkdir -p "$h/.agents/skills/pdf/agents" "$h/work/.git"
printf 'policy:\n  allow_implicit_invocation: true\n' > "$h/.agents/skills/pdf/agents/openai.yaml"
ln -s "$h/.agents/skills/pdf/agents" "$h/work/.agents/skills/pdf/agents"
( cd "$h/work" && HOME="$h" "$bin" set pdf ask ) | grep -q 'outside this repo' || fail "a Codex file that links out of the repo should be refused"
grep -q 'true' "$h/.agents/skills/pdf/agents/openai.yaml" || fail "the global skill's Codex file must not change from inside a repo"
grep -q 'disable-model-invocation' "$h/work/.agents/skills/pdf/SKILL.md" && fail "a refused command must change nothing"

# Redo is checked like the command it makes again.
new_home redo2; skill .claude/skills/pdf pdf
r set pdf off --agent claude >/dev/null; r undo >/dev/null
printf '{"skillOverrides":[]}' > "$h/.claude/settings.json"
r redo >/dev/null && fail "redo into a list where an object stood must be refused"
[ "$(cat "$h/.claude/settings.json")" = '{"skillOverrides":[]}' ] || fail "a refused redo must leave the settings as they are"
new_home lastredo; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r away .codex/skills/pdf >/dev/null || fail "away of a second copy should work"
r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
r redo | grep -q 'no copy is left for Codex:pdf' || fail "redo of away must refuse to take the last copy"
[ -d "$h/.codex/skills/pdf" ] || fail "a refused redo must leave the last copy"
r history | grep -q 'away .*(taken back, redo makes it again)' || fail "a refused redo stays there to redo"
new_home redoskill; skill .agents/skills/pdf pdf
r set pdf off --agent codex >/dev/null; r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
r redo | grep -q 'something else changed these since' || fail "redo for a skill that is gone must be refused"
[ ! -e "$h/.codex/config.toml" ] || fail "a refused redo must leave no setting"

# Undo does not take away a file its owner may not write. A link that took the file's place leads to
# another file than the one the change wrote: undo names it and follows it nowhere.
new_home linked; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; chmod 400 "$h/.agents/wants.toml"
r undo >/dev/null && fail "undo must not take away a file its owner may not write"
grep -q 'pdf = "ask"' "$h/.agents/wants.toml" && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "a refused undo must leave everything"
chmod 644 "$h/.agents/wants.toml"; mkdir "$h/dot"; mv "$h/.agents/wants.toml" "$h/dot/wants.toml"; ln -s "$h/dot/wants.toml" "$h/.agents/wants.toml"
r undo | grep -q 'something else changed these since' || fail "undo must name a link that took the file's place"
[ -L "$h/.agents/wants.toml" ] && grep -q 'pdf = "ask"' "$h/dot/wants.toml" && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "undo must not write the file behind a link that took the file's place"

# A change that a stopped run left unfinished: what cannot be put back, and what someone else changed, is said.
new_home stuck; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(changes)")"; unfinish "$id" .making
printf '[skills]\npdf = "off"\n' > "$h/.agents/wants.toml"; chmod 444 "$h/.agents/skills/pdf/SKILL.md"
r undo > "$h/out.txt" || true
grep -q 'could not be put back' "$h/out.txt" && grep -q 'skills/pdf/SKILL.md' "$h/out.txt" || fail "what could not be put back should be named"
grep -q 'something else changed them' "$h/out.txt" && grep -q 'wants.toml' "$h/out.txt" || fail "what someone else changed should be named"
[ -d "$(changes)/$id.making" ] || fail "a change that could not be put back stays unfinished"
chmod 644 "$h/.agents/skills/pdf/SKILL.md"; r undo >/dev/null || true
[ -d "$(changes)/$id.making" ] && ! grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "the next command takes back what it can, and the change stays open while a file is left"
r set pdf ask | grep -q 'an earlier change did not finish' || fail "a change that is still open holds its files"
printf '[skills]\n' > "$h/.agents/wants.toml"; r undo >/dev/null || true
[ -d "$(changes)/$id.dropped" ] || fail "once the file is set right, the next command ends the change"

# What an earlier build left: its records are named, not read, and the folder is closed. An unfinished one
# stops every change until its folder is moved out, because the files it holds are not known.
new_home oldbuild; skill .agents/skills/pdf pdf; c="$(changes)"
mkdir -p "$c/20261201T000000-001" "$c/20261201T000000-002.open"
printf '{"asked":"set pdf ask","edits":[{"Lines":{"file":"%s","was":[],"now":[]}}]}' "$h/.agents/skills/pdf/SKILL.md" > "$c/20261201T000000-001/change.json"
cp "$c/20261201T000000-001/change.json" "$c/20261201T000000-002.open/change.json"
chmod 755 "$c" "$c"/2*; chmod 644 "$c"/2*/change.json
r history | grep -q '^20261201T000000-001  written by an earlier build' || fail "history should say which records it cannot read"
r set pdf ask > "$h/out.txt" && fail "an unfinished change whose paths are not known must stop a new change"
grep -q 'Unfinished changes this program cannot read' "$h/out.txt" && grep -q '002.open' "$h/out.txt" && grep -q 'Move its folder out of' "$h/out.txt" || fail "an unfinished change of an earlier build should be named, with the way out"
[ "$(stat -f %Lp "$c")" = 700 ] && [ "$(stat -f %Lp "$c/20261201T000000-001")" = 700 ] && [ "$(stat -f %Lp "$c/20261201T000000-001/change.json")" = 600 ] || fail "history an earlier build left open must be closed"
mv "$c/20261201T000000-002.open" "$h/aside"
r undo > "$h/out.txt" && fail "undo of a change this build cannot read must be refused"
grep -q 'change 20261201T000000-001 cannot be used: written by an earlier build' "$h/out.txt" && ! grep -q 'Invalid' "$h/out.txt" || fail "undo should say why in words"
r set pdf ask | grep -q 'now only when asked' || fail "with that folder moved out, a new change should work"
[ "$(stat -f %Lp "$(ls "$c"/2*/change.json | tail -1)")" = 600 ] || fail "a new record is for its owner alone"

# A wish for an agent that does not load the skill is said, and is no success.
new_home idle; mkdir -p "$h/.agents/skills/bare"; printf -- '---\nname: bare\n---\n' > "$h/.agents/skills/bare/SKILL.md"
printf '[skills]\nbare = { codex = "off" }\n' > "$h/.agents/wants.toml"
r apply > "$h/out.txt" && fail "apply should not report success for a wish it cannot meet"
grep -q 'Wished off for an agent that does not load it.*bare for Codex' "$h/out.txt" || fail "apply should name the wish it cannot meet"

# A preview shows the key, not the line. Off for Cursor twice says how Cursor stands.
new_home preview; skill .claude/skills/pdf pdf; skill .cursor/skills/note note
printf '{"env":{"TOKEN":"s3cret"},"skillOverrides":{}}' > "$h/.claude/settings.json"
r set pdf off --preview > "$h/out.txt"
grep -q 's3cret' "$h/out.txt" && fail "a preview must not print other settings"
grep -q 'skillOverrides.pdf: not set -> "off"' "$h/out.txt" || fail "a preview should name the key and its values"
r set note off --agent cursor >/dev/null; r set note off --agent cursor > "$h/out.txt"
grep -q 'already off' "$h/out.txt" && fail "Cursor has no off: the answer must not say off"
grep -q 'note already stands as asked' "$h/out.txt" && grep -q '^  Cursor: only when asked' "$h/out.txt" || fail "the answer should say how Cursor stands"

# Uses: a name two agents use for different skills counts for the agent that used it, and an empty log gives no date.
new_home sharedname; skill .claude/skills/manual pdf; skill .codex/skills/guide manual; mkdir -p "$h/.claude/projects/-w"
claude_read m1 "$h/.claude/skills/manual/SKILL.md" > "$h/.claude/projects/-w/m1.jsonl"
: > "$h/.claude/projects/-w/empty.jsonl"; touch -t 202501010000 "$h/.claude/projects/-w/empty.jsonl"
r uses > "$h/out.txt"
grep -q '^ *1 *0 *0 *1  pdf ' "$h/out.txt" && ! grep -q '^ *[0-9][0-9 ]*  manual ' "$h/out.txt" || fail "Claude Code's read of its folder manual is a use of pdf, not of Codex's skill manual"
grep -q 'the first on 2026-12-01' "$h/out.txt" || fail "an empty log from an earlier day must not move the date"
echo "ok: what the third review found stays fixed: quoted tables and keys, text inside strings, rows with other contents, a repo's border for every file, redo and undo checked like the command, unfinished changes reported, an earlier build's history, wishes that cannot be met, previews, and names two agents share"

# What the fourth review found. Python's tomllib and json and Ruby's YAML say what each written file holds.
rin() { ( cd "$h/$1" && shift && HOME="$h" "$bin" "$@" ); }
json() { python3 -c 'import json,sys
def once(pairs):
    assert len({k for k, _ in pairs}) == len(pairs), "a key is there twice"
    return dict(pairs)
d = json.load(open(sys.argv[1]), object_pairs_hook=once); sys.exit(0 if eval(sys.argv[2]) else 1)' "$@"; }
policy_is() { ruby -ryaml -e 'exit(YAML.load_file(ARGV[0])["policy"]["allow_implicit_invocation"].to_s == ARGV[1] ? 0 : 1)' "$@"; }

# Codex's rows where a list already stands under that name, written as tables in a list, or without a
# true or false: no file that TOML refuses is written, and a row is read however it is written.
new_home codexlist; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex"; file="$h/.agents/skills/pdf/SKILL.md"
for text in '[skills]\nconfig = []\n' 'skills = {config = []}\n'; do
  printf "$text" > "$h/.codex/config.toml"; cp "$h/.codex/config.toml" "$h/was.toml"
  r set pdf off --agent codex >/dev/null && fail "a row under a name that already holds a list must be refused"
  cmp -s "$h/.codex/config.toml" "$h/was.toml" && toml "$h/.codex/config.toml" 'True' || fail "a refused command must leave Codex's settings as valid as they were"
done
printf '[skills]\nconfig = [{path = "%s", enabled = false}]\n' "$file" > "$h/.codex/config.toml"
r show pdf | grep -q '^Codex: off' || fail "a row written as a table in a list turns the skill off too"
r set pdf auto >/dev/null || fail "set auto should work on a row written in a list"
toml "$h/.codex/config.toml" 'd == {"skills": {"config": [{"path": sys.argv[3], "enabled": True}]}}' "$file" || fail "the row in the list must say enabled = true"
r show pdf | grep -q '^Codex: on its own' || fail "after set auto Codex has the skill on its own"
printf '[[skills.config]]\npath = "%s"\nenabled = false\n\n[tools]\nfoo = nope\n' "$file" > "$h/.codex/config.toml"; cp "$h/.codex/config.toml" "$h/was.toml"
r set pdf auto >/dev/null && fail "a file with a value that is no TOML value must be refused"
cmp -s "$h/.codex/config.toml" "$h/was.toml" || fail "a refused command must not edit a file it cannot read"
printf '[[skills.config]]\npath = "%s"\nenabled = "bad"\n' "$file" > "$h/.codex/config.toml"
r look | grep -q 'Could not read ~/.codex/config.toml' || fail "a row that says neither true nor false must be reported, not read as on"

# A name written with an escape is the same name, in TOML and in JSON.
new_home escaped; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf; mkdir -p "$h/.claude"
printf '[skills]\n"p\\u0064f" = "auto"\n' > "$h/.agents/wants.toml"
r set pdf ask >/dev/null || fail "set ask should work on a wish whose name is written with an escape"
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' || fail "the wish must be one line, changed in place"
printf '{"skillOverr\\u0069des":{"notes":"off","p\\u0064f":"on"}}' > "$h/.claude/settings.json"
r set pdf off --agent claude >/dev/null || fail "off for Claude Code should work on names written with escapes"
json "$h/.claude/settings.json" 'd == {"skillOverrides": {"notes": "off", "pdf": "off"}}' || fail "Claude Code's settings must hold each key once, with the other override kept"

# A repo's change stays in the repo when it is undone and made again: a link put there later is not followed.
new_home relink; skill .agents/skills/pdf pdf; skill work/.agents/skills/pdf pdf; mkdir -p "$h/.agents/skills/pdf/agents" "$h/work/.agents/skills/pdf/agents" "$h/work/.git"
printf 'policy:\n  allow_implicit_invocation: true\n' | tee "$h/.agents/skills/pdf/agents/openai.yaml" > "$h/work/.agents/skills/pdf/agents/openai.yaml"
rin work set pdf ask >/dev/null || fail "set ask in a repo should work"
policy_is "$h/work/.agents/skills/pdf/agents/openai.yaml" false || fail "the repo's Codex file should say false"
rin work undo >/dev/null || fail "undo in a repo should work"
rm "$h/work/.agents/skills/pdf/agents/openai.yaml"; ln -s "$h/.agents/skills/pdf/agents/openai.yaml" "$h/work/.agents/skills/pdf/agents/openai.yaml"
rin work redo >/dev/null && fail "redo through a link out of the repo must be refused"
policy_is "$h/.agents/skills/pdf/agents/openai.yaml" true || fail "redo of a repo's change must not write the global Codex file"
grep -q 'disable-model-invocation' "$h/work/.agents/skills/pdf/SKILL.md" && fail "a refused redo must change nothing"

# Redo is judged from the folder the change was made in, and from the home folder: a repo's copy does not
# stand in for the last global one. A repo's change can be undone and made again from anywhere.
new_home repohides; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; skill work/.agents/skills/pdf pdf; mkdir -p "$h/work/.git"
r away .codex/skills/pdf >/dev/null || fail "away of a second copy should work"
r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
rin work redo > "$h/out.txt" && fail "redo from a repo must not take the last global copy"
grep -q 'no copy is left for Codex:pdf' "$h/out.txt" && [ -d "$h/.codex/skills/pdf" ] || fail "the last global copy must stay, and the answer say why"
new_home anywhere; skill work/.agents/skills/pdf pdf; mkdir -p "$h/work/.git"
rin work set pdf ask >/dev/null || fail "set ask in a repo should work"
r undo | grep -q 'Codex: on its own' || fail "undo from the home folder should say how the repo's skill stands"
r redo >/dev/null || fail "redo of a repo's change should work from the home folder"
grep -q 'disable-model-invocation: true' "$h/work/.agents/skills/pdf/SKILL.md" || fail "redo from the home folder should make the repo's change again"

# A redo that is refused takes back only what it did: a wish the person wrote again by hand stays.
new_home handwish; skill .agents/skills/pdf pdf
r set pdf off --agent codex >/dev/null; r undo >/dev/null
printf '[skills]\npdf = { codex = "off" }\n' > "$h/.agents/wants.toml"; mv "$h/.agents/skills/pdf" "$h/gone"
r redo >/dev/null && fail "redo for a skill that is gone must be refused"
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": {"codex": "off"}}}' || fail "a refused redo must leave the wish the person wrote"
[ ! -e "$h/.codex/config.toml" ] || fail "a refused redo must take back the setting it made"
# And a redo that would leave a skill against what the wants file asks now is refused.
new_home rewish; skill .agents/skills/pdf pdf; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r apply >/dev/null || fail "apply should work"
r undo >/dev/null; printf '[skills]\npdf = "auto"\n' > "$h/.agents/wants.toml"
r redo > "$h/out.txt" && fail "redo against the wants file must be refused"
grep -q 'now asks something else for pdf' "$h/out.txt" && ! grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "redo must say the wants file asks otherwise, and change nothing"

# A file that can no longer be read is said, never taken for one without the key. What an unfinished
# change left is said also when the command after it fails.
new_home unreadable; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; printf 'bad syntax!\n' > "$h/.agents/wants.toml"
r undo > "$h/out.txt" && fail "undo over a wants file that is not TOML must be refused"
grep -q 'wants.toml' "$h/out.txt" && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "undo must name the file and change nothing"
new_home lostnote; skill .agents/skills/pdf pdf; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r apply >/dev/null; id="$(ls "$(changes)")"; unfinish "$id" .making
chmod 400 "$h/.agents/skills/pdf/SKILL.md"; chmod 000 "$h/.agents/wants.toml"
r apply > "$h/out.txt" && fail "apply over a wants file it may not read must fail"
chmod 644 "$h/.agents/skills/pdf/SKILL.md" "$h/.agents/wants.toml"
grep -q 'could not be put back' "$h/out.txt" && grep -q 'skills/pdf/SKILL.md' "$h/out.txt" || fail "what an unfinished change left must be said though the command failed"

# History is closed to others at every start, also by a command that only reads, and a record cut short
# is called damaged, not old.
new_home closed; skill .agents/skills/pdf pdf; r set pdf ask >/dev/null; c="$(changes)"; id="$(ls "$c")"
[ "$(stat -f %Lp "$c/$id")" = 700 ] || fail "a new change's folder is for its owner alone"
chmod 755 "$c" "$c/$id"; chmod 644 "$c/$id/change.json"; r history >/dev/null
[ "$(stat -f %Lp "$c")$(stat -f %Lp "$c/$id")$(stat -f %Lp "$c/$id/change.json")" = 700700600 ] || fail "history must close what was left open"
chmod 755 "$c/$id"; chmod 644 "$c/$id/change.json"; r show pdf >/dev/null
[ "$(stat -f %Lp "$c/$id")$(stat -f %Lp "$c/$id/change.json")" = 700600 ] || fail "any start must close a change's folder and record behind a closed root"
printf '{' > "$c/$id/change.json"
r history | grep -q 'damaged' || fail "a record cut short should be called damaged"
r undo | grep -q 'damaged' || fail "undo should say the record is damaged"
echo "ok: what the fourth review found stays fixed: Codex rows in every spelling, names with escapes, a repo's border on undo and redo, the last global copy, redo taking back only its own edits, redo against the wants file, unreadable files and unfinished changes reported, and history closed at every start"

# What the fifth review found. The same outside parsers say what each written file holds.
c() { changes; }
# A Codex row with a list of its own below it: the row stays, says true, and keeps its list.
new_home nested; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.codex"
file="$h/.agents/skills/pdf/SKILL.md"; other="$h/.agents/skills/notes/SKILL.md"
printf '[[skills.config]]\npath = "%s"\nenabled = false\n\n[[skills.config.extra]]\ntext = "pdf"\n\n[[skills.config]]\npath = "%s"\nenabled = true\n' "$file" "$other" > "$h/.codex/config.toml"
r set pdf auto >/dev/null || fail "set auto should work on a row that has a list below it"
toml "$h/.codex/config.toml" 'd == {"skills": {"config": [{"path": sys.argv[3], "enabled": True, "extra": [{"text": "pdf"}]}, {"path": sys.argv[4], "enabled": True}]}}' "$file" "$other" || fail "the row must keep its own list, and the next row its own keys"
# Rows that do not say which file, or true or false, are reported by show too, and nothing is built on them.
printf '[skills]\npdf = "auto"\n' > "$h/.agents/wants.toml"
for rows in '[[skills.config]]\npath = "%s"\n' '[[skills.config]]\npath = "%s"\nenabled = "no"\n' '[skills]\nconfig = [false]\n# %s\n' '[[skills.config]]\nenabled = false\n# %s\n'; do
  printf "$rows" "$file" > "$h/.codex/config.toml"
  r show pdf | grep -q 'Could not read ~/.codex/config.toml' || fail "show must say that Codex's rows cannot be read"
  r apply >/dev/null && fail "apply must not call everything matched over rows it cannot read"
done
printf '' > "$h/.codex/config.toml"

# A skill put aside in a repo goes back into that repo only: a link put in the folder's place is not followed.
new_home awaylink; skill work/.agents/skills/pdf pdf; skill work/.codex/skills/pdf pdf; mkdir -p "$h/work/.git" "$h/.codex/skills"
rin work away .codex/skills/pdf >/dev/null || fail "away of a second copy in a repo should work"
rmdir "$h/work/.codex/skills"; ln -s "$h/.codex/skills" "$h/work/.codex/skills"
r undo >/dev/null && fail "undo of a repo's away through a link to the global folder must be refused"
[ ! -e "$h/.codex/skills/pdf" ] || fail "undo of a repo's away must not put a skill into the global folder"
rm "$h/work/.codex/skills"; mkdir "$h/work/.codex/skills"
r undo >/dev/null && [ -f "$h/work/.codex/skills/pdf/SKILL.md" ] || fail "undo should put the copy back once the folder is the repo's own again"

# An undo that a stopped run left unfinished is finished, not sent back: the last copy stays.
new_home lastundo; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r away .codex/skills/pdf >/dev/null; r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
id="$(ls "$(c)")"; unfinish "$id" .undoing
r set missing ask >/dev/null 2>&1 || true
[ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "settling an unfinished undo must not take the last copy"
[ -d "$(c)/$id" ] || fail "an unfinished undo is finished"

# A redo that stopped before its first edit made nothing: a wish written by hand since is not taken away.
new_home crashredo; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; id="$(ls "$(c)")"
sed 's/Make/Redo/; s/"n":0/"n":2/' "$(c)/$id/turn.0.kept" > "$(c)/$id/turn.2"; grep -q 'Redo' "$(c)/$id/turn.2" && grep -q '"n":2' "$(c)/$id/turn.2" || fail "a turn's record names the turn and its number"
mv "$(c)/$id" "$(c)/${id%.undone}.redoing"; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r set missing ask >/dev/null 2>&1 || true
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' || fail "settling a redo that made nothing must leave a wish written by hand"
[ -d "$(c)/$id" ] || fail "a redo that made nothing is still there to redo"
# And undo takes back what the redo made, not the wish the person wrote before it.
new_home handundo; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r redo >/dev/null || fail "redo beside a wish written by hand should work"
r undo >/dev/null || fail "undo after that redo should work"
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' || fail "undo must leave the wish the person wrote by hand"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "undo must take back what the redo made"

# A link to another skill's file in the same repo is not this change's file: undo and a later start leave it.
new_home otherskill; skill work/.agents/skills/pdf pdf; skill work/.agents/skills/notes notes; mkdir -p "$h/work/.git" "$h/work/.agents/skills/pdf/agents" "$h/work/.agents/skills/notes/agents"
printf 'policy:\n  allow_implicit_invocation: true\n' > "$h/work/.agents/skills/pdf/agents/openai.yaml"
printf 'policy:\n  allow_implicit_invocation: false\n' > "$h/work/.agents/skills/notes/agents/openai.yaml"
rin work set pdf ask >/dev/null || fail "set ask in a repo should work"
rm "$h/work/.agents/skills/pdf/agents/openai.yaml"; ln -s ../../notes/agents/openai.yaml "$h/work/.agents/skills/pdf/agents/openai.yaml"
rin work undo >/dev/null && fail "undo through a link to another skill's file must be refused"
id="$(ls "$(c)")"; unfinish "$id" .making; rin work set missing ask >/dev/null 2>&1 || true
policy_is "$h/work/.agents/skills/notes/agents/openai.yaml" false || fail "another skill's file must stay as it is"

# Redo is held against what the wants file asks now, also for a skill that already was against it.
new_home wishoff; skill .agents/skills/pdf pdf; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r apply >/dev/null || fail "apply should work"
r undo >/dev/null; printf '[skills]\npdf = "off"\n' > "$h/.agents/wants.toml"
r redo > "$h/out.txt" && fail "redo to ask against a wish for off must be refused"
grep -q 'now asks something else for pdf' "$h/out.txt" && ! grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "redo must say the wants file asks otherwise, and change nothing"
# Redo builds on no settings or wants file it cannot read.
new_home redoblind; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf; mkdir -p "$h/.codex"
r set pdf off --agent claude >/dev/null; r undo >/dev/null
printf 'bad syntax!\n' > "$h/.codex/config.toml"
r redo | grep -q 'config.toml cannot be read' || fail "redo over Codex settings it cannot read must be refused"
printf '' > "$h/.codex/config.toml"; printf 'bad syntax!\n' > "$h/.agents/wants.toml"
r redo | grep -q 'is not TOML this program can read' || fail "redo over a wants file it cannot read must be refused"
[ ! -e "$h/.claude/settings.json" ] || ! grep -q pdf "$h/.claude/settings.json" || fail "a refused redo must change nothing"
printf '' > "$h/.agents/wants.toml"

# An unfinished change whose turn record is gone or names an edit it does not have is reported and left
# open, and its files are not built on.
new_home noturn; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; mv "$(c)/$id.making/turn.0" "$h/turn.was"
for record in '' '[100]' '{"n":0,"turn":"Make","edits":[100]}'; do
  [ -z "$record" ] || printf '%s' "$record" > "$(c)/$id.making/turn.0"
  code=0; r set pdf auto > "$h/out.txt" 2>&1 || code=$?
  [ "$code" = 1 ] || fail "a command after a change without a usable turn record must answer 1, not $code"
  grep -q 'the records of its turns are missing or damaged' "$h/out.txt" || fail "a missing or damaged turn record must be reported"
  [ -d "$(c)/$id.making" ] && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "such a change must stay open and untouched"
  rm -f "$(c)/$id.making/turn.0"
done

# Closing the history follows no link, and closes the turn records too. A record in this build's form
# that is no change is damaged, not old.
new_home shut; skill .agents/skills/pdf pdf; r set pdf ask >/dev/null; id="$(ls "$(c)")"
mkdir "$h/elsewhere"; printf '{}' > "$h/elsewhere/change.json"; printf 'x' > "$h/open.txt"; chmod 644 "$h/elsewhere/change.json" "$h/open.txt"; chmod 755 "$h/elsewhere"
ln -s "$h/open.txt" "$(c)/a-file"; ln -s "$h/elsewhere" "$(c)/a-folder"; ln -s "$h/open.txt" "$(c)/$id/turn.9"; chmod 644 "$(c)/$id/turn.0.kept"
r history >/dev/null
[ "$(stat -f %Lp "$h/open.txt")$(stat -f %Lp "$h/elsewhere")$(stat -f %Lp "$h/elsewhere/change.json")" = 644755644 ] || fail "closing the history must not change a file or folder behind a link"
[ "$(stat -f %Lp "$(c)/$id/turn.0.kept")" = 600 ] || fail "a turn record must be closed to others"
rm "$(c)/a-file" "$(c)/a-folder" "$(c)/$id/turn.9"; form="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["form"])' "$(c)/$id/change.json")"
printf '{"form":%s}' "$form" > "$(c)/$id/change.json"
r history | grep -q 'damaged' || fail "a record in this build's form that is no change is damaged"
r history | grep -q 'earlier build' && fail "a damaged record of this build must not be called old"
printf '{"form":%s}' "$((form - 1))" > "$(c)/$id/change.json"
r history | grep -q 'earlier build' || fail "a record in another form is an earlier build's"

# A wants file whose skills are a list of tables is not read as wishes, and a name twice in Claude Code's
# settings is not read as either value.
new_home listwish; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf; mkdir -p "$h/.claude"
printf '[[skills]]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r apply >/dev/null && fail "wishes written as a list of tables must be refused"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "a refused apply must change nothing"
printf '[skills]\n' > "$h/.agents/wants.toml"; printf '{"skillOverrides":{"p\\u0064f":"on","pdf":"off"}}' > "$h/.claude/settings.json"; cp "$h/.claude/settings.json" "$h/was.json"
r set pdf off --agent claude > "$h/out.txt" && fail "settings that name a skill twice must be refused, also when the last one says off"
grep -q 'settings.json cannot be read' "$h/out.txt" && cmp -s "$h/.claude/settings.json" "$h/was.json" || fail "the answer must name the settings, and leave them"
echo "ok: what the fifth review found stays fixed: a Codex row with its own list, rows that say too little, a repo's away through a link, an unfinished undo and redo, wishes written by hand, another skill's file behind a link, redo against the wants file and unreadable settings, turn records gone or wrong, history closed without following links, and names written twice"

# What the sixth review found.
# Another skill now stands in the folder: redo is not made for it.
new_home occupant; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes
r set pdf ask >/dev/null; r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"; mv "$h/.agents/skills/notes" "$h/.agents/skills/pdf"
r redo >/dev/null && fail "redo into a folder that now holds another skill must be refused"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "redo must not edit the skill that took the folder"
[ ! -e "$h/.agents/wants.toml" ] || ! grep -q pdf "$h/.agents/wants.toml" || fail "a refused redo must leave no wish"
# A repo's path that was a link to the global folder from the start is not the repo's to move.
new_home prelink; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; mkdir -p "$h/work/.git" "$h/work/.codex"; ln -s "$h/.codex/skills" "$h/work/.codex/skills"
rin work away .codex/skills/pdf > "$h/out.txt" && fail "away through a repo's link to the global folder must be refused"
grep -q 'leads out of this repo' "$h/out.txt" && [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "the global skill must stay, and the answer say why"
# A skill's file that was a link to another skill's file from the start is not written.
new_home sharedpolicy; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.agents/skills/pdf/agents" "$h/.agents/skills/notes/agents"
printf 'policy:\n  allow_implicit_invocation: true\n' > "$h/.agents/skills/notes/agents/openai.yaml"; ln -s ../../notes/agents/openai.yaml "$h/.agents/skills/pdf/agents/openai.yaml"
r set pdf ask > "$h/out.txt" && fail "set ask through a link to another skill's file must be refused"
policy_is "$h/.agents/skills/notes/agents/openai.yaml" true && ! grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "the other skill's file must stay, and nothing else change"
# A settings file that is a link: the change writes the file behind it. When the link leads to another file
# later, undo writes neither the old file nor the new one.
new_home repointed; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex" "$h/dot"; printf 'model = "x"\n' > "$h/dot/a.toml"; ln -s "$h/dot/a.toml" "$h/.codex/config.toml"
r set pdf off --agent codex >/dev/null && toml "$h/dot/a.toml" 'd["skills"]["config"][0]["enabled"] is False' || fail "set off should write the settings file behind a link that was there"
cp "$h/dot/a.toml" "$h/dot/b.toml"; rm "$h/.codex/config.toml"; ln -s "$h/dot/b.toml" "$h/.codex/config.toml"
r undo >/dev/null && fail "undo must be refused when the settings link leads to another file now"
cmp -s "$h/dot/a.toml" "$h/dot/b.toml" && toml "$h/dot/a.toml" 'd["skills"]["config"][0]["enabled"] is False' || fail "a refused undo must write neither file"

# A kept turn whose record is gone or damaged: undo does not fall back on an older record, so the wish
# written by hand before the redo stays.
new_home lostredo; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"; r redo >/dev/null || fail "redo beside a wish written by hand should work"
id="$(ls "$(c)")"; cp "$(c)/$id/turn.2.kept" "$h/turn.was"; printf 'x' > "$h/x"
for how in gone damaged; do
  [ "$how" = gone ] && mv "$(c)/$id/turn.2.kept" "$h/aside" || { rm -f "$(c)/$id/turn.2.kept"; cp "$h/x" "$(c)/$id/turn.2.kept"; }
  r undo >/dev/null && fail "undo of a change whose last record is $how must be refused"
  toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "a refused undo must change nothing"
  [ "$how" = gone ] && mv "$h/aside" "$(c)/$id/turn.2.kept" || :
done
rm -f "$(c)/$id/turn.2.kept"; cp "$h/turn.was" "$(c)/$id/turn.2.kept"; r undo >/dev/null || fail "with its record back, undo should work"
toml "$h/.agents/wants.toml" 'd == {"skills": {"pdf": "ask"}}' || fail "undo must leave the wish written by hand"
# A change that could not be taken back whole is not called taken back, and holds its files under every
# spelling of their path.
new_home halfback; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; printf '[skills]\npdf = "off"\n' > "$h/.agents/wants.toml"
r undo >/dev/null 2>&1 || true
r history | grep -q '(not finished)' && [ -d "$(c)/$id.making" ] || fail "a change with a file left is not finished, and not called taken back"
ln -s "$h" "$home/alias-halfback"
( cd "$home/alias-halfback" && HOME="$home/alias-halfback" "$bin" set pdf auto ) | grep -q 'an earlier change did not finish' || fail "an open change holds its files also when the home folder is reached through a link"

# A file the change made, made private since, comes back private when the change is made again.
new_home keepmode; skill .agents/skills/pdf pdf
r set pdf off --agent codex >/dev/null; chmod 600 "$h/.codex/config.toml" "$h/.agents/wants.toml"
r undo >/dev/null; [ ! -e "$h/.codex/config.toml" ] || fail "undo takes the file the change made away"
r redo >/dev/null || fail "redo should work"
[ "$(stat -f %Lp "$h/.codex/config.toml")$(stat -f %Lp "$h/.agents/wants.toml")" = 600600 ] || fail "redo must bring the files back with the bits they had"
# A file somebody else made in between is not this turn's to take away.
r undo >/dev/null; printf 'model = "x"\n' > "$h/.codex/config.toml"; r redo >/dev/null || fail "redo into a file made since should work"
printf '[[skills.config]]\npath = "%s"\nenabled = false\n' "$h/.agents/skills/pdf/SKILL.md" > "$h/.codex/config.toml"; r undo >/dev/null || fail "undo should work"
[ -e "$h/.codex/config.toml" ] || fail "undo must not take away a file that was there before the redo"

# A wish with a field this program cannot read is not rewritten: the command is refused and the line stays.
new_home badfield; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf
printf '[skills]\npdf = { all = "ask", codex = "of" }\n' > "$h/.agents/wants.toml"; cp "$h/.agents/wants.toml" "$h/was.toml"
r set pdf off --agent claude > "$h/out.txt" && fail "set over a wish with a field it cannot read must be refused"
grep -q 'has a line this program cannot read' "$h/out.txt" && cmp -s "$h/.agents/wants.toml" "$h/was.toml" || fail "the answer must name the line, and the wants file stay byte for byte"
echo "ok: what the sixth review found stays fixed: another skill in the folder, links that were there from the start, a settings link that moved, records gone or damaged, a change left half taken back, files kept private and in place, and a wish with a bad field"

# The program's own TOML reader, held against Python's tomllib on 184 short files: it reads none that tomllib
# refuses, and finds the same keys under the same tables and rows.
new_home tomlcases; mkdir -p "$h/.agents"
python3 "$(dirname "$0")/toml_cases.py" "$h" "$bin" || fail "the TOML reader and tomllib disagree"
echo "ok: the TOML reader reads no file that tomllib refuses, and finds every key under the same table or row"

# Every settings file left in every home above, read by an outside parser: Python's tomllib and json, and
# Ruby's YAML. The only ones they refuse are the three a case broke on purpose.
broken="$(python3 -c 'import sys, os, json, tomllib, subprocess
for root, _, files in os.walk(sys.argv[1]):
    for f in files:
        p = os.path.join(root, f)
        try:
            if f.endswith(".toml"): tomllib.load(open(p, "rb"))
            elif f.endswith(".json") and os.path.getsize(p) > 0: json.load(open(p))
            elif f.endswith(".yaml"): subprocess.run(["ruby", "-ryaml", "-e", "YAML.load_file(ARGV[0])", p], check=True, capture_output=True)
        except Exception: print(os.path.relpath(p, sys.argv[1]))' "$home" | sort | sed 's|/changes/[^/]*/|/changes/ID/|' | tr '\n' ' ')"
[ "$broken" = "case-closed/.agents/skill-studio-blood/changes/ID/change.json case-codexlist/was.toml case-unreadable/.agents/wants.toml " ] || fail "an outside parser refuses a settings file a case did not break on purpose: $broken"
echo "ok: every TOML, JSON and YAML file left in the homes is one an outside parser reads"
