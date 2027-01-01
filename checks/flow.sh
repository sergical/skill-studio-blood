#!/bin/sh
# Runs the built program through its main flows in a throwaway home folder: look, the agents' own lists, a
# repo's skills also from a folder below, count uses by every agent, set ask, auto and off with every agent's
# own setting, the wants file, a preview, the history, undo and redo.
# Usage: checks/flow.sh [path to the built program]. Exits non-zero on the first thing that is wrong.
# The stops of cuts.py take nearly all of its time. While a step is built, CUTS_ONLY="fix update" runs only
# those of the commands the step changed, and CUTS_ONLY=none runs none: see cuts.py for the words. Such a run
# prints one `ok` line less and says at its end that it was a part. AGENTS.md says who runs the whole.
# CUTS_KEEP=FILE lets a run that was cut off go on with the cases that had not passed: see cuts.py.
set -eu
began="$(date +%s)"
bin="$(cd "$(dirname "${1:-out/skill-studio}")" && pwd)/$(basename "${1:-out/skill-studio}")"
all="$(cd "$(mktemp -d)" && pwd -P)"; home="$all/home"; mkdir "$home"
# However it ends, it says how long it took and whether it was a part.
ended() {
  took="$(($(date +%s) - began))"; echo "Took $((took / 60)) min $((took % 60)) s."
  [ -z "${CUTS_ONLY:-}" ] || echo "A part, not the whole check: of the stops of cuts.py only: $CUTS_ONLY"
  [ -n "${KEEP:-}" ] || { chmod -R u+rwx "$all"; rm -rf "$all"; }
}
trap ended EXIT; [ -z "${KEEP:-}" ] || echo "home: $home"
# Every command runs from a folder of the throwaway home, so the folder it is started in is never a real one.
# A refusal goes to stderr. These helpers give both, as a person sees them in a terminal; json_cases.py checks which is which.
run() { ( cd "$home" && HOME="$home" "$bin" "$@" 2>&1 ); }
run_in() { ( cd "$1" && shift && HOME="$home" "$bin" "$@" 2>&1 ); }
fail() { echo "FAILED: $1"; exit 1; }

