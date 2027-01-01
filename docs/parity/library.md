# Parity: the library

> The column "Blood today" says how it was on 28 December 2026, before most of it was built. What is still missing now
> is in [the plan](plan.md#what-is-still-missing).

What a person can do today in the Rust Skill Studio to see their skills, and what the Blood version does about it.
Made by reading the code of both, the user flows and the change log; nothing was built or run. Turning skills on and
off, updates, installs and counting uses have their own files and appear here only where a screen shows their result.

**Short answer.** The hard half is done: Blood reads what each agent sees, why, and what the agent's own list held.
The prototype measured about 8 ms for that, without a cache. Five things are missing that a person would notice: a
list they can filter, a full page for one skill, some warnings, a way to pick a repo, and every screen. The largest
savings are the 4,000 lines that predict agents' lists, all scan caches, and the parked-folder checks.

**Sizes** are for the program without tests: S is under 150 lines of Blood, M is 150 to 500, L is more. A row marked
*screen* counts only that screen, not the app around it. **Blood today**: done, partly or missing.

## What a person can do

### Looking

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **See what needs me** (`status`, `scan`, Home counts): per agent, how many skills it has, and what is broken | keep: `look`, and Home in the window | partly: no missing-folder or update rows | S |
| **List and filter skills** (`library`, `scan`, Skills page): search; filter by agent, source, state, repo, problem, used or not; sort; limit | keep: `list` with the same filters in text and JSON | missing: only the whole `look --json` | M |
| **Page of one skill** (`show`, Skill page): description, state per agent and why, where it lives, source, size, problems with the fix, uses, who names it, last changes with undo | keep: `show` | partly: has state, reason, path, uses; lacks description, source, size, problems, names, changes | M |
| **See why an agent has it, or not**: which setting, folder or header decides | keep | partly: OpenCode patterns, its newer rule list and `opencode.jsonc` are not read; "only the agent may start it" is not a state | S |
| **See the skills that plugins bring**, read only | keep, from the agents' own lists | partly: listed; the file cannot be opened | S |
| **See skills of agents installed elsewhere** (`CODEX_HOME`, `CLAUDE_CONFIG_DIR` and so on) | keep | missing: folders are fixed under the home | S |
| **Know which agents are here, and choose which count** (`harnesses`, first run, Settings) | keep: show an agent only if it is found and not hidden | done: `agents`, `agents hide KEY`, with `--history` its history alone, `agents show KEY` | S |
| **Read `SKILL.md` as formatted text, open it in my editor** | keep: *screen* and an `open` command | done, in the window and as `open` | S |
| **Edit `SKILL.md` inside the app** | merge into "open in my editor" | missing | S |
| **Ask what an agent supports** (`capabilities`) | merge into the reason lines of `show`; the table of agents is the source | partly | S |
| **List hooks, MCP servers and instruction files** (`extras`; terminal and MCP only, no screen of its own) | **ask**: not about skills. My pick: drop | missing | M |
| **Old install folders of agents outside the five** | drop: five agents are supported | missing | S |

### What the agent's model really got

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **See each skill as described, cut, name only or left out** (`listing`, "What it sees") | keep, only from lists that agents wrote | how many of each stands on the page of an agent in the window. Done for Claude Code, Codex, pi and OpenCode; for Grok Build it says "not known" | S |
| **See what fills the list** (largest skills and packs) | keep | done, and in the window on the page of an agent, with the five that take most | S |
| **Try another limit and see who gains** | merge into one line: "this value shows all of them". No prediction per skill | done for Claude Code and Codex: `limit claude`, `limit codex`. pi and OpenCode have no limit, for Grok Build it is not known | - |
| **Save or take back the limit** from the app | keep: one more key for the existing settings edit and undo. The only decision known to come from this product's output | done: `limit claude all`, a value or `default`, with undo. See [how each agent counts](../architecture.md#the-limit-of-an-agents-list) | - |
| **Compare two agents** | merge into `list --agent A --not B` and the coverage grid | partly: "agents disagree" lines | S |
| **Copy guidance or a prompt for an agent** | keep one: "Copy for an Agent" on what needs me | done, in the window | S |

### What is wrong

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **One list of problems** (`diagnose`, `doctor`, `invocation`, Home) | merge into `look` and `show`; one rule set for all | partly | S |
| **Broken header**, with file, line, cause | keep | done, with `fix` | S |
| **Dead link** | keep. The fix removes the link; undo makes it again with the same target | partly: a link that may not be read is also called dead | S |
| **Same name, different content**: which copy wins for each agent | keep | done | S |
| **Compare two copies side by side** (`conflicts`, Compare) | keep: `show NAME --diff`, opens both files | missing | S |
| **Listed by an installer, but no folder** | keep: names the installer's file and the command | missing | S |
| **A script that hides code** | keep: malware used this in December 2026 | done: `look`, `show`, `list --problems` | S |
| **Folder that macOS blocks**: names Documents, Desktop or Downloads and where to allow it | keep | partly: gives the plain error | S |
| **Health of our own files** (journal, quarantine, parked folders, recovery) | drop: the design that needed them is gone | missing | S |
| **Agent reads the whole shared folder through one link, so one skill cannot be off for it** | drop: off by name works through a link | missing | S |

**Accepted for now:**

- The text of `look` offers `fix NAME`. Typed from an old answer it can mend another copy that has the name by then. `problems` in its JSON, and so the window, names the copy by its ID.

### Skills that name other skills

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **See which skills this one needs or names, and who names it** (`links`, `show`) | keep: two strengths, "needs" and "mentions" | done, in `show` | M |
| **Warn when turning off a skill that another needs** | keep: one line in the `set` preview | done: `set … off`, `set … ask` and `remove`, in the preview and in the answer | S |
| **State of every link for every agent, index skills, four strengths** | merge into the two rows above | done: merged | S |

### Repos

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **See the skills of the repo I am in** | keep | done: current folder and the home | S |
| **Pick another repo; see all repos at once** (project menu, filter) | keep: `--repo PATH`, and `list --all-repos` over the remembered ones | done in the terminal; the window comes later | M |
| **Repos appear by themselves** from agents' history | keep small: folders named in logs that `uses` reads anyway | done | S |
| **Add, stop tracking, remove a repo; `~/src/*`** | keep add and hide; merge the pattern into "add"; drop "remove" beside "stop tracking", and the history switch per agent | done: `repo add PATH...` and `repo hide PATH...`. The shell writes out `~/src/*` | S |

**Accepted for now:**

- A skill in a folder below the repo's top, as in a package of a monorepo, is not in `list --all-repos`: an agent started at the top does not have it. `--repo PATH` with that folder shows it.
- New sessions count from the next `uses` on. Nothing runs by itself in the terminal.
- A repo that moved is known at its new place after the next session there. Its choice to hide it stays with the old place.
- Outside git each folder counts for itself, also one below another. When both have skills both are listed, and no skill is there twice.
- A worktree, or a path through a link, that a person writes into `added_repos` by hand counts as it is written. `repo add` writes the main folder.
- A session that began in a repo which could not be read during the count is kept by the folder it names, and not by its repo.
- A repo whose only skills are a plugin's, or lie where only pi's settings lead, its own or the person's, is not a repo here: `repo add` leaves it out too. In a repo with others, `list --all-repos` has those as well, and the number in `repo` does not.
- When a list of repos was changed by hand since, undo puts its own entry back once, at the front of the list, and not beside its old neighbours or comment. The order says nothing there.
- The day of the last session goes by the time of its log file.
- An agent is found by its own folder in the home folder. One that was taken away and left that folder behind still counts until it is hidden.
- With no agent on this Mac, `agents --json` has the same ones in `agents` and in `absent`: they count because none was found. The text says so in one line.
- A skill that is called like an agent, such as `codex`: undo of a choice for it that was made before `agents hide codex` takes that for a later change of the skill, and asks to take it back first.
- `can_fix` in `list` and `show` asks only the agents that count. With a hidden one whose folder cannot be read the offer is there, and `fix` and its preview refuse it and say why.
- `redo` of an update that was made before pi was found here, with pi hidden since: it puts back a version that pi cannot load. `show` and `agents show pi` say so.
- An agent hidden or installed while `add`, `new` or `update` reads its source: the version is judged by the agents that counted at the start. Asking again gives the right answer.
- `redo` of `agents hide` after the only other agent was taken off this Mac: hiding every agent hides none, so nothing breaks.
- A repo that only a hidden agent worked in stays among the repos: the record keeps folders without the agent. `repo hide` takes it out.
- `--source ADDRESS` goes by the name of the source that has it. Two hosts with a repo of one name are both meant.
- Only this Mac's record counts. The sessions of another Mac, whose record may lie beside it, name folders that are not here.

### Screens (the app shows the program's JSON)

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **Home**: what needs me, updates, not used, weeks, most used, per agent | keep: *screen*. First is what needs me | done: what needs me, advice, most used, per agent. Newer versions come with step 31, weeks are in Activity | M |
| **Skills**: search, filters, sort, many selected, arrow keys, fix button on the row | keep: *screen* | partly: search, filters, sort, arrow keys. Many selected and the fix button come with step 37 | M |
| **Skill**: the page of one skill, with changes from there | keep: *screen* | partly: data only | M |
| **Coverage grid**: skills by agents | keep: a second view of Skills, same data | done | S |
| **What it sees**: one agent, its list, the limit | keep: *screen*, reached from the agent's name | partly: data only | S |
| **Plugins page** | merge into Skills as a source filter | partly: the filter is there; a plugin on or off comes with step 37 | S |
| **Command palette** (⌘K): jump to skill, agent, action | keep, last | done, Go → Find Anything | S |
| **Refreshes when files change** (`watch`) | keep the result, not the machine: look again on focus and on a file event | missing | S |
| **First run**: found agents, empty state, blocked folder | keep: *screen* | missing | S |

### For agents and scripts

| What it does | Decision | Blood today | Size |
|---|---|---|---|
| **Short text first, JSON on request, paging, chosen fields, counts by** | merge: short text, `--json` and the `list` filters; no cursors or field lists | partly | S |
| **Scan timings, `schema`, `health`, scan caches, "busy" partial answers** | drop: a look needs no cache or lease | missing | S |

## One choice for the owner

**Hooks, MCP servers and instruction files.** Keep the list, or drop it? It has never had its own screen, no skill
question needs it, and its file formats change with each agent. My pick: drop it. If the app keeps a "connect your
agents" page, that page only needs to look for our own entry.

## Order that gives most for least
1. The reading gaps in Blood that make a wrong answer: moved agent homes, OpenCode rules, unreadable versus dead
   links, Claude Code's `synced` folder, header parsing. All S.
2. `list` with filters, then the full `show`. Every screen is one of these two answers.
3. The missing warnings: installer entry without a folder, blocked folder.
4. Repos, then links between skills.
5. Screens: Skills, Skill, Home, the rest.

## Behaviour worth keeping

Paths: *core* is `crates/skill-studio-core/src`, *host* is `crates/skill-studio-host/src`, *desktop* is
`apps/desktop`, all in the Rust repo. "Gap" means Blood gets it wrong or lacks it today.

**Reading folders**
- A link has three states: works, target missing, cannot be read. Only the second is broken. `core/ops.rs:1831`, `:5127`. **Gap.**
- `synced` inside Claude Code's skills folder belongs to the vendor. The Rust app skips it, `core/ops.rs:1749`. Three other agents load it, so Blood lists it for those.
- One folder that cannot be read never hides the rest. Name it, and say the answer is not complete. A folder that does not exist is not an error. `core/ops.rs:1427`.
- One real folder read through many links is one copy: read it once, count its problems once. A real folder may hold only a linked `SKILL.md`. `core/ops.rs:1908`.
- A `SKILL.md` over 2 MB is read up to the cap, with a note. The skill does not vanish. `core/ops.rs:2432`, `:2495`.
- A hash of a half-read folder must fail. A plausible wrong hash says "copies differ". Never follow linked folders in the walk. `core/ops.rs:3674`.
- Asking for a skill that does not exist is an error with the closest name, not an empty answer. `core/ops.rs:4154`.
- macOS privacy blocks look like missing skills. The error is `EPERM`; plain file permissions give `EACCES`, which System Settings cannot fix. Resolve links first: a folder elsewhere may lead into Documents. `desktop/src-tauri/src/skills/skill_refresh.rs:3021`, `:3040`. **Gap.**

**Agents' rules**
- Agent homes move with `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `PI_CODING_AGENT_DIR`, `GROK_HOME`, `OPENCODE_CONFIG_DIR`, `XDG_CONFIG_HOME`. Claude Code's `.claude.json` moves too. A test home ignores all of them. An app started from Finder does not get shell variables. `host/discovery.rs:72`, `docs/agent-skill-conventions.md:792`. **Gap.**
- Codex switch rows: in order, last match wins, no `enabled` means on, a row with both or neither of path and name matches nothing; compare real paths, also when the file is gone. `core/ops.rs:2994`.
- Codex ignores `disable-model-invocation`. Only `agents/openai.yaml` hides a skill from its model, so "only when I ask" for Claude Code alone leaves it automatic in Codex. `docs/agent-skill-conventions.md:481`.
- Claude Code keeps old plugin versions on disk for about 14 days. `installed_plugins.json` says which is live; if it cannot decide, keep all. `core/ops.rs:2843`.
- OpenCode and Grok Build also read Claude Code's folder. Without this they look as if they lack skills they have. `docs/agent-skill-conventions.md:168`.
- pi reads `.pi/skills` inside sub-folders. The walk needs a limit on depth and count, and must never start at `/` or the home. `host/discovery.rs:159`, `:244`.

**Headers**
- The `---` lines may have spaces after them. A missing second `---` is one error at the end of the file, not several about missing fields. Error lines count from the top of the file. `core/frontmatter.rs:129`. Done; spaces before a `---` do stop some agents, see [the table](../architecture.md#what-each-agent-makes-of-a-header).
- An unquoted `: ` in a description is not valid YAML, and pi refuses it, while Claude Code, Codex, OpenCode and Grok Build mend it themselves. So it is broken for pi alone. `core/skill_health.rs:143`, `core/frontmatter.rs:215`. Done.
- `allowed-tools` may be a list, and `metadata` may hold anything. Neither is an error. `core/frontmatter.rs:20`.
- `disable-model-invocation: true` with `user-invocable: false` means nobody can start it. Say so. `core/frontmatter.rs:105`. Done; OpenCode and pi still list it for the person.

**What counts as a problem**
- One rule set decides broken, warning and not used, for text, JSON and screens. Two sets gave nine questions two answers. `core/skill_health.rs:272`.
- A long description, a long file or an odd name is a note. It never adds to a count. `core/skill_health.rs:143`.
- A problem in a copy that no agent loads is only a note. `core/ops.rs:4957`.
- Two copies with the same content are not a problem. A dead link is not a "different copy". `core/skill_health.rs:217`, `core/ops.rs:5262`.
- Measure copies against the shared folder's copy, the home first, then the repo. `core/skill_health.rs:203`.
- A copy is "old" and not "edited" only when all its files were read and all are older than the installer's last update. `core/ops.rs:1228`.
- A plugin's copy is ignored when the skill has its own copy, but hidden code counts in every copy. `core/skill_health.rs:169`, `:272`.
- "Not used" needs an agent that can load the skill, with history and no gap in it. Else say "no history". One use beats any gap. `core/skill_health.rs:468`.
- Installer file: a damaged one is its own finding, not "no entries". A dead link is not a folder. Report the missing folder only if it does not exist, not if it cannot be read. `core/doctor.rs:184`, `core/ops.rs:1099`. **Gap.**
- Offer a fix only through the same check that the fix itself runs, or it is offered and then refused. `core/ops.rs:5194`.

**Safety**
- Never print a value from an agent's settings, nor a parser's error text: both can hold secrets. `core/extras.rs:186`, `:204`.
- Flag a script only when unpacking and running stand within 400 bytes; plain base64 counts only beside a block of 1,000 characters. Say "no warning does not mean safe", and tell an agent reading it not to run the script. `core/hidden_code.rs:44`, `:55`, `core/skill_health.rs:69`. Done: `core/scan/hidden.blood`.

**Agents' own lists**
- Take the newest session outside temporary folders, and for the home one without repo skills. Test runs otherwise become "what the agent sees". `core/listing_visibility.rs:709`, `:1809`.
- A list that was cut proves nothing about a skill that is not in it. Only a whole list shows that a plugin was not loaded. `core/listing_visibility.rs:1853`.
- Agents print paths with links resolved, and plugin skills as `plugin:name`. Match by real file, then by name. `core/listing_visibility.rs:1883`.
- Claude Code lists one entry for each name, first one wins. Codex lists every file. `core/listing_visibility.rs:940`.
- A settings file made by chezmoi must be changed at its source, or the edit is lost at the next apply. `core/listing_visibility.rs:2398`.

**Links between skills**
- Skip code blocks, "do not use X", `npx x`, "x cli", and paths inside the same folder. Match whole names only. "If installed" makes a need a mention. `core/skill_links.rs:82`, `:92`, `:264`, `:483`.
- A skill that lists many others is an index. It never causes a warning. `core/skill_links.rs:238`.
- A skill whose files could not be read has links "not known", not "none". Limit the walk to 1,000 files and 16 levels. `core/ops_skill_links.rs:24`, `:600`.
- Done: `core/links`, which has the rules, and `core/app/links.blood`, which reads the files. A need is one of two: the text has the agent start the other skill, or read a file of it. Off moves no folder here, so it stops only the first; `remove` stops both.
  A warning compares the look before with the look after, both from the folder one stands in: a start works for an agent that can start any copy of that name, and a read when its path leads to something, from the link where the agent finds the skill or from the skill's real folder.
  Only the disk tells which skill a path leads to: the innermost one it lies in, also for a skill in a folder of skills or inside another skill. The folder's name in the path counts only when nothing is there.
  What "ask" stops is in [switching.md](switching.md#ask-and-automatic-for-one-agent).
- **What counts as a start**, decided on 30 December 2026: a call of the Skill tool, and a verb right before the marked name, as in "Use the `pdf` skill" or "Invoke the tools:pdf skill". The verbs are `use`, `run`, `invoke`, `load`, `start`, `follow`, `apply` and "hand off to". Today's app knows
  only the call and warns of none of the others. In ten public repos `use` has 93 links, `invoke` 39, `run` 15, "hand off to" 13, `load` 8, `follow` 2 and `start` 1. `apply` has none there and stands in skills people use. Left out: `launch`, `trigger` and `read` stand before no name there, and
  `call` before one, which says what other skills do. The text of a link to a path, as in "hand off to [pdf](../pdf/SKILL.md)", is read and not started. A name that no skill here has is a start only when the word "skill" comes after it, or every "run `pnpm`" would be one.
- **Compared with 0.5.6** on 30 December 2026, on the 350 skills of those ten repos in one throw-away home. It has 1,160 links and `show` 1,159, and 1,150 of them are between the same two skills. Of these 992 have the same strength. The other 158 are starts for `show`: 154 are mentions in 0.5.6 and 4 are needs by a path,
  where a line in plain words starts the skill too. So 19 starts became 177. Six links name a skill by its folder, whose header has another name: 0.5.6 gives the folder's name, and `show` that of the skill. Three are of `show` alone, for a name that no skill there has: `schedule`, `static-analysis`, and the placeholder in "Use the [skill-name] skill". The last four of 0.5.6 are no names of a skill: in `/trailmark:taint-trace-run` a plugin stands before the colon.

**Accepted for now**, for links, because it is rare or changes no warning:

- No skill is marked as an index. What an index lists is a mention, which never warns. One that says "use `pdf`" is named like any other skill, since what it says then does not work: of the 177 starts 13 are in the five that today's app marks, such as `ask-matt`.
- "Tell the user to run `/pdf`" counts as a start by the agent, so `set pdf ask` names that skill too, though the person can still start pdf. So does a line that quotes such an instruction as an example, or whose "do not" stands further back in the sentence. All 158 new starts were read: 7 are of the first kind, and 7 of the others.
- "Uses `pdf`" and "running `pdf`" are mentions: most tell what another skill does.
- "Called by `/pdf`" is a mention. Today's app leaves it out; none of the ten repos has it before the name of a skill.
- A name with a dot or a space is found only in a path or in a call of the Skill tool.
- Claude Code, pi and OpenCode start a skill by the name of its folder or of the link to it. When a person's link has another name than the skill, a text that says that other name is not known for one that starts it.
- A skill whose SKILL.md is a link to a file of another ending, such as `prompt.txt`, has no links.
- A folder in a skill that is a link to one outside every skill is not read: the links of that skill are not known.
- `set` and `remove` of a whole plugin, `apply`, `undo` and `redo` of a `set` name no skill that they stop.
- Two copies of one skill, one for each agent, that differ in where they name pdf: the warning gives the place of one, and `show` has both.
- [Missing skill warnings](../json.md#missing-skills) cover explicit Skill tool calls and relative paths into sibling skills. Other broken Markdown links are left out.
- A path that spells a folder in other capitals than the disk has, as `../Paper/SKILL.md` for `paper`, works on a Mac and is in `show`, but `remove` does not warn of it.
- `other:pdf` in plain words, with no such plugin here, counts as `pdf`, since the skills of a plugin are often installed alone.

**Repos**
- The home is never a repo, though agents record it as one. This once broke every default scan. `host/discovery.rs:752`.
- Folder names in agents' logs lose information. Read the real path from inside the log; Grok Build encodes it or keeps it in `.cwd`. `host/discovery.rs:403`, `:700`.
- Open history only if it is a regular file: a named pipe blocks forever. Skip workspaces of Grok Build's desktop app that are remote or hold several folders. `host/discovery.rs:734`, `:541`.
- "Stop tracking" must be remembered, or the repo returns from history. Adding it again clears that. `core/tracked_projects.rs:204`.

**Screens**
- A refresh in the background never moves the list, the focus or the scroll. `desktop/e2e/background-refresh.e2e.ts`.
- Opening a skill from an agent's filter opens the copy that agent reads; from a repo, that repo's copy first. `CHANGELOG.md:197`.
- Do not look again on each write to an agent's log. Agents write all day, and the app was busy most of the time. `CHANGELOG.md:13`.
- Show "still reading" while it is reading. Never show zero or "nothing wrong" before the first answer. `CHANGELOG.md:116`.
