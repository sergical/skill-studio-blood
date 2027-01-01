# Switching and history: what the rewrite keeps

This page covers turning skills on and off, undo, history, the Activity screen
and review dates. It compares Skill Studio in Rust with the Blood version.

**In short.** Off is now a line in each agent's own settings, so everything
that moved or copied folders can go. Three jobs were left before switching was
as good as the Rust app:

1. Write and read off **by name** for Codex and pi, and for Grok Build by the name of each copy.
2. Add `--here` (one repo) and `--agent` for all three states. Done in steps 7a and 7b.
3. Give history a form an app window can show, with undo of any one change. Done in step 8.

Already decided, not reopened here: three states (automatic, only when I ask,
off), one command `skill-studio set <skill> auto|ask|off [--agent X] [--here]`,
no folder is ever moved, choices live in one small file per Mac and are put
back after updates, and undo makes the opposite edit.

Words: a **copy** is one folder with a `SKILL.md`. The **header** is the block
at the top of that file. The **choices file** is `~/.agents/wants.toml` today.
Size: S is under a day of agent work, M a few pieces, L a project of its own.

## What a person can do

### Switching

| What you can do | What it does | Decision | Blood today | Size |
| --- | --- | --- | --- | --- |
| See how each agent stands to a skill, and why | One answer per agent, naming the setting that decides | Keep | Partly. `look` and `show` work, but miss name rows, patterns, second config files and repo settings (list below) | M |
| Find skills whose agents disagree (`invocation --mismatches`) | Lists skills that start by themselves in one agent and not in another | Merge into `look` | Done | S |
| Only when I ask, or automatic, for all agents | Edits the header and Codex's `agents/openai.yaml` | Keep | Done | S |
| Ask or automatic for one agent | Same, for one agent | Keep as `--agent` | Done where the agent has a place of its own: ask for Claude Code, Codex and OpenCode, automatic for Codex and OpenCode. The others share the header: refused, with who else would change and the command for all | S |
| Ask or automatic for one copy | A menu per copy in the app | Merge into all, `--agent` and `--here` | Not offered | S |
| "The model may use it, I cannot type it" | A fourth state | Drop. Show it if an author set it; do not offer it | Not offered | S |
| Off for all agents, and on again | A line in each agent's settings | Keep | Partly. Codex and pi by path, Grok Build by one name | M |
| Off for one agent, and on again | Same, for one agent | Keep | Done | S |
| Off, ask or automatic in one repo (`--here`) | A line only that repo sees | Keep | Done for the agents that have a setting for one repo: Claude Code and OpenCode for every skill, pi, Codex and Grok Build for the repo's own. `ask` only for Claude Code. Remembered, and put back by `apply` | S |
| Several skills in one command, one undo | Up to 100 names today | Keep, no limit of 100 | Done | S |
| Choices come back after an update | Puts the choices file back into force | Keep | Done as `apply`; must also run by itself after our own add and update | S |
| See what would change first (`--check`, `dry_run`) | Changes nothing, not even history | Keep | Done as `--preview` | S |
| Allow a by-name off (`--global`) | Extra consent flag, new in Blood | Drop. By name is now the rule; the answer says so | Done, remove it | S |

### Folder work that goes away

| What you can do | Decision | Why |
| --- | --- | --- |
| Park, unpark, disable, enable, batch park, git warning before a park | Drop | Became `off` and `auto` |
| Split a shared copy into one per agent, and undo of a split update | Drop | Only needed to turn one agent off |
| `away` in Blood | Drop | Same as park |
| Discard a parked copy, restore a moved folder | Drop | Nothing is parked or moved any more |
| Turn one linked skills folder into many links | Drop here | Only served per-agent off |
| Stop dotagents putting a parked skill back | Drop | The skill may come back; it stays off by name |
| Repair a broken link; make your own copy to edit | Not this page | Belongs to health and to installing |

### Undo and history