# pdf lives in the shared folder, Claude Code reaches it through a link, and pi has its own different copy.
mkdir -p "$home/.agents/skills/pdf/scripts" "$home/.agents/skills/notes" "$home/.claude/skills" "$home/.pi/agent/skills/pdf" "$home/.config/opencode"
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
# pi opens notes' file with its read tool. The desktop app of Grok Build opens pdf's, the file of its project's skill deploy, and
# the file of a skill that only pi can load, which is no use by Grok Build.
pilogs="$home/.pi/agent/sessions/--$(printf %s "${work#/}" | tr / -)--"
applogs="$home/.cursor/projects/$(printf %s "${work#/}" | sed -E 's/[^A-Za-z0-9]+/-/g')/agent-transcripts/u1"
mkdir -p "$pilogs" "$applogs"
{ printf '{"type":"session","id":"p1","cwd":"%s","timestamp":"%s"}\n' "$work" "$now"
  printf '{"type":"message","timestamp":"%s","message":{"role":"assistant","content":[{"type":"toolCall","name":"read","arguments":{"path":"%s"}}]}}\n' "$now" "$home/.agents/skills/notes/SKILL.md"; } > "$pilogs/2026-12-01_p1.jsonl"
for file in "$home/.agents/skills/pdf/SKILL.md" "$work/.claude/skills/deploy/SKILL.md" "$home/.pi/agent/skills/pionly/SKILL.md"; do
    printf '{"role":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"path":"%s"}}]}}\n' "$file"
done > "$applogs/u1.jsonl"

# The folder `work` is a repo with two skills of its own: deploy, and its own copy of pdf.
mkdir -p "$work/.git" "$work/packages/web" "$work/.claude/skills/deploy" "$work/.agents/skills/pdf"
printf -- '---\nname: deploy\ndescription: Deploy this repo to the test server.\n---\nRun make deploy.\n' > "$work/.claude/skills/deploy/SKILL.md"
printf -- '---\nname: pdf\ndescription: This repo keeps its PDF files in docs.\n---\n' > "$work/.agents/skills/pdf/SKILL.md"
# The repo also keeps a skill in its own shared folder, with a link from where Claude Code looks.
mkdir -p "$work/skills/build"
printf -- '---\nname: build\ndescription: Build this repo.\n---\n' > "$work/skills/build/SKILL.md"
ln -s ../../skills/build "$work/.claude/skills/build"
# The person trusts it in pi and in Grok Build, which leave out what a repo has until then: checks/agents/repos.py has the repos that are not trusted.
mkdir -p "$home/.grok"
printf '{"%s": true}\n' "$work" > "$home/.pi/agent/trust.json"
printf '[folders."%s"]\ntrusted = true\ndecided_at = 1798585177\n' "$work" > "$home/.grok/trusted_folders.toml"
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
uses="$(run uses --days all)"
echo "$uses" | grep -q '^ *5 *1 *1 *3  pdf (Claude Code, Codex, Grok Build)$' || fail "pdf: typed in 1 session, called in 1, read in 3 (Claude Code's Read tool, Codex's cat with its helper, Grok Build's app), 5 sessions"
echo "$uses" | grep -q '^ *3 *0 *1 *2  notes (Claude Code, Codex, pi)$' || fail "notes: called by a helper agent, read by Codex's sed -n and by pi; ls, git diff, a source repo's copy and a continued session's copy are no uses"
echo "$uses" | grep -q '^ *1 *0 *0 *1  deploy (Grok Build)$' || fail "Grok Build opening the file of its project's skill should count as a use"
echo "$uses" | grep -q 'pionly (' && fail "Grok Build opening a skill only pi can load is not a use of it"
echo "$uses" | grep -q 'compact' && fail "/compact is the agent's own command, so it should not be listed"
echo "$uses" | grep -q '^Unknown for Grok Build' && fail "the history of one of its programs is the history of Grok Build"
echo "$uses" | grep -q '^Unknown for OpenCode: it left no history' || fail "OpenCode without a database should be reported as unknown"
echo "$uses" | grep -q '^  fresh$' || fail "a skill no session used should be listed as never used"
run | grep -q '^Uses, counted .* 3 skills were used, the first on .* pdf 5, notes 3, deploy 1\.' || fail "look should show the counts of the last run without reading the logs"
run show pdf | grep -q '^Used in 5 sessions on this Mac (typed in 1, called in 1, read as a file in 3) by Claude Code, Codex, Grok Build' || fail "show should give a skill's uses by kind"
# The index is a record: a log that is gone keeps its uses, and a second run reads nothing again.
rm "$applogs/u1.jsonl"
run uses --days all | grep -q '^ *5 *1 *1 *3  pdf (Claude Code, Codex, Grok Build)$' || fail "uses from a log that is gone should stay counted"
ls "$home/.agents/skill-studio-blood/uses/"*.json >/dev/null || fail "uses should keep its index under ~/.agents/skill-studio-blood/uses"
echo "ok: uses by four agents, read as a file, and the kept index all behave"

# The agents' own lists, seen from the repo `work`.
seen="$(run_in "$work" look)"
echo "$seen" | grep -q 'Its list of 2099-01-01 00:00, version 2.1.358: 5 skills in 144 characters. 1 global (17), 2 this folder (73), 1 built in (7), 1 from plugins (47, of which vercel 47)' || fail "Claude Code's list should be split into global, this folder, built in and plugins, with sizes"
echo "$seen" | grep -q 'Did not fit for Claude Code: 1 descriptions were cut (pdf)\.' || fail "a full list should name what was cut"
echo "$seen" | grep -q '^What limits Claude Code.s list: skill-studio limit claude$' || fail "a list that was cut should come with the command that says what limits it"
echo "$seen" | grep -q 'Codex gave every skill by name only' || fail "Codex's names-only list should be said once, not as a full list"
echo "$seen" | grep -q "Changed since pi's session: pdf, pionly, fresh, lint" || fail "a skill made after pi's session should be reported as changed since"
echo "$seen" | grep -q 'Not known what OpenCode, Grok Build gave the model' || fail "agents with no list should be said to be unknown"
echo "$seen" | grep -q 'Rule and list disagree' && fail "no rule should disagree with these lists"
[ "$(printf %s "$seen" | wc -c)" -lt 2048 ] || fail "look should answer in under 2 KB"
run_in "$work" show vercel:deploy | grep -q '^Claude Code: known from its list alone (plugin vercel); given with its description' || fail "a plugin's skill should have a row from the list alone"
run_in "$work" show init | grep -q '^Claude Code: known from its list alone (built in); given by name only' || fail "a built-in skill should have a row from the list alone"
run_in "$work" show imagegen | grep -q '^Codex: known from its list alone (built in)' || fail "Codex's built-in skill should have a row from its list alone"
run_in "$work" show pdf | grep -q '^Claude Code: on its own; given with the first 8 characters of its description: the list was full' || fail "show should keep the rule and what was given apart"
run_in "$work" look --json | python3 -c 'import json,sys; d=json.load(sys.stdin)["data"]; assert [(a["id"], a["here"]) for a in d["agents"] if a["here"]][0][0] == "claude"; assert any(n.startswith("Did not fit for Claude Code") for n in d["needs"])' || fail "look --json should hold each agent's counts and every line of what needs you"

# A repo's skills: seen only from the repo, each agent with its own order, and Codex keeps both of one name.
[ "$(run_in "$work" show pdf | grep -c '^Codex: on its own')" = 2 ] || fail "Codex should offer both skills called pdf"
run_in "$work" show pdf | grep -q "^OpenCode: on its own.*work/.agents/skills/pdf (this folder's)" || fail "OpenCode should put the repo's pdf first"
run_in "$work" show deploy | grep -q "^Claude Code: on its own; given with its description, at ~/work/.claude/skills/deploy (this folder's)" || fail "a repo's skill should be marked as this folder's"
run show deploy >/dev/null && fail "a repo's skill should not be seen from the home folder"
# From a folder below the repo's root, the agents that look in the folders above still see the repo's skills.
web="$work/packages/web"
run_in "$web" show deploy | grep -q "^Claude Code: on its own.*work/.claude/skills/deploy (this folder's)" || fail "Claude Code reads .claude/skills in every folder up to the repo's root"
run_in "$web" show deploy | grep -q '^Grok Build: on its own, only in its program for the terminal' || fail "the desktop app of Grok Build is not known to look in the folders above"
[ "$(run_in "$web" show pdf | grep -c '^Codex: on its own')" = 2 ] || fail "Codex reads .agents/skills in every folder up to the repo's root"
# A skill one folder deeper is seen by the agents that look inside grouping folders.
run show lint | grep -q '^Codex: on its own' || fail "Codex finds a skill inside a folder that groups skills"
run show lint | grep -q '^Grok Build: on its own;' || fail "both programs of Grok Build find a skill one folder deeper"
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
create table session_message (id text, session_id text, type text, data text, time_created integer, time_updated integer);
create table instruction_state (session_id text, current_values text);
create table instruction_blob (hash text, value text);
insert into session_v2 values ('o1', '', '$work', '2.6.6', 4070908800000);
insert into session_message values ('m1', 'o1', 'assistant', '{\"content\":[{\"type\":\"tool\",\"name\":\"skill\",\"state\":{\"status\":\"completed\",\"input\":{\"name\":\"fresh\"}}}]}', $(date +%s)000, $(date +%s)000);
insert into instruction_state values ('o1', '{\"core/skill-guidance\":\"h1\"}');
insert into instruction_blob values ('h1', '[{\"id\":\"fresh\",\"name\":\"fresh\",\"description\":\"Made after pi last ran here.\"}]');"
run uses --days all | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "OpenCode calling a skill should be counted from its database"
run_in "$work" look | grep -A1 '^  OpenCode:' | grep -q 'Its list of 2099-01-01 00:00, version 2.6.6: 1 skills in 38 characters' || fail "OpenCode's list should be read from its database"
# OpenCode deletes old sessions from its database. Another version of this program reads every log and row
# again: the uses of the sessions that are gone stay counted.
sqlite3 "$db/opencode.db" "delete from session_message; delete from session_v2;"
index="$(ls "$home/.agents/skill-studio-blood/uses/"*.json)"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["reader"]+=1; json.dump(d,open(p,"w"))' "$index"
run uses --days all | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "uses of OpenCode sessions that left its database should stay counted after a change to the reader"
rm "$db/opencode.db"
run uses --days all | grep -q '^ *1 *0 *1 *0  fresh (OpenCode)$' || fail "OpenCode's uses should stay counted after its database is gone"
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
[ "$(cat "$home/.agents/wants.toml")" = "$(printf '# my wishes\n[skills]\npdf = "ask" # quiet\nfresh = "auto"')" ] || fail "the person's comments in the wants file should stay when the program writes it"
run apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
run show pdf | grep -q '^Claude Code: only when asked (disable-model-invocation in its SKILL.md)' || fail "apply should restore disable-model-invocation"
run set pdf auto | grep -q 'back on its own' || fail "set pdf auto should clear disable-model-invocation"
run show pdf | grep -q '^Claude Code: on its own' || fail "set pdf auto should restore on its own"
grep -q '^pdf = "auto" # quiet$' "$home/.agents/wants.toml" || fail "set auto should be stored in ~/.agents/wants.toml"
[ ! -e "$home/.agents/skills/pdf/agents/openai.yaml" ] || grep -q 'allow_implicit_invocation: true' "$home/.agents/skills/pdf/agents/openai.yaml" || fail "set auto should set Codex's key back"
run show pdf | grep -q '^Codex: on its own' || fail "set auto should give pdf back to Codex"
run history | grep -q '^[0-9T-]*  [0-9-]* [0-9:]*  set pdf auto  (in effect)$' || fail "history should list each change with whether it is in effect"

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
grep -q '^name = "pdf"$' "$home/.codex/config.toml" || fail "Codex's off setting should go by the skill's name"
grep -q '"pdf": "deny"' "$home/.config/opencode/opencode.json" || fail "set pdf off should write OpenCode permission.skill deny"
grep -q '"!pdf"' "$home/.pi/agent/settings.json" || fail "set pdf off should write pi's !pdf in settings.json skills"
grep -q 'disabled = \["pdf"\]' "$home/.grok/config.toml" || fail "set pdf off should write Grok Build [skills].disabled"
grep -q '^user-invocable: false$' "$home/.agents/skills/pdf/SKILL.md" || fail "the desktop app of Grok Build has no off setting, so set pdf off should hide pdf by two lines of its header"

run show pdf | grep -q '^Codex: off' || fail "show should say Codex is off from its own setting"
run_in "$work" show pdf | grep -q "^Codex: off.*work/.agents/skills/pdf" || fail "Codex's off setting goes by name, so the repo's own pdf should be off too"
run show pdf | grep -q '^OpenCode: off' || fail "show should say OpenCode is off from its own setting"
run show pdf | grep -q '^pi: off' || fail "show should say pi is off from its own setting"
run show pdf | grep -q '^Grok Build: off' || fail "show should say Grok Build is off once both its programs are"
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
for file in .claude/settings.json .codex/config.toml .config/opencode/opencode.json .pi/agent/settings.json .grok/config.toml; do
    grep -q 'pdf' "$home/$file" && fail "set auto should take pdf out of ~/$file"
done
grep -q '^pdf = "auto"' "$home/.agents/wants.toml" || fail "set auto is a choice like the others and should be stored"
for agent in 'Claude Code' Codex OpenCode 'Grok Build'; do
    run show pdf | grep -q "^$agent: on its own" || fail "after set auto, $agent should offer pdf on its own"
done
run show pdf | grep -q '^pi: on its own.*\.pi/agent/skills/pdf' || fail "after set auto, pi should offer its own pdf"
run undo | grep -q '^Took back: set pdf auto' || fail "undo of set auto should work"
run show pdf | grep -q '^Codex: off' || fail "undo of set auto should turn pdf off again for Codex"
run undo >/dev/null || fail "undo of set pdf off should work"
[ "$(snapshot)" = "$before2" ] || fail "undo of set auto and of set off should put everything back"
# An off setting the person wrote names pdf by a path, through Claude Code's link. It counts, set off adds
# one by name, which also holds for other copies, and set auto takes both out.
printf '[[skills.config]]\npath = "%s/.claude/skills/pdf/SKILL.md"\nenabled = false\n' "$home" > "$home/.codex/config.toml"
run show pdf | grep -q '^Codex: off' || fail "an off setting that names the skill through a link should count"
run set pdf off --agent codex >/dev/null
grep -q '^name = "pdf"$' "$home/.codex/config.toml" || fail "set off should add a setting by name beside one that names a path"
grep -q '^pdf = { all = "auto", codex = "off" }' "$home/.agents/wants.toml" || fail "set off for one agent should store the wish for that agent"
run set pdf auto >/dev/null
! grep -q 'pdf' "$home/.codex/config.toml" && grep -q '^pdf = "auto"' "$home/.agents/wants.toml" || fail "set auto should take out an off setting that names the skill through a link, and the wish for one agent"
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
grep -q '"!pdf"' "$home/.pi/agent/settings.json" || fail "--agent pi should write !pdf"
run undo >/dev/null

# The desktop app of Grok Build is here too and has no such setting: while it has the skill, Grok Build has it.
run set pdf off --agent grok | grep -q 'pdf cannot be off for Grok Build alone' || fail "--agent grok should be refused with the reason where the desktop app is"
[ "$(snapshot)" = "$before2" ] || fail "the refused --agent grok must change nothing"

# remove PATH takes a dead link or a second copy, and refuses the only copy of a skill, naming the command for the skill.
mkdir -p "$home/.cursor/skills"
ln -s /no/such/skill "$home/.cursor/skills/gone"
run remove "$home/.cursor/skills/gone" | grep -q '^Took away ' || fail "remove should take a dead link away"
[ ! -L "$home/.cursor/skills/gone" ] || fail "the dead link must be gone from where agents look"
run undo >/dev/null || fail "undo of remove should work"
[ -L "$home/.cursor/skills/gone" ] || fail "undo should restore the dead link"

run remove "$home/.pi/agent/skills/pdf" | grep -q '^Took away ' || fail "remove should take a second copy away"
[ ! -d "$home/.pi/agent/skills/pdf" ] || fail "the second copy must be gone from where agents look"
[ -d "$home/.agents/skills/pdf" ] || fail "remove of a second copy must leave the other copy"
run undo >/dev/null
[ -d "$home/.pi/agent/skills/pdf" ] || fail "undo should restore the second copy"

mkdir -p "$home/.agents/skills/notes"
printf -- '---\nname: notes\ndescription: Keep notes.\n---\n' > "$home/.agents/skills/notes/SKILL.md"
run remove "$home/.agents/skills/notes" > "$home/out.txt" && fail "remove PATH must refuse the only copy of a skill"
grep -q 'skill-studio remove notes' "$home/out.txt" || fail "the refusal must name the command that takes the skill"
[ -d "$home/.agents/skills/notes" ] || fail "refused remove must leave the only copy"
echo "ok: each agent's off setting, set auto taking them out, a setting through a link, --agent, and remove all behave"

# What a review found. Each case has a small home of its own inside the throwaway home.
h=""
# The folder of every agent is there: one whose folder is not does not count, so nothing is shown or written for it.
new_home() { h="$home/case-$1"; mkdir -p "$h/.claude" "$h/.codex" "$h/.config/opencode" "$h/.pi/agent" "$h/.cursor" "$h/.grok"; }
# Without the desktop app Grok Build has a setting of its own that turns a skill off.
no_app() { rmdir "$h/.cursor"; }
r() { ( cd "$h" && HOME="$h" "$bin" "$@" 2>&1 ); }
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
r uses --days all | grep -q '^  short$' && fail "a skill read under its real folder's name is not unused under its link's name"
TZ=UTC r show short | grep -q '^Used in 1 sessions .* last on 2026-12-01 15:00' || fail "show should give the uses under the link's name, with the time of the last one"
# A log that cannot be read for a while keeps what was counted in it.
echo >> "$h/.claude/projects/-w/n1.jsonl"; chmod 000 "$h/.claude/projects/-w/n1.jsonl"
r uses --days all | grep -q '^ *1 *0 *0 *1  pdf ' || fail "a log that cannot be read should keep its counted uses"
chmod 600 "$h/.claude/projects/-w/n1.jsonl"; rm "$h/.claude/projects/-w/n1.jsonl"
r uses --days all | grep -q '^ *1 *0 *0 *1  pdf ' || fail "uses counted before a log could not be read should stay after it is gone"

# A change for one agent stays with the skills that agent reads.
new_home reach; skill .codex/skills/pdf convert; skill .claude/skills/pdf pdf; skill .pi/agent/skills/solo solo
r set convert off --agent claude | grep -q 'Claude Code does not load convert' || fail "off for an agent that does not read the skill should be refused"
[ ! -e "$h/.claude/settings.json" ] || fail "Claude Code's other skill in a folder of the same name must stay on"
r set solo ask --agent grok >/dev/null && fail "Grok Build cannot load a skill only pi reads"
grep -q 'disable-model-invocation' "$h/.pi/agent/skills/solo/SKILL.md" && fail "a skill Grok Build cannot load must not be edited for Grok Build"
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
new_home modes; skill .agents/skills/priv priv; skill .agents/skills/pdf pdf; mkdir -p "$h/src" "$h/.codex" "$h/.claude/skills" "$h/.grok"; no_app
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
r set raw ask | grep -q '^Nothing was changed. .*raw/SKILL.md is not written in a way this program can change safely' || fail "set ask on a skill without a header should say it did not work"
[ ! -e "$h/.agents/wants.toml" ] || fail "a change that did not work must leave no wish"
printf '{"skillOverrides": null}\n' > "$h/.claude/settings.json"
r set pdf off --agent claude >/dev/null && fail "set off should say no when the settings cannot be edited"
[ "$(cat "$h/.claude/settings.json")" = '{"skillOverrides": null}' ] || fail "settings the program cannot edit must stay as they are"
# With no history of any agent, nothing is known about uses, and no date is made up.
r uses --days all | grep -q '1970' && fail "without any history there is no first day"
r uses --days all | grep -q 'Whether they were used is not known' || fail "without any history, uses should say that nothing is known"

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

# remove takes only a path an agent reads, and puts it back where it was, wherever undo is run.
new_home remove; skill .agents/skills/pdf pdf; skill .pi/agent/skills/pdf pdf; skill .claude/skills/only only; mkdir -p "$h/work/pdf" "$h/.cursor/skills"
ln -s ../../.claude/skills/only "$h/.cursor/skills/only"
r remove work/pdf >/dev/null && fail "remove must refuse a folder no agent reads"
r remove .claude/skills/only >/dev/null && fail "remove PATH must refuse the only copy of a skill"
[ -d "$h/work/pdf" ] && [ -L "$h/.cursor/skills/only" ] && [ -d "$h/.claude/skills/only" ] || fail "a refused remove must move nothing"
r remove .pi/agent/skills/pdf >/dev/null || fail "remove should take a path given from the current folder"
( cd "$h/work" && HOME="$h" "$bin" undo >/dev/null ) || fail "undo of remove should work from another folder"
[ -d "$h/.pi/agent/skills/pdf" ] && [ ! -e "$h/work/.pi" ] || fail "undo of remove should put the copy back where it was"
echo "ok: what the review found stays fixed: wishes that clash, names per agent, reach, private and linked files, failed commands, undo after other writes, the look after a change, spellings, and remove"

# What the second review found. One rule decides where a setting is, for reading it and for changing it.
claude_read() { printf '{"type":"assistant","sessionId":"%s","cwd":"%s","timestamp":"2026-12-01T12:00:00.000Z","message":{"role":"assistant","content":[{"type":"tool_use","id":"t","name":"Read","input":{"file_path":"%s"}}]}}\n' "$1" "$h" "$2"; }

# The skill's name in another section of a settings file is not the setting, in a change or in its undo.
new_home section; skill .agents/skills/pdf pdf; mkdir -p "$h/.grok"; no_app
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

# A skill only Grok Build reads, a home folder and a skill with letters beyond ASCII: no crash.
new_home grok-only; skill .cursor/skills/pdf pdf
r set pdf off | grep -q '^  Grok Build: off' || fail "set off for a skill only Grok Build reads should answer how it stands"
new_home 'hôme'; skill .agents/skills/français français
r set français off --agent codex | grep -q 'off for Codex' || fail "set off should work in a home folder with a letter beyond ASCII"
r >/dev/null || fail "look should work after that"
r apply | grep -q '^Everything already matches' || fail "apply should work for a skill with a letter beyond ASCII"

# Codex's folder cannot be flushed: the command fails, and nothing of it stays.
new_home flush; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex" "$h/.claude/skills"; ln -s ../../.agents/skills/pdf "$h/.claude/skills/pdf"
printf 'model = "x"\n' > "$h/.codex/config.toml"; chmod 300 "$h/.codex"
r set pdf off > "$h/out.txt" && fail "set off should fail when Codex's folder cannot be flushed"
chmod 700 "$h/.codex"
grep -q '^Nothing was changed, because this could not be read or written' "$h/out.txt" || fail "the failed command should say what could not be written"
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
( cd "$h/work" && HOME="$h" "$bin" set pdf ask 2>&1 ) | grep -q 'outside this repo' || fail "a header that links out of the repo should be refused"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "the global skill must not change from inside a repo"

# remove PATH says which agent no longer has the skill, or a skill inside the copy, and undo gives both back.
new_home lastcopy; skill .pi/agent/skills/pdf pdf; skill .cursor/skills/team/pdf pdf; skill .codex/skills/outer outer; skill .codex/skills/outer/child child; skill .agents/skills/outer outer
r remove .pi/agent/skills/pdf | grep -q 'pi no longer has pdf' || fail "remove must say that pi no longer has the skill"
r remove .codex/skills/outer | grep -q '^With it goes child' || fail "remove must name the skill inside the copy that goes with it"
[ ! -e "$h/.pi/agent/skills/pdf" ] && [ ! -e "$h/.codex/skills/outer" ] || fail "remove must take both copies"
r undo >/dev/null && r undo >/dev/null && [ -d "$h/.codex/skills/outer/child" ] || fail "undo should give back the copy with the skill inside"
r show pdf | grep -q '^pi: on its own' || fail "after undo, pi should have pdf again"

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
printf '{"skills":["!pdf"]}' > "$h/.pi/agent/settings.json"
r show pdf | grep -q '^pi: off' || fail "pi's off setting by name should count"
r set pdf ask >/dev/null || fail "set ask should take pi's off setting out"
r show pdf | grep -q '^pi: only when asked' || fail "after set ask, pi should have pdf only when asked"
printf -- '---\nname: meta\ndescription: About meta.\ndisable-model-invocation: true\nmetadata:\n  opencode/autoinvoke: true\n---\n' > "$h/.agents/skills/meta/SKILL.md"
printf '[skills]\nnotes = "ask"\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied' || fail "apply should carry an author's ask to Codex beside OpenCode's own key"
grep -q 'disable-model-invocation' "$h/.agents/skills/notes/SKILL.md" && grep -q 'false' "$h/.agents/skills/meta/agents/openai.yaml" || fail "apply should make both changes"
r apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"
# A policy of an agent that does not read the skill is left alone.
new_home policy; skill .claude/skills/pdf pdf; mkdir -p "$h/.claude/skills/pdf/agents"
printf 'policy:\n  allow_implicit_invocation: false\n' > "$h/.claude/skills/pdf/agents/openai.yaml"
r set pdf auto >/dev/null; grep -q 'false' "$h/.claude/skills/pdf/agents/openai.yaml" || fail "Codex's policy in a skill Codex does not read must stay"

# The wants file: a line that cannot be read is named, never a crash, and "auto" is a wish.
new_home wants; skill .agents/skills/pdf pdf; printf 'disable-model-invocation: true\n---\n' > "$h/tail"
sed -i '' '$d' "$h/.agents/skills/pdf/SKILL.md"; cat "$h/tail" >> "$h/.agents/skills/pdf/SKILL.md"
printf '[skills]\npdf = "later"\n' > "$h/.agents/wants.toml"
r | grep -q 'has a line this program cannot read, for: pdf' || fail "look should name a line of the wants file it cannot read"
r apply | grep -q 'cannot read, for: pdf.* Nothing was changed' || fail "apply should refuse a wants file with a line it cannot read"
# A file that is not TOML is refused whole: a table that does not close, and a word without quotes. A
# choice for an agent nobody knows is named, since a later version of this program may know it.
for text in 'pdf = {' 'pdf = off'; do
    printf '[skills]\n%s\n' "$text" > "$h/.agents/wants.toml"
    r | grep -q 'is not TOML this program can read' || fail "look should say that the wants file is not TOML: $text"
    r apply > "$h/out.txt" && fail "apply should refuse a wants file that is not TOML: $text"
    grep -q 'is not TOML this program can read.* Nothing was changed' "$h/out.txt" || fail "apply should say why it refused: $text"
done
printf '[skills]\npdf = { codxe = "off" }\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied.* Told Codex .* pdf has a choice for codxe, which is no agent' || fail "apply should name a wish for an agent it does not know, and still tell Codex what the author wrote"
[ ! -e "$h/.claude/settings.json" ] && [ ! -e "$h/.codex/config.toml" ] || fail "a wish for an agent it does not know must reach no other one"
rm -r "$h/.agents/skills/pdf/agents"; printf '[skills]\npdf = "auto"\n' > "$h/.agents/wants.toml"
r apply | grep -q '^Applied' || fail "apply should honour an explicit auto"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "an explicit auto should take the author's ask out"
[ ! -e "$h/.agents/skills/pdf/agents/openai.yaml" ] || fail "an explicit auto must not carry the author's ask to Codex"
r apply | grep -q '^Everything already matches' || fail "a second apply should find nothing to do"

# Settings in more spellings: a list over several lines, a single-quoted path, a header with Windows line ends.
new_home lists; mkdir -p "$h/.grok" "$h/.codex" "$h/.agents/skills/pdf"; no_app
printf -- '---\r\nname: pdf\r\ndescription: About pdf.\r\n---\r\nText\r\n' > "$h/.agents/skills/pdf/SKILL.md"
printf '[skills]\ndisabled = [\n  "pdf",\n]\n' > "$h/.grok/config.toml"
printf "[[skills.config]]\npath = '%s/.agents/skills/pdf/SKILL.md'\nenabled = false\n" "$h" > "$h/.codex/config.toml"
r show pdf | grep -q 'broken' && fail "a header with Windows line ends is a good header"
for agent in 'Grok Build' Codex; do r show pdf | grep -q "^$agent: off" || fail "$agent should read its off setting in this spelling"; done
r set pdf off --agent codex | grep -q 'pdf is off for Codex' || fail "off for Codex should find the single-quoted path and store the wish"
r set pdf ask | grep -q 'now only when asked' || fail "set ask should work on a header with Windows line ends"
r show pdf | grep -q '^Grok Build: only when asked' || fail "after set ask, Grok Build's multi-line off list should be without pdf"
r show pdf | grep -q '^Codex: off' || fail "an off wished for one agent stays under set ask"
[ "$(grep -c "$(printf '\r')" "$h/.agents/skills/pdf/SKILL.md")" = 6 ] || fail "the header's new line should end as the others do"

# Uses: one skill under every name it goes by, its first day, and a record that outlives what cannot be read.
new_home alias; skill .agents/skills/manual pdf; mkdir -p "$h/.claude/skills" "$h/.claude/projects/-w"; ln -s ../../.agents/skills/manual "$h/.claude/skills/short"
claude_read n1 "$h/.agents/skills/manual/SKILL.md" > "$h/.claude/projects/-w/n1.jsonl"
claude_read n2 "$h/.claude/skills/short/SKILL.md" > "$h/.claude/projects/-w/n2.jsonl"
r uses --days all > "$h/out.txt"
grep -q '^ *2 *0 *0 *2  pdf ' "$h/out.txt" || fail "reads through the folder and through a link should count as two sessions of one skill"
grep -q "Claude Code is known since $(date -v-29d +%F)" "$h/out.txt" || fail "an agent whose logs are all new is known for the last 30 days, because it deletes none that young"
r show pdf | grep -q '^Used in 2 sessions' || fail "show should give the uses under the skill's own name"
r show pdf | grep -q '^OpenCode: ' || fail "show should list an agent that calls the skill by its folder"
index="$(ls "$h"/.agents/skill-studio-blood/uses/*.json)"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["reader"] += 1; json.dump(d, open(p,"w"))' "$index"
chmod 000 "$h/.claude/projects/-w/n1.jsonl"
r uses --days all | grep -q '^ *2 *0 *0 *2  pdf ' || fail "another version should keep what was counted in a log it cannot read"
chmod 600 "$h/.claude/projects/-w/n1.jsonl"; rm "$h/.claude/projects/-w/n1.jsonl"
r uses --days all | grep -q '^ *2 *0 *0 *2  pdf ' || fail "that record should stay after the log is gone"
cp "$index" "$h/index.was"; chmod 000 "$index"
r uses >/dev/null && fail "an index that cannot be read should stop the count"
chmod 600 "$index"; cmp -s "$index" "$h/index.was" || fail "an index that cannot be read must not be replaced"
echo "ok: what the second review found stays fixed: a setting only at its place, redo into a changed file, private files, letters beyond ASCII, a failed flush, hidden skills, two names, links out of a repo, remove, quotes, the look after a change, the wants file, spellings, and uses"

# What the third review found. An outside reader, Python's tomllib and json, says what each file holds afterwards.
toml() { f="$1"; shift; python3 -c 'import tomllib,sys; d=tomllib.load(open(sys.argv[1],"rb")); sys.exit(0 if eval(sys.argv[2]) else 1)' "$f" "$@"; }
changes() { echo "$h/.agents/skill-studio-blood/changes"; }
# Leaves the change in folder $1 as a run that stopped in a turn leaves it: its newest record has no ending
# again, and its folder gets the turn's name, $2.
unfinish() { d="$(changes)/$1"; rec="$(ls "$d" | grep '^turn\.[0-9]*\.kept$' | sort -t. -k2 -n | tail -1)"; mv "$d/$rec" "$d/${rec%.kept}"; mv "$d" "$(changes)/${1%.undone}$2"; }

# A table whose name is in quotes is another table, and a row written inside a string is text.
new_home tables; skill .agents/skills/pdf pdf; mkdir -p "$h/.grok" "$h/.codex"; file="$h/.agents/skills/pdf/SKILL.md"; no_app
printf '[skills]\n\n[tools."local"]\ndisabled = ["x"]\n' > "$h/.grok/config.toml"
r set pdf off --agent grok >/dev/null || fail "off for Grok Build should work beside a table with a quoted name"
toml "$h/.grok/config.toml" 'd == {"skills": {"disabled": ["pdf"]}, "tools": {"local": {"disabled": ["x"]}}}' || fail "Grok Build's off list must be the one under [skills], and the other table's list must stay"
printf 'notes = """\n[[skills.config]]\npath = "%s"\nenabled = true\n"""\n' "$file" > "$h/.codex/config.toml"
r set pdf off --agent codex >/dev/null || fail "off for Codex should work beside a string that holds a row's text"
toml "$h/.codex/config.toml" '"enabled = true" in d["notes"] and d["skills"]["config"] == [{"name": "pdf", "enabled": False}]' || fail "the string must stay as it is and the row must be a real one"
# The row gets a comment and another key. Codex refuses a row without `enabled`, so undo makes it say true.
printf '# why\nother = 9\n' >> "$h/.codex/config.toml"
r undo >/dev/null || fail "undo should work after the row got a comment and a key"
toml "$h/.codex/config.toml" 'd["skills"]["config"] == [{"name": "pdf", "enabled": True, "other": 9}]' && grep -q '^# why$' "$h/.codex/config.toml" || fail "undo must leave what else the row holds"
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
( cd "$h/work" && HOME="$h" "$bin" set pdf ask 2>&1 ) | grep -q 'outside this repo' || fail "a Codex file that links out of the repo should be refused"
grep -q 'true' "$h/.agents/skills/pdf/agents/openai.yaml" || fail "the global skill's Codex file must not change from inside a repo"
grep -q 'disable-model-invocation' "$h/work/.agents/skills/pdf/SKILL.md" && fail "a refused command must change nothing"

# Redo is checked like the command it makes again.
new_home redo2; skill .claude/skills/pdf pdf
r set pdf off --agent claude >/dev/null; r undo >/dev/null
printf '{"skillOverrides":[]}' > "$h/.claude/settings.json"
r redo >/dev/null && fail "redo into a list where an object stood must be refused"
[ "$(cat "$h/.claude/settings.json")" = '{"skillOverrides":[]}' ] || fail "a refused redo must leave the settings as they are"
new_home lastredo; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null || fail "remove of a second copy should work"
r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
r redo > "$h/out.txt" && fail "redo of remove PATH must be refused as remove PATH is, when that copy is the only one by now"
grep -q 'skill-studio remove pdf' "$h/out.txt" && [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "the refused redo must name the command that takes the skill, and leave the last copy"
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
r undo | grep -q 'wants.toml: it leads to ~/dot/wants.toml now' || fail "undo must name a link that took the file's place"
[ -L "$h/.agents/wants.toml" ] && grep -q 'pdf = "ask"' "$h/dot/wants.toml" && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "undo must not write the file behind a link that took the file's place"

# A change that a stopped run left unfinished: what cannot be put back, and what someone else changed, is said.
new_home stuck; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(changes)")"; unfinish "$id" .making
printf '[skills]\npdf = "off"\n' > "$h/.agents/wants.toml"; chmod 444 "$h/.agents/skills/pdf/SKILL.md"
r undo > "$h/out.txt" || true
grep -q 'could not be fully reversed' "$h/out.txt" && grep -q 'skills/pdf/SKILL.md' "$h/out.txt" || fail "what could not be put back should be named"
grep -q 'something else changed them' "$h/out.txt" && grep -q 'wants.toml' "$h/out.txt" || fail "what someone else changed should be named"
[ -d "$(changes)/$id.making" ] || fail "a change that could not be put back stays unfinished"
chmod 644 "$h/.agents/skills/pdf/SKILL.md"; r undo >/dev/null || true
[ -d "$(changes)/$id.making" ] && ! grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "the next command takes back what it can, and the change stays open while a file is left"
r set pdf ask | grep -q 'another change did not finish' || fail "a change that is still open holds its files"
printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"; r undo >/dev/null || true
[ -d "$(changes)/$id.making" ] && grep -q 'pdf = "ask"' "$h/.agents/wants.toml" || fail "a file the person wrote again is theirs, even with the same words: it stays, and the change stays open"
r undo "$id" --let-go >/dev/null && [ -d "$(changes)/$id.let-go" ] && r set pdf auto >/dev/null || fail "letting go of the open change must free its files"

# What an earlier build left: its records are named, not read, and the folder is closed. An unfinished one
# can never be settled: every command that writes names it, and goes on.
new_home oldbuild; skill .agents/skills/pdf pdf; c="$(changes)"
mkdir -p "$c/20261201T000000-001" "$c/20261201T000000-002.open" "$c/20261201T000000-003.making"
printf '{"asked":"set pdf ask","edits":[{"Lines":{"file":"%s","was":[],"now":[]}}]}' "$h/.agents/skills/pdf/SKILL.md" > "$c/20261201T000000-001/change.json"
cp "$c/20261201T000000-001/change.json" "$c/20261201T000000-002.open/change.json"
# The build before this one, as it wrote them: form 5, a spot with `inside`, and a turn that lists edits.
f="$h/.agents/skills/pdf/SKILL.md"; cp "$f" "$h/was.md"; cp "$f" "$c/20261201T000000-003.making/0.0"
printf '{"form":5,"asked":"set pdf ask","from":"%s","edits":[{"Keys":{"at":{"asked":"%s","real":"%s","inside":"%s"},"sets":[{"place":{"Header":{"key":"disable-model-invocation"}},"was":null,"now":"true"}]}}],"hopes":[]}' "$h" "$f" "$f" "$h/.agents/skills/pdf" > "$c/20261201T000000-003.making/change.json"
printf '{"n":0,"turn":"Make","edits":[0]}' > "$c/20261201T000000-003.making/turn.0"
chmod 755 "$c" "$c"/2*; chmod 644 "$c"/2*/change.json
r history | grep -q '^20261201T000000-001  .*written by an earlier build' || fail "history should say which records it cannot read"
r set pdf ask --agent codex > "$h/out.txt" || fail "an unfinished change that cannot be read must not stop a new one"
grep -q 'Unfinished changes this program cannot read' "$h/out.txt" && grep -q '002.open' "$h/out.txt" && grep -q 'undo 20261201T000000-002 --let-go' "$h/out.txt" || fail "an unfinished change of an earlier build should be named, with the way out"
[ "$(stat -f %Lp "$c")" = 700 ] && [ "$(stat -f %Lp "$c/20261201T000000-001")" = 700 ] && [ "$(stat -f %Lp "$c/20261201T000000-001/change.json")" = 600 ] || fail "history an earlier build left open must be closed"
grep -q '003.making' "$h/out.txt" && cmp -s "$f" "$h/was.md" || fail "an unfinished change of the build before this one is named and its file left as it is"
r undo 20261201T000000-002 --let-go >/dev/null && r undo 20261201T000000-003 --let-go >/dev/null && [ -d "$c/20261201T000000-002.let-go" ] && [ -d "$c/20261201T000000-003.let-go" ] || fail "a change that cannot be read can be let go of"
r undo >/dev/null; r undo > "$h/out.txt" && fail "undo of a change this build cannot read must be refused"
grep -q 'change 20261201T000000-001 cannot be used: written by an earlier build' "$h/out.txt" && ! grep -q 'Invalid' "$h/out.txt" || fail "undo should say why in words"
r set pdf ask | grep -q 'now only when asked' || fail "a new change should work"
[ "$(stat -f %Lp "$(ls "$c"/2*/change.json | tail -1)")" = 600 ] || fail "a new record is for its owner alone"

# A wish for an agent that does not load the skill is said, and is no success.
new_home idle; mkdir -p "$h/.agents/skills/bare"; printf -- '---\nname: bare\n---\n' > "$h/.agents/skills/bare/SKILL.md"
printf '[skills]\nbare = { codex = "off" }\n' > "$h/.agents/wants.toml"
r apply > "$h/out.txt" && fail "apply should not report success for a wish it cannot meet"
grep -q 'bare for Codex, which does not load the skill' "$h/out.txt" || fail "apply should name the wish it cannot meet"

# A preview shows the key, not the line. Off for Grok Build twice says how it stands.
new_home preview; skill .claude/skills/pdf pdf; skill .cursor/skills/note note
printf '{"env":{"TOKEN":"s3cret"},"skillOverrides":{}}' > "$h/.claude/settings.json"
r set pdf off --preview > "$h/out.txt"
grep -q 's3cret' "$h/out.txt" && fail "a preview must not print other settings"
grep -q 'skillOverrides.pdf: not set -> "off"' "$h/out.txt" || fail "a preview should name the key and its values"
r set note off >/dev/null; r set note off > "$h/out.txt"
grep -q 'note already stands as asked' "$h/out.txt" && grep -q '^  Grok Build: off' "$h/out.txt" || fail "the answer should say how Grok Build stands"

# Uses: a name two agents use for different skills counts for the agent that used it, and an empty log gives no date.
new_home sharedname; skill .claude/skills/manual pdf; skill .codex/skills/guide manual; mkdir -p "$h/.claude/projects/-w"
claude_read m1 "$h/.claude/skills/manual/SKILL.md" > "$h/.claude/projects/-w/m1.jsonl"
: > "$h/.claude/projects/-w/empty.jsonl"; touch -t 202501010000 "$h/.claude/projects/-w/empty.jsonl"
r uses --days all > "$h/out.txt"
grep -q '^ *1 *0 *0 *1  pdf ' "$h/out.txt" && ! grep -q '^ *[0-9][0-9 ]*  manual ' "$h/out.txt" || fail "Claude Code's read of its folder manual is a use of pdf, not of Codex's skill manual"
grep -q "Claude Code is known since $(date -v-29d +%F)" "$h/out.txt" || fail "an empty log from an earlier day must not move the date"
echo "ok: what the third review found stays fixed: quoted tables and keys, text inside strings, rows with other contents, a repo's border for every file, redo and undo checked like the command, unfinished changes reported, an earlier build's history, wishes that cannot be met, previews, and names two agents share"

# What the fourth review found. Python's tomllib and json and Ruby's YAML say what each written file holds.
rin() { ( cd "$h/$1" && shift && HOME="$h" "$bin" "$@" 2>&1 ); }
json() { python3 -c 'import json,sys
def once(pairs):
    assert len({k for k, _ in pairs}) == len(pairs), "a key is there twice"
    return dict(pairs)
d = json.load(open(sys.argv[1]), object_pairs_hook=once); sys.exit(0 if eval(sys.argv[2]) else 1)' "$@"; }
policy_is() { ruby -ryaml -e 'exit(YAML.load_file(ARGV[0])["policy"]["allow_implicit_invocation"].to_s == ARGV[1] ? 0 : 1)' "$@"; }

# Off for every agent goes by the name each agent's own settings use, for each agent on this Mac: also for one whose only copy is in a repo.
# set auto clears every copy again, also the one Grok Build does not get to see.
new_home everywhere; mkdir -p "$h/.claude" "$h/work/.git"; skill .agents/skills/paper pdf; skill .codex/skills/paper pdf; skill work/.claude/skills/paper pdf
r set pdf off >/dev/null || fail "set off for a skill in a folder of another name should work"
rin work show pdf | grep -q '^Claude Code: off' || fail "off for every agent should hold for Claude Code, which has the skill only in a repo"
for agent in pi OpenCode Codex 'Grok Build'; do r show pdf | grep -q "^$agent: off" || fail "off should hold for $agent, whatever the folder is called"; done
r set pdf auto >/dev/null || fail "set auto should work for a skill in a folder of another name"
rin work show pdf | grep '^Claude Code' | grep -q 'on its own' || fail "set auto should give the repo's copy back to Claude Code"
grep -q 'user-invocable\|disable-model' "$h/.agents/skills/paper/SKILL.md" "$h/.codex/skills/paper/SKILL.md" && fail "set auto should clear the header of every copy"

# Codex's rows written as tables in a list, also an empty one, or without a true or false: no file that
# TOML refuses is written, and a row is read however it is written.
new_home codexlist; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex"; file="$h/.agents/skills/pdf/SKILL.md"
for text in '[skills]\nconfig = []\n' 'skills = {config = []}\n'; do
  printf "$text" > "$h/.codex/config.toml"
  r set pdf off --agent codex >/dev/null && toml "$h/.codex/config.toml" 'd == {"skills": {"config": [{"name": "pdf", "enabled": False}]}}' || fail "off for Codex should be written into the list that is there"
done
printf '[skills]\nconfig = [{path = "%s", enabled = false}]\n' "$file" > "$h/.codex/config.toml"
r show pdf | grep -q '^Codex: off' || fail "a row written as a table in a list turns the skill off too"
r set pdf auto >/dev/null || fail "set auto should work on a row written in a list"
toml "$h/.codex/config.toml" 'd == {"skills": {"config": []}}' || fail "set auto should take the row out of the list"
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

# Redo is judged from the folder the change was made in: a repo's copy does not count as another one of the last global skill. A repo's change can be undone and made again from anywhere.
new_home repohides; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; skill work/.agents/skills/pdf pdf; mkdir -p "$h/work/.git"
r remove .codex/skills/pdf >/dev/null || fail "remove of a second copy should work"
r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
rin work redo > "$h/out.txt" && fail "redo from a repo must not take the last global copy, though the repo has one"
grep -q 'the only pdf there is' "$h/out.txt" && [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "the refused redo must say that it is the only one, and leave it"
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
grep -q 'could not be fully reversed' "$h/out.txt" && grep -q 'skills/pdf/SKILL.md' "$h/out.txt" || fail "what an unfinished change left must be said though the command failed"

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
echo "ok: what the fourth review found stays fixed: off under every name of a skill and for every agent on this Mac, Codex rows in every spelling, names with escapes, a repo's border on undo and redo, redo of remove from a repo, redo taking back only its own edits, redo against the wants file, unreadable files and unfinished changes reported, and history closed at every start"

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
rin work remove .codex/skills/pdf >/dev/null || fail "remove of a second copy in a repo should work"
rmdir "$h/work/.codex/skills"; ln -s "$h/.codex/skills" "$h/work/.codex/skills"
r undo >/dev/null && fail "undo of a repo's remove through a link to the global folder must be refused"
[ ! -e "$h/.codex/skills/pdf" ] || fail "undo of a repo's remove must not put a skill into the global folder"
rm "$h/work/.codex/skills"; mkdir "$h/work/.codex/skills"
r undo >/dev/null && [ -f "$h/work/.codex/skills/pdf/SKILL.md" ] || fail "undo should put the copy back once the folder is the repo's own again"

# An undo that a stopped run left unfinished is not sent back over a skill moved since: the last copy stays,
# and the undo stays open.
new_home lastundo; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null; r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"
id="$(ls "$(c)")"; unfinish "$id" .undoing
r set missing ask >/dev/null 2>&1 || true
[ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "settling an unfinished undo must not take the last copy"
[ -d "$(c)/${id%.undone}.undoing" ] || fail "an unfinished undo stays open while the disk is not as it was before it"

# A redo that stopped before its first edit made nothing: a wish written by hand since is not taken away.
new_home crashredo; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; id="$(ls "$(c)")"
python3 -c 'import sys, re, hashlib
flips, seen = re.search(r"\"flips\":(.*),\"seen\":(\[.*?\])", open(sys.argv[1]).read(), re.S).groups(); said = ("2 Turn.Redo x %s %s []" % (seen, flips)).encode()
open(sys.argv[2], "w").write("{\"n\":2,\"turn\":\"Redo\",\"when\":\"x\",\"flips\":%s,\"seen\":%s,\"sum\":{\"File\":{\"hash\":\"%s\"}},\"back\":[]}" % (flips, seen, hashlib.sha1(b"blob %d\0" % len(said) + said).hexdigest()))' "$(c)/$id/turn.0.kept" "$(c)/$id/turn.2"
mv "$(c)/$id" "$(c)/${id%.undone}.redoing"; printf 'form = 1\n[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r set missing ask >/dev/null 2>&1 || true
toml "$h/.agents/wants.toml" 'd == {"form": 1, "skills": {"pdf": "ask"}}' || fail "settling a redo that made nothing must leave a wish written by hand"
[ -d "$(c)/${id%.undone}.redoing" ] || fail "a stopped redo stays open while the spot is not as its record says"
rm "$h/.agents/wants.toml"; r set missing ask >/dev/null 2>&1 || true
[ -d "$(c)/$id" ] || fail "a redo that made nothing is there to redo again once the spot is as it was"
# And undo takes back what the redo made, not the wish the person wrote before it.
new_home handundo; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; printf 'form = 1\n[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"
r redo >/dev/null || fail "redo beside a wish written by hand should work"
r undo >/dev/null || fail "undo after that redo should work"
toml "$h/.agents/wants.toml" 'd == {"form": 1, "skills": {"pdf": "ask"}}' || fail "undo must leave the wish the person wrote by hand"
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
# Redo builds on no wants file it cannot read, and on no settings of an agent the change is about. Those of another agent do not stop it.
new_home redoblind; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf; mkdir -p "$h/.codex"
r set pdf off --agent codex >/dev/null; r undo >/dev/null; cp "$h/.codex/config.toml" "$h/was" 2>/dev/null || true
printf 'bad syntax!\n' > "$h/.codex/config.toml"
r redo | grep -q 'config.toml cannot be read' || fail "redo over Codex settings it cannot read must be refused"
rm "$h/.codex/config.toml"; [ ! -e "$h/was" ] || cp "$h/was" "$h/.codex/config.toml"; r set pdf off --agent claude >/dev/null; r undo >/dev/null
printf 'bad syntax!\n' > "$h/.codex/config.toml"
r redo >/dev/null && grep -q pdf "$h/.claude/settings.json" && r undo >/dev/null || fail "redo of a change to Claude Code's settings must not be stopped by those of Codex"
printf '' > "$h/.codex/config.toml"; printf 'bad syntax!\n' > "$h/.agents/wants.toml"
r redo | grep -q 'is not TOML this program can read' || fail "redo over a wants file it cannot read must be refused"
[ ! -e "$h/.claude/settings.json" ] || ! grep -q pdf "$h/.claude/settings.json" || fail "a refused redo must change nothing"
printf '' > "$h/.agents/wants.toml"

# An unfinished change whose turn record is gone or names an edit it does not have is reported and left
# open, and its files are not built on.
new_home noturn; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; mv "$(c)/$id.making/turn.0" "$h/turn.was"
for record in '' '[100]' '{"n":0,"turn":"Make","flips":[{"edit":100}]}'; do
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
echo "ok: what the fifth review found stays fixed: a Codex row with its own list, rows that say too little, a repo's remove through a link, an unfinished undo and redo, wishes written by hand, another skill's file behind a link, redo against the wants file and unreadable settings, turn records gone or wrong, history closed without following links, and names written twice"

# What the sixth review found.
# Another skill now stands in the folder: redo is not made for it.
new_home occupant; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes
r set pdf ask >/dev/null; r undo >/dev/null; mv "$h/.agents/skills/pdf" "$h/gone"; mv "$h/.agents/skills/notes" "$h/.agents/skills/pdf"
r redo >/dev/null && fail "redo into a folder that now holds another skill must be refused"
grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" && fail "redo must not edit the skill that took the folder"
[ ! -e "$h/.agents/wants.toml" ] || ! grep -q pdf "$h/.agents/wants.toml" || fail "a refused redo must leave no wish"
# A repo's path that was a link to the global folder from the start is not the repo's to move.
new_home prelink; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; mkdir -p "$h/work/.git" "$h/work/.codex"; ln -s "$h/.codex/skills" "$h/work/.codex/skills"
rin work remove .codex/skills/pdf > "$h/out.txt" && fail "remove through a repo's link to the global folder must be refused"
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
r set pdf ask >/dev/null; r undo >/dev/null; printf 'form = 1\n[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"; r redo >/dev/null || fail "redo beside a wish written by hand should work"
id="$(ls "$(c)")"; cp "$(c)/$id/turn.2.kept" "$h/turn.was"; printf 'x' > "$h/x"
for how in gone damaged; do
  [ "$how" = gone ] && mv "$(c)/$id/turn.2.kept" "$h/aside" || { rm -f "$(c)/$id/turn.2.kept"; cp "$h/x" "$(c)/$id/turn.2.kept"; }
  r undo >/dev/null && fail "undo of a change whose last record is $how must be refused"
  toml "$h/.agents/wants.toml" 'd == {"form": 1, "skills": {"pdf": "ask"}}' && grep -q 'disable-model-invocation' "$h/.agents/skills/pdf/SKILL.md" || fail "a refused undo must change nothing"
  [ "$how" = gone ] && mv "$h/aside" "$(c)/$id/turn.2.kept" || :
done
rm -f "$(c)/$id/turn.2.kept"; cp "$h/turn.was" "$(c)/$id/turn.2.kept"; r undo >/dev/null || fail "with its record back, undo should work"
toml "$h/.agents/wants.toml" 'd == {"form": 1, "skills": {"pdf": "ask"}}' || fail "undo must leave the wish written by hand"
# A change that could not be taken back whole is not called taken back, and holds its files under every
# spelling of their path.
new_home halfback; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; printf '[skills]\npdf = "off"\n' > "$h/.agents/wants.toml"
r undo >/dev/null 2>&1 || true
r history | grep -q '(not finished)' && [ -d "$(c)/$id.making" ] || fail "a change with a file left is not finished, and not called taken back"
ln -s "$h" "$home/alias-halfback"
( cd "$home/alias-halfback" && HOME="$home/alias-halfback" "$bin" set pdf auto 2>&1 ) | grep -q 'another change did not finish' || fail "an open change holds its files also when the home folder is reached through a link"

# A file the change made, made private since, comes back private when the change is made again.
# No agent is on this Mac yet, so all count, and the change makes the folder of Codex.
new_home keepmode; rm -rf "$h"; mkdir "$h"; skill .agents/skills/pdf pdf
r set pdf off --agent codex >/dev/null; chmod 600 "$h/.codex/config.toml" "$h/.agents/wants.toml"
r undo >/dev/null; [ ! -e "$h/.codex/config.toml" ] || fail "undo takes the file the change made away"
r redo >/dev/null || fail "redo should work"
[ "$(stat -f %Lp "$h/.codex/config.toml")$(stat -f %Lp "$h/.agents/wants.toml")" = 600600 ] || fail "redo must bring the files back with the bits they had"
# A file somebody else made in between is not this turn's to take away.
r undo >/dev/null; [ ! -e "$h/.codex" ] || fail "undo takes the folder away that the change made for its file"
mkdir "$h/.codex"; printf 'model = "x"\n' > "$h/.codex/config.toml"; r redo >/dev/null || fail "redo into a file made since should work"
printf '[[skills.config]]\npath = "%s"\nenabled = false\n' "$h/.agents/skills/pdf/SKILL.md" > "$h/.codex/config.toml"; r undo >/dev/null || fail "undo should work"
[ -e "$h/.codex/config.toml" ] || fail "undo must not take away a file that was there before the redo"

# A wish with a field this program cannot read is not rewritten: the command is refused and the line stays.
new_home badfield; skill .agents/skills/pdf pdf; skill .claude/skills/pdf pdf
printf '[skills]\npdf = { all = "ask", codex = "of" }\n' > "$h/.agents/wants.toml"; cp "$h/.agents/wants.toml" "$h/was.toml"
r set pdf off --agent claude > "$h/out.txt" && fail "set over a wish with a field it cannot read must be refused"
grep -q 'has a line this program cannot read' "$h/out.txt" && cmp -s "$h/.agents/wants.toml" "$h/was.toml" || fail "the answer must name the line, and the wants file stay byte for byte"
echo "ok: what the sixth review found stays fixed: another skill in the folder, links that were there from the start, a settings link that moved, records gone or damaged, a change left half taken back, files kept private and in place, and a wish with a bad field"

# What the seventh review found.
asks() { grep -q 'disable-model-invocation' "$1"; }
# What a change's folder saved beside its records.
saved() { find "$1" -mindepth 1 -type f ! -name change.json ! -name 'turn.*' ! -name 'at.*'; }
# The link an agent reaches the skill by leads to a new version now: undo takes the settings and the lines in the old version back, and leaves the new one alone.
new_home linkmoved; skill src/v1/pdf pdf; skill src/v2/pdf pdf; mkdir -p "$h/.claude/skills" "$h/.codex/skills"; ln -s "$h/src/v1/pdf" "$h/.claude/skills/pdf"; ln -s "$h/src/v1/pdf" "$h/.codex/skills/pdf"
r set pdf off >/dev/null || fail "set off through links to the skill's folder should work"
for d in claude codex; do rm "$h/.$d/skills/pdf"; ln -s "$h/src/v2/pdf" "$h/.$d/skills/pdf"; done
was="$(cat "$h/src/v2/pdf/SKILL.md")"; r undo >/dev/null || fail "undo should work after the skill's links lead to a new version"
r show pdf | grep '^Claude Code\|^Codex' | grep -qv 'on its own' && fail "after that undo the new version must be on"
! asks "$h/src/v1/pdf/SKILL.md" && [ "$(cat "$h/src/v2/pdf/SKILL.md")" = "$was" ] || fail "that undo must clear the old version's header and not write the new one"
# A link to the skill that is gone, not moved, is in nobody's way: undo works, also after a stopped set.
for gone in link folder repo stopped; do
  new_home "gone$gone"; skill .agents/skills/pdf pdf; mkdir -p "$h/.claude/skills" "$h/work/.git" "$h/work/.agents"
  ln -s "$h/.agents/skills/pdf" "$h/.claude/skills/pdf"; ln -s "$h/.agents/skills" "$h/work/.agents/skills"
  rin work set pdf ask >/dev/null || fail "set ask through links should work"
  case "$gone" in link) rm "$h/.claude/skills/pdf";; folder) rm -rf "$h/.claude";; repo) rm -rf "$h/work";; stopped) unfinish "$(ls "$(c)")" .making; rm "$h/.claude/skills/pdf";; esac
  if [ "$gone" = stopped ]; then r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(taken back)' || fail "a stopped set is taken back after a link to the skill was removed"
  else r undo >/dev/null || fail "undo should work after a link to the skill was removed ($gone)"; fi
  asks "$h/.agents/skills/pdf/SKILL.md" && fail "the setting should be taken back after a link was removed ($gone)"
done
# So is a link left dead because a link further along its chain was removed, and a path whose folder a
# plain file replaced, and a link in the chain that leads to a new version.
for chain in dead stopped file midfile midstopped moved; do
  new_home "chain$chain"; skill .agents/skills/pdf pdf; skill v2/pdf pdf; mkdir -p "$h/.codex/skills" "$h/.claude/skills"
  ln -s "$h/.agents/skills/pdf" "$h/.codex/skills/pdf"; ln -s "$h/.codex/skills/pdf" "$h/.claude/skills/pdf"
  r set pdf ask >/dev/null || fail "set ask through a chain of links should work"
  case "$chain" in dead) rm "$h/.codex/skills/pdf";; stopped) unfinish "$(ls "$(c)")" .making; rm "$h/.codex/skills/pdf";; file) rm -rf "$h/.claude/skills"; printf 'x\n' > "$h/.claude/skills";; midfile) rm -rf "$h/.codex/skills"; printf 'x\n' > "$h/.codex/skills";; midstopped) unfinish "$(ls "$(c)")" .making; rm -rf "$h/.codex/skills"; printf 'x\n' > "$h/.codex/skills";; moved) rm "$h/.codex/skills/pdf"; ln -s "$h/v2/pdf" "$h/.codex/skills/pdf";; esac
  if [ "$chain" = stopped ] || [ "$chain" = midstopped ]; then r set missing ask >/dev/null 2>&1 || true; else r undo >/dev/null 2>&1 || true; fi
  asks "$h/.agents/skills/pdf/SKILL.md" && fail "the setting should be taken back whatever a path to the skill leads to now ($chain)"
