# The build order

How the Blood version gets to everything Skill Studio does today, in 41 steps. Made on 28 December 2026 from the seven
files in this folder, [architecture.md](../architecture.md) and the code of branch `beta` at commit `9be0e0f`. Where the
files disagreed, the code or a test on this Mac decided; see [the list](#where-the-files-disagreed). It also
replaces "Order of work" and "Left out for now" in architecture.md.

## 1. The window

**A thin window written in Swift, Apple's own language for Mac apps. It starts the Blood program and shows its JSON.
Every rule about skills stays in Blood.**

- **Why not a window drawn by Blood.** [The trial](proof-ui.md) works and is fast: open in 0.3 to 0.6 s, 219 real
  skills. But this app is for reading and changing texts. There, text cannot be selected or copied, a paragraph cannot
  hold bold words or links, VoiceOver (the Mac's screen reader) hears wrong states, and there is no ready editor for
  long text. All four are open in Blood ([#477](https://github.com/anomalyco/blood/issues/477),
  [#3273](https://github.com/anomalyco/blood/issues/3273), [#3000](https://github.com/anomalyco/blood/issues/3000),
  [#2249](https://github.com/anomalyco/blood/issues/2249)).
- **Why not today's React screens.** They would come fastest, but they keep 36,800 lines and three languages. Many of
  those screens show parking and splitting, which are gone.
- **It is proven.** [A real Swift window](proof-swift.md) does each thing the Blood window failed at, and stays right when the
  program crashes, hangs or prints half an answer. Step 27 grows it into the app. `explore/ui` is no longer needed.
- **All other work stays in Blood.** [The nine trials behind the window](proof-services.md) all ran: git, watching
  files, large logs, settings edits, and packing, signing and updating a Mac app. For web requests we use the Mac's
  `curl`, because Blood's own encryption is not audited.

## 2. What is dropped

- Everything that moves folders to turn a skill off: park, unpark, split, one copy per agent, restore, discard, `away`,
  turning one linked folder into many links, and the notice about an edit saved while its folder was moved.
- The fourth state, "only the agent may start it". We show it when an author set it and do not offer it.
- The `--global` consent flag, because off by name is now the rule.
- An editor inside the app (it opens yours), the Learn page (short help beside each word), the `sessions` command.
- Predicting an agent's skill list, about 4,000 lines. We show the list the agent wrote down.
- Review dates, skills offered by MCP servers (programs that lend tools to an agent), and the list of hooks and
  MCP servers. None helps to decide anything about a skill.
- The guess that a session should have used a skill and did not. It was right 63% of the time and found 29 of 66.
- The check of Node, GitHub and the network at first run. A command that needs a tool says so and names the fix.
- Choosing how each skill is installed, or a link or a copy for each agent (question 2 decides one way for all).
- The event database, scan caches, `watch`, `health`, `schema`, `capabilities`, `report-problem`, `feedback` in the terminal, `--fields`,
  `--count-by`, `--cursor`, and wildcards for repos.
- One choice for a whole source (`[sources]` in architecture.md). The Rust app has none, and `set a b c off` takes several names.
- Install counts on installed skills, the "Installed" tab in Browse (the skill list shows the same), and macOS 13 and 14.

### Where the files disagreed

| Question | One file | Another file | What holds, and how I know |
|---|---|---|---|
| Intel Macs | [shell.md](shell.md): drop | [proof-services.md](proof-services.md): works | Keep. The test app's file holds both kinds (`lipo` says `x86_64 arm64`). Dropped only if step 33 fails on a real one |
| OpenCode's database | proof-services: `sqlite3 -readonly` changes nothing | [usage.md](usage.md): it can create files | Neither. Tried here: with the two side files it updates the time of `-shm`; without them it cannot open the file at all, and `uses` says OpenCode is not known. So: side files there, `-readonly`; not there, `immutable=1` |
| `away`, and moving folders in `change` | [install.md](install.md): done, keep | [switching.md](switching.md): drop now | The command went in step 20: `remove PATH`. The folder edit (`Swap`, `core/change/change.blood:36`) stays, since add, update and remove need it |
| Turning a skill off in the desktop app of Grok Build | architecture: not possible | switching: possible for all agents at once | Possible as off for all: both header lines hid it in the real app. Off for Grok Build alone is refused where the app is here |
| Choices in one repo | architecture: not stored | switching: stored | Stored, because two agents keep them by path |
| List of hooks and MCP servers | [library.md](library.md): drop | usage: keep, late | Drop |
| Connect agents over MCP | shell: keep | usage: no server at first | Keep, as step 38, over the same answers as the commands |
| Updating the app | shell: Sparkle, a common Swift tool | proof-services: our own 92 lines | Our own. It reads the update list that 0.5.6 already reads |
| Macs below macOS 15 | proof-services: they stay on the old app | the code of 0.5.6: no check for the macOS version found in its updater | They would be offered an app that cannot start. See the note on shipping |
| Our own TOML editor | proof-services: use Blood's `toml` package | | Keep ours in this plan. It refuses an edit that changes anything else, and has checks for that. Look again when it next needs work |

## 3. The parts, and what is fixed first

Each part is one Blood package in `core/`. "New" ones come with the step that first needs them.

| Package | Owns |
|---|---|
| `agents` | One row for each coding agent: folders, settings files, what it obeys. No disk |
| `disk` | The only code that reads or changes files. An error is never "nothing there" |
| `facts`, `scan` (new) | `facts`: the plain tables and reading a setting from a text. `scan`: fills them from the disk. Split in step 4, so that `view` and `plan` need no disk rights |
| `keys` | Changes one key in a TOML, JSON or YAML text and nothing else |
| `view` | The state of each skill for each agent, why, and every problem. The only set of rules |
| `wants` (new) | The choices file `~/.agents/wants.toml` |
| `plan` | A wish becomes edits, or a sentence that says why not |
| `change` | Saves, makes, undoes and settles edits |
| `uses` | Counts from the agents' logs, and the record that outlives them |
| `links` (new) | Which skills a skill names |
| `tools` (new) | The only code that starts `git`, `curl`, `npx` and `claude` |
| `sources`, `fetch`, `installers`, `plugins`, `store` (new) | Who installed a skill; its files from git; running an installer; Claude Code's plugins; skills.sh |
| `answer` (new), `app` | `answer`: what each command says, as text and JSON. `app`: one file per command and one table of commands |
| `report` (new) | Sends a crash report, if that is wanted |
| `window/`, `ship/`, `skill/` (new, outside `core/`) | The Swift app; packing and signing; the skill for agents |

**Fixed before agents work side by side.** The step in brackets writes each one. After that a change to it is a step of
its own. The types below pass `blood check` on 0.0.26 as a sketch, and an answer and an edit turn into JSON.

```blood
// facts (1): one reader of settings, from text. The look uses it, and so does the check of an edit that is not written yet.
pub fn switches_in(a: agents.Agent, file: str, text: str) -> Option<Vec<Switch>>
pub enum Means { Name { pattern: str }, Path { real: str, spelled: str } }
pub struct Switch { agent: u64, file: str, means: Means, value: str, repo: str }    // repo is "" for the whole Mac

// uses (2): one use. `folder` is the project the session ran in.
pub struct Hit { skill: str, session: str, folder: str, at: i64, kind: Kind }

// answer (3): the same frame around every answer. `form` goes up when a field changes its meaning.
pub enum End { Done, Failed, WrongUse, Busy, Partial }                              // exit numbers 0, 1, 2, 3, 4
pub struct Answer<T> { form: u64, command: str, end: End, said: str, next: Vec<str>, undo: Option<str>, data: T }

// agents (5): every path already worked out, moved folders too. `scan.here` calls it with the variables of the run.
pub fn here(home: str, variables: Map<str, str>) -> Vec<Agent>

// change (18): `now` is new. A new folder is first put into the change's own folder, then exchanged with what is there.
pub enum Edit { Keys { at: Spot, sets: Vec<Set> }, Swap { at: Spot, was: disk.Print, now: disk.Print } }

// tools (17): no password questions, no input, always a time limit. `folder` is where it runs.
pub shareable service Tools { fn run(tool: Tool, args: Vec<str>, folder: str, seconds: u64) -> Ran fails { std.sys.IoError }; }
```

The choices file, fixed in step 6. `from`, `path`, `at`, `pin` and `all` can never be the name of an agent. A file with a higher `form` than the program
knows is not changed, and the answer says to update. Steps 12 and 19 use the options.

```toml
form = 1
[skills]
notes = "ask"
pdf = { all = "ask", codex = "off", from = "owner/repo", path = "skills/pdf", at = "<whole commit>", pin = "v1" }
[repos."~/src/shop"]
deploy = "off"
[options]
added_repos = ["~/src/new"]
hidden_repos = ["~/src/old"]
hidden_agents = ["grok"]
no_history = ["grok"]
```

There is no list of trusted sources: a source is known while a skill of it is on this Mac by the person's own records, which the program reads anyway. A list would be a second truth, and one that stays after the last skill is gone.

**The JSON is fixed in [json.md](../json.md)**, from what the Swift trial needed and a review of it. Step 3 builds the frame, the exit
numbers and stopping between edits; step 6 the answer of `set`; step 9 the skills, `show` and `show --diff`. It wins where the sketch above
differs: `data` and `undo` may be null, and `next` holds arguments.

**Rules for every step**
- Read "Behaviour worth keeping" in the file of that area first: [switching.md](switching.md) for steps 1 and 5 to 8, [usage.md](usage.md) for 2 and
  13 to 15, [library.md](library.md) for 4, 9 to 12, 28 and 37, [install.md](install.md) for 16 to 26 and 31, [shell.md](shell.md) for 3 and 27 to 36.
- Every command that changes something has `--preview`, which shows the change and writes nothing.
- After an edit is planned and before it is written, `facts.switches_in` and `view` read the new text. If another setting
  still decides, nothing is changed and the answer names that setting.
- A step touches only its own packages, its own files in `app` and `answer`, and its own file in `checks/`. These lines are
  shared: its row in the table of commands, a new package's line in `core/app/package.blood` and `core/answer/package.blood`, its line in the window's
  sidebar and, for a new package of Blood's, `package.lock`. Who merges second adds them again.
- A program we start (`git`, `curl`, an installer) stays in our process group. The window ends that whole group when a change hangs.
- Which checks a builder, a reviewer and who merges run is in [AGENTS.md](../../AGENTS.md#which-checks-and-when): a part while a step is built, the whole of
  `checks/flow.sh` once on the merged result, and never two at a time on one Mac.
- Checks run in a temporary home with an empty environment. An inherited `CODEX_HOME` would lead a test to real settings.
- Blood's own advice, from [proof-services.md](proof-services.md#good-practice-and-where-core-breaks-it): step 3 splits
  files and names results; step 4 handles read errors, gives `keys` its `caps` line and fixes the compiler version.

## 4. The steps

One step is one branch to review. "Lines" counts code and tests. Scripts named below: `e2e.py`, `two.py` and
`count_uses.py` are in `~/.t3/projects/skill-studio-blood/research/`, which is not in git; the step that uses one copies it to
`checks/agents/` without personal details and changes it as its row says. They need Grok Build, which is not on this Mac now; the step downloads it to a temporary folder.

Steps with the same **round** number can be built at the same time: they touch no common package or file, apart from the
shared lines above. A script compared the "Touches" columns and checked that each step comes after those it needs.
Rounds 1 to 3 are the base. Only one agent builds at a time.

**Finished, in `beta`:**

| Step | Merged | Shown by |
|---|---|---|
| 2 | `116ade7` | 0 differences to a second counter over 1,401 uses |
| Window trial, the start of step 27 | `b020e5a` | [proof-swift.md](proof-swift.md) |
| 1 | `0a52178` | 30 of 30 cases with five real agents; all of `flow.sh` in 36 minutes on a busy Mac, with 164,367 checks after stops at every write and none failed |
| 3 | `2143634` | [json_cases.py](../../checks/json_cases.py): 21 of 21; `cuts.py` holds every exit number against the disk, 164,367 checks, none failed |
| 33 | `bb93789` | [install.py](../../checks/install.py): 5 of 5 on an Apple chip and under Rosetta; one package without a starter, tried with npm, pnpm, Yarn and Bun, and updating the real 0.5.6. Not published: see [ship](../../ship/README.md) |
| 4 | `414bae3` | [json_cases.py](../../checks/json_cases.py) closes folders, links, settings and files in turn: each is named, and no write goes past it. The real home shows the same 226 skills. `cuts.py`: 164,367 checks after 1,155 stops, none failed |
| 13 | `337502c` | A second counter in Python gives the same numbers on a copy of the real logs, 0 differences over 1,252 logs; [period_cases.py](../../checks/uses/period_cases.py): 22 of 22 |
| 16 | `290da2f` | [sources.py](../../checks/sources.py): 35 of 35, and with `--tools` 8 of 8 against the real dotagents, `npx skills` and Claude Code; on the owner's Mac the same numbers as a count by hand: 104 skills from dotagents, 6 from `npx skills`, 55 from plugins, 121 by hand |
| 5 | `1c77c55` | [e2e.py](../../checks/agents/e2e.py): 51 cases with five real agents and no miss, among them moved folders, each form of OpenCode's settings and what `pi config` writes |
| 17 | `63b0003` | [outdated.py](../../checks/outdated.py): 31 of 31; with `--real` 647 answers about 23 real addresses equal git's own, and of 159 installed skills none is called edited |
| 14 | `cf12607` | [moved_cases.py](../../checks/uses/moved_cases.py): 33 of 33, five agents in their usual and in a moved folder; [grok.py](../../checks/uses/grok.py): the real Grok Build 1.0.122, 6 of 6, a use and a use in a fork are 2 |
| 8 | `83c0644` | `cuts.py`: 169,778 checks after 1,538 stops, none failed, among them stops of `undo` and `redo` followed by an edit of the person's; every order of undoing three choices of one skill equals a fresh home with what is left |
| 6 | `f3f2790` | All of `flow.sh`: 26 of 26, and `cuts.py` with 189,837 checks after 1,708 stops, none failed; [json_cases.py](../../checks/json_cases.py): 94 of 94; 68 orders of undoing changes of one skill for one agent and for all, each equal to what is left |
| 24 | `b9f6f36` | All of `flow.sh`: 26 of 26, and `cuts.py` with 189,837 checks after 1,708 stops, none failed; [plugins.py](../../checks/plugins.py) with the real Claude Code: 18 of 18, among them a repo whose own settings decide, a stopped `remove`, and `redo` after one |
| Moved folders, and the folders pi's settings name | `3b4f75a` | All of `flow.sh`: 26 of 26, and `cuts.py` with 189,837 checks after 1,708 stops, none failed; 49 cases with the real pi and moved folders, no miss |
| 18, and offering only what works | `3abce6e` | All of `flow.sh`: 26 of 26, and `cuts.py` with 225,987 checks after 2,075 stops, none failed; [json_cases.py](../../checks/json_cases.py): 130 of 130; real Claude Code, Codex, pi, OpenCode and Grok Build offer a skill after `add`, and `undo` leaves no trace |
| 9 | `06ef5fd` | All of `flow.sh`: 26 of 26, without `cuts.py`, since nothing that writes files changed; [json_cases.py](../../checks/json_cases.py): 155 of 155; in a copy of the owner's home `list --agent codex --state auto` has the names of `codex debug prompt-input` but for the 4 skills built into Codex, and `list` and `uses` agree on 317 names and their numbers |
| 20 | `cff97cd` | All of `flow.sh`: 26 of 26, with 234,550 checks after 2,219 stops in 22 commands and none failed; after the last changes, none of them in the part that writes, once more without `cuts.py`; [json_cases.py](../../checks/json_cases.py): 194 of 194; with real agents 5 removals and 8 installs with 0 misses |
| 7a | `11abcee` | All of `flow.sh`: 26 of 26, with 234,550 checks after 2,219 stops in 22 commands and none failed; after the last changes, none of them in the part that writes, once more without `cuts.py`; [json_cases.py](../../checks/json_cases.py): 216 of 216; [repos.py](../../checks/agents/repos.py): five real agents in repos with settings of their own, 40 of 40 |
| 10a | `d1ed129` | All of `flow.sh`: 26 of 26, with 250,681 checks after 2,358 stops in 24 commands and none failed; [json_cases.py](../../checks/json_cases.py): 242 of 242; the header cases of [e2e.py](../../checks/agents/e2e.py): 162 headers read by five real agents and by this program, with 0 misses, and those that `fix` mends load after it |
| 10b | `8669bdf` | All of `flow.sh` but `cuts.py`, as nothing here writes: 26 of 26; [json_cases.py](../../checks/json_cases.py): 249 of 249; the samples of the Rust app are all found, and nine planted in a copy of the real skills at the right line. The 520 scripts of that copy give no warning, so there was none to open and judge |
| 27 | `7a6315d` | `window/run.sh test`: 10 of 10; the names in the window equal `list --json`, 202 of 202 in a made-up home and 347 of 347 on the owner's Mac, where nothing was written; Off, Undo and Redo pressed through the accessibility interface leave the same bytes as before |
| 7b | `f5c0453` | All of `flow.sh`: 26 of 26. `cuts.py`: 263,863 checks after 2,403 stops in 25 commands. Three of them were odd, since `flow.sh` ran it below its own home folder, whose skill of the same name OpenCode took. In a folder of its own that case passes, 14,934 of 14,934; [json_cases.py](../../checks/json_cases.py): 271 of 271; [repos.py](../../checks/agents/repos.py) with five real agents: 49 of 49 |
| 19a | `58c7b79` | With 20b: all of `flow.sh`, 26 of 26, and `cuts.py` with 350,162 checks after 3,692 stops in 25 commands, none failed; [add_git.py](../../checks/add_git.py): 23 cases, 0 wrong, and with `--real` six public repos, 0 wrong |
| 20b | `910b2cf` | The same run as 19a; [json_cases.py](../../checks/json_cases.py): 296 of 296, among them the 21st removed folder that goes to a stand-in for the Trash and every way back from there |
| 29 | `693bf83` | All of `flow.sh` but `cuts.py`, as nothing that writes changed: 26 of 26; `window/run.sh test`: 14 of 14; an edit shows in the open window after at most 0.25 s, and 45,007 writes to agents' logs in ten minutes caused no look. Since 28c it also looks when the person comes back to the window, as macOS loses changes while many programs write |
| 19b | `8b7ff6d` | All of `flow.sh`, 26 of 26, and `cuts.py` with 372,713 checks after 4,009 stops in 27 commands, none failed; [add_git.py](../../checks/add_git.py): 48 cases, 0 wrong. Several names in one `add` are step 19c |
| 11 | `fe17e83` | [json_cases.py](../../checks/json_cases.py): 315 of 315; `show` of the 341 names on a real Mac takes 0.11 s and has 106 starts, 99 reads and 386 mentions; `remove` of a whole source names who needs one of its skills |
| 12a | `7fc10d4` | All of `flow.sh`, 26 of 26, and `cuts.py` with 387,644 checks after 4,111 stops in 28 commands, none failed; [json_cases.py](../../checks/json_cases.py): 342 of 342; on a real Mac `repo` found the repos that 275 folders in the agents' logs lead to, held against a second count by [repos.py](../../checks/uses/repos.py), and `list --all-repos` takes 0.26 s |
| 21a | `3644c71` | All of `flow.sh`, 26 of 26, and `cuts.py` with 393,926 checks after 4,408 stops in 30 commands, none failed, on the head that joined 21a and 12b; [add_git.py](../../checks/add_git.py) `--update`: 27 of 27; a skill of a real public repo has the git folder hash of that repo after the update, and stays on `ask` in real Codex and Claude Code |
| 12b | `3644c71` | The same run; [json_cases.py](../../checks/json_cases.py): 366 of 366. What was chosen for a hidden agent holds over an update |
| 30a | `3644c71` | `window/run.sh test`: 19 of 19; each of 30 days, and the busiest one by hour, skill and repo, equals `uses --json`; from the data to the drawn page 63 to 68 ms with 440 skills and 19,452 uses |
| 15a | `5c82c13` | All of `flow.sh`, 26 of 26, and `cuts.py` with 403,051 checks after 4,569 stops in 32 commands, none failed, on the head that joined 15a and 22a; [json_cases.py](../../checks/json_cases.py): 0 wrong. On a real Mac, read only: 15 pieces of advice, and 73 skills held back with their reason, in 0.25 s |
| 22a | `5c82c13` | The same run. After our `remove` the real dotagents 3.5.0 and 2.2.0 and `npx skills` 1.13.1 and 1.6.0 leave the skill gone, and after our `undo` every byte is back |
| 22b | `f17928f` | All of `flow.sh`, 26 of 26, and `cuts.py` with 412,204 checks after 5,047 stops in 34 commands, none failed; [add_git.py](../../checks/add_git.py): 0 wrong. After our `update` the real dotagents 3.5.0 and `npx skills` 1.13.1 change no file |
| 15b | `f17928f` | [e2e.py](../../checks/agents/e2e.py), `claude-limit` and `codex-limit`: lists that were cut have every description after `limit AGENT all`, as the real agents wrote them; [json_cases.py](../../checks/json_cases.py): 406 of 406. It writes by the same change as the others, so `cuts.py` has no case of its own for it |
| 21b | `7d052ea` | All of `flow.sh`, 26 of 26, and `cuts.py` with 417,392 checks after 5,374 stops in 35 commands, none failed, on the head that joined 21b and 30b; [add_git.py](../../checks/add_git.py) `--update`: 0 wrong |
| 30b | `a2a4ebe` | The same run. `window/run.sh test`, `HistoryTests`: every past change in the window has the program's own way back or its reason |
| 26 | `1d14241` | [find.py](../../checks/find.py): 23 of 23 against a server of its own, which sees the typed words, the number and fixed headers, and nothing else; the first ten names were those of skills.sh |
| 28a | `e2b60db` | [json_cases.py](../../checks/json_cases.py): 0 wrong; Home names what `look --json` names, in 0.5 to 0.8 s with 401 skills |
| 28b | `ea24912` | `window/run.sh test`: 33 of 33; the numbers on the page of an agent equal those of `limit`, `uses` and `look`, and a change made there is undone there, byte for byte |
| 28c | `d9a7bfc` | `window/run.sh test`: 43 of 43; filters and sort in the list and the grid of skills by agents, with a change made in the grid and undone there, byte for byte |
| 23a | `170f698` | All of `flow.sh`, 26 of 26, and `cuts.py` with 428,875 checks after 5,832 stops in 37 commands, none failed, on the head that joined 23a and 28c; [own.py](../../checks/own.py): 0 wrong, and with `--real` the installers' own next run leaves an edited skill as it is |
| 10a, again | `d15bb9f` | OpenCode 2.7.0 loads headers that 2.6.7 refused, so each agent has a reader of its own now in place of one table of faults. [json_cases.py](../../checks/json_cases.py): 419 cases, 0 wrong; 244 to 250 headers read by each of five real agents and by this program, 0 misses |
| 34a | `24bde6f` | [app.py](../../checks/app.py) `--open`: 47 of 47, with the app opened as an Apple and as an Intel program (Rosetta) and its list loaded, and each thing that must stop a release stopping one; [install.py](../../checks/install.py): 5 of 5; `window/run.sh test`: 43 of 43. Real signing, Apple's check, the workflow on GitHub, macOS 15 and a real Intel Mac are not tried yet |
| 34b | [Mac updater](https://github.com/sergical/skill-studio-blood/commit/e80288eb0e775b117f32c486dd99883ddd15ad05) | On the merged build, 50 window tests, 34 [updater checks](../../checks/update.py) with real buttons and 5 [installation checks](../../checks/install.py) passed. The test app restarted on the selected build in its temporary home. Cancel followed by an immediate retry failed with the previous installer and passed with the fix. These runs use throwaway keys. The upgrade from the Rust app and the older Mac check still need the bridge release described in [the shipping plan](ship-app.md). |
| 23b | [Merge my edits](https://github.com/sergical/skill-studio-blood/commit/604383f6a3ffd6c30395e2184bc474c5832b19f8) | On the combined build, 42 [own and merge checks](../../checks/own.py) and 59 [update checks](../../checks/add_git.py) passed. Edits made during the download and changes to executable permissions are covered below. |
| 19, 21, 22 | [Reported sources](https://github.com/sergical/skill-studio-blood/commit/6e71506719a622e1d39fec31f2400bce60753299) | All 11 [reported source checks](../../checks/add_git.py) passed. Git was never called for a refused source. Allowing a fetch still required trust to install. A bulk update fetched only the clean neighbour. |
| 32a | [Choose agents and history](https://github.com/sergical/skill-studio-blood/commit/cbd04d59361b9a94cc04a67e4f451d19596542e4) | 50 Mac window tests passed. In the running app the first launch found a moved agent, counted one test session only after consent and remembered the choice on relaunch. Turning history off hid Activity. After a read or save failure, Continue opened Skills without counting sessions or overwriting choices. |
| 25a | [Share and export](https://github.com/sergical/skill-studio-blood/commit/99198965d73e26971b32a2caa60d348ba85b6a98) | [Sharing checks](../../checks/share.py) reproduced the sender’s two folders, including links and executable bits. Local edits stayed private, and the exported pack included them only on request. Export refused a destination that would revive a broken link. All 427 [JSON checks](../../checks/json_cases.py) passed. |
| 38 | `skill-studio mcp` | [mcp.py](../../checks/mcp.py): 19 of 19, with the answers of four tools held against `--json`, answers too long for an agent, values that a tool does not take, a shell that does not tell where the folders are, a server started in `/` whose folders only the shell names, and one in a terminal. Real Claude Code and Codex, each with this server alone, listed the skills of a temporary home, turned one off, and undid it by its ID. Not built: a button that connects it to an agent |
| 37, one skill | Window: act on one skill with the mouse | [acts.py](../../window/checks/acts.py): in the real app Mend, Update, Keep as My Own and Remove each made the files that the command makes in a second home, an edited skill was not written over, and one Undo brought a removed skill back byte for byte. The window's own tests: 51 of 51. Also there: Compare shows how the copies of a skill differ, and a button turns the plugin of a skill on or off; pressed in the real app, it wrote `enabledPlugins`, and Undo gave the settings file back byte for byte |
| 37, several skills | Window: one switch, one command and one export for the rows that are chosen together | [acts.py](../../window/checks/acts.py): in the real app one switch and one removal of three skills each made the files that the command makes in a second home, and one Undo took each back byte for byte. Export wrote the pack that the command writes |
| 31, add | Window: add skills from a repo or a folder with the mouse | [acts.py](../../window/checks/acts.py): in the real app two skills of a repo, chosen from its list and read before, made the files that `add` makes in a second home, and one Undo took both away byte for byte. The same for a folder on this Mac, whose text and hidden code the sheet shows first. The button does exactly what the preview told: `add` takes `--as-previewed` too. |
| 31, Sources | Window: where skills are from, what is newer there, asked at the start, every 6 hours and by a button, and Update and Remove of a whole source | [acts.py](../../window/checks/acts.py): in the real app Update and Remove of a source made the files that `update` and `remove` make in a second home, and one Undo each took them back byte for byte. [add_git.py](../../checks/add_git.py) `--hosts`: with `team/kit` on GitHub and on GitLab, a whole address changes only its own, a skill that became the person's own stays with its host, and an old record without an address is looked up nowhere. Each source has an ID, by which the window asks: with two installers, two records in one repo or two hosts, only the one on screen changes. The sidebar shows how many skills are newer, on every screen |
| 31, Browse | Window: search skills.sh, see the most installed skills, and read one before adding it | [acts.py](../../window/checks/acts.py): in the real app, against a server of its own, a search showed its skills, one was read and added, and one Undo took it away byte for byte. The search is in the sheet Add Skills and no screen of its own, since both lead to the same reading before adding. It has its own field, which the person chooses: a folder name typed as a source is sent nowhere. A skill that is in no repo on GitHub says so and has no button |
| 31, a pasted text | Window: a text that the person has becomes a skill | [acts.py](../../window/checks/acts.py): in the real app a pasted SKILL.md made the files that `new` makes in a second home, and one Undo took it away byte for byte. A text without a header is refused with the lines it needs, and stays in the sheet |
| 32, Settings | Window: colors, the editor that opens a skill, whether the app looks for new versions, and feedback on GitHub | [setup.py](../../window/checks/setup.py): in the real app Cancel kept nothing, and Save kept the colors and the editor for the next start. By hand: a skill in a folder called `$(touch x)` opened in TextEdit and nothing ran; light and dark were looked at; with an address for new versions the switch was off for a home where 0.5.6 had it off, and stayed on after it was turned on. macOS keeps an app's own settings in the real home also in a test, so the check puts them back |
| 32, Cmd-K | Window: one field finds each skill, place, agent, repo and action, and what needs the person | [acts.py](../../window/checks/acts.py): in the real app Cmd+K, words and Return led to a skill and to a sheet. By hand: the second row by the arrow key, a click, an agent, and a problem, which leads to its row on Home. It works while the person types and not under another sheet. It leads only to what the window has elsewhere |
| 38, connect | `skill-studio agents connect`, and Settings with a button for each agent | [connect.py](../../checks/agents/connect.py): 20 of 20. Real Claude Code, Codex, OpenCode, pi and Grok Build each added the server by their own command, in a temporary home, and Claude Code and pi themselves reached it. A second copy of the program took the place of the first in all five. One without its program was named while the other was connected. In the real app two were connected with the mouse, one of them from the entry that 0.5.6 writes. The desktop app of Grok Build has no such command and asks the person itself: only its address was checked |
| 13 and 14, `pulls`, and the review of the steps from 34 on | `9363d41` | Astra reviewed the last six changes in three rounds: 13 findings, all fixed, the last one after the third round. Most were about connecting agents: an entry with settings of the person's own is not replaced now. On one program: all of `flow.sh`, 26 of 26, with 464,495 checks after 6,509 stops and none failed; [e2e.py](../../checks/agents/e2e.py): 122 cases, 0 misses; `json_cases.py`, `mcp.py`, `connect.py`, `pulls_cases.py`, `install.py`, `app.py`, `update.py`, `acts.py` and `setup.py` with nothing wrong; 53 of 53 window tests |
| One Grok Build: its desktop app and its program for the terminal are one agent | `df50f83` | Astra reviewed it in three rounds: 22 findings, all fixed, the last ones after the third round. Two of those have a test, and one was tried by hand. On one program: all of `flow.sh`, 27 of 27, with 464,495 checks after 6,509 stops and none failed; [e2e.py](../../checks/agents/e2e.py): 117 cases with five real agents just before the last fixes, and the 15 of Grok Build again after them, 0 misses; `json_cases.py`, `moved_cases.py`, `mcp.py`, `connect.py` and [grok.py](../../checks/uses/grok.py) 0 wrong. The window: 53 of 53, and `setup.py` and `acts.py` in the real app |
| Undo of what the earlier app changed, `eval`, `open`, and the old commands that name the new ones | `85dce13` | Astra reviewed the history in three rounds, and the three commands in three more. All that must or should be fixed is, but for one rare case: `eval` counts a case whose `graders:` holds only a comment. The last fix of each part came after its third round and was tried by hand. One finding was older than this work: after off and ask for one agent the app said "Not what you wanted" of a choice just made. On one program: all of `flow.sh`, 27 of 27, with 464,495 checks after 6,509 stops and none failed, in two goes; [earlier.py](../../checks/earlier.py) 24 of 24; `json_cases.py`, `mcp.py`, `share.py` and [eval.py](../../checks/eval.py) with nothing wrong; 53 of 53 window tests |
| Bold headings in a terminal, a command for a slip, the last sessions of an agent in the window, and how to turn a skill off in Grok Build's terminal alone | `40f59d2` | Astra reviewed it in three rounds: 9 findings. Seven are fixed, the last one after the third round and tried by hand in six cases. Two were left as they are: an empty `NO_COLOR` is as if it were not set, as its convention has it, and a heading that is itself indented stays plain. On one program: all of `flow.sh`, 27 of 27, with 464,495 checks after 6,509 stops and none failed, in two goes because a restart of the Mac's T3 Code ended the first. The window's tests 53 of 53, old history 24 of 24. The check with five real agents ran on `04bc80c`, before the headings: 117 cases, no miss |

After each merge, on the program built from `beta`: `json_cases.py`, `flow.sh`, `checks/agents/e2e.py` with five real agents, and `install.py`. Last on all steps up to the pasted text together (`dcc2bf3`, 31 December), one program for all of it: `flow.sh` 26 of 26 lines with 464,495 checks after 6,509 stops in all 45 parts of `cuts.py`, `json_cases.py` 0 wrong, 122 cases of the five agents with 0 misses. `cuts.py` ran in two goes, the second from the parts the first had kept. Settings, Cmd-K and `agents connect` came after it. Before that on 28c, 23a and the header readers together: 0 wrong, 26 of 26 lines, 117 cases of the five agents with 0 misses, 5 of 5, `repos.py` 49 of 49, `add_git.py` and `own.py` 0 wrong, the window's 43 tests, 115,999 checks after 1,170 stops in ten cases of `cuts.py`, and the checks of steps 13, 14, 16, 17, 24 and 26.

**One change of its own, after steps 5 and 8. Built:** a run reads the variables that move an agent's folder once, `scan.here(home, variables)` works out every agent, and that list is passed on as `who` to `scan.read`, to `change`, to the history and to the count of uses. It is a value and not the service first planned: nothing asks for it a second time, and a test gives a list. `change` compares a file with all of an agent's `settings`, and undo asks what all of them say together. Checked: with `CODEX_HOME` moved, a skill turned off, the list changed by hand and undone, every other skill stays as it was.

**Then, on top of that. Built:** the extra folders that pi's own settings name (`skills` with a path that has no sign), of skills or one skill's own, are folders pi reads, before its usual ones as in pi itself. Checked with the real pi 1.12.0: with such folders `look` has every skill it lists and no other, `uses` counts them, `set x off --agent pi` is off there, `auto` brings it back, and undo is to the byte. Off that a `+path` in the list would undo is refused, by `redo` too. A folder in the current repo stays the repo's, also when pi's list names it. Still "not known", with the reason: a list that also picks from those folders by a pattern, and an entry that starts with `file://`.

**Condition for step 7, met by 7a:** in a repo whose `.pi/settings.json` names its own folder of skills, `set x off --agent pi` exits 0 today while pi still offers the repo's copy (found in the review of the moved folders, tried with the real pi). Step 7 is not finished until that case, and the same one for each other agent that reads a repo's settings, is off for real or is refused with the file named. It holds for `apply` and `redo` too.

**Condition for step 7, met by 7a:** pi leaves out a repo's skills until the person trusts the repo, while `show` and `add --here` said it has them (found in the review of step 18). Grok Build does the same. Codex 0.180.0 does not, which this plan said before: its list has a repo's skills with no entry for the repo and with either answer, in `codex exec`, `codex debug prompt-input`, its `skills/list` and its own screen.

**Condition for step 22b:** a dotagents source with the name `*` brings every skill it has, and `dotagents install` then writes over a skill of the same name that the person wrote by hand (tried with dotagents 3.5.0). `update` does not run it, so it writes over none; it must also not add a skill that `agents.lock` does not have.

**For step 7, measured while the Rust app got the same** ([PR #1154](https://github.com/sergical/skill-studio/pull/1154), `opencode_config.rs`, checked against OpenCode 2.6.7 in 102 cases):
- OpenCode's own agents (`build`, `plan`, `general`, `explore`, and any the person adds) can each have rules about skills: under `agent`, `mode` or `agents` in a settings file, or in the header of a Markdown file in `agent/`, `agents/`, `mode/` or `modes/`. An agent's own rule goes before the general one, also one in the user's file. A skill is off for OpenCode only when none of them loads it; otherwise say which one does. `explore` has no skills until a rule gives it some. We do not read these yet, not for a global skill either.
- OpenCode takes settings from every folder above the project, up to `/`.
- Claude Code takes `.claude/settings.local.json` from the top of the git repo for every folder below it, and that one goes before the project's own two files. It does not take `settings.json` from there. pi reads only the folder it runs in.

| # | Round | What you can do when it is done | Touches | After | The one check that proves it | Lines |
|---|---|---|---|---|---|---|
| | | **The base** | | | | |
| 1 | 1 | **Turn a skill off by name**, for all agents or one, and on again: `set pdf off`, `set pdf auto`. Codex row `name =`, pi `!name`, Grok Build by header and folder name, and its desktop app by two header lines (only as off for all). Drop the `--global` flag | `keys`, `facts`, `view`, `plan`, `app`, `checks/flow` | none | `e2e.py` (see above), with `--global` taken out, runs our program against five real agents, 25 cases with links, second copies and reinstall: 0 misses, 3 today; after `undo` every settings file has its old bytes. The desktop app of Grok Build is not in it, so a real session of it is asked once by hand | L 700 |
| 2 | 1 | **Counts that are right, with the project.** Store the folder of each use; fix the eight wrong cases in [usage.md](usage.md#wrong-today); open OpenCode's database when its two side files are gone | `uses`, `disk`, `checks/uses` | none | On a copy of the real logs, a second counter in Python gives the same numbers for every skill and every project. `count_uses.py` is only a start: it reads Claude Code alone, leaves out skills read as a file, and stops on our present output. Each of the eight cases fails before and passes after | M 600 |
| 3 | 2 | **Every answer as JSON**, `--help`, `--version`, exit numbers 0 to 4, errors on stderr, control codes in names replaced. Split `app` into one file per command | `app`, `answer`, `checks` | 1 | Every command with `--json` in a copy of the real home parses in Python; one wrong option and one failed change each give their exit number, with nothing on stdout but the answer; the text of `look` and `show` is the same as before the split | L 700, plus moved lines |
| 4 | 3 | **A look that never says "nothing there" when it may not read.** Links that work, are dead, or cannot be read; macOS privacy blocks named; Claude Code's own `synced` folder skipped | `agents`, `disk`, `facts`, `scan`, `view`, `plan`, `change`, `uses`, `keys`, `app` | 2, 3 | A home with a locked folder, a dead link and a blocked link: each is named, no other skill vanishes, and no `set` goes ahead. The real home's copy shows the same skills as before | L 800 |
| | | **Switching** | | | | |
| 5 | 4 | **The state each agent really has**: moved agent folders (`CODEX_HOME` and the like), `opencode.jsonc`, OpenCode's patterns and newer list, an author's `user-invocable: false`; all folders Grok Build reads: that of its desktop app too (`~/.cursor/skills` and in repos, unless `[compat.cursor] skills = false`), and each folder up to the top of the repo ([xAI's guide](https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/08-skills.md)), checked with `grok inspect --json` | `agents`, `scan`, `facts`, `keys`, `view`, `plan`, `answer/look` | 4 | Real Codex, Claude Code and OpenCode started with moved folders and with each OpenCode form: our state equals what the agent offers. Includes deny in `.json` with allow in `.jsonc` | L 800 |
| 6 | 5 | **Ask or automatic for one agent, and several skills at once**: `set a b ask --agent codex`, one undo. Refuse where agents share the header, and name who else would change | `wants`, `plan`, `keys`, `app/set`, `app/apply` | 5 | Real Claude Code asks, real Codex still picks the skill by itself; one wrong name among three changes nothing; one `undo` brings back all bytes | M 600 |
| 7a | 6 | **A repo's own settings** win over the user's in every agent that reads them, so `show`, `list`, `look`, `set`, `apply`, `undo` and `redo` know them. OpenCode's own agents, and the trust that pi and Grok Build ask for | `agents`, `scan`, `facts`, `view`, `plan`, `app` | 5 | [repos.py](../../checks/agents/repos.py): what `show --json` says, from the top of a repo and below it, beside what five real agents offer there. A repo's `opencode.json` says `permission.skill.x = "allow"`: `set x off --agent opencode` from that repo does not say Done while real OpenCode still offers x there | L 500 |
| 7b | 7a | **A choice for one repo**: `set pdf off --here`, remembered in the choices file and put back by `apply`. Each agent's file is named under "A repo's own settings" in [architecture.md](../architecture.md), and goes into the table of agents with this step | `agents`, `plan`, `wants`, `change`, `app/set`, `app/apply` | 6 | `repos.py`, changed to call `set --here` where it writes the settings itself: off in repo A, on in repo B, for five real agents. Delete the lines, run `apply`, they are back; `undo` leaves both repos clean | M 350 |
| 8 | 4 | **History, and undo of any one change**: `history pdf --limit 5`, `undo ID`, let go of a stuck change | `change`, `app/history`, `app/undo`, `answer/history` | 4 | Three changes, undo the middle one: the other two stay. Stop the program at every write (`checks/cuts.py`): the next command settles it or `history` offers to let go | M 500 |
| | | **Seeing and counting** | | | | |
| 9 | 5 | **Find skills, and the full page of one**: `list --agent codex --state off`, `list --agent codex --not claude`, `show pdf` with description, folder, size, state per agent and why, uses, last changes, `--diff` of copies. An unknown name gives the closest one | `view`, `app/list`, `app/show`, `answer/list`, `answer/show` | 4, 8, 13 | In the real home's copy, `list --agent codex` has the same names as `codex debug prompt-input`; `list --not-used` agrees with `uses` | L 800 |
| 10a | 7 | **Know which agent refuses a skill for its header, and repair it**: the file, the line and why, read the way each agent reads it; `list --problems`; `fix pdf` | `agents`, `facts`, `keys`, `view`, `app/look`, `app/fix`, `answer/skills` | 9 | A skill that real pi refuses loads after `fix`, and `undo` gives the old bytes; the same for each other agent that refuses something | L 550 |
| 10b | 7 | **Know which skill hides code in its files** | `scan`, `view`, `app/look`, `answer/look` | 10a | Every hidden-code warning on the real skills is opened and judged; the Rust test samples are all found | M 350 |
| 11 | 8 | **Who needs this skill**: `show` names both directions, also a link from one skill's folder into another; `set pdf off` and `remove pdf` warn first | `links`, `app/show`, `app/set`, `app/remove`, `answer/show` | 7, 9 | Same answer as `links` of the released 0.5.6 command on a copy of the real home, or each difference explained | M 550 |
| 12a | 9 | **All my repos**: `list --all-repos`, `repo`, `repo add PATH`, `repo hide PATH`, `--repo PATH`; repos appear by the sessions that `uses` reads | `scan`, `uses`, `wants`, `app/list`, `app/repo`, `answer/list`, `answer/repos` | 7, 9, 13 | The repos found equal the folders named inside the real logs that still exist and hold skills, counted a second way. A hidden repo stays hidden after new use | L 600 |
| 12b | 9 | **Which agents count**: `agents` shows those found, `agents hide grok`; stop reading one agent's history. Split off from step 12 | `scan`, `uses`, `wants`, `app/agents`, `answer/agents` | 12a | With Grok Build hidden, no answer names it and no count holds its uses | M 350 |
| 13 | 4 | **Uses for a period, an agent, a repo**: `uses --days 30 --agent codex --here`, or between two dates; `uses pdf` names the last sessions, with project and time; "not known" where no agent that can load the skill left history | `uses`, `app/uses`, `answer/uses` | 3, 4 | Python adds up the same logs for 7 and 30 days and gets the same rows; a home without history says "not known", never 0 | M 500 |
| 14 | 5 | **Uses in Grok Build, and in agents whose folders moved** (`CODEX_HOME` and the like) | `uses` | 5, 13 | Real Grok Build, talking to a stand-in model on this Mac, uses a skill once, then in a forked session: 2 uses, not 3. With `CODEX_HOME` moved, Codex's counts are the same as before | M 450 |
| 15a | 9 | **Advice I can act on**: `advice` names the skills to turn off or to set to ask, each with the reason and the exact command | `app/advice`, `answer/advice`, `uses`, `scan` | 10a, 11, 13, 16 | [json_cases.py](../../checks/json_cases.py), `what_is_worth_changing`: no advice for a skill that is new, needed by another, cut from a list, of a plugin or a repo's own, nor while an agent's history has a gap; an agent without a history stops nothing; each advice runs as it stands and is not given again. On the real home's copy the same holds | M 300 |
| 15b | 9 | **Raise the limit of an agent's list**: `limit claude` and `limit codex`, with undo | `view`, `sources/limits`, `app/limit`, `answer/limit` | 15a | [e2e.py](../../checks/agents/e2e.py), cases `claude-limit` and `codex-limit`: after `limit … all` the next session of each gives its model every description, and after `undo` the settings are the same to the byte. What goes before the person's own file: [json_cases.py](../../checks/json_cases.py), `the_limit_of_a_list` | M 300 |
| | | **Getting and updating skills** | | | | |
| 16 | 4 | **Where my skills come from**: `sources`, `show SOURCE`, and skills a record names that have no folder | `sources`, `app/sources`, `app/show`, `answer/sources` | 4 | On this Mac's records: 104 skills of 12 sources from dotagents, 6 from `npx skills`, 17 plugins, as counted by hand in [install.md](install.md). A damaged record is named, not shown as empty | M 550 |
| 17 | 5 | **What has a newer version**: `outdated`, also when a pinned source has moved on | `tools`, `fetch`, `app/outdated`, `answer/outdated` | 16 | For all 12 real sources, "moved on" equals `git ls-remote`, and each skill's answer equals `git diff` of its own folder between the two commits: a source that moved without touching the skill is not "newer". A source we may not read says "not known". `set ask` on a skill does not count as an edit | L 700 |
| 18 | 5 | **Add a skill from a folder, or write one**: `add ./pdf`, `new pdf`, also `--here`. First edit that puts a whole folder in place | `change`, `app/add`, `app/new`, `answer/add` | 8 | Real Claude Code and Codex offer it; power cut before and after every write leaves all or nothing; `undo` leaves no trace | L 800 |
| 19 | 8 | **Add from git**: `add owner/repo pdf`; without a name it lists what is there, also helper agents it does not install; asks once whether I trust the source; shows a hidden-code warning before anything is placed | `fetch`, `wants`, `sources`, `app/add`, `answer/add` | 6, 10a, 10b, 17, 18 | A skill from a real public repo has the same git folder hash as in that repo; a branch, a pin, an ssh address and a refused login each give the right answer; without Apple's tools it names the fix and opens no install window | L 800 |
| 20 | 6 | **Remove a skill, a whole source, a second copy or a dead link**, with undo. Replaces `away` | `change`, `sources`, `app/remove` | 16, 18 | Remove and `undo` bring back every byte, permission and link. A name that also stands in a repo's own `skills/` folder is left alone there | M 600 |
| 20b | 7 | **Limit what is kept for undo**: the newest 20 removed folders stay, older ones go to the Mac's Trash, and the history says so. Split off from step 20: it is the first code that takes a kept copy away | `change`, `app/history`, `answer/history` | 20 | Remove 21 skills in a temporary home with a stand-in for the Trash: 20 can be undone and the history says why the first cannot. A change that did not finish is never touched, and a power cut at every step loses no folder | S 200 |
| 21a | 9 | **Update what Skill Studio added**: `update pdf`, `update SOURCE`, `update --all`, `--pin`, `--newest`; Ctrl-C stops between two skills; skips a skill I edited and says so; choices are put back | `fetch`, `sources`, `app/update`, `answer/update` | 7, 19 | From an old real commit to the newest: files equal the repo's, `ask` still holds in real Codex, one edited skill is untouched, one `undo` takes all back | L 700 |
| 21b | 10 | **Move a skill to another repo**, such as my fork: `update pdf --from SOURCE`; `show SOURCE` then says how it differs from the first | `fetch`, `app/update`, `app/sources` | 21a | Undo brings the old source back; the files equal those of the new one | S 250 |
| 22a | 10 | **Remove what dotagents or `npx skills` installed**, without running them: the folder and its links go, and in the same change what their records say of it. One `undo` brings all of it back | `keys`, `sources`, `app/remove` | 20, 21a | The real tools in a temporary home, after our `remove` and after our `undo`: the skill stays gone, then it is there again, and they write nothing. A stop at every call loses nothing | M 250 |
| 22b | 10 | **Update what dotagents or `npx skills` installed**, in the same way: the new folder from our own `git`, and the new commit or hash in their record. The proof that it works, and what a `ref` in `agents.toml` asks for, are in [install.md](install.md#the-records-of-the-two-installers) | `sources`, `app/update`, `answer/update` | 22a | Update one of three skills while another has an edit. The edit survives, no new links stay, the tool itself says "up to date" and writes nothing, and `undo` restores folders and record | L 500 |
| 23 | 11 | **My own version of a skill**: `own pdf`; `update` merges the newest changes; at an overlap nothing is written until the person takes `--mine` or edits it; `update pdf --original` goes back to the original. In two changes: 23a `own` and `--original`, 23b the merge | `fetch`, `sources`, `wants`, `app/own`, `app/update`, `answer/own` | 21a, 22b | Edit one line, the source changes another: merged. Both change one line: the live skill keeps its bytes and still loads in real pi. An installer's next run does not replace it | L 750 |
| 24 | 7 | **Plugins**: version and state, turn on or off with undo, update, remove; `show` also gives the text of a plugin's skill. Claude Code lists a plugin's commands (`commands/abc.md`) among its skills, `sources` does not yet: name them too | `plugins`, `app/plugin`, `answer/plugin` | 8, 16, 17 | Real `claude plugin` in a temporary home: off takes the plugin's skills out of the next session's list, `undo` brings them back. Update and remove say there is no undo | M 600 |
| 25 | 11 | **Share**: a line a teammate can run, `export FOLDER a b`, and `apply --here` for a repo's lock file or npm packages | `installers`, `app/export`, `app/sources`, `app/apply`, `answer/sources` | 22b | The printed line, run in an empty home, gives folders with the same hashes. It holds no login and no path of this Mac | M 550 |
| 26 | 10 | **Search skills.sh**: `find pdf`, popular skills, read one before adding | `tools`, `store`, `app/find`, `answer/find` | 19 | The first ten names equal those on the site; with a private repo installed, no request holds its name | M 450 |
| | | **The window** | | | | |
| 27 | 6 | **A window with my skills**: sidebar, list, page of one skill with its `SKILL.md` as formatted text, and the automatic / ask / off switch | `window` | 3, 6, 9 | The names in the window equal `list --json`. The Mac's accessibility interface presses Off for Codex and `config.toml` holds the row. Text can be selected and copied, and each control reads out its right state: the two things the Blood window failed. When the `data` of a change is null, the window asks for the whole list, as its queue already does after an unclear change; today its reader takes that for a broken answer | L 900 |
| 28 | 10 | **Home, what one agent sees and used, and the grid** of skills by agents; search, filters and sort in the list; copy a problem as a prompt for an agent. In three changes: 28a Home and the prompt, 28b the page of one agent, 28c the list and the grid | `window/home`, `window/agent`, `window/grid`, `window/list` | 15a, 27 | Every number on the screens equals `look --json` for the same home; 438 skills scroll without a blank | L 800 |
| 29 | 7 | **The window follows the disk by itself**, and says so when macOS blocks a folder or the program ends badly | `window/refresh` | 27 | Save a skill in a real editor: the row changes within a second, scroll and focus stay. Ten minutes of agents writing logs cause no redraw. Kill the program: the old list stays with a retry | M 500 |
| 30a | 10 | **Activity**: 30 days, one day by hour, filters | `window/activity` | 13, 27 | Each day's total equals `uses --json`; an agent without history is shown as not known | L 700 |
| 30b | 10 | **Past changes** in the window, with Undo on each: an entry "Changes" in the sidebar, and the last ones on the page of a skill | `window/changes` | 30a | Undo on an older change works, one that cannot be taken back says why, one that did not finish is at the top with its way out | M 450 |
| 31 | 12 | **Add, Sources and Browse by mouse**, with Update and Remove of a whole source, progress and Stop; paste a text as a new skill; looks for newer versions every 6 hours or when I press, and shows the count | `window/add`, `window/sources`, `window/browse` | 25, 26, 27 | Add, update and remove a real public skill with the mouse only; the files equal those the commands make | L 900 |
| 32 | 10 | **First run, settings, a repo to look at, Cmd-K, menus, open in the editor I chose**, back and forward, feedback page on GitHub. Settings: agents, history, repos, editor, light or dark, automatic app updates | `window/first`, `window/settings`, `window/repo`, `window/palette` | 12b, 27, 34b | Started from Finder in a new home, it finds `git` and `claude`, never traps me, and opens a folder called `$(touch x)` without running it. A repo picked in the window shows the same skills as the command started in that repo | L 900 |
| 37 | 12 | **Act on a skill with the mouse**: Fix, Update, Remove, my own version and back, compare two copies, a plugin on or off; select several skills for one switch, update, removal or export | `window/skill`, `window/list` | 23, 24, 25, 28 | Each button is pressed through the accessibility interface; the files then equal those the command makes in a second copy of the home. One Undo takes back a switch of three skills | L 800 |
| | | **Shipping** | | | | |
| 33 | 3 | **Install the command**: `npx skill-studio` and a plain download, one signed file for both kinds of Mac | `ship` | 3 | From a stand-in package registry, `npx` runs it on an Apple chip and on the real Intel runner; what it installs is byte for byte the file Apple checked | M 500 |
| 34a | 8 | **Build the app for people**: a disk image for both kinds of Mac with the command inside, the archive that the updaters take, their signed lists, a Homebrew file. How: [ship-app.md](ship-app.md) | `ship`, `window/bundle.sh` | 27, 33 | [app.py](../../checks/app.py): both chips in both programs, one version everywhere, right signatures, and no list for an app that has another id, another Apple team or no higher version | L 700 |
| 34b | 8 | **The app updates itself**, also from today's 0.5.6: it looks at start, every four hours and when I press, and installs only on a click | `window`, `Update` | 34a | [update.py](../../checks/update.py): one press installs our build, which opens again with its skills. A changed archive, an older version, a list of another key and a list that needs macOS 99 are refused and the old app goes on. An app with 0.5.6's updater installs it too, tried once by hand. **Not met:** that an old app's updater refuses it on a Mac below macOS 15. There was no such Mac, and 0.5.6 cannot refuse. 0.5.7 has to, on macOS 13 and 14, and that is checked [when 0.5.7 is built](ship-app.md#what-the-last-rust-release-057-has-to-contain) | L 600 |
| 35 | 9 | **Agents can do all of this**: the program installs one short skill that names the commands. The names come from the table of commands, so later steps are in it by themselves | `skill`, `app/skill` | 8, 9, 10a, 13, 20 | The five jobs of the Rust repo's `tools/agent-bench` with Claude Code and Codex: at least as many right as with the released command. Its score counts parked folders and its texts say "park", so a right `off` fails today; first it is changed to ask the agents for their lists. It uses paid models (stops at $15), so ask before it runs | M 450 |
| 38 | 10 | **Agents can use Skill Studio as tools**: an MCP server over the same answers as the commands, `skill-studio mcp`. Tools to look, count and set; a change names its undo | `mcp` (new), `app/mcp` | 9, 13, 21, 35 | Real Claude Code and Codex, each with only this server, list the skills, turn one off and undo it; the answers equal the commands' `--json` | M 350 |
| 36 | 12 | **Crash reports**, only if you say yes (section 5) | `report`, `app/report`, `window/report`, `window/settings` | 32, 34b | A test build whose window crashes, and one whose Blood program crashes, each sends one report to a test Sentry project, also with the switch set in the terminal; it holds no path, no skill name; with the switch off nothing leaves the Mac | M 400 |

After round 6 the Blood version can replace the Rust command for looking and switching, and there is a first window. After round 10 only
own versions, sharing, crash reports, and adding, updating and fixing by mouse are missing.

**On shipping.** Releases have to come from [sergical/skill-studio](https://github.com/sergical/skill-studio), because 0.5.6
reads its update list (`latest.json`) there and the signing secrets are there. This code
has its own public repo until then, so the agent that first puts it there asks you before it pushes. Before it comes one last small
release of the Rust app, 0.5.7, which checks for macOS 15 and then reads a new list, and turns parked skills on again, or asks, before
parking goes. Every later release carries the old list unchanged. The first release here also waits for step 38, `mcp`, which agents that
were connected in the old app start from npm. [ship-app.md](ship-app.md) has the order.
The homepage, docs, README and setup prompt describe parking and the MCP server. They must change with the first release. Drafts, not published: the [README](../launch/readme.md), [coming from 0.5](../launch/coming-from-0.5.md) and [what changes on the website](../launch/website.md).

### Changes since the Rust comparison on 28 December

Check these before calling the rewrite complete. The command, window and MCP must give the same answer wherever they offer the action.
Use temporary homes and local sources. For a refusal, compare the files and the history before and after.

| Steps | What must hold | How to tell |
|---|---|---|
| 19, 21, 22, 31, 37 | [Reported sources](https://github.com/sergical/skill-studio/issues/1264) need a separate warning and permission. Checking scripts alone misses a reported source. | Use the Rust list's test entry with a local URL. Add and update must stop before fetching that source. A bulk update skips it, says why and updates a clean neighbour. Ordinary trust cannot stand in for explicit permission. |
| 19, 21–23 | [Refuse to restore from a reported source](https://github.com/sergical/skill-studio/pull/1298) without [making a backup](https://github.com/sergical/skill-studio/issues/1299). | For both skills.sh and dotagents, mark the declared source, the resolved Git URL or the source saved by `own` as reported. Run `update saw --original --trust` twice for each. All 12 refusals made no Git call and left the entire test home unchanged, including the edit, backups and history. After restoring the clean source in each owned copy, the update succeeded and Undo returned the edit. |
| 21–23 | Keep [edits made during a download](https://github.com/sergical/skill-studio/issues/1188) and [edits in dotagents plugins](https://github.com/sergical/skill-studio/issues/1051). | Pause the source, save an edit, finish the download. Check that edit and an edited sibling plugin after update and Undo. In the combined build the edit made during the download survived. Updating and undoing the selected skill left the edited plugin untouched. |
| 21–23 | Keep [project hooks and MCP settings](https://github.com/sergical/skill-studio/issues/1290) when a dotagents skill changes. | With dotagents 3.5.0, edit the Claude Stop hook and a server command for Claude and Grok Build. Update one skill, change the model and a second server, then undo. All three files matched byte for byte at each step. The updated skill and its lock entry went from the first commit to the second and back. The other skill and its lock entry stayed on the first. |
| 8, 19, 22, 30b | Undo covers [every folder added](https://github.com/sergical/skill-studio/issues/1214), protects [an edited agent copy](https://github.com/sergical/skill-studio/issues/1210) and agrees with [history](https://github.com/sergical/skill-studio/issues/1246). | Stop an add with two matching names and an update with two copies. Keep a later edit in the agent copy even when the shared copy is gone. In the combined build Undo refused to replace an edited agent copy after the shared copy was removed. Both folders stayed as found. A [failed add with no writes](https://github.com/sergical/skill-studio/issues/1259) with two matches left the home empty and offered no Undo. |
| 8, 30b, 32 | [One history for the Dock and shell](https://github.com/sergical/skill-studio/issues/1240) | With XDG_DATA_HOME set only in the shell, turn a skill off for Codex. The Mac window found the change. Pressing Take it back on the Changes page restored the original settings byte for byte. |
| 8, 30b, 38 | [MCP launched from the Dock](https://github.com/sergical/skill-studio/pull/1283) and [earlier desktop history](https://github.com/sergical/skill-studio/issues/1274) | Built with step 38: on the first tool call the server fills only missing folder settings, from a shell in a session of its own. In a pseudo-terminal the client kept the terminal and read its next key. History and the write lock lie at a fixed place in the home folder, so no variable splits them. The earlier app's history is read in place and never written: see the row on its Undo below. |
| 10, 11, 28 | [Warnings about skill references and invocation](https://github.com/sergical/skill-studio/issues/1019) | Show the evidence for a missing skill, a home path that will not travel, and a change in who can invoke a skill. |
| 17, 21, 22 | [Warn when a Git pack changes automatic use](https://github.com/sergical/skill-studio/pull/1303). | In a four-skill Git pack, preview and update named both changes for Claude Code, from automatic to manual and back. Neither warned about a body-only edit or a skill with a saved manual setting. The setting survived and Undo restored the original files. `outdated` tells the same in `turned` and in its text, from the checkout it already has: `checks/outdated.py` has a pack with both changes, one for Codex alone, a body-only edit and a saved setting. |
| 17, 19, 21, 22 | [Stalled connections](https://github.com/sergical/skill-studio/issues/1250) must end, and a [permission-only update](https://github.com/sergical/skill-studio/issues/1232) counts. | The Git checks passed with a server that accepted a connection and never answered. For [dotagents updates](https://github.com/sergical/skill-studio/pull/1285), an unrelated commit and a local edit each showed zero newer skills. Changing only the executable bit moved the requested pin from v1 to v2 and the installed mode from 644 to 755. Undo restored 644 and both original records byte for byte. |
| 8, 21–23 | [Preserve a later change to an install record](https://github.com/sergical/skill-studio/pull/1297). | Blood uses the installer’s lock entry. After a dotagents update, changing the recorded commit for that skill made Undo refuse. The new mode, edited entry and remaining files all stayed as found. |
| 25 | [Choose the installer in an npm workspace](https://github.com/sergical/skill-studio/pull/1288). | Blood restores with installed tools outside the repo. With the workspace’s own tools first on the search path, the restore checks passed using the external installers. Neither workspace installer nor the workspace’s npx ran. |
| 7b, 32, 37 | [Off in one repo](https://github.com/sergical/skill-studio/issues/1273) | With settings files that Git tracks, off for one repo was refused by name until `--allow-shared`, for a repo skill and a home skill. Then Claude Code, Codex and OpenCode had the repo skill off, and Claude Code and OpenCode the home skill. The answer named the agents without such a setting. The second repo stayed as it was, and Undo restored every file byte for byte. |
| 8, 30b | Undo and Redo of [updates](https://github.com/sergical/skill-studio/pull/1310), [header repairs](https://github.com/sergical/skill-studio/pull/1316), [review dates](https://github.com/sergical/skill-studio/pull/1321) and [who may start a skill](https://github.com/sergical/skill-studio/pull/1326) that the earlier Mac app recorded | Built, with removals: [earlier.py](../../checks/earlier.py) replays what 0.5.6 recorded, 24 of 24, with undo, redo and a later edit that stays. A change is offered only when the copy, its path, the saved bytes and the files as they are all agree. Else it stays to look at, and the reason is told. Review dates are only listed, since none are kept here. Not offered either: a change in a repo, and an update of more than one copy |
| 21–25 | [A skill of your own under a name that a dotagents source gets](https://github.com/sergical/skill-studio/issues/1200) stays | With dotagents 3.5.0 as the control, which wrote over it, `add`, `update`, `update --all`, `remove` and `apply --here` each kept the skill and its notes, in the home folder and in a repo. No answer offers `dotagents install`, and `update` names the skills that it could write over. It gives no `exclude` line to paste: which names dotagents brings is not to be foretold from here |
| 21, 24, 37, 38 | [Add](https://github.com/sergical/skill-studio/pull/1313), [take away](https://github.com/sergical/skill-studio/pull/1317) and [export](https://github.com/sergical/skill-studio/pull/1323) several skills or a pack in one call over MCP, with one Undo | Built in step 37: `add SOURCE NAME...`, `remove NAME...` and `export FOLDER NAME...`. `several` in `checks/add_git.py` checks that one Undo takes all that was added away. |
| 13, 14 | [Which skills ran before a pull request](https://github.com/sergical/skill-studio/pull/1325), and [how often](https://github.com/sergical/skill-studio/pull/1329) | Built as `skill-studio pulls`, from session logs on this Mac alone, without prompts or details of a pull request in the answer: [pulls_cases.py](../../checks/uses/pulls_cases.py). On the owner's own logs of 20 days it found 158 tries, and 123 that made one. Not in it: pushes, which the Rust app added later. |
| 35 | [Prepare a comparison of a skill offline](https://github.com/sergical/skill-studio/pull/1324) | Built: `skill-studio eval ./draft FOLDER --model opus,sonnet` makes the folder for `claude plugin eval`, counts the runs and prints the lines that start them. [eval.py](../../checks/eval.py) checks it, and the offline check of Claude Code 2.1.358, `claude plugin validate`, found the skill in it. Otherwise than there, the whole skill is copied and not only the files its text names, so nothing has to be listed by hand, and cases with a `case.yaml` or mocks go along. No run was paid for: that needs Sergiy's yes |

### What is still missing

On 1 January 2027 each row with "keep" or "merge" in the other documents was held against the program and the window.
This is what a person of the earlier app may still look for:

| What | How it stands |
|---|---|
| A way to switch crash reports on from the terminal | Left out. The switch is in the window, which also sends those of the command inside the app. A command from npm sends none |
| A signed app that people can download, and the last version of the earlier app that leads to it | Written down in [ship-app.md](ship-app.md), and waits for Sergiy |
| A note that the repo a skill is from is a fork and behind its original | Left out. Git does not say what a repo was forked from, so each look would have to ask GitHub about every source |
| A note when an editor saved into a file that a change had put aside | Left out. The file stays in the folder of that change, and nothing is lost |
| A button that mends a skill on its row in the list | In another place. The row has the warning, and its page and Home have the button |
| Helper agents that a source ships, in `show SOURCE` | In another place. `add SOURCE` names them before anything is installed |
| Uses counted anew by `show` and `look` | Left out. Both say from when the last count is, and `uses` counts. The window counts by itself |
| The first message of a session, in the list of sessions | Left out. What a person wrote to an agent stays in the agent's log. The window lists the last sessions of each agent that used a skill, with the time, the folder and the skills |
| The keys `j`, `k` and `/` in a list | Left out. Typing in a list of the Mac finds a row by its name. The arrow keys and Cmd-F do the same |

## 5. Choices made

Sergiy was shown these four on 28 December 2026 and then asked to work through the whole plan and build what is best.
The steps follow the picks below; Sergiy can still change any of them.

1. **The window is Swift.** [The trial](proof-swift.md) did the hard parts: copying text, formatted text, VoiceOver.
2. **Skill Studio installs new skills itself**, with `git`, and writes where they came from into the choices file. Undo is
   then exact and Node is not needed. Skills that dotagents or `npx skills` installed stay in their records, which Skill Studio keeps right (steps 22a and 22b).
3. **The MCP server stays**, because Sergiy asked for feature parity and the homepage, docs and setup prompt offer it. It is step 38.
4. **Crash reports are off until the person switches them on**, hold only the place in the code where it crashed, and no
   timings.

**Still for Sergiy alone:** putting this code in a public repo, a release, and any run that costs more than about a dollar.
