# Parity: the app around the skills

> The column "Blood today" says how it was on 28 December 2026, before most of it was built. What is still missing now
> is in [the plan](plan.md#what-is-still-missing).

This covers everything around the skill list itself: the Mac window, first run,
settings, keeping the list fresh, installing, updating, releasing, and what the
command line prints. The Rust app is the checkout `skill-studio/parity-ref`.
Rust paths below use these short forms:

- `D/` = `apps/desktop/src/`, `T/` = `apps/desktop/src-tauri/src/`
- `H/` = `crates/skill-studio-host/src/`, `C/` = `crates/skill-studio-core/src/`, `CLI/` = `apps/cli/src/`

Sizes: S = up to a day, M = a few days, L = a week or more, for a person.
"Blood today" is `core/app/app.blood` in this branch. It is a command only.
There is no window, no MCP server, no installer, no version number, no network
use, and this repo has no git remote to release from.

## Two choices only Sergiy can make

1. **What is the window made of?** Pick: a thin Swift window that runs the Blood
   program and shows its JSON, as [architecture.md](../architecture.md) already
   says. All rules stay in Blood. A window drawn by Blood 0.0.26 cannot yet do
   four things we use: own Mac menu items
   ([#4132](https://github.com/anomalyco/blood/issues/4132)), a multi-line editor
   in the app runner ([#2249](https://github.com/anomalyco/blood/issues/2249)),
   following light and dark ([#2553](https://github.com/anomalyco/blood/issues/2553)),
   and correct VoiceOver button names
   ([#3000](https://github.com/anomalyco/blood/issues/3000)). All were open on
   28 December 2026. The third option, the present React screens in a web view,
   saves the most drawing work but keeps a second large codebase.
2. **Does the app send anything to us?** Rust sends crash reports, anonymous
   timings and written feedback to Sentry, on unless switched off. Pick: crash
   location and written feedback only, off until switched on, no timings.
   Blood's `tls` package says "do not use in production", so the sending must
   be done by the window or by the system `curl`.

## What a user can do

### Window

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| Open a Mac app and see all skills in a window | **ask** (choice 1) | missing | L |
| First run: see which agents were found, choose them, continue | keep, one screen, no artwork | done in the Mac window, [first run check](../../window/checks/setup.py) | M |
| First run: check Node, Git, GitHub sign-in and network, each with a one-line fix | merge into "Needs you"; check only when a feature needs the tool | missing | S |
| First run: allow reading agent history (finds projects, counts uses) | keep as one switch | off until allowed in the window. Settings can change it | S |
| Sidebar: Home, Skills, Plugins, Packs, Agents, Activity | keep; an entry appears only if it has content | missing | M |
| Sidebar: Parked | drop: nothing is moved any more; "off" is a filter in Skills | missing | S |
| Search everything with Cmd-K: skills, places, actions, what needs attention | keep | done, Go → Find Anything | M |
| Shortcuts: Cmd-K, Cmd-N, Cmd-comma, Cmd-[ and ], `/`; j, k, Enter, Space, Shift-arrows, Esc in lists | keep | missing | S |
| Back and forward, also with mouse side buttons | keep | Toolbar, Go menu, Cmd-[ and Cmd-], and mouse side buttons. [Window check](../../window/checks/repos.py) | S |
| Light, dark, or same as the Mac; a Mac menu at the top (Rust has only the default one) | keep | done, Settings and the menus | S |
| Learn page that explains the words | merge into short help next to each word | missing | S |
| Error screen with Reload | keep; the window must survive the Blood program ending badly | missing | S |
| "Your data is from a newer version" screen | keep, one line in the choices file | missing | S |
| "We saved your unsaved edit" notice at start | drop: it existed because folders were moved under the editor | missing | S |

### Keeping the list fresh, and settings

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| The list changes by itself when a skill file or agent setting changes | keep, with Blood's `watch` package or the window's own file events | missing: each command looks once | M |
| Sync button with last time and error | merge: look again on focus and after each change; show a button only on failure | missing | S |
| A full look at the disk every 30 minutes, after sleep, and each new hour so that use counts stay right | merge: look on focus, plus one slow timer | missing | S |
| Progress lines while scanning | merge: a look takes about 8 ms; keep one line for reading history | missing | S |
| Told when macOS blocks Desktop, Documents or Downloads, and where to allow it | keep | missing | S |
| Choose which agents are shown and searched for projects | keep | done, Settings uses `agents settings` | S |
| Connect an agent to Skill Studio (MCP): button, copy command, copy a prompt | keep; one command does it for all agents | done: `agents connect`, and Settings with a button for each agent. No command or prompt to copy, as the button does it for every agent we know | M |
| Add, pause and remove project folders, also `*` patterns | merge: projects from agent history, plus one list in the choices file; drop patterns | Settings → Manage Repos uses `repo`, `repo add` and `repo hide`. The picker opens a repo with `--repo` | S |
| Offer skills from other MCP servers (experimental) | drop | missing | L |
| Choose the editor that opens a skill | keep: Mac default or one chosen app. `$EDITOR` is mostly a program for a terminal, which the window does not have | done, Settings and Skill → Open in Editor | S |
| Privacy switch, and `telemetry on, off, status` | **ask** (choice 2) | done as a switch in Settings, off at first. Only crash reports are sent | S |
| Send written feedback from the app, command or agent | keep the outcome; until choice 2 is made, open a GitHub issue page | done, Help → Send Feedback | S |
| See version and what's new | keep | missing: no `--version` | S |

### Installing and updating

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| Download a signed, Apple-checked DMG | keep | built, not published: [ship](../../ship/README.md) | M |
| The app finds a new version, downloads it, and restarts on a click | keep, with Sparkle, a common Mac updater | done, with a switch in Settings for looking by itself. It is off from the start for those who turned it off in 0.5.6: [ship-app.md](ship-app.md) | M |
| `npx skill-studio` and `npm install -g skill-studio` | keep: same names, new program inside | built, not published: [ship](../../ship/README.md) | M |
| Plain download of the command | merge: the same file is attached to the release | built, not published: [ship](../../ship/README.md) | S |
| Run on Intel Macs | keep: one file holds both kinds | done, run under Rosetta only, not yet on a real Intel Mac | S |
| Run on macOS 13 and 14 | drop: Blood's program needs macOS 15, which the npm page says | none: older ones show the system's own message | S |

### What the command prints, and work for us

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| Short text: answer first, then rows, then the next command to run | keep | partly: `look` does this | S |
| `--json` on every command | keep; one document with a format number | partly: only `look` | M |
| `--fields`, `--count-by`, `--cursor`, `schema` | drop; keep `--limit` and full JSON for `jq` | missing | S |
| `--help` for all and for each command, with examples; "did you mean" | keep | partly: prints usage but ends with 2, must be 0 | S |
| Exit numbers a script can trust | keep, fewer: 0 fine, 1 failed, 2 wrong use, 3 busy or changed, 4 partial, 130, 141 | partly: 0, 1, 2 | S |
| Errors on stderr, results on stdout | keep | missing: errors go to stdout | S |
| Colour only in a terminal, off with `NO_COLOR` | keep | done | S |
| `watch`, `health`, `report-problem`, `--time` | drop: they were for us, not for users | missing | S |
| Release on a `v*` tag: build, sign, Apple check, draft, verify, publish, npm | keep; both kinds of Mac in one build | written, not active: [release.yml](../../ship/release.yml) | L |
| Crash details with readable names | merge into choice 2 | missing | M |
| Run against a test home (`--home`, `SKILL_STUDIO_FIXTURE`) | merge: set `HOME` | done | S |

Not in the Rust app either, so not needed: a menu bar icon, Mac notifications, links that open the app, and installing the command from the app.

## Two faults seen in the Blood command on 28 December 2026 (built file, temporary home)

- A skill name that holds terminal control codes is printed as is, so a
  downloaded skill can recolour or rewrite the screen. Rust replaces them.
- `--help` ends with exit number 2, and `--version` prints the usage text.

## Behaviour worth keeping

The number after each rule is the line in the Rust file named in its heading or beside it.

**Watching files (`T/skills/skill_refresh.rs`)**

- Start watching before the first look, or edits in between are lost (1609).
- macOS can take from 0.05 to 153 seconds to start a watch. Wait at most 250 ms, look anyway, and look again when the watch is live (84, 2247).
- Clear the "changed" mark before looking, not after (1803). A failed look keeps the old list and tries again after 5 seconds (69, 1835).
- If some folders cannot be read, keep old rows only under those folders, so a real removal still shows (1025).
- Agents write logs all day. Redraw only if the answer changed (1495).
- Group events for 100 ms, and always show the last edit of a burst (49, 1749).
- Ignore editor temporary files and plugin bookkeeping, but never ignore a folder (3396, 3553). A dotfile inside a skill does count (3504).
- Events name the real path, not the link (1682). "Look again" events have no path at all (2143).
- Notice sleep by comparing the clock with uptime; check fully on focus (1769).
- "Operation not permitted" is the macOS privacy block and can be fixed in System Settings. "Permission denied" is not that (3016).

Accepted for now, in the window:

- A build or a download inside a skill's own folder is a change of that skill: one look after the other until it ends.
- A disk that tells macOS nothing, such as some network disks, is read again only by Look Again, after sleep or with the next change elsewhere.
- Git's own files in the folder of a skill that is a checkout cause a look, which changes nothing.
- A link on the way to an agent's folder that is replaced in the tenth of a second between a look and the start of the watch is missed until the next look.
- A folder further above such a link that is moved aside, with another put in its place, is missed until the next look.
- When the folder that holds such a link is closed to the person while the window is open, the old answer stays until the next look.
- When that folder may be passed through but not read, the window follows nothing and says so in its line. Try Again helps once it can be read.
- Where macOS gives an app only a few thousand open files, a link replaced among hundreds of them can bring the same line. Try Again helps.
- Uses are counted from logs, which are not watched. A new use shows after the next count: when Activity is opened, on coming back to it, or with Look Again there.
- A row of the history has names of skills and not their folders. With several copies of one name it opens the one for the whole Mac.
- In Activity a skill that is not in the window's list, such as one of a different repo than the one selected, has its numbers but no link.
- When the count at midnight fails, the calendar keeps yesterday as its last day, and calls it today, beside the message that says why. The next count that works puts it right.
- A change made in the window is heard from the disk too, so one look follows it.
- When the program still fails after the one try by itself, the next change on the disk or Try Again asks it again.

**Window**

- Subscribe to changes before the first read; the newer result wins (`D/hooks/useSkillSnapshot.ts` 44).
- A sync is finished only when a newer result arrives (`D/lib/sidebar-nav.ts` 36).
- A background error never opens anything by itself (`D/components/Sidebar/Sidebar.tsx`).
- Going back returns to the same scroll place and row (`D/App.tsx` 163), never reopens a dialog, and skips removed skills (`D/lib/nav-history.ts` 47, 78).
- Cmd-K works while typing; other shortcuts do not, nor under a dialog (`D/hooks/useAppShortcuts.ts` 22).
- Ask before leaving unsaved edits, but not when there is nowhere to go (`D/store/appStore.ts`).
- Escape must not close a form while someone composes Japanese or Chinese text; failed feedback keeps the draft (`FeedbackSection.tsx` 73).
- First run never traps the user: failed detection or saving still continues (`D/hooks/useFirstRun.ts` 151), and `telemetry off` from a terminal while the screen is open wins (`T/skills/harness_first_run.rs` 129).

**Finding and starting other programs**

- An app opened from Finder gets a tiny `PATH`. Ask the login shell, put markers around the answer because shell files print banners, and use a time limit (`H/tools.rs` 70, 83, 127). Sort versions as numbers: v10 is after v9 (329).
- It also gets only 256 open files; 438 skills once hit that (`docs/capabilities.md`).
- Running `/usr/bin/git` without Apple's tools opens an install window. Ask `xcode-select -p` first (`C/requirements.rs` 206). GitHub "signed in" can still be refused; that needs its own message (250).
- Do not use `open -t`: it starts TextEdit, which refuses folders. Quote the path so that `$(...)` in a folder name is not run (`T/skills/skill_editor.rs` 272, 337).
- Connect agents to the program on this Mac, so nothing is downloaded and Codex, which waits only 10 seconds, has it in time. Only from the folder of npx it is `skill-studio@latest`: the bare name can pick a local package. Claude Code refuses a name that it has, so there remove, then add, from the home folder (`T/skills/skill_mcp_connect.rs` 16, 23, 136).

**Updating and installing**

- A failed check must never say "up to date" (`T/skills/skill_update.rs` 49). Never install without a click (109). After a failed install, show the error and do not keep a restart button that has nothing to install (293).
- npm can skip the platform package silently, and npx then reuses the broken install. The launcher repairs it, prints that on stderr because MCP uses stdout, and passes signals on (`packages/npm/skill-studio/bin/skill-studio.js` 74, 83, 135).

**Printing (`CLI/output.rs`, `CLI/text.rs`)**

- Replace control characters in text; JSON keeps them, escaped (output 66, 110).
- A closed pipe ends quietly with 141; a full disk is an error, 74 (output 32).
- Never say "nothing found" if a folder could not be read (text 26, 45).
- People who came by `npx` get `npx` commands in hints (text 323).

**Privacy (`H/telemetry.rs`), if anything is sent**

- Send where it crashed, never the message: messages hold paths (494).
- Check the switch again right before sending (363). An unreadable settings file means off (1112). `DO_NOT_TRACK=1` and `CI` force off (1128).
- Do not follow redirects: a sign-in page looks like success (`H/telemetry/feedback.rs` 243).
- A failed Blood run-time check ends the process without clean-up, so the window or launcher must be the one that notices a crash.

**Releasing (`.github/workflows/release.yml`)**

- Missing Apple secrets must fail the build; an empty value counts as set (172).
- Keep a draft until every file is checked on a signed Mac (271).
- Read Apple's answer from its JSON, not the exit number (399). A bare command file cannot carry the Apple ticket (391). Use tar: zip loses the run bit (417).
- Publish npm platform packages first, wait until they can be downloaded, then the main one (`wait-for-npm.sh`). README commands must exist (366).