done
# An off setting named the skill by a path of its own, absolute or relative. Once that path leads to another
# skill, or to nothing, where another skill may be put later, taking the setting out is not undone: a finished
# undo is refused, and a stopped set and a stopped undo stay open. The other skill stays on. For pi it is a path pi walks: it follows no link for this.
for agent in codex pi; do for spelled in whole relative; do for to in notes nothing; do for how in undo stoppedset stoppedundo; do
  new_home "named$agent$spelled$to$how"; a="$h/alias"; [ "$agent" != pi ] || a="$h/.pi/agent/skills"; skill .agents/skills/pdf pdf; skill store/notes notes; mkdir -p "$a" "$h/.codex" "$h/.pi/agent"; ln -s "$h/.agents/skills/pdf" "$a/pdf"
  if [ "$spelled" = whole ]; then path="$a/pdf"; else path="${a##*/}/pdf"; fi
  if [ "$agent" = codex ]; then file="$h/.codex/config.toml"; printf '[[skills.config]]\npath = "%s/SKILL.md"\nenabled = false\n' "$path" > "$file"; else file="$h/.pi/agent/settings.json"; printf '{"skills": ["-%s"]}' "$path" > "$file"; fi
  r set pdf auto >/dev/null || fail "set auto should take out an off setting that names the skill by a path"
  grep -q "${a##*/}/pdf" "$file" && fail "set auto should take the setting out ($agent, $spelled)"
  case "$how" in stoppedset) unfinish "$(ls "$(c)")" .making;;
    # An undo stopped before it exchanged a file: the wants file (0.0) and the settings file (1.0) are traded back.
    stoppedundo) r undo >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .undoing; kept="$(c)/${id%.undone}.undoing"; mv "$file" "$h/t"; mv "$kept/1.0" "$file"; mv "$h/t" "$kept/1.0"; mv "$kept/0.0" "$h/.agents/wants.toml";; esac
  rm "$a/pdf"; if [ "$to" = notes ]; then ln -s "$h/store/notes" "$a/pdf"; else ln -s "$h/nowhere" "$a/pdf"; fi
  if [ "$how" = undo ]; then r undo >/dev/null && fail "undo must be refused once a setting's path no longer leads to the skill"; else r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped turn stays open once a setting's path no longer leads to the skill"; fi
  grep -q "${a##*/}/pdf" "$file" && fail "a setting whose path no longer leads to the skill must not be put back ($agent, $spelled, $to, $how)"
  rm "$a/pdf"; ln -s "$h/store/notes" "$a/pdf"; ln -s "$a/pdf" "$h/.agents/skills/notes"
  r show notes | grep -q '^Codex: on its own' && r show notes | grep -q '^pi: on its own' || fail "another skill at that path must be on ($agent, $spelled, $to, $how)"