| What you can do | What it does | Decision | Blood today | Size |
| --- | --- | --- | --- | --- |
| Undo the last change | Gives the settings file its old bytes back; if the file changed since, only what the change wrote | Keep | Done | S |
| Undo one named change | `undo <id>`, not only the newest | Keep | Done. Refused under a later change for a skill of the same name and the same agent, or where one of the two is for all, and where your own edit wrote the same setting. It says which | S |
| Redo | Makes the edit again | Keep | Done | S |
| Force undo (`--force`) | Overwrites later edits | Merge. An undo touches one setting, so other edits stay. If that same setting changed since and it cannot be taken back cleanly, stop and say what to put back by hand | Done | S |
| List past changes, by skill, with a limit, "changed since" | The history list | Keep | Done: `history pdf --limit 5`, also as `--json`. "Changed since" shows as the reason in the place of Undo | S |
| See and drop a stuck change (`recovery list`, `drop`) | Lets work go on after a crash | Merge into history: "take back" or "let go" | Done. Take-back is automatic where the disk is as recorded; else `undo ID` or `undo ID --let-go` | S |
| Old backups expire | Keeps 20 per skill and 30 days | Drop. A record is a few hundred bytes once no folders are stored | Not needed | S |
| Event database, step journal, file leases | Nobody sees these | Drop | Replaced by one folder per change and one lock | S |

### Activity screen and review dates

| What you can do | What it does | Decision | Blood today | Size |
| --- | --- | --- | --- | --- |
| See 30 days of use as a calendar, pick a day, filter by agent and by who started it | Counts of skill use | Keep. Counting belongs to the uses page | Yes, in the window (step 30a) | Done |
| See one day: uses by hour, projects, "3x a usual day" | Detail of the calendar | Keep, after the calendar | Yes, in the window (step 30a) | Done |
| Know which agents have no history to count | A note, so a zero is not read as "unused" | Keep | Partly | S |
| See past changes in the app, with Undo on each | Says what was done, to which agent, and why it cannot be undone | Keep | Yes, in the window (step 30b): "Changes" in the sidebar, and "Last changes" on the page of a skill | Done |
| Set a date to review a skill, list what is due | Command line and agent tools only, never in the app | **Ask Sergiy** | Missing | S |

**The one question for Sergiy: keep review dates?** My pick is to drop them.
There are none saved on his Mac and the app never showed them. A list of unused
skills answers the same need without a date.

## What is left of park and split

Nothing that a person sees. In the code, four things survive:

- **Finding every copy.** Off by name does not need the paths, but the names
  come from the copies: folder names for Claude Code, pi and OpenCode, and
  for Grok Build when it has several. And `--here` needs the repo's real path for Codex and Grok Build.
- **Knowing who else reads a copy.** Needed for the header, which agents share.
- **Reading what is already there.** An off written by hand, by path, must still
  be shown, and `auto` must remove it.
- **The careful file exchange** in `core/change/change.blood`: check the file,
  swap it in, check again, take back after a crash.

Folder swaps and their checks (`leads`, `skills_in`, `leans`, `through`, `led`)
can go from `core/change/change.blood`, if installing and updating do not need
them. Settle that with the installing page first. `away` is gone: `remove PATH` took its place.

## What the by-name rules must cover

`core/plan/plan.blood` writes, and `core/facts/facts.blood` reads. Both change.
Forms marked * were run against the real agents, three runs each: links, second
copies, reinstalls and back on.