done; done; done; done
# A repo's path that leads to the global folder is not the repo's to move, however the path is spelled.
for spelling in '~/./work/.codex/skills/pdf' 'HOME//work/.codex/skills/pdf' 'HOME/alias/work/.codex/skills/pdf' '.codex/skills/../skills/pdf' '~/Work/.codex/skills/pdf' 'HOME/repo/.codex/skills/pdf' 'HOME/shortcut/skills/pdf' 'HOME/straight/pdf' 'HOME/a12/pdf'; do
  new_home spelled; rm -rf "$h"; mkdir -p "$h"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; mkdir -p "$h/work/.git" "$h/work/.codex"
  ln -s "$h/.codex/skills" "$h/work/.codex/skills"; ln -s "$h" "$h/alias"; ln -s "$h/work" "$h/repo"; ln -s "$h/work/.codex" "$h/shortcut"; ln -s "$h/work/.codex/skills" "$h/straight"
  to="$h/work/.codex/skills"; for n in 1 2 3 4 5 6 7 8 9 10 11 12; do ln -s "$to" "$h/a$n"; to="$h/a$n"; done
  [ "$spelling" != '~/Work/.codex/skills/pdf' ] || [ -e "$h/Work" ] || continue
  rin work remove "$(printf %s "$spelling" | sed "s|HOME|$h|")" > "$h/out.txt" && fail "remove $spelling through the repo's link must be refused"
  grep -q 'leads out of this repo' "$h/out.txt" && [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "remove $spelling must leave the global skill and say why"
done
# Also when the global name the repo's link leads to is itself a link back into the repo.
new_home linkedback; skill .agents/skills/pdf pdf; skill work/vendor/pdf pdf; mkdir -p "$h/work/.git" "$h/work/.codex" "$h/.codex/skills"
ln -s "$h/work/vendor/pdf" "$h/.codex/skills/pdf"; ln -s "$h/.codex/skills" "$h/work/.codex/skills"
rin work remove .codex/skills/pdf >/dev/null && fail "remove of a global link through the repo's link must be refused, wherever that link points"
[ -L "$h/.codex/skills/pdf" ] || fail "the global link must stay"
new_home spelledown; skill work/.agents/skills/pdf pdf; skill work/.codex/skills/pdf pdf; mkdir -p "$h/work/.git"
rin work remove '~/./work/.codex/skills/pdf' >/dev/null && [ ! -e "$h/work/.codex/skills/pdf" ] || fail "the repo's own second copy goes aside under any spelling"
# A skill's Codex file that is a link to the file of a skill nested inside it is not this skill's to write.
new_home nestedpolicy; skill .agents/skills/pdf pdf; skill .agents/skills/pdf/child child; mkdir -p "$h/.agents/skills/pdf/agents" "$h/.agents/skills/pdf/child/agents"
printf 'policy:\n  allow_implicit_invocation: true\n' > "$h/.agents/skills/pdf/child/agents/openai.yaml"; ln -s ../child/agents/openai.yaml "$h/.agents/skills/pdf/agents/openai.yaml"
r set pdf ask >/dev/null && fail "set ask through a link to a nested skill's file must be refused"
policy_is "$h/.agents/skills/pdf/child/agents/openai.yaml" true && ! asks "$h/.agents/skills/pdf/SKILL.md" || fail "the nested skill's file must stay, and nothing else change"
printf '[skills]\npdf = "ask"\nchild = "auto"\n' > "$h/.agents/wants.toml"; r apply >/dev/null && fail "apply through that link must be refused"
policy_is "$h/.agents/skills/pdf/child/agents/openai.yaml" true || fail "apply must not write one skill's wish into the other's file"
# An undo stopped after it took the wish away, and the person wrote the wish again: settling leaves it.
new_home rewritten; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; cp "$h/.agents/wants.toml" "$h/wish.toml"; r undo >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .undoing
cp "$h/wish.toml" "$h/.agents/wants.toml"; r set missing ask >/dev/null 2>&1 || true
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" || fail "settling a stopped undo must leave a wish written again by hand"
r history | grep -q '(not finished)' || fail "a stopped undo is not closed while a spot is not as its record says"
# When the undo had found the wish gone and so exchanged nothing for it, the stopped undo is taken back
# whole: the change is in effect again, with the wish.
new_home undoquiet; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; cp "$h/.agents/wants.toml" "$h/wish.toml"; rm "$h/.agents/wants.toml"; r undo >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .undoing
cp "$h/wish.toml" "$h/.agents/wants.toml"; r set missing ask >/dev/null 2>&1 || true
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" && r history | grep -q '(in effect)' || fail "a stopped undo that found the wish gone is taken back, and the wish written again stays"
# The wants file was a link. After a stopped undo the person put the wish back as a plain file in its place.
new_home wantslink; skill .agents/skills/pdf pdf; mkdir -p "$h/dot"; printf '[skills]\nnotes = "auto"\n' > "$h/dot/wants.toml"; ln -s "$h/dot/wants.toml" "$h/.agents/wants.toml"
r set pdf ask >/dev/null || fail "set ask through a linked wants file should work"
cp "$h/dot/wants.toml" "$h/wish.toml"; r undo >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .undoing
rm "$h/.agents/wants.toml"; cp "$h/wish.toml" "$h/.agents/wants.toml"; r set missing ask >/dev/null 2>&1 || true
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" && r history | grep -q '(not finished)' || fail "an undo is not called done once the wants link was replaced by a file with the wish"
new_home undonamed; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; cp "$h/.agents/wants.toml" "$h/wish.toml"; r undo >/dev/null; id="$(ls "$(c)")"; mv "$(c)/$id" "$(c)/${id%.undone}.undoing"
cp "$h/wish.toml" "$h/.agents/wants.toml"; r set missing ask >/dev/null 2>&1 || true
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" && r history | grep -q '(taken back' || fail "an undo that ended before its folder was named is done, and a wish the person wrote since stays"
# Records taken out of a change's folder do not make undo take a wish the person wrote.
new_home cutrecords; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; cp "$h/.agents/wants.toml" "$h/wish.toml"; r undo >/dev/null; cp "$h/wish.toml" "$h/.agents/wants.toml"; r redo >/dev/null || fail "redo beside a wish written again should work"
id="$(ls "$(c)")"; rm "$(c)/$id/turn.1.kept" "$(c)/$id/turn.2.kept"; r undo >/dev/null 2>&1 || true
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" || fail "undo with records gone must leave a wish written by hand"
# The same with a wants file that was there before, and another line the person added: the first saved copy
# is still as it was, but a saved file no record names shows that records are gone.
new_home cutlater; skill .agents/skills/pdf pdf; printf '[skills]\n' > "$h/.agents/wants.toml"
r set pdf ask >/dev/null; printf 'notes = "off"\n' >> "$h/.agents/wants.toml"; cp "$h/.agents/wants.toml" "$h/wish.toml"; r undo >/dev/null; cp "$h/wish.toml" "$h/.agents/wants.toml"; r redo >/dev/null
id="$(ls "$(c)")"; rm "$(c)/$id/turn.1.kept" "$(c)/$id/turn.2.kept"; r undo > "$h/out.txt" && fail "undo with records gone must be refused"
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" && grep -q 'the records of its turns are missing or damaged' "$h/out.txt" || fail "undo with records gone must leave the wish and say why in words"
# The same when neither later turn touched the wants file, so no saved file shows it: the count of records does.
new_home cutquiet; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; cp "$h/.agents/wants.toml" "$h/wish.toml"; rm "$h/.agents/wants.toml"; r undo >/dev/null; cp "$h/wish.toml" "$h/.agents/wants.toml"; r redo >/dev/null
id="$(ls "$(c)")"; rm "$(c)/$id/turn.1.kept" "$(c)/$id/turn.2.kept"; r undo >/dev/null && fail "undo with the last records gone must be refused"
cmp -s "$h/.agents/wants.toml" "$h/wish.toml" || fail "that undo must leave the wish written by hand"
# An undo refused for one file can be done once that file is put right.
new_home retry; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; printf 'notes = "off"\n' >> "$h/.agents/wants.toml"; cp "$h/.agents/skills/pdf/SKILL.md" "$h/was.md"; sed -i '' 's/: true/: false/' "$h/.agents/skills/pdf/SKILL.md"
r undo >/dev/null && fail "undo beside a header someone changed must be refused"
cp "$h/was.md" "$h/.agents/skills/pdf/SKILL.md"; r undo >/dev/null || fail "undo should work once the header is as the change left it"
toml "$h/.agents/wants.toml" 'd == {"skills": {"notes": "off"}}' || fail "that undo takes the wish out and leaves the other"
# A saved copy that is the live file under a second name proves nothing: the stopped making stays open.
new_home secondname; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; ln "$h/.agents/wants.toml" "$(c)/$id.making/0.0"; r set missing ask >/dev/null 2>&1 || true
grep -q 'pdf = "ask"' "$h/.agents/wants.toml" && r history | grep -q '(not finished)' || fail "a making whose wish still stands is not called taken back"
# A file nobody may read, put where a stopped remove took a folder from, is not nothing: it is not moved.
new_home occupied; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; printf 'mine\n' > "$h/.codex/skills/pdf"; chmod 000 "$h/.codex/skills/pdf"
r set missing ask >/dev/null 2>&1 || true
[ -f "$h/.codex/skills/pdf" ] && r history | grep -q '(not finished)' || fail "settling must not move a file it cannot read out of the way"
new_home occupiedfolder; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null; mkdir "$h/.codex/skills/pdf"; printf 'mine\n' > "$h/.codex/skills/pdf/secret"; chmod 000 "$h/.codex/skills/pdf/secret"
r undo >/dev/null && fail "undo must be refused while a folder with a file it cannot read is in the way"
[ -f "$h/.codex/skills/pdf/secret" ] || fail "that folder must stay where it is"
new_home addedfile; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null; r undo >/dev/null; printf 'mine\n' > "$h/.codex/skills/pdf/secret"; chmod 000 "$h/.codex/skills/pdf/secret"
r redo >/dev/null && fail "redo of remove must be refused once the folder holds a file it cannot read"
[ -f "$h/.codex/skills/pdf/secret" ] || fail "that folder must stay too"
# A saved copy that was replaced is not the change's: the stopped making is not closed as taken back.
new_home wrongcopy; skill .agents/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; cp "$h/.agents/skills/pdf/SKILL.md" "$(c)/$id.making/1.0"
r set missing ask >/dev/null 2>&1 || true
[ -d "$(c)/$id.making" ] && asks "$h/.agents/skills/pdf/SKILL.md" && r history | grep -q '(not finished)' || fail "a making whose saved copy was replaced stays not finished"
# A stopped making whose saved files are gone cannot be taken back: it is not closed, and not called taken back.
new_home savedgone; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; mkdir "$h/aside"; saved "$(c)/$id.making" | while read -r f; do mv "$f" "$h/aside/"; done
r set missing ask > "$h/out.txt" 2>&1 || true
grep -q -- '--let-go$' "$h/out.txt" && asks "$h/.agents/skills/pdf/SKILL.md" && r history | grep -q '(not finished)' || fail "a making that cannot be taken back stays not finished, with the way out said"
# It holds the folder above each of its files, and the files below a folder it moved.
r remove .codex/skills/pdf > "$h/out.txt" && fail "remove of a folder must be refused while an unfinished change holds a file in it"
grep -q 'another change did not finish' "$h/out.txt" && [ -d "$h/.codex/skills/pdf" ] || fail "the folder must stay, and the answer say why"
new_home heldbelow; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r remove .codex/skills/pdf >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; skill .codex/skills/pdf pdf; cp "$h/.codex/skills/pdf/SKILL.md" "$h/was.md"
r set pdf ask > "$h/out.txt" && fail "a file must not be written while an unfinished change holds the folder above it"
grep -q 'another change did not finish' "$h/out.txt" && cmp -s "$h/.codex/skills/pdf/SKILL.md" "$h/was.md" || fail "the file below a held folder must stay"
# A whole stopped making is taken back, and called so.
new_home wholeback; skill .agents/skills/pdf pdf; cp "$h/.agents/skills/pdf/SKILL.md" "$h/was.md"
r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making; r set missing ask >/dev/null 2>&1 || true
cmp -s "$h/.agents/skills/pdf/SKILL.md" "$h/was.md" && [ ! -e "$h/.agents/wants.toml" ] && r history | grep -q '(taken back)' || fail "a whole stopped making is taken back"
# A file made private comes back private when the change is made again, also when its saved copy is gone,
# damaged, or opened to others.
for how in gone damaged opened; do
  new_home "mode$how"; skill .agents/skills/pdf pdf
  r set pdf off --agent codex >/dev/null; chmod 600 "$h/.codex/config.toml" "$h/.agents/wants.toml"; r undo >/dev/null; id="$(ls "$(c)")"
  saved "$(c)/$id" | while read -r f; do case "$how" in gone) mv "$f" "$h/";; damaged) chmod 644 "$f"; printf '# x\n' >> "$f";; opened) chmod 644 "$f";; esac; done
  r redo >/dev/null || fail "redo with the saved copy $how should work"
  [ "$(stat -f %Lp "$h/.codex/config.toml")$(stat -f %Lp "$h/.agents/wants.toml")" = 600600 ] || fail "redo with the saved copy $how must make the files private again"
done
# A wants file the person made private stays private through undo and redo, with or without the saved copies.
for how in kept gone; do
  new_home "private$how"; skill .agents/skills/pdf pdf; printf '[skills]\nnotes = "auto"\n' > "$h/.agents/wants.toml"
  r set pdf ask >/dev/null; chmod 600 "$h/.agents/wants.toml"; r undo >/dev/null || fail "undo of a file made private should work"
  [ "$(stat -f %Lp "$h/.agents/wants.toml")" = 600 ] || fail "undo must not bring back a file open to others in place of a private one"
  [ "$how" = kept ] || saved "$(c)/$(ls "$(c)")" | while read -r f; do rm "$f"; done
  r redo >/dev/null && [ "$(stat -f %Lp "$h/.agents/wants.toml")" = 600 ] || fail "redo with the saved copies $how must keep the file private"
done
new_home privatemade; skill .agents/skills/pdf pdf
( umask 077; r set pdf off --agent codex >/dev/null ); rm "$h/.codex/config.toml"; r undo >/dev/null; r redo >/dev/null
[ "$(stat -f %Lp "$h/.codex/config.toml")" = 600 ] || fail "redo must make a file private again that was made private and then taken away"
new_home privatelater; skill .agents/skills/pdf pdf; printf '[skills]\nnotes = "auto"\n' > "$h/.agents/wants.toml"
r set pdf ask >/dev/null; r undo >/dev/null; chmod 600 "$h/.agents/wants.toml"
r redo >/dev/null && [ "$(stat -f %Lp "$h/.agents/wants.toml")" = 600 ] || fail "redo must keep a file private that was made private after undo"
echo "ok: what the seventh review found stays fixed: a skill's link that leads to a new version, a repo's border under every spelling, a link to a nested skill's file, a wish written again by hand, a change that cannot be taken back, paths above and below a held one, records and saved copies that were changed, and private files whose saved copy is gone"

# What the review of 27 December found. A setting belongs to the skill it names: the real folder with a skill
# file of the same name, looked at from the folder the change was made in. Nothing is written once that differs.
setting() { if [ "$1" = codex ]; then file="$h/.codex/config.toml"; printf '[[skills.config]]\npath = "%s/SKILL.md"\nenabled = false\n' "$2" > "$file"; else file="$h/.pi/agent/settings.json"; printf '{"skills": ["-%s"]}' "$2" > "$file"; fi; }
notes_on() { r show notes | grep -q '^Codex: on its own' && r show notes | grep -q '^pi: on its own'; }
# A relative path in Codex's settings is read from the folder the change was made in, not the one undo runs in. pi reads one from its own folders.
for agent in codex; do for how in undo redo stopped; do
  new_home "otherfolder$agent$how"; skill .agents/skills/pdf pdf; skill store/notes notes; mkdir -p "$h/alias" "$h/other/alias" "$h/.codex" "$h/.pi/agent"
  ln -s "$h/.agents/skills/pdf" "$h/alias/pdf"; ln -s "$h/.agents/skills/pdf" "$h/other/alias/pdf"; setting "$agent" alias/pdf
  r set pdf auto >/dev/null || fail "set auto should take out an off setting with a relative path"
  case "$how" in redo) r undo >/dev/null || fail "undo while the path leads to the skill should work";; stopped) unfinish "$(ls "$(c)")" .making;; esac
  cp "$file" "$h/was"; rm "$h/alias/pdf"; ln -s "$h/store/notes" "$h/alias/pdf"; ln -s "$h/alias/pdf" "$h/.agents/skills/notes"
  if [ "$how" = stopped ]; then rin other set missing ask >/dev/null 2>&1 || true; rin other history | grep -q '(not finished)' || fail "a stopped set stays open when recovery runs in another folder ($agent)"
  else rin other "$how" >/dev/null && fail "$how from another folder must be refused once the path leads to another skill where the change was made ($agent)"; fi
  cmp -s "$file" "$h/was" || fail "$how from another folder must not write the setting ($agent)"
done; done
# A link that remove put aside goes back, and away again, only while it leads to the skill it led to.
for agent in codex pi; do for how in undo redo stopped; do
  new_home "awaylink$agent$how"; skill .agents/skills/pdf pdf; skill store/pdf pdf; skill store/notes notes; ln -s "$h/store/pdf" "$h/mid"
  if [ "$agent" = codex ]; then place="$h/.codex/skills"; else place="$h/.pi/agent/skills"; fi
  mkdir -p "$place"; ln -s "$h/mid" "$place/pdf"; setting "$agent" "$place/pdf"
  r remove "$place/pdf" >/dev/null || fail "remove of a second copy behind two links should work ($agent)"
  case "$how" in redo) r undo >/dev/null || fail "undo of remove should work while the link leads to the skill";; stopped) unfinish "$(ls "$(c)")" .making;; esac
  rm "$h/mid"; ln -s "$h/store/notes" "$h/mid"
  if [ "$how" = stopped ]; then r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped remove stays open once its link leads to another skill ($agent)"
  else r "$how" >/dev/null && fail "$how of remove must be refused once the link leads to another skill ($agent)"; fi
  if [ "$how" = redo ]; then [ -L "$place/pdf" ] || fail "redo of remove must leave the link ($agent)"; else [ -L "$place/pdf" ] && fail "a link that now leads to another skill must not be put back ($agent, $how)"; fi
done; done
# A dead link put aside stays aside once a skill stands where it pointed.
new_home awaydead; skill .agents/skills/pdf pdf; mkdir -p "$h/.codex/skills"; ln -s "$h/store/notes" "$h/.codex/skills/pdf"
r remove "$h/.codex/skills/pdf" >/dev/null || fail "remove of a dead link should work"
skill store/notes notes; r undo >/dev/null && fail "undo of remove must be refused once a skill stands where the dead link pointed"
[ -L "$h/.codex/skills/pdf" ] && fail "that dead link must stay aside"
# A turn whose record is marked ended is over, though its folder still has the turn's name. Once the setting's path leads to another skill, the next turn is refused and the setting stays.
for agent in codex pi; do for spelled in whole relative; do for how in set undo; do
  new_home "ended$agent$spelled$how"; a="$h/alias"; [ "$agent" != pi ] || a="$h/.pi/agent/skills"; skill .agents/skills/pdf pdf; skill store/notes notes; mkdir -p "$a" "$h/.codex" "$h/.pi/agent"; ln -s "$h/.agents/skills/pdf" "$a/pdf"
  if [ "$spelled" = whole ]; then setting "$agent" "$a/pdf"; else setting "$agent" "${a##*/}/pdf"; fi
  r set pdf auto >/dev/null || fail "set auto should take out an off setting that names the skill by a path"
  if [ "$how" = undo ]; then r undo >/dev/null || fail "undo should work"; id="$(ls "$(c)")"; mv "$(c)/$id" "$(c)/${id%.undone}.undoing"; else id="$(ls "$(c)")"; mv "$(c)/$id" "$(c)/$id.making"; fi
  rm "$a/pdf"; ln -s "$h/store/notes" "$a/pdf"
  cp "$file" "$h/was"; if [ "$how" = set ]; then next=undo; else next=redo; fi
  r "$next" >/dev/null && fail "$next must be refused once the setting's path leads to another skill ($agent, $spelled)"
  r history | grep -q '(not finished)' && fail "a turn that ended on the disk but not by name is over ($agent, $spelled, $how)"
  cmp -s "$file" "$h/was" || fail "a refused $next must leave the setting ($agent, $spelled)"
  rm "$a/pdf"; ln -s "$h/.agents/skills/pdf" "$a/pdf"; r "$next" >/dev/null || fail "$next must work once the path leads to the skill again ($agent, $spelled)"
done; done; done
echo "ok: what the review of 27 December found stays fixed: undo, redo and recovery from another folder, a link put aside that leads elsewhere, and a turn that ended on the disk but not by name"

# What the second review of 27 December found. Who gets a setting is asked of the look at the disk, from the
# folder the change was made in and from the one the command runs in, and the look reads every skill's name.
# A relative path that leads to the skill where the change was made, and to another skill where undo runs.
for agent in codex; do for how in undo redo stopped; do
  new_home "otherleads$agent$how"; skill .agents/skills/pdf pdf; skill store/notes notes; mkdir -p "$h/alias" "$h/other/alias" "$h/.codex" "$h/.pi/agent"
  ln -s "$h/.agents/skills/pdf" "$h/alias/pdf"; ln -s "$h/store/notes" "$h/other/alias/pdf"; setting "$agent" alias/pdf
  r set pdf auto >/dev/null || fail "set auto should take out an off setting with a relative path"
  case "$how" in redo) r undo >/dev/null || fail "undo where the path leads to the skill should work";; stopped) unfinish "$(ls "$(c)")" .making;; esac
  cp "$file" "$h/was"
  if [ "$how" = stopped ]; then rin other set missing ask >/dev/null 2>&1 || true; rin other history | grep -q '(not finished)' || fail "a stopped set stays open in a folder where its setting's path leads to another skill ($agent)"
  else rin other "$how" >/dev/null && fail "$how must be refused in a folder where the setting's path leads to another skill ($agent)"; fi
  cmp -s "$file" "$h/was" || fail "$how in a folder where the path leads to another skill must not write the setting ($agent)"
done; done
# A header the look reads a name in, closed by a marker with a comment, is read the same by undo.
for agent in codex pi; do for how in undo stopped; do
  new_home "header$agent$how"; mkdir -p "$h/.agents/skills/pdf"; printf -- '---\ndescription: About PDF.\n---\n' > "$h/.agents/skills/pdf/SKILL.md"
  r set pdf off --agent "$agent" >/dev/null || fail "set off for a skill without a name in its header should work"
  if [ "$agent" = codex ]; then file="$h/.codex/config.toml"; else file="$h/.pi/agent/settings.json"; fi
  r set pdf auto >/dev/null || fail "set auto for a skill without a name in its header should work"
  [ "$how" = undo ] || unfinish "$(ls "$(c)" | tail -1)" .making
  cp "$file" "$h/was"; printf -- '---\nname: notes\ndescription: About notes.\n--- # end\n' > "$h/.agents/skills/pdf/SKILL.md"
  if [ "$how" = undo ]; then r undo >/dev/null && fail "undo must be refused once the look reads another name in the header ($agent)"; else r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped set stays open once the look reads another name in the header ($agent)"; fi
  cmp -s "$file" "$h/was" || fail "an off setting must not come back for a skill of another name ($agent, $how)"
  # Codex itself refuses a header that ends in such a line, and pi loads it: see the table in docs/architecture.md.
  r show notes | grep -q '^pi: on its own' && r show notes | grep -q '^Codex: broken' || fail "the skill of the new name must be on for pi, and Codex must be said to refuse it ($agent, $how)"
done; done
# A copy that holds a link goes back only while the link leads to a skill of the same name.
for agent in codex pi; do
  new_home "awayholdslink$agent"; skill .agents/skills/pdf pdf; skill store/pdf pdf; skill store/notes notes; ln -s "$h/store/pdf/SKILL.md" "$h/mid.md"
  if [ "$agent" = codex ]; then place="$h/.codex/skills"; else place="$h/.pi/agent/skills"; fi
  mkdir -p "$place/pdf"; ln -s "$h/mid.md" "$place/pdf/SKILL.md"
  r remove "$place/pdf" >/dev/null && [ ! -e "$place/pdf" ] || fail "remove of a second copy whose skill file is a link should work ($agent)"
  rm "$h/mid.md"; ln -s "$h/store/notes/SKILL.md" "$h/mid.md"
  r undo > "$h/out.txt" && fail "undo of remove must be refused once the link inside the copy leads to another skill ($agent)"
  grep -q 'something else changed' "$h/out.txt" && [ ! -e "$place/pdf" ] || fail "that copy must stay aside, and undo must say why ($agent)"
done
# A setting that goes by a name is not put back, or taken out again, once the agent calls another skill by it.
for how in undo redo stopped; do
  new_home "inherits$how"; skill .agents/skills/pdf pdf
  r set pdf off --agent opencode >/dev/null && r set pdf auto >/dev/null || fail "set off and auto for OpenCode should work"
  case "$how" in redo) r undo >/dev/null || fail "undo should work";; stopped) unfinish "$(ls "$(c)" | tail -1)" .making;; esac
  skill .config/opencode/skills/pdf notes; cp "$h/.config/opencode/opencode.json" "$h/was"
  if [ "$how" = stopped ]; then r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped set stays open once another skill goes by the setting's name"
  else r "$how" >/dev/null && fail "$how must be refused once another skill goes by the setting's name"; fi
  cmp -s "$h/.config/opencode/opencode.json" "$h/was" || fail "$how must not write a setting that another skill would get"
done
# Two copies that shared the name when the setting was made still share it: undo works.
new_home sharedname; skill .agents/skills/pdf pdf; skill .config/opencode/skills/pdf pdf
r set pdf off --agent opencode >/dev/null && r undo >/dev/null || fail "undo should work while the same copies share the setting's name"
# A change made in a repo is settled by a command run anywhere: the look is also from the repo. The names are
# ones no folder above the case's home holds, because the look also reads the folders above a repo.
for how in recovered undo; do
  new_home "repoheir$how"; skill .agents/skills/scan scan; mkdir -p "$h/work/.git"
  rin work set scan off --agent opencode >/dev/null && rin work set scan auto >/dev/null || fail "set off and auto for OpenCode from a repo should work"
  [ "$how" = undo ] || unfinish "$(ls "$(c)" | tail -1)" .making
  skill work/.opencode/skills/scan memo; cp "$h/.config/opencode/opencode.json" "$h/was"
  if [ "$how" = undo ]; then r undo >/dev/null && fail "undo from home must be refused once the repo has another skill by the setting's name"
  else r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a set stopped in a repo stays open, from home too, once the repo has another skill by the setting's name"; fi
  cmp -s "$h/.config/opencode/opencode.json" "$h/was" || fail "$how from home must not write a setting a repo's skill would get"
  rin work show memo | grep -q '^OpenCode: on its own' || fail "the repo's skill must be on ($how)"
done
# Two skills that OpenCode knows by one folder name cannot be told apart in its settings, also while one hides the other: nothing is written.
new_home twins; skill .agents/skills/pdf other; skill .config/opencode/skills/pdf pdf
r set pdf off > "$h/out.txt" && fail "off must be refused where an agent's setting would be about another skill too"
grep -q 'know two skills as pdf: pdf, .* and other' "$h/out.txt" && [ ! -e "$h/.config/opencode/opencode.json" ] && [ ! -e "$h/.agents/wants.toml" ] || fail "the refusal must name both skills, and nothing may be written"
# A folder of skills the look cannot read may hold a skill of any name: nothing is written past it.
for how in undo redo stopped; do for bits in 111 000; do
  new_home "unreadrepo$how$bits"; skill .agents/skills/scan scan; mkdir -p "$h/work/.git"
  rin work set scan off --agent opencode >/dev/null && rin work set scan auto >/dev/null || fail "set off and auto for OpenCode from a repo should work"
  case "$how" in redo) rin work undo >/dev/null || fail "undo in the repo should work";; stopped) unfinish "$(ls "$(c)" | tail -1)" .making;; esac
  skill work/.opencode/skills/scan memo; cp "$h/.config/opencode/opencode.json" "$h/was"; chmod "$bits" "$h/work/.opencode/skills"
  if [ "$how" = stopped ]; then r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || { chmod 755 "$h/work/.opencode/skills"; fail "a stopped set stays open while a folder of skills cannot be read ($bits)"; }
  else r "$how" > "$h/out.txt" && { chmod 755 "$h/work/.opencode/skills"; fail "$how must be refused while a folder of skills cannot be read ($bits)"; }; fi
  chmod 755 "$h/work/.opencode/skills"
  [ "$how" = stopped ] || grep -q 'cannot be read' "$h/out.txt" || fail "$how must say which folder cannot be read ($bits)"
  cmp -s "$h/.config/opencode/opencode.json" "$h/was" || fail "$how must not write a setting while a folder of skills cannot be read ($bits)"
done; done
echo "ok: what the second review of 27 December found stays fixed: a relative path that leads elsewhere where undo runs, a header only the look read a name in, a copy that holds a link, a setting by name that another skill would get, also in a repo, behind another one of the same folder name or behind a folder that cannot be read"

# What the third review of 27 December found. One rule holds every write: it is made only when two whole looks at
# the disk, as it is and as the write would leave it, from the home folder, the change's folder and this one,
# with nothing unread, differ only in the skills the change was made for. The program takes those looks itself.
snap() { cat "$h/.config/opencode/opencode.json" "$h/.codex/config.toml" "$h/.pi/agent/settings.json" 2>/dev/null || true; }
# A folder above a repo's skills that cannot be read, or a link from them into one, may hide a skill of any name.
for agent in opencode codex pi; do for how in undo redo stopped; do for kind in above linkinto; do
  new_home "unreadabove$agent$how$kind"; skill .agents/skills/scan scan; mkdir -p "$h/work/.git"
  rin work set scan off --agent "$agent" >/dev/null && rin work set scan auto >/dev/null || fail "set off and auto from a repo should work ($agent)"
  case "$how" in redo) rin work undo >/dev/null || fail "undo in the repo should work ($agent)";; stopped) unfinish "$(ls "$(c)" | tail -1)" .making;; esac
  if [ "$kind" = above ]; then skill "work/.$agent/skills/scan" memo; lock="$h/work/.$agent"
  else skill work/vault/in/scan memo; mkdir -p "$h/work/.$agent/skills"; ln -s "$h/work/vault/in/scan" "$h/work/.$agent/skills/scan"; lock="$h/work/vault"; fi
  snap > "$h/was"; chmod 000 "$lock"
  if [ "$how" = stopped ]; then r set missing ask > "$h/out.txt" 2>&1 || true; r history | grep -q '(not finished)' || { chmod 755 "$lock"; fail "a stopped set stays open while a folder above a skill cannot be read ($agent, $kind)"; }
  else r "$how" > "$h/out.txt" && { chmod 755 "$lock"; fail "$how must be refused while a folder above a skill cannot be read ($agent, $kind)"; }; fi
  chmod 755 "$lock"
  grep -q 'cannot be read' "$h/out.txt" || fail "$how must say what cannot be read ($agent, $kind)"
  grep -q 'something else changed' "$h/out.txt" && fail "a folder that cannot be read is not something that changed ($agent, $how, $kind)"
  snap | cmp -s - "$h/was" || fail "$how must not write a setting while a folder above a skill cannot be read ($agent, $kind)"