| Agent | Off everywhere | Off in one repo | Change needed |
| --- | --- | --- | --- |
| Codex | `[[skills.config]]` with `name = "x"`, `enabled = false` * | Same file, `path =` the repo's `SKILL.md` | `core/keys/keys.blood` has no "row by name" place. Today a name row makes the file unreadable or is missed. To turn on, remove name rows **and** path rows of its copies |
| pi | `"!x"` in `skills` in `~/.pi/agent/settings.json` * | `"!x"` in the repo's `.pi/settings.json` | `-path` and `+path` count only as pi reads them: letter for letter against the path it walks to the skill, no link followed. A path without a sign is a folder pi reads before its usual ones, or one skill. `!x` in the user file does not reach a skill only the repo has |
| Grok Build | `[skills] disabled`: the header name. With several copies of that name, also the folder name of each one after the first * | User file, `[skills] ignore` with each real folder | Today writes one name. The repo's own Grok Build config does nothing |
| Claude Code | `skillOverrides.x = "off"`, x is the folder name * | `.claude/settings.local.json` in the repo's main folder, which wins in every worktree | Off in a repo also hides a global skill of that name. Plugin skills ignore this setting: say how to turn the plugin off |
| OpenCode | `permission.skill.x = "deny"`, x is the folder name * | The repo's `opencode.json` | Read patterns, the newer `permissions` list and `opencode.jsonc` |
| Grok Build, its desktop app | None of its own. Header: `disable-model-invocation: true` plus `user-invocable: false` | Same, in the repo's copy | Only possible as off for all, since other agents obey those lines too. Where the app is here, off for Grok Build alone is refused with the reason |

Rules for all of them:

- Match the whole name. `x` must not touch `x-more`. When one agent
  knows two different skills by one name, change nothing and name both.
- After planning the edit, work out the agent's state again from the new text.
  If another rule still decides, change nothing and name that rule.