done; done; done
# A repo's link to the global skill hides, from the repo, the other skill that gets a global setting at home.
for how in undo redo stopped; do
  new_home "repohides$how"; skill .agents/skills/scan scan; mkdir -p "$h/work/.git" "$h/work/.opencode/skills"
  rin work set scan off --agent opencode >/dev/null && rin work set scan auto >/dev/null || fail "set off and auto for OpenCode from a repo should work"
  case "$how" in redo) rin work undo >/dev/null || fail "undo in the repo should work";; stopped) unfinish "$(ls "$(c)" | tail -1)" .making;; esac
  ln -s "$h/.agents/skills/scan" "$h/work/.opencode/skills/scan"; skill .config/opencode/skills/scan memo; snap > "$h/was"
  if [ "$how" = stopped ]; then rin work set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped set stays open once another skill gets its setting at home"
  else rin work "$how" >/dev/null && fail "$how in the repo must be refused once another skill gets the setting at home"; fi
  snap | cmp -s - "$h/was" || fail "$how must not write a global setting that another skill gets at home"
  [ "$how" = redo ] || r show memo | grep -q '^OpenCode: on its own' || fail "the skill at home must be on ($how)"
done
# A file of Codex's that another skill reads through a link is not written for one of the two.
for how in set undo redo; do
  new_home "sharedfile$how"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; file="$h/.agents/skills/pdf/agents/openai.yaml"
  mkdir -p "$h/.agents/skills/pdf/agents" "$h/.agents/skills/notes/agents"; printf 'policy:\n  allow_implicit_invocation: true\n' > "$file"
  case "$how" in undo) r set pdf ask >/dev/null || fail "set ask should work";; redo) r set pdf ask >/dev/null && r undo >/dev/null || fail "set ask and undo should work";; esac
  ln -s "$file" "$h/.agents/skills/notes/agents/openai.yaml"; cp "$file" "$h/was"; r show notes | grep '^Codex' > "$h/was.txt"
  if [ "$how" = set ]; then r set pdf ask > "$h/out.txt" && fail "set ask must be refused while another skill reads the same file"
  else r "$how" > "$h/out.txt" && fail "$how must be refused while another skill reads the same file"; fi
  grep -q 'would stand otherwise to notes' "$h/out.txt" || fail "$how must name the other skill that reads the file"
  cmp -s "$file" "$h/was" && r show notes | grep '^Codex' | cmp -s - "$h/was.txt" || fail "$how must leave the shared file and the other skill as they were"
done
# remove, and a file of Codex's beside another skill, are held to the same rule: nothing is written past what cannot be read.
new_home awayunread; skill .agents/skills/pdf pdf; ln -s nowhere "$h/.agents/skills/dead"; mkdir -p "$h/.codex/skills"; chmod 000 "$h/.codex/skills"
r remove .agents/skills/dead > "$h/out.txt" && { chmod 755 "$h/.codex/skills"; fail "remove must be refused while a folder of skills cannot be read"; }
chmod 755 "$h/.codex/skills"; grep -q 'cannot be read' "$h/out.txt" && [ -L "$h/.agents/skills/dead" ] || fail "remove must say what cannot be read, and leave the link"
new_home fileunread; skill .agents/skills/pdf pdf; r set pdf off --agent codex >/dev/null && r set pdf auto >/dev/null || fail "set off and auto for Codex should work"
skill .agents/skills/notes notes; mkdir -p "$h/.agents/skills/notes/agents"; file="$h/.agents/skills/notes/agents/openai.yaml"
printf 'policy:\n  allow_implicit_invocation: false\n' > "$file"; chmod 000 "$file"; snap > "$h/was"
r undo > "$h/out.txt" && { chmod 644 "$file"; fail "undo must be refused while a file of Codex's beside a skill cannot be read"; }
chmod 644 "$file"; grep -q 'cannot be read' "$h/out.txt" && snap | cmp -s - "$h/was" || fail "undo must say what cannot be read, and write nothing"
# What the fourth review of 27 December found.
# A link that spells a folder's name in other letters leads to the same file where the disk takes both spellings.
mkdir -p "$home/CaseProbe"
if [ -d "$home/caseprobe" ]; then for how in set undo redo stopped; do
  new_home "letters$how"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; file="$h/.agents/skills/pdf/agents/openai.yaml"
  mkdir -p "$h/.agents/skills/pdf/agents" "$h/.agents/skills/notes/agents"; printf 'policy:\n  allow_implicit_invocation: true\n' > "$file"
  case "$how" in undo) r set pdf ask >/dev/null || fail "set ask should work";; redo) r set pdf ask >/dev/null && r undo >/dev/null || fail "set ask and undo should work";;
    stopped) r set pdf ask >/dev/null || fail "set ask should work"; unfinish "$(ls "$(c)" | tail -1)" .making;; esac
  ln -s "$h/.agents/skills/PDF/agents/openai.yaml" "$h/.agents/skills/notes/agents/openai.yaml"; cp "$file" "$h/was"; r show notes | grep '^Codex' > "$h/was.txt"
  case "$how" in set) r set pdf ask >/dev/null && fail "set ask must be refused while another skill reads the same file under other letters";;
    stopped) r set missing ask >/dev/null 2>&1 || true; r history | grep -q '(not finished)' || fail "a stopped set stays open while another skill reads the same file under other letters";;
    *) r "$how" >/dev/null && fail "$how must be refused while another skill reads the same file under other letters";; esac
  cmp -s "$file" "$h/was" && r show notes | grep '^Codex' | cmp -s - "$h/was.txt" || fail "$how must leave the file and the other skill as they were, however the link spells the folder"
done; fi
# remove leaves every other skill as it stands: a skill that reads its Codex file through a link into the copy keeps the copy there.
new_home awayfile; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; skill .codex/skills/pdf pdf
mkdir -p "$h/.codex/skills/pdf/agents" "$h/.agents/skills/notes/agents"; printf 'policy:\n  allow_implicit_invocation: false\n' > "$h/.codex/skills/pdf/agents/openai.yaml"
ln -s "$h/.codex/skills/pdf/agents/openai.yaml" "$h/.agents/skills/notes/agents/openai.yaml"
r show notes | grep -q '^Codex: only when asked' || fail "notes should be only when asked through the linked file"
r remove .codex/skills/pdf > "$h/out.txt" && fail "remove must be refused when another skill would stand otherwise"
grep -q 'skills/notes/agents/openai.yaml, which leads to what would be moved' "$h/out.txt" && [ -d "$h/.codex/skills/pdf" ] || fail "remove must name the other skill's file, and leave the copy"
r show notes | grep -q '^Codex: only when asked' || fail "notes must stay only when asked"
# Every copy stands for itself: of three copies Codex has under one name, the one that reads its Codex file through a link into the copy
# that remove would move keeps that copy there, also when another copy of the name stands as it would then.
new_home awaysamename; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; for n in n1 n2 n3; do skill ".agents/skills/$n" notes; done
mkdir -p "$h/.codex/skills/pdf/agents" "$h/.agents/skills/n1/agents" "$h/.agents/skills/n2/agents"
printf 'policy:\n  allow_implicit_invocation: false\n' > "$h/.codex/skills/pdf/agents/openai.yaml"; cp "$h/.codex/skills/pdf/agents/openai.yaml" "$h/.agents/skills/n1/agents/openai.yaml"
ln -s "$h/.codex/skills/pdf/agents/openai.yaml" "$h/.agents/skills/n2/agents/openai.yaml"
r remove .codex/skills/pdf > "$h/out.txt" && fail "remove must be refused when one of several copies under a name would stand otherwise"
grep -q 'n2' "$h/out.txt" && [ -d "$h/.codex/skills/pdf" ] || fail "remove must name the copy that would stand otherwise, and leave the folder"
# A file an agent reads as its settings is held like a skill's own: a folder that an agent's global settings lead into is not put aside.
new_home awaysettings; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; mkdir -p "$h/.config/opencode" "$h/work/.git"; skill work/.opencode/skills/scan memo
printf '{"permission":{"skill":{"scan":"deny"}}}' > "$h/.codex/skills/pdf/opencode.json"; ln -s "$h/.codex/skills/pdf/opencode.json" "$h/.config/opencode/opencode.json"
( cd "$h/work" && HOME="$h" "$bin" show memo ) | grep -q '^OpenCode: off' || fail "the repo's skill should be off by the linked settings"
r remove .codex/skills/pdf > "$h/out.txt" && fail "remove must be refused when an agent's settings lead into the folder"
grep -q 'opencode.json' "$h/out.txt" && [ -d "$h/.codex/skills/pdf" ] || fail "remove must name the settings file, and leave the folder"
( cd "$h/work" && HOME="$h" "$bin" show memo ) | grep -q '^OpenCode: off' || fail "the repo's skill must stay off"

# What the nineteenth review of 27 December found.
# A path is followed as the disk follows it: `..` after a folder that would be gone leads nowhere, so settings read that way hold the folder.
new_home awaydots; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.config/opencode"
printf '{"permission":{"skill":{"notes":"deny"}}}' > "$h/.codex/skills/rules"; ln -s "$h/.codex/skills/pdf/../rules" "$h/.config/opencode/opencode.json"
r show notes | grep -q '^OpenCode: off' || fail "notes should be off by the settings read through the folder"
r remove .codex/skills/pdf > "$h/out.txt" && fail "remove must be refused when settings are read through the folder and back out of it"
[ -d "$h/.codex/skills/pdf" ] && r show notes | grep -q '^OpenCode: off' || fail "the folder must stay and notes must stay off"
# What comes back brings no skill that was not there: a dead link inside a copy put aside, that since leads to a new skill, keeps the copy aside.
for how in undo stopped; do
new_home "awaynew$how"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; ln -s "$h/store/notes" "$h/.codex/skills/pdf/extra"
r remove .codex/skills/pdf > /dev/null || fail "$how: remove of a second copy that holds a dead link should work"
skill store/notes surprise
if [ "$how" = undo ]; then r undo > "$h/out.txt" && fail "undo must be refused when the copy would bring a new skill"
else id="$(ls "$(c)")"; unfinish "$id" .making; r set missing ask > /dev/null 2>&1 || true; [ -d "$(c)/$id.making" ] || fail "the unfinished remove must stay open"; fi
! r show surprise 2>&1 | grep -q '^Codex: on its own' || fail "$how: Codex must not get the new skill"
[ ! -d "$h/.codex/skills/pdf" ] || fail "$how: the copy must stay aside"
done

# What the twentieth review of 27 December found. The engine no longer works out what the disk would be: it makes the exchanges, looks, and exchanges back.
deny() { printf '{"permission":{"skill":{"notes":"deny"}}}' > "$1"; }
notes_on() { r show notes | grep -q '^OpenCode: on its own' || fail "$1: notes must stay on for OpenCode"; }
# A folder the write makes for its file is part of the write: settings read through it and back out hold the write, and the folder goes back with the file.
for how in set apply redo stopped; do
  new_home "parent$how"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.config/opencode"; deny "$h/.agents/skills/pdf/rules"
  case "$how" in redo) r set pdf ask >/dev/null; r undo >/dev/null;; stopped) r set pdf ask >/dev/null; id="$(ls "$(c)")"; unfinish "$id" .making;; esac
  ln -s "$h/.agents/skills/pdf/agents/../rules" "$h/.config/opencode/opencode.json"
  case "$how" in
    set) r set pdf ask > "$h/out.txt" && fail "set must be refused when the folder it makes turns another skill off";;
    apply) printf '[skills]\npdf = "ask"\n' > "$h/.agents/wants.toml"; r apply > "$h/out.txt" && fail "apply must be refused when the folder it makes turns another skill off";;
    redo) r redo > "$h/out.txt" && fail "redo must be refused when the folder it makes turns another skill off";;
    # A set that stopped after its exchanges is taken back to the look its record keeps, though that turns notes on again.
    stopped) r set missing ask >/dev/null 2>&1 || true; [ -d "$(c)/$id.dropped" ] || fail "a stopped set is taken back to where its record says it began";;
  esac
  notes_on "parent$how"; [ ! -e "$h/.agents/skills/pdf/agents" ] || fail "parent$how: the folder made for the file must go back with it"
  rm "$h/.config/opencode/opencode.json"
done
# A skill file inside the copy that is a link out of it: when it was dead and since leads to a skill, the copy stays aside.
for how in undo stopped link; do
  new_home "manifest$how"; skill .agents/skills/pdf pdf; copy="$h/.codex/skills/pdf"
  if [ "$how" = link ]; then copy="$h/store/pdf"; mkdir -p "$h/.codex/skills"; ln -s "$copy" "$h/.codex/skills/pdf"; fi
  skill "${copy#"$h/"}" pdf; mkdir -p "$copy/a/extra"; ln -s "$h/out/SKILL.md" "$copy/a/extra/SKILL.md"
  r remove .codex/skills/pdf >/dev/null || fail "manifest$how: remove of a second copy that holds a dead link should work"
  id="$(ls "$(c)")"; skill out surprise
  if [ "$how" = stopped ]; then unfinish "$id" .making; r set missing ask >/dev/null 2>&1 || true; [ -d "$(c)/$id.making" ] || fail "the unfinished remove must stay open"
  else r undo > "$h/out.txt" && fail "manifest$how: undo must be refused when the copy would bring a new skill"; fi
  ! r show surprise 2>&1 | grep -q '^Codex: on its own' || fail "manifest$how: Codex must not get the new skill"
  [ ! -e "$h/.codex/skills/pdf" ] || fail "manifest$how: what was put aside must stay aside"
done
# A name is the name the disk takes it for: a path spelled with other spelled for the same name, where the disk takes both, is the same path.
nfc="$(printf 'caf\303\251')"; nfd="$(printf 'cafe\314\201')"; mkdir "$home/$nfc"
if [ -d "$home/$nfd" ]; then
  for how in remove undo stopped; do
    new_home "spelled$how"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; skill ".codex/skills/$nfc" pdf; mkdir -p "$h/.config/opencode"; deny "$h/.codex/skills/rules"
    [ "$how" = remove ] || r remove ".codex/skills/$nfc" >/dev/null || fail "spelled$how: remove of a second copy should work"
    ln -s "$h/.codex/skills/$nfd/../rules" "$h/.config/opencode/opencode.json"
    case "$how" in
      remove) r remove ".codex/skills/$nfc" > "$h/out.txt" && fail "remove must be refused when settings are read through the folder under its other spelling"
        r show notes | grep -q '^OpenCode: off' && [ -d "$h/.codex/skills/$nfc" ] || fail "spelledaway: the folder must stay and notes must stay off";;
      undo) r undo > "$h/out.txt" && fail "undo must be refused when settings are read through the folder under its other spelling"; notes_on spelledundo;;
      stopped) id="$(ls "$(c)")"; unfinish "$id" .making; r set missing ask >/dev/null 2>&1 || true; [ -d "$(c)/$id.making" ] || fail "the unfinished remove must stay open"; notes_on spelledstopped;;
    esac
    rm "$h/.config/opencode/opencode.json"
  done
fi
# A link that remove put aside goes back only to the skill it led to, also when the agent has the other skill's name already.
for agent in codex pi; do
  new_home "awayother$agent"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; skill store/pdf pdf; skill store/notes notes; ln -s "$h/store/pdf" "$h/mid"
  if [ "$agent" = codex ]; then place="$h/.codex/skills"; else place="$h/.pi/agent/skills"; fi
  mkdir -p "$place"; ln -s "$h/mid" "$place/pdf"
  r remove "$place/pdf" >/dev/null || fail "remove of a second copy behind two links should work ($agent)"
  rm "$h/mid"; ln -s "$h/store/notes" "$h/mid"
  r undo >/dev/null && fail "undo of remove must be refused once the link leads to another skill the agent has by name ($agent)"
  [ -L "$place/pdf" ] && fail "a link that now leads to another skill must stay aside ($agent)"
  # The copy that was put aside comes back as it was, also when it is then the only one.
  new_home "awaylast$agent"; skill .agents/skills/pdf pdf; skill "${place#"$home/case-awayother$agent/"}/pdf" pdf; place="$h/${place#"$home/case-awayother$agent/"}"
  r remove "$place/pdf" >/dev/null && [ ! -e "$place/pdf" ] || fail "remove of a second copy should work ($agent)"
  rm -r "$h/.agents/skills/pdf"; r undo >/dev/null && [ -f "$place/pdf/SKILL.md" ] || fail "undo of remove must give back the copy, also when no other is left ($agent)"
done
echo "ok: what the third review of 27 December found stays fixed: a folder above a skill that cannot be read, a link into one, a repo that hides the skill a global setting reaches at home, a file two skills read, remove past a folder that cannot be read, a file of Codex's that cannot be read, and what the answer says then; and what the fourth found: a link that spells a folder in other letters, remove that would change another skill, also one of several copies under a name, or an agent's settings, a put-aside link turned to a skill the agent already has, and the last copy coming back"

# The program's own TOML reader, held against Python's tomllib on 184 short files: it reads none that tomllib
# refuses, and finds the same keys under the same tables and rows.
new_home tomlcases; mkdir -p "$h/.agents"
python3 "$(dirname "$0")/toml_cases.py" "$h" "$bin" || fail "the TOML reader and tomllib disagree"
echo "ok: the TOML reader reads no file that tomllib refuses, and finds every key under the same table or row"

# What the twenty-first review of 27 December found. A turn that did not end is taken back, and is closed only when a look finds the disk as the turn's record
# says it was before: else it stays open and is reported. The folders above a new file are exchanged with it, so no folder that was there is made, removed or changed.
# Making the folder of changes is held to the same rule.
new_home historylink; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.config/opencode"; deny "$h/.agents/skills/pdf/rules"
ln -s "$h/.agents/skill-studio-blood/changes/../../skills/pdf/rules" "$h/.config/opencode/opencode.json"
r set missing ask > "$h/out.txt" && fail "a command must be refused when the folder of changes it would make turns another skill off"
grep -q 'the folder for changes, .* cannot be made' "$h/out.txt" && [ ! -e "$h/.agents/skill-studio-blood" ] || fail "the folder of changes must not be made, and the answer say why"
notes_on "making the folder of changes"; rm "$h/.config/opencode/opencode.json"
# A folder that was there before the write, empty and closed to others, stays there as closed: through set, undo, redo and an undo that is refused.
new_home privatefolder; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; mkdir -p "$h/.config/opencode" "$h/.agents/skills/pdf/agents"; chmod 700 "$h/.agents/skills/pdf/agents"
closed() { [ "$(stat -f %Lp "$h/.agents/skills/pdf/agents")" = 700 ] || fail "$1 must leave a folder that was there before as closed as it was"; }
r set pdf ask >/dev/null || fail "set ask into a folder closed to others should work"; closed set
r undo >/dev/null || fail "undo out of a folder closed to others should work"; closed undo
r redo >/dev/null || fail "redo into a folder closed to others should work"; closed redo
chmod 500 "$h/.agents/skills/pdf/agents"
r undo >/dev/null && fail "undo must be refused when the folder cannot be written"
[ "$(stat -f %Lp "$h/.agents/skills/pdf/agents")" = 500 ] || fail "a refused undo must leave the folder's bits as they were"
chmod 700 "$h/.agents/skills/pdf/agents"
echo "ok: what the twenty-first review found stays fixed: the folder of changes is not made where that changes a skill, and a folder that was there keeps its bits"

# What the twenty-second review of 28 December found. What is at a path is one notion for every check: a folder is each thing in it, down to the last, by which
# file or folder it is, so an empty folder is something and a file written again is another. The look a record keeps holds nothing of the folder a command runs in.
same_folder() { [ "$(stat -f '%i %Lp' "$1")" = "$2" ] || fail "$3"; }
# A stopped set whose new folder got something by hand is not taken back over it: an empty folder, or its file written again with the same words.
for how in folder file; do
  new_home "handmade$how"; skill .agents/skills/pdf pdf
  r set pdf ask >/dev/null; unfinish "$(ls "$(c)")" .making
  case "$how" in folder) mkdir "$h/.agents/skills/pdf/agents/mine";; file) cp "$h/.agents/skills/pdf/agents/openai.yaml" "$h/x"; rm "$h/.agents/skills/pdf/agents/openai.yaml"; mv "$h/x" "$h/.agents/skills/pdf/agents/openai.yaml";; esac
  was="$(ls -iR "$h/.agents/skills/pdf/agents")"; r set missing ask > "$h/out.txt" 2>&1 || true
  [ "$(ls -iR "$h/.agents/skills/pdf/agents")" = "$was" ] || fail "settling must leave a $how a person put into the folder a stopped set made"
  grep -q 'Left as they are' "$h/out.txt" && r history | grep -q '(not finished)' || fail "a stopped set stays open, and says so, once a $how was added by hand"
done
# An empty folder a person made where a change would put its own is not exchanged away: redo writes into it, and undo of remove is refused.
new_home handfolder; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
r set pdf ask >/dev/null; r undo >/dev/null; mkdir "$h/.agents/skills/pdf/agents"; chmod 700 "$h/.agents/skills/pdf/agents"; was="$(stat -f '%i %Lp' "$h/.agents/skills/pdf/agents")"
r redo >/dev/null || fail "redo into an empty folder made by hand should work"
same_folder "$h/.agents/skills/pdf/agents" "$was" "redo must keep the folder a person made, with its bits"
[ -f "$h/.agents/skills/pdf/agents/openai.yaml" ] || fail "redo must write its file into the folder a person made"
r undo >/dev/null || fail "undo out of that folder should work"; same_folder "$h/.agents/skills/pdf/agents" "$was" "undo must leave the folder a person made"
r remove .codex/skills/pdf >/dev/null; mkdir "$h/.codex/skills/pdf"; chmod 700 "$h/.codex/skills/pdf"; was="$(stat -f '%i %Lp' "$h/.codex/skills/pdf")"
r undo >/dev/null && fail "undo of remove must be refused where a person made an empty folder in the copy's place"
same_folder "$h/.codex/skills/pdf" "$was" "a refused undo must leave the empty folder a person made"
# A set stopped after its exchanges is taken back by a command run in another folder, and that command then works.
new_home otherplace; skill .agents/skills/pdf pdf; mkdir "$h/sub"
r set pdf ask >/dev/null; unfinish "$(ls "$(c)")" .making
rin sub set pdf ask >/dev/null || fail "a command run in another folder must take a stopped set back and then work"
r history | grep -q '(not finished)' && fail "a stopped set must not stay open because the next command runs in another folder"
# A note of an unfinished setup names no path: one that does is not acted on, and a folder it names stays.
new_home strangenote; skill .agents/skills/pdf pdf; mkdir "$h/precious"; printf '%s\n%s' "$h/precious" "$h/precious" > "$h/.skill-studio-blood.setup"
r set pdf ask >/dev/null || fail "set beside a note this program did not write should work"
[ -d "$h/precious" ] || fail "a folder named in a note must stay"
# What decides in each agent when a person set it up another way. e2e.py asks the real agents the same.
new_home setup; skill .agents/skills/pdf pdf; skill moved/skills/own own; skill .cursor/skills/cur cur; mkdir -p "$h/.grok" "$h/.config/opencode"
CODEX_HOME="$h/moved" r show own | grep -q '^Codex: on its own' || fail "CODEX_HOME moves the folder Codex reads"
CODEX_HOME="$h/moved" r set pdf off --agent codex >/dev/null || fail "set off should work with a moved folder"
grep -q 'name = "pdf"' "$h/moved/config.toml" && [ ! -e "$h/.codex/config.toml" ] || fail "off is written where CODEX_HOME says, and nowhere else"
CODEX_HOME="$h/moved" r undo >/dev/null && [ ! -s "$h/moved/config.toml" ] || fail "undo takes it out of the moved file"
# The list changed by hand since, and Claude Code's settings closed, which are nothing to Codex's: only pdf is taken back, and what the person wrote stays.
skill .agents/skills/notes notes; skill .agents/skills/lint lint; mkdir -p "$h/.claude"; echo '{}' > "$h/.claude/settings.json"; chmod 000 "$h/.claude/settings.json"
for name in notes pdf; do CODEX_HOME="$h/moved" r set "$name" off --agent codex >/dev/null || fail "set $name off with a moved folder goes by Codex's settings alone"; done
printf '\n[[skills.config]]\nname = "lint"\nenabled = false\n' >> "$h/moved/config.toml"
CODEX_HOME="$h/moved" r undo >/dev/null || fail "undo in a moved file whose list was changed by hand"
for name in pdf:on notes:off lint:off; do CODEX_HOME="$h/moved" r show "${name%:*}" | grep -q "^Codex: ${name#*:}" || fail "after undo in a moved file Codex must have ${name%:*} ${name#*:}"; done
chmod 644 "$h/.claude/settings.json"
unset CODEX_HOME # sh keeps a variable that stands before a function, also after it
r undo > "$h/out.txt" && fail "undo of a list changed by hand must be refused while Codex keeps its settings elsewhere"
grep -q "Run this again with CODEX_HOME=$h/moved" "$h/out.txt" || fail "the refusal says which variable to set, and to what"
rm "$h/moved/config.toml"; rm -r "$h/.agents/skills/notes" "$h/.agents/skills/lint"
printf '{ "permission": { "skill": { "pdf": "deny" } } }\n' > "$h/.config/opencode/opencode.json"; printf '{\n  // mine\n  "permission": { "skill": { "p*": "allow" } },\n}\n' > "$h/.config/opencode/opencode.jsonc"
cp "$h/.config/opencode/opencode.jsonc" "$h/was"
r show pdf | grep -q '^OpenCode: on its own' || fail "an allow in opencode.jsonc goes before a deny in opencode.json"
r set pdf off --agent opencode | grep -q 'OpenCode: off (permission.skill in .config/opencode/opencode.jsonc)' && grep -q '// mine' "$h/.config/opencode/opencode.jsonc" || fail "off goes into the file that decides, with its comments kept"
r undo >/dev/null && cmp -s "$h/.config/opencode/opencode.jsonc" "$h/was" || fail "undo brings back opencode.jsonc byte for byte"
printf '{ "permission": { "skill": { "*": "allow" } } }\n' > "$h/more.json"
OPENCODE_CONFIG="$h/more.json" r set pdf off --agent opencode > "$h/out.txt" && fail "off must be refused while a later file says on"
unset OPENCODE_CONFIG
grep -q 'Another setting still decides: pdf is on .*more.json' "$h/out.txt" && cmp -s "$h/.config/opencode/opencode.jsonc" "$h/was" || fail "the refusal names the setting that decides, and writes nothing"
r show cur | grep -q '^Grok Build: on its own;' || fail "both programs of Grok Build read .cursor/skills"
printf '[compat.cursor]\nskills = false\n' > "$h/.grok/config.toml"
r show cur | grep -q '^Grok Build: on its own, only in its desktop app' || fail "once the terminal's settings say so, only the desktop app reads .cursor/skills"
echo "ok: moved folders, OpenCode's two files, and the folder that both programs of Grok Build read"
# One agent, two programs. A setting of the terminal is nothing to the desktop app, so Grok Build is off only when both are. When this fails: `view.of_both`.
new_home two-programs; skill .agents/skills/pdf pdf; printf '[skills]\ndisabled = ["pdf"]\n' > "$h/.grok/config.toml"
r show pdf | grep -q '^Grok Build: on its own, only in its desktop app (in its program for the terminal: off by \[skills\].disabled' || fail "off in the terminal alone is not off for Grok Build"
r set pdf off >/dev/null; r show pdf | grep -q '^Grok Build: off' || fail "off for every agent is off in both programs of Grok Build"
r set pdf auto >/dev/null; rmdir "$h/.cursor"; r set pdf off --agent grok-build | grep -q '^pdf is off for Grok Build\.' || fail "without the desktop app Grok Build alone can have pdf off"
mkdir "$h/.cursor"; r show pdf | grep -q '^Grok Build: on its own, only in its desktop app' || fail "once the desktop app is there, pdf is on in it"
rm -r "$h/.grok"; mkdir -p "$h/.grok/build-desktop"; r show pdf | grep -q '^Grok Build: on its own;' || fail "the folder that the desktop app makes in ~/.grok is not the program for the terminal"
r set pdf off >/dev/null; [ ! -e "$h/.grok/config.toml" ] || fail "nothing is written for the program for the terminal where it is not"
# What the terminal alone goes by, its list of names, of folders and of trusted repos, decides nothing for the desktop app.
new_home terminal-alone; skill .agents/skills/notes notes; skill src/new new; skill work/.grok/skills/pdf pdf; mkdir "$h/work/.git"
printf '[skills]\ndisabled = ["pdf"]\nignore = ["~/.agents/skills/notes"]\n' > "$h/.grok/config.toml"
( cd "$h/work" && HOME="$h" "$bin" set pdf ask >/dev/null && HOME="$h" "$bin" show pdf ) | grep -q '^Grok Build: only when asked, only in its desktop app' || fail "a repo's skill that is off in the terminal alone can be set to ask"
r set notes ask | grep -q 'Grok Build: only when asked, only in its desktop app' || fail "a skill that the terminal ignores can be set to ask"
( cd "$h/work" && HOME="$h" "$bin" add "$h/src/new" --here --preview ) | grep -q '^Grok Build (terminal) leaves it out until' || fail "only the program for the terminal waits for trust"
# A skill that the desktop app does not read, in a folder of the terminal that a person moved.
mkdir -p "$h/moved"; skill moved/skills/own own; printf '[skills]\nignore = ["%s"]\n' "$(cd "$h" && pwd -P)/moved/skills/own" > "$h/moved/config.toml"
GROK_HOME="$h/moved" r set own ask | grep -q 'Another setting still decides' || fail "ask is refused while the terminal, which alone has the skill, ignores it"
rm "$h/moved/config.toml"; GROK_HOME="$h/moved" r set own off --agent grok | grep -q '^own is off for Grok Build\.' || fail "off for Grok Build alone holds for a skill that its desktop app does not read"
GROK_HOME="$h/moved" r set own ask >/dev/null || [ $? = 4 ]; grep -q 'grok = "off"' "$h/.agents/wants.toml" && GROK_HOME="$h/moved" r show own | grep -q '^Grok Build: off' || fail "off for Grok Build alone stays when every agent is asked to wait"
GROK_HOME="$h/moved" r set own ask --agent grok | grep -q '^own is ask for Grok Build\|Grok Build: only when asked' || fail "the off that stayed can be lifted for Grok Build alone"
unset GROK_HOME
# What one agent was turned off for and then asked to wait with is as it was chosen. When this fails: `aimed`.
new_home waits-again; skill .claude/skills/own own; r set own off --agent claude >/dev/null; r set own ask >/dev/null || [ $? = 4 ]; r set own ask --agent claude >/dev/null
r | grep -q 'Not what you wanted' && fail "a choice just made for Claude Code alone is what the disk has"
r undo >/dev/null; r redo | grep -q '^Made again' || fail "that choice can be taken back and made again"
# Off for a repo alone was done while the terminal was the only one. When this fails: `wanted_repos`.
new_home app-came; no_app; skill work/.agents/skills/pdf pdf; git -C "$h/work" init -q
printf '[folders."%s"]\ntrusted = true\ndecided_at = 1798585177\n' "$(cd "$h/work" && pwd -P)" > "$h/.grok/trusted_folders.toml"
( cd "$h/work" && HOME="$h" "$bin" set pdf off --here --allow-shared ) | grep -q '^  Grok Build: off' || fail "the terminal alone can have a repo's skill off"
mkdir "$h/.cursor"; r apply | grep -q 'In ~/work: .*Grok Build has no setting' || fail "once the desktop app is there, apply says that it has the skill"
echo "ok: Grok Build is off only when both its programs are"

# Every writing command stopped at every call that changes the disk, and the commands that follow: see cuts.py. It fails when no stop happens.
cc -dynamiclib -install_name cut.dylib -o "$home/cut.dylib" "$(dirname "$0")/cut.c" || fail "the cut library must build: the stops at every call need a C compiler"
# Beside the home folder and not in it: OpenCode also reads the skills of every folder above the one it runs in.
if [ "${CUTS_ONLY:-}" = none ]; then echo "left out: every stop of cuts.py"
else
  mkdir "$all/cuts"; python3 "$(dirname "$0")/cuts.py" "$bin" "$home/cut.dylib" "$all/cuts" || fail "a command stopped at one of its calls did not end as it must"
  [ -n "${CUTS_ONLY:-}" ] || echo "ok: what the twenty-second review found stays fixed: a stop at any call is taken back to the very files and folders that were there, what a person adds meanwhile stays, failed tries leave the history usable, and the folder a command runs in changes nothing"
fi

# What the twenty-third review of 28 December found. What a person put into a folder is theirs, also into one a stopped setup made: no cleanup moves it. The owner's right to
# write is asked of the file and of each folder that moves with it. A stopped turn is judged by what its taking back changes, not by what others changed since.
# A home with no `.agents` folder: setup is killed right after it put the folder in place, and a person installs a skill there, or makes an empty folder.
for how in skill folder; do
  k=0; while [ ! -e "$h/.skill-studio-blood.setup" ] || [ ! -d "$h/.agents" ]; do
    k=$((k + 1)); [ "$k" -lt 40 ] || fail "no kill of the first writing command left the new .agents folder with its note"
    new_home "newagents$how$k"; skill .claude/skills/pdf pdf
    { ( cd "$h" && DYLD_INSERT_LIBRARIES="$home/cut.dylib" CUT_AT="$k" HOME="$h" "$bin" set pdf ask >/dev/null 2>&1 ); } 2>/dev/null || true
  done
  case "$how" in skill) skill .agents/skills/notes notes; mine="$h/.agents/skills/notes";; folder) mkdir "$h/.agents/mine"; mine="$h/.agents/mine";; esac
  was="$(ls -diR "$mine")"; r set pdf ask >/dev/null || fail "set after a stopped setup should work beside a $how a person put into the new .agents folder"
  [ "$(ls -diR "$mine" 2>/dev/null)" = "$was" ] || fail "a $how a person put into the .agents folder a stopped setup made must stay where it is"
  [ ! -e "$h/.skill-studio-blood.setup" ] && [ ! -e "$h/.skill-studio-blood.new" ] || fail "the setup must be finished, with nothing left of the stopped one ($how)"
  [ "$how" = folder ] || r show notes | grep -q '^Codex: on its own' || fail "the skill a person installed during a stopped setup must be on where they installed it"
done
# A file a change made in a folder it also made, closed to writing since: undo leaves it, as it would in a folder that was there before. The same for the folder.
new_home closedfile; skill .agents/skills/pdf pdf; made="$h/.agents/skills/pdf/agents"
r set pdf ask >/dev/null; chmod 444 "$made/openai.yaml"
r undo > "$h/out.txt" && fail "undo must be refused when the file it would take away is closed to writing"
[ -f "$made/openai.yaml" ] && grep -q 'could not be read or written' "$h/out.txt" || fail "a file closed to writing must stay, and undo must say so"
chmod 644 "$made/openai.yaml"; chmod 555 "$made"; r undo >/dev/null && fail "undo must be refused when the folder it would take away is closed to writing"
[ -f "$made/openai.yaml" ] || fail "a folder closed to writing must stay with its file"
chmod 755 "$made"; r undo >/dev/null && [ ! -e "$made" ] || fail "undo should work once the file and folder are open to writing again"
new_home closedstopped; skill .agents/skills/pdf pdf; made="$h/.agents/skills/pdf/agents"
r set pdf ask >/dev/null; unfinish "$(ls "$(c)")" .making; chmod 444 "$made/openai.yaml"
r set missing ask > "$h/out.txt" 2>&1 || true
[ -f "$made/openai.yaml" ] && grep -q 'could not be fully reversed' "$h/out.txt" && r history | grep -q '(not finished)' || fail "a stopped set stays open, with its file, once the file is closed to writing"
# A stopped set and something that has nothing to do with it: another skill installed, or another skill's file written again. The set is taken back and the next command works.
for how in skill file; do
  new_home "unrelated$how"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes
  r set pdf ask >/dev/null; unfinish "$(ls "$(c)")" .making
  case "$how" in skill) skill .agents/skills/other other;; file) cp "$h/.agents/skills/notes/SKILL.md" "$h/x"; rm "$h/.agents/skills/notes/SKILL.md"; mv "$h/x" "$h/.agents/skills/notes/SKILL.md";; esac
  r set pdf auto >/dev/null || fail "a stopped set must be taken back, and the next command work, whatever happened to another skill ($how)"
  r history | grep -q '(not finished)' && fail "a stopped set must not stay open because of another skill ($how)"
  [ ! -e "$h/.agents/skills/pdf/agents" ] && r show notes | grep -q '^Codex: on its own' || fail "the stopped set must be gone and the other skill stand as it stood ($how)"
done
echo "ok: what the twenty-third review found stays fixed: what a person puts into a folder a stopped setup made stays there, a file or folder closed to writing is left, and a stopped change is taken back whatever happened to other skills"

# What the twenty-fourth review of 28 December found. Taking a stopped change back never makes an exchange the stopped command had not made: what a command did not reach stays
# as it is, whatever else happened since. Where taking back would cost another agent a skill, the exchanges go forth again in the same run and the change stays open.
cut() { k="$1"; shift; { ( cd "$h" && DYLD_INSERT_LIBRARIES="$home/cut.dylib" CUT_AT="$k" HOME="$h" "$bin" "$@" >/dev/null 2>&1 ); } 2>/dev/null || true; }
# A set killed once its change is named as being made, before any live file is exchanged. Then another skill cannot be read, or the skill is closed to writing and another installed.
kb=0; for how in unread closed; do
  k="$kb"; while :; do
    k=$((k + 1)); [ "$k" -lt 120 ] || fail "no kill of set left its change open with no live file changed"
    new_home "before$how$k"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; cut "$k" set pdf ask
    if ls "$(c)" 2>/dev/null | grep -q '\.making$' && [ ! -e "$h/.agents/skills/pdf/agents" ]; then break; fi
  done
  kb=$((k - 1)); file="$h/.agents/skills/pdf/SKILL.md"; was="$(ls -i "$file")"
  case "$how" in unread) chmod 000 "$h/.agents/skills/notes/SKILL.md";; closed) chmod 444 "$file"; skill .agents/skills/other other;; esac
  r set missing ask > "$h/out.txt" 2>&1 || true
  [ ! -e "$h/.agents/skills/pdf/agents" ] && [ "$(ls -i "$file")" = "$was" ] || fail "a set stopped before its first exchange must leave the skill as it is ($how)"
  [ "$how" = unread ] || { grep -q 'There is no skill called' "$h/out.txt" && ! r history | grep -q '(not finished)'; } || fail "a set that changed nothing must close, and the next command run, beside a skill closed to writing and another installed"
  chmod 644 "$h/.agents/skills/notes/SKILL.md" "$file"; r set pdf ask >/dev/null && [ -f "$h/.agents/skills/pdf/agents/openai.yaml" ] || fail "set should work once the stopped one is settled ($how)"