- Even a file called `.claude/settings.local.json` can be shared through Git.
  The [CLI and its preview](../json.md#shared-settings) name the files Git tracks
  or could not check. Writing them takes `--allow-shared` for that command.
- A Codex or Grok Build repo choice holds a path. It does not follow a moved repo or
  a second worktree, so the choices file must know the repo and put it back.
- Codex: also write `allow_implicit_invocation: false`. With both, an open
  conversation drops the skill in about 11 seconds; pi needs a reload.
- OpenCode off hides the skill from the model; it can still be loaded by hand.
- Settings folders can be moved by `CLAUDE_CONFIG_DIR`, `CODEX_HOME`,
  `XDG_CONFIG_HOME` and `OPENCODE_CONFIG_DIR`, and so by `PI_CODING_AGENT_DIR` and `GROK_HOME`. Blood follows them since step 5.
- A settings file that chezmoi builds is overwritten at the next
  `chezmoi apply`. Pick: write it, say so and name the source file, and put the
  choice back later. The Rust app refused, which leaves the skill on.

OpenCode 2.6.7, checked for this page in throw-away homes: a deny in
`opencode.json` **loses** to an allow in `opencode.jsonc` beside it. A deny only in
`opencode.jsonc`, a pattern such as `zt*`, and a deny in the newer list all work.
An old-style deny next to a newer list works only while no rule in that list fits
the skill, so Blood writes into the list where there is one (step 5).

## Ask and automatic for one agent

Asked of the real agents on 29 December 2026 in throw-away homes, with a stand-in for the model: whether the model gets the skill, and whether a person can still start it.

| Agent | Ask alone | Automatic alone, when the header says ask |
| --- | --- | --- |
| Claude Code 2.1.358 | `skillOverrides.x = "user-invocable-only"`. Not with an author's `user-invocable: false`: then nobody can start it | No: `"on"` and `"name-only"` leave it hidden |
| Codex 0.180.0 | `allow_implicit_invocation: false` in `agents/openai.yaml` | Yes: it does not read the header key |
| OpenCode 2.6.7 | `metadata: opencode/autoinvoke: false` in the header. `permission.skill.x = "ask"` does not hide it | `opencode/autoinvoke: true` beats the header |
| pi 1.11 | No setting of its own | No |
| Grok Build 1.0.122 | No setting of its own | No |
| Grok Build, its desktop app | None in its documents. It needs an account, so it was not asked | No |

Claude Code, Codex, pi and Grok Build ignore OpenCode's key. After `auto` it stays and says `true`, as Codex's file does.
**Whether another skill can still start one that is only for when a person asks**, asked on 30 December 2026 with a stand-in model that calls the agent's skill tool for it: Claude Code 2.1.358 refuses ("cannot be used with Skill tool due to disable-model-invocation"). OpenCode 2.6.7 does not:
the skill is in no list, and its tool gives the text all the same. With off it refuses too. Codex and pi have no such tool, and their list does not say where the skill is. Grok Build was not asked. So `set pdf ask` names the skills that start pdf for every agent but OpenCode.

"No" means that nothing can keep it so. Where the header says it anyway, `set` answers that and stores nothing.

## Accepted for now

A review on 29 December 2026 found these. They need two different skills whose folder and header names cross, or settings changed
by hand between a change and its undo. Of the 232 skills on the owner's Mac (207 global, 25 in repos) none had a folder named
otherwise than the skill, and Codex and pi held no hand-written rule. No text is lost in any of them, and `show` tells the state. The last three are from the review of step 4.

- A folder that now holds another skill: `apply` follows the folder's name when no skill has the wished name in its header.
- `off` for all also reaches a repo's skill that is another one but lies in a folder of the same name.
- Pi with two different skills in folders of one name, and an off entry that is there already: `off` does not name both.
- Codex with a hand-written row that says on, by path, after ours: `off` refuses and says so.
- After an off entry was replaced by `!*`, or one of two was removed by hand, `undo` ends the change or refuses; rows put in another
  order by hand between `undo` and `redo` come back in the first order.
- Two rows for the same skill in Codex's settings: `undo ID`, after other changes, brings back one of them. The skill is as it was before.
- `fix` stopped just before its end, and then a person links the mended skill under another name: the next command puts the old header back. Nothing is lost, and `fix` can be run again.
- Undo out of order can leave an empty list or object in a settings file that did not have one before. No agent reads anything into it.
- It can leave an empty `metadata:` in a skill's header too. Claude Code, Codex and OpenCode load such a skill as any other. Pi and Grok Build were not asked.
- `description: 2026-12-29`, a date alone: OpenCode refuses it, and this program says that it loads.
- `description: 0x1F`, a hexadecimal number alone: pi and OpenCode refuse it, and this program says that they load it.
- A key with a dot and `: ` in its text, as `a.b: c: d`: Codex loads the skill, and this program says that it refuses it.
- `?Read: it` as description, with no blank after the `?`: OpenCode loads the skill, and this program says that it refuses it.
- A skill's folder that is closed for writing while its `SKILL.md` is open: `fix` is offered, then fails with the reason and changes nothing. The history has a line for it that says it was taken back.
- A repo's `SKILL.md` that is itself a link to a global copy's.
- A Codex rule by path that leads through a closed folder to a skill that lies elsewhere.
- `agents/openai.yaml` that is closed beside one skill, with its `SKILL.md` open: every write that Codex would read is refused, also about another
  skill, and the answer names the file. Counting it for its own skill alone let four writes through that had to be refused.
- A copy that vanishes while `show` reads it: asking again gives the right answer.
- Claude Code also skips a settings file whose `model`, `env`, `permissions.allow` or `skillListingBudgetFraction` has the wrong type. This program looks only at `skillOverrides` and `enabledPlugins`, and shows and changes the skills of such a file as if it counted.
- A change that an earlier test build made in Claude Code's settings although a value there was unknown: `undo` refuses until the value is mended, and names it.
- A home folder that the person trusts in pi, with pi started in it: pi then also reads `~/.pi/settings.json` as the settings of a project. This program does not read that file.
- Grok Build's trust file with an empty table for a folder, or a table inside a folder's own, both written by hand: with the first Grok Build trusts no folder and this program goes by the rest, with the second it is the other way round.
- A repo's skill that is `off --here` for all agents, then `ask --here` while pi or Grok Build does not trust the repo: the saved `off` of that agent goes, since it does not load the skill then. Once the repo is trusted and its line is gone too, that agent offers the skill by itself.
- Three choices for one skill, each held back by the next: the refusal names the next one, and that one names the third. Taken back newest first, all three go.
- `apply` refuses as long as the settings or the trust file of any agent cannot be read, also when only another agent needs a change, and names the file. Grok Build's trust file counts only outside the home folder.
- `apply` says "Everything already matches" when a choice for one repo reaches no agent there, such as when a folder above the repo has another skill of that name which the agent takes instead. `show` in that repo says which copy each agent has.
- `redo` says "Done" while the choices file also asks for something, for another agent, that a later settings file of that agent makes impossible. `apply` names it.
- A choices file that a newer version of this program wrote: the history still offers undo of a change that wrote in it, and undo refuses and says why.

From step 6, only for the change that made the choices file, since `form = 1` is one of the lines it wrote:

- When it was taken back and a person then wrote the file by hand without that line, `redo` is refused.
- When it is taken back and later choices stay, the file goes on without that line. A file that names no form is read as form 1.

Also from step 6, about the comment line that says what `user-invocable` was, see "Off goes by name" in [architecture.md](../architecture.md):

- A `user-invocable: false` without that line, which an earlier program wrote for `off`, stays after `auto`: it is taken for the author's.
- A person who writes the very value that stands below the line changes nothing, so `auto` still puts the author's back.
- An author's key without a value, or with quotes around it, comes back as no key, or without the quotes.

Also from step 6: history that `beta` wrote before this step is not read, so those changes cannot be taken back. No Blood version was released, so nobody has such a history.

And from step 6: when something puts a second copy back that `remove` had taken, that `remove` stays in effect, and its undo is refused, since its place is taken.

Left out of step 5, since nobody was seen to have them:

- pi and Grok Build leave out a repo's skills until the person trusts the repo, and the answers say so.
- Grok Build looks into hidden folders inside a folder of skills too. No other agent does, and Blood does not.
- `[skills] paths` of Grok Build, OpenCode's settings for a whole company, and those in `OPENCODE_CONFIG_CONTENT`.
- A variable that holds a relative path.
- A rule of OpenCode with `{env:NAME}` or `{file:PATH}`, and a pattern of pi with `/`, brackets, `**` or `!!`: the state is "not known" and names the entry. `undo` leaves a rule alone once a person wrote a comment inside it, and says what to take out.
- In a folder pi's list names, as in its usual ones: a loose `.md` file that pi takes for a skill, what a `.gitignore` there leaves out, and skills more than six folders deep. An entry that starts with `file://`, or picks with `*` or `?` from the folders named: the state is "not known".
- A folder that is taken out of pi's list: a later session that reads a file there still counts as a use, since the saved record does not say when a folder left. Older sessions need the folder, so it stays in the record.
- The desktop app of Grok Build also picks up `.cursor/skills` in folders below the one it is started in.
- pi's patterns with `/`, `[`, `{`, `(` or `**`, such as `!**/x`. pi's state is then not known, and a write for pi is refused.

From step 7b, a choice for one repo with `--here`:

- A `set` for every folder and a `--here` choice for a skill of one name are undone newest first, whichever came first. This holds back some undos that would do no harm, such as that of a plain `set` under a later choice for another repo's own copy, and the answer gives the undo to run first.
- A home folder that is itself a git repo: `--here` is refused in it, as it is with `add` and `remove`.
- A skill that lies only in the own skills folder of a folder below the repo's top: `--here` does not find it, since it looks from the top.
- A repo that was moved, or a worktree that is gone: its lines stay in the choices file until a person takes them out. `apply` names the folder each time. For Codex and Grok Build the row with the old path stays in the person's file, and no skill is there.
- `auto --here` can leave an empty object in the repo's settings file or an empty table in the choices file, as an undo out of order can. No agent reads anything into it.
- A skill in one repo that another repo links to: Codex and Grok Build know it by its real folder, so off in the first is off in the second too, and the answer does not say so.
- A skill that lies in two checkouts of one repo with another header in each: `apply` goes by the first checkout that has it, the main folder before its worktrees. When that header stands in the way of the choice, `apply` says so and does not try the next checkout.
- A person's own settings file that is a link into a repo's settings: `show` offers `off` in `can_here` there, and `set --here` then refuses and changes nothing.
- `look` does not say that lines for one repo are gone. `apply` puts them back.
- Codex, pi and Grok Build with a repo's own skill and a global one of that name: when the repo's is off, the global one would come in its place. So nothing is written for that agent, and the global copy is named.

A repo's own settings that win over the user's, such as `permission.skill.x = "allow"` in its `opencode.json`, are read since step 7a: see [A repo's own settings](../architecture.md#what-is-read).

## Behaviour worth keeping

Rust files are under `crates/skill-studio-core/src/` in the Skill Studio repo.

**Settings files**
- An agent may write its settings file after the change. Undo puts the saved copy back only when nobody wrote the file since; else it touches only the list or key of the change. `ops_agent_switch.rs:6-7`, `events.rs:394-400`
- Undo returns to the earlier choice, such as Claude Code's `name-only`, not just to "on". `ops_agent_switch.rs:140-160`
- Re-read the edited text before saving; refuse with "Another rule decides this skill". `ops_agent_switch.rs:235-237`
- Codex: a row counts by path or by name, a row with both is ignored, the last match wins, a missing `enabled` means on. `ops.rs:3024-3047`
- Codex compares real paths on both sides; for a missing path use its nearest existing parent. `ops.rs:3071-3094`. Rows may also be one inline list. `ops.rs:3104-3125`
- OpenCode: last match wins, `"skill": "ask"` means a rule for `*`, so expand it and put ours last. `ops_agent_switch.rs:217`, `opencode_config.rs:86-137`
- A read-only or linked settings file is refused with the exact line to add. `ops_agent_switch.rs:246-275`
- A chezmoi `modify_` script keeps our line; a whole-file template does not. `ops_agent_switch.rs:393-401`
- A repo's shared settings are not written, only personal ones. `listing_setting_edit.rs:42-52`
- `~/.claude/skills/synced` belongs to Claude Code. `harness.rs:1437-1451` never counts it as a skill; OpenCode and Grok Build load it, so Blood does.

**The header and Codex's file**
- Read, edit the text, read again, refuse if anything else changed. Keep line endings. `invocation.rs:129-144`
- "Ask" must turn an existing `user-invocable: false` to true, or nobody can start the skill. `invocation.rs:164-177`
- `metadata: opencode/autoinvoke` beats the header in OpenCode; flip it if present. It can be true, false, 1 or 0. `invocation.rs:178-191`
- "Automatic" does not create a missing Codex file or key. `invocation.rs:206-219`
- Several links to one folder mean one edit. Plugin-owned copies are refused. `ops_invocation.rs:144-204`
- A broken control file affects only the agents that read it. `ops_invocation.rs:410-411`

**Undo and history**
- One command over many skills is one undo, newest first; it once brought back only one of 20. `ops.rs:6368-6456`
- Check every name before changing the first. `ops.rs:8036-8052,8107-8135`
- "Already back" is a success, not an error. `ops_undo_move.rs:449-458`
- Work out "undone" from later changes instead of storing it twice. `ops_undo_move.rs:67-83`
- Record what we meant to write, not what is there afterwards, or someone's edit made at that moment becomes "ours". `ops_invocation.rs:242-243`
- Write the record before the edit; after a crash look at the disk to see what landed. `journal.rs:1-27`
- Files kept for a take-back stay outside the skill folder, or agents and hashes see them. `ops_invocation.rs:284-287`
- One stuck change must never block all others for good. `ops_recovery.rs:1-6`
- Every command that changes something prints the command that undoes exactly that.

**Why folder moves are gone (do not try them again)**
- `dotagents install` puts every listed skill back. `ops_park_dotagents.rs:1-13`
- Agents read each other's folders, so a split copy is seen again. `ops_agent_off.rs:49-63,372-380`
- A path-based off stops covering a copy that moved. `ops_agent_off.rs:418-421`

**Activity**
- An agent without history is shown as "not known", never as zero. An agent once advised parking 32 valued skills because of this.
- When undo is not possible, show the reason in place of the button. Read again when the window gets focus.