done
# An undo of remove killed once the copy is back. Claude Code is then given the skill by a link to that copy: the copy stays, the link works, and the change stays open.
k=0; while :; do
  k=$((k + 1)); [ "$k" -lt 80 ] || fail "no kill of undo left the copy back and the undo unfinished"
  new_home "removeundo$k"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; r remove .codex/skills/pdf >/dev/null; cut "$k" undo
  if [ -f "$h/.codex/skills/pdf/SKILL.md" ] && ls "$(c)" | grep -q '\.undoing$'; then break; fi
done
mkdir -p "$h/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/.claude/skills/pdf"
r set missing ask > "$h/out.txt" 2>&1 || true
[ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a link a person made to the copy an unfinished undo brought back must keep working"
r history | grep -q '(not finished)' || fail "an undo that cannot be taken back without breaking a link must stay open"
# A home with no `.agents` folder, setup killed once the folder is in place. A person makes a folder beside the folder of changes, and the next command is killed at each call.
ks=0; j=0; while [ "$j" -lt 30 ]; do
  j=$((j + 1)); k="$ks"; h="$home"; while [ ! -e "$h/.skill-studio-blood.setup" ] || [ ! -d "$h/.agents" ]; do
    k=$((k + 1)); [ "$k" -lt 40 ] || fail "no kill of the first writing command left the new .agents folder with its note"
    new_home "beside$j-$k"; skill .claude/skills/pdf pdf; cut "$k" set pdf ask
  done
  ks=$((k - 1)); mine="$h/.agents/skill-studio-blood/mine"; mkdir "$mine"; was="$(ls -di "$mine")"
  cut "$j" set pdf ask; r set pdf ask >/dev/null 2>&1 || true
  [ "$(ls -di "$mine" 2>/dev/null)" = "$was" ] || fail "a folder a person made beside the folder of changes must stay where it is (next command killed after call $j)"
done
# The same stop, and the person gives the new `.agents` folder other bits: it is theirs, and stays the folder it is.
h="$home"; k="$ks"; while [ ! -e "$h/.skill-studio-blood.setup" ] || [ ! -d "$h/.agents" ]; do k=$((k + 1)); [ "$k" -lt 40 ] || fail "no stopped setup"; new_home "bits$k"; skill .claude/skills/pdf pdf; cut "$k" set pdf ask; done
chmod 700 "$h/.agents"; was="$(ls -di "$h/.agents")"; r set pdf ask >/dev/null || fail "set should work after a stopped setup whose .agents folder a person made private"
[ "$(ls -di "$h/.agents")" = "$was" ] && [ "$(stat -f %Lp "$h/.agents")" = 700 ] || fail "an .agents folder a person made private must stay the same folder with the same bits"
echo "ok: what the twenty-fourth review found stays fixed: a stopped change is taken back only as far as it got, a link to a copy it brought back keeps working, and a folder a person made or changed during a stopped setup stays theirs"

# What the twenty-fifth review of 28 December found. No look outlives the run that took it: a run that finds a taking back stopped half way puts the change as that run found
# it and judges from a look of now. The list of what was found made is under the record's checksum. An agent seen from the folder the command runs in may not lose a skill either.
# An undo of remove killed once the copy is back, in a home $1, and the next command killed at its call $2. The stop is at the same call each time, so the search starts there.
removeundo() { k="${from:-0}"; while :; do
    k=$((k + 1)); [ "$k" -lt 80 ] || fail "no kill of undo left the copy back and the undo unfinished"
    new_home "$1$k"; skill .agents/skills/pdf pdf; skill .agents/skills/notes notes; skill .codex/skills/pdf pdf; r remove .codex/skills/pdf >/dev/null; cut "$k" undo
    if [ -f "$h/.codex/skills/pdf/SKILL.md" ] && ls "$(c)" | grep -q '\.undoing$'; then break; fi
  done; from=$((k - 1)); [ "$2" = 0 ] || cut "$2" set missing ask; }
# The command that takes the undo back is killed at each of its calls, and then Claude Code is given the copy by a link: the link keeps working, whatever was kept of the look before.
j=0; while [ "$j" -lt 30 ]; do
  j=$((j + 1)); removeundo "stale$j-" "$j"; [ -f "$h/.codex/skills/pdf/SKILL.md" ] || continue
  mkdir -p "$h/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/.claude/skills/pdf"; r set missing ask >/dev/null 2>&1 || true
  [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a link made after the next command was killed at its call $j must keep working"
done
# A repository whose Claude Code skill is a link to the copy, and the next command runs from the repository.
removeundo repo 0; mkdir -p "$h/work/.git" "$h/work/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/work/.claude/skills/pdf"
( cd "$h/work" && HOME="$h" "$bin" set missing ask >/dev/null 2>&1 ) || true
[ -f "$h/work/.claude/skills/pdf/SKILL.md" ] && r history | grep -q '(not finished)' || fail "a repository's link to the copy must keep working, and the undo stay open, when the next command runs from the repository"
# The next command killed once it wrote what it found made into the record, and that list emptied in the record: the record is damaged, and the change is not closed.
j=0; while :; do
  j=$((j + 1)); [ "$j" -lt 40 ] || fail "no kill of the next command left its list in the record"
  removeundo "sum$j-" 0; cut "$j" set missing ask; ls "$(c)" | grep -q '\.undoing$' || continue
  rec="$(ls "$(c)"/*.undoing/turn.* | grep -Ev '\.(kept|back)$')"
  if grep -q '"back":\[{' "$rec"; then break; fi
done
python3 -c 'import sys, re; p = sys.argv[1]; s = open(p).read(); open(p, "w").write(re.sub(r"\"back\":\[.*\]\}$", "\"back\":[]}", s, flags=re.S))' "$rec"; grep -q '"back":\[\]}' "$rec" || fail "the record's list was not emptied"
r set missing ask > "$h/out.txt" 2>&1 || true
ls "$(c)" | grep -q '\.undoing$' && grep -q 'missing or damaged' "$h/out.txt" || fail "a record whose list of what was found made was changed must be called damaged, and its change stay open"
# The link in the home folder and the next command run forty times: the change's folder does not grow, and once the link is gone the next command works.
removeundo many 0; mkdir -p "$h/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/.claude/skills/pdf"
i=0; while [ "$i" -lt 40 ]; do i=$((i + 1)); r set missing ask >/dev/null 2>&1 || true; [ "$i" != 2 ] || two="$(ls "$(c)"/*.undoing | wc -l)"; done
[ "$(ls "$(c)"/*.undoing | wc -l)" = "$two" ] && [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a change that cannot be taken back must not grow with every try"
rm "$h/.claude/skills/pdf"; r set notes ask >/dev/null || fail "set should work once the link is gone"
r history | grep -q '(not finished)' && fail "the undo must be taken back once the link is gone"
echo "ok: what the twenty-fifth review found stays fixed: a link made while a change was being taken back keeps working, also one in the repository the command runs from, a changed record is called damaged, and a change that stays open does not grow"

# What the twenty-sixth review of 28 December found. Nothing is moved that a path outside the change leads into: that is asked of a look before the first exchange of any
# pass, by where each agent's skill entry really leads, not by its name. A change's folder holds one record for each turn and one spare, however often a run is stopped.
# A remove killed once the copy is put aside, and the next command killed at each call. Where the copy is back, Claude Code is given it by a link, and two more commands run.
ka=0; while :; do
  ka=$((ka + 1)); [ "$ka" -lt 80 ] || fail "no kill of remove left the copy put aside and the change open"
  new_home "aside$ka"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; cut "$ka" remove .codex/skills/pdf
  if [ ! -e "$h/.codex/skills/pdf" ] && ls "$(c)" 2>/dev/null | grep -q '\.making$'; then break; fi
done
j=0; tried=0; while [ "$j" -lt 30 ]; do
  j=$((j + 1)); new_home "relink$j"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; cut "$ka" remove .codex/skills/pdf; cut "$j" set missing ask
  if [ -f "$h/.codex/skills/pdf/SKILL.md" ] && ls "$(c)" | grep -q '\.making$'; then
    tried=$((tried + 1)); mkdir -p "$h/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/.claude/skills/pdf"
    r set missing ask >/dev/null 2>&1 || true; r set missing ask > "$h/out.txt" 2>&1 || true
    [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a link to the copy a stopped taking back brought must keep working (next command killed at its call $j)"
    ! ls "$(c)" | grep -q '\.making$' || grep -q 'which leads to what would be moved' "$h/out.txt" || fail "the command must name the link that keeps the change open (call $j)"
  fi
done
[ "$tried" -gt 0 ] || fail "no kill of the next command left the copy back and the change open"
# Claude Code has a pdf of its own in the home folder, and a repository's pdf is a link to the copy an unfinished undo brought back. The home one does not stand in for the link.
new_home samename; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; skill .claude/skills/pdf pdf; r remove .codex/skills/pdf >/dev/null
k=0; while :; do
  k=$((k + 1)); [ "$k" -lt 80 ] || fail "no kill of undo left the copy back and the undo unfinished"
  new_home "samename$k"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; skill .claude/skills/pdf pdf; r remove .codex/skills/pdf >/dev/null; cut "$k" undo
  if [ -f "$h/.codex/skills/pdf/SKILL.md" ] && ls "$(c)" | grep -q '\.undoing$'; then break; fi
done
mkdir -p "$h/work/.git" "$h/work/.claude/skills"; ln -s "$h/.codex/skills/pdf" "$h/work/.claude/skills/pdf"
( cd "$h/work" && HOME="$h" "$bin" set missing ask >/dev/null 2>&1 ) || true
[ -f "$h/work/.claude/skills/pdf/SKILL.md" ] && r history | grep -q '(not finished)' || fail "a repository's link to the copy must keep working beside a home skill of the same name, and the undo stay open"
# The shared copy is moved away by hand, so taking the undo back would leave every agent without pdf, and each run puts the copy back and leaves the undo open. The next
# command is killed at its call $j sixty times: at least twenty of the kills happen, and the change's folder holds no more than it did after two.
cutlog() { : > "$home/cut.log"; k="$1"; shift; { ( cd "$h" && DYLD_INSERT_LIBRARIES="$home/cut.dylib" CUT_LOG="$home/cut.log" CUT_AT="$k" CUT_HOW="${how:-after}" CUT_RUN="${then:-}" HOME="$h" "$bin" "$@" >/dev/null 2>&1 ); } 2>/dev/null || true; }
for j in 3 5 7 9; do
  removeundo "bound$j-" 0; mv "$h/.agents/skills/pdf" "$h/gone"
  i=0; hit=0; while [ "$i" -lt 60 ]; do
    i=$((i + 1)); cutlog "$j" set missing ask; ! grep -q '^fired$' "$home/cut.log" || hit=$((hit + 1)); [ "$i" != 2 ] || two="$(ls "$(c)"/*.undoing | wc -l)"
  done
  [ "$hit" -ge 20 ] || fail "only $hit of 60 kills of the next command at its call $j happened"
  [ "$(ls "$(c)"/*.undoing | wc -l)" -le "$two" ] || fail "a change's folder must not grow when the next command is killed again and again at its call $j"
  r set missing ask >/dev/null 2>&1 || true
  [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "the next whole command must leave the copy in its place while taking the undo back would leave no pdf (call $j)"
done
echo "ok: what the twenty-sixth review found stays fixed: nothing a link leads into is moved, whatever name the link has and wherever a taking back was stopped, and a change's folder keeps a fixed number of records"

# What the twenty-seventh review of 28 December found. A path leans on a moved folder when following it, link by link, comes by the folder at all: where it ends does not
# matter. That is asked before every pass, and again of a look after it for each path the pass left empty, so a link made in between is found and the pass taken back.
# Claude Code reads pdf by a link to Codex's link, which leads outside: remove of Codex's link is refused, and both links work.
new_home chain; skill .agents/skills/pdf pdf; skill outside/pdf pdf; mkdir -p "$h/.codex/skills" "$h/.claude/skills"
ln -s ../../outside/pdf "$h/.codex/skills/pdf"; ln -s ../../.codex/skills/pdf "$h/.claude/skills/pdf"
r remove .codex/skills/pdf --preview > "$h/out.txt" 2>&1 && fail "the preview of a remove that is refused must refuse too"
r remove .codex/skills/pdf > "$h/out.txt" 2>&1 && fail "remove of a link that another link leads through must be refused"
grep -q '^Nothing was changed' "$h/out.txt" && grep -q '~/.claude/skills/pdf is a link to it' "$h/out.txt" || fail "the refusal must name the link that leads through what would be moved"
r set missing ask >/dev/null 2>&1 || true; r set missing ask >/dev/null 2>&1 || true
[ -L "$h/.codex/skills/pdf" ] && [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a chain of links through a link that remove was asked to move must keep working"
# A remove killed once the copy is put aside, the next command killed at each call. Where the copy is back, Claude Code gets a link that passes through the copy and ends at
# another skill, or its whole skills folder becomes a link to Codex's. Three more commands: the copy stays, and Claude Code reads pdf.
for shape in through folder; do
  j=0; tried=0; while [ "$j" -lt 30 ]; do
    j=$((j + 1)); new_home "$shape$j"; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; cut "$ka" remove .codex/skills/pdf; cut "$j" set missing ask
    if [ -f "$h/.codex/skills/pdf/SKILL.md" ] && ls "$(c)" | grep -q '\.making$'; then
      tried=$((tried + 1))
      if [ "$shape" = through ]; then mkdir -p "$h/.claude/skills"; ln -s ../../.codex/skills/pdf/../../../.agents/skills/pdf "$h/.claude/skills/pdf"; else mkdir -p "$h/.claude"; ln -s ../.codex/skills "$h/.claude/skills"; fi
      for n in 1 2 3; do r set missing ask >/dev/null 2>&1 || true; done
      [ -f "$h/.codex/skills/pdf/SKILL.md" ] && [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a path that passes through the copy a stopped taking back brought must keep working ($shape, next command killed at its call $j)"
    fi
  done
  [ "$tried" -gt 0 ] || fail "no kill of the next command left the copy back and the change open ($shape)"
done
# Claude Code gets a link to Codex's copy just before remove moves the copy: the call is reached, the link is made, and it works when remove ends and after two more commands.
new_home racetrace; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; cutlog 999 remove .codex/skills/pdf
at="$(grep 'rename .*\.making/0\.0$' "$home/cut.log" | head -1 | sed 's/ .*//')"; [ -n "$at" ] || fail "remove of a copy must move it into the change's folder by one rename"
new_home race; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf
how=before; then="mkdir -p '$h/.claude/skills' && ln -s ../../.codex/skills/pdf '$h/.claude/skills/pdf'"; cutlog "$at" remove .codex/skills/pdf; how=after; then=
grep -q '^fired$' "$home/cut.log" && [ -L "$h/.claude/skills/pdf" ] || fail "the link must be made just before remove's call $at"
for n in 0 1 2; do
  [ -f "$h/.claude/skills/pdf/SKILL.md" ] || fail "a link made just before the copy is moved must work once remove has ended, and after $n more commands"
  r set missing ask >/dev/null 2>&1 || true
done
# The home folder is named through a link, as a temporary folder on a Mac is: remove of a copy works as it does under the folder's own name, and undo brings the copy back.
new_home alias; skill .agents/skills/pdf pdf; skill .codex/skills/pdf pdf; ln -s "$h" "$home/alias"
( cd "$home/alias" && HOME="$home/alias" "$bin" remove .codex/skills/pdf >/dev/null ) && [ ! -e "$h/.codex/skills/pdf" ] || fail "remove must work in a home folder that is named through a link"
( cd "$home/alias" && HOME="$home/alias" "$bin" undo >/dev/null ) && [ -f "$h/.codex/skills/pdf/SKILL.md" ] || fail "undo must work in a home folder that is named through a link"
echo "ok: what the twenty-seventh review found stays fixed: nothing is moved that a path passes through, by a chain of links, by .. or by a linked skills folder, and a link made just before a move is found after it"

# Three things a review of normal use found. An author's "only when asked" in the header, Codex set to ask and then back to auto by the person: apply leaves Codex on its own.
# The same from each state before: set to ask, set to off, and never set.
for was in ask off none; do
  new_home "keepauto$was"; mkdir -p "$h/.codex/skills/team/notes"
  printf -- '---\nname: notes\ndescription: About notes.\ndisable-model-invocation: true\n---\n' > "$h/.codex/skills/team/notes/SKILL.md"
  [ "$was" = none ] || r set notes "$was" >/dev/null; r set notes auto >/dev/null
  r apply | grep -q '^Everything already matches' && r show notes | grep -q '^Codex: on its own' || fail "apply must leave Codex on its own after set auto, though the header asks (before: $was)"
done
# An install writes the author's folder again, without Codex's file: apply puts back what the person set in it, off for every agent and an auto for Codex alone.
for set in "off" "auto --agent codex"; do
  new_home "again${set%% *}"; mkdir -p "$h/.agents/skills/notes"; printf -- '---\nname: notes\ndescription: About notes.\ndisable-model-invocation: true\n---\n' > "$h/.agents/skills/notes/SKILL.md"; cp "$h/.agents/skills/notes/SKILL.md" "$h/was"
  r set notes $set >/dev/null || fail "set notes $set should work"
  cp "$h/.agents/skills/notes/agents/openai.yaml" "$h/key"; rm -r "$h/.agents/skills/notes/agents"; cp "$h/was" "$h/.agents/skills/notes/SKILL.md"
  r apply >/dev/null && cmp -s "$h/.agents/skills/notes/agents/openai.yaml" "$h/key" || fail "apply must put back Codex's file after an install (set notes $set)"
done
r set notes auto >/dev/null; cp "$h/was" "$h/.agents/skills/notes/SKILL.md"; r apply >/dev/null; r show notes | grep -q '^pi: on its own' || fail "apply must keep an auto for every agent after an install, though the author's header asks"
# A skill of pi's with a name and no description, which no agent can load: set says so and stores no wish.
new_home noload; mkdir -p "$h/.pi/agent/skills/notes"; printf -- '---\nname: notes\n---\n' > "$h/.pi/agent/skills/notes/SKILL.md"
r set notes ask > "$h/out.txt" 2>&1 && fail "set must not report success for a skill no agent can load"
grep -q '^Nothing was changed. No agent can load notes from here: it is broken: its header, from line 1 of its SKILL.md, has no description' "$h/out.txt" && [ ! -e "$h/.agents/wants.toml" ] || fail "set must say that no agent can load the skill, and store no wish"
# A skill of pi's set to ask, then its file closed to reading: look, show and set name the file that could not be read.
new_home noread; skill .pi/agent/skills/notes notes; r set notes ask >/dev/null; chmod 000 "$h/.pi/agent/skills/notes/SKILL.md"
r | grep -q 'but not among the skills that could be read: notes' || fail "look must not call a skill whose file cannot be read missing from this Mac"
for cmd in "show notes" "set notes auto"; do
  r $cmd > "$h/out.txt" 2>&1 && fail "$cmd must fail while the skill's file cannot be read"
  grep -q 'Could not read .*/.pi/agent/skills/notes/SKILL.md: Permission denied' "$h/out.txt" || fail "$cmd must name the file that could not be read"
done
chmod 644 "$h/.pi/agent/skills/notes/SKILL.md"; r set notes auto | grep -q 'back on its own' || fail "set must work again once the file can be read"
echo "ok: what the review of normal use found stays fixed: apply keeps an auto the person set, set says when no agent can load a skill, and a file that cannot be read is named, not called missing"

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
