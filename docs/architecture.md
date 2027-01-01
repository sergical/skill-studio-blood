# Skill Studio, designed again for Blood

This is the design of a new, separate program that does Skill Studio's job. It is not a port.
[What Skill Studio is](what-skill-studio-is.md) covers the job, the history and the evidence.
[Blood fit](blood-fit.md) covers what the language can and cannot do today.

## The design in one page

A skill is a folder with a `SKILL.md` file that teaches a coding agent something. You have many of them, in
folders that several agents read, each by its own rules. The program answers one question and keeps one promise.

- **The question:** in this folder, what does each agent see, and do I use it?
- **The promise:** what you decided about a skill stays true, also after the next install.

```
 skill folders, settings ───▶ facts ──▶ view ──────▶ answer, as text or JSON
 lists the agents wrote down ───┘        │  ▲
 session logs ──────────────▶ uses ──────┼──┘
                                         ▼
 wants file: "pdf: only when I ask" ──▶ plan ──▶ change ──settle──▶ disk
                                                 (saved first)
```

Seven decisions carry the design:

1. **Looking is the product.** A look reads the disk fresh, takes under 100 ms and writes nothing. It needs no
   cache, no background work and no progress state.
2. **Every question has a place.** An agent sees your global skills plus those of the folder it was started in.
   So the program looks at one folder, the current one. It never searches for all your projects first.
3. **The agent's own list is the answer.** Four agents write down the skill list they gave the model. The program
   shows that list. It never imitates how an agent builds it. It adds what the list cannot say: why a skill is
   missing, and what a change will do.
4. **Your wish is stored. The state of the disk is not.** A small text file says what you want. Everything else is
   read again each time. `apply` makes the disk match the file and can run after every install.
5. **"Only when I ask" is the main switch.** All five agents have it, and it is a key inside the skill's own
   folder. No folder moves, and no agent's settings file is touched.
6. **Nothing is ever deleted.** One function applies a change, undoes it, redoes it and cleans up after a crash.
7. **One short process per question.** Nothing stays running, so a crash costs one answer.

## Using it

```
skill-studio                      what each agent sees from this folder, and what needs you
skill-studio list                 every skill with its state, uses and source (also: --agent codex --state off, --agent codex --not claude, --not-used, --source, --here)
skill-studio show pdf             one skill: what it is for, its size, each agent's state and why, uses, source, last changes (also: --diff, to compare its copies)
skill-studio list --all-repos     the same for the home folder and every repo you work in
skill-studio repo                 which repos those are, and why (also: repo add PATH..., repo hide PATH...)
skill-studio sources              each source with its skills, and those made by hand
skill-studio outdated             which skills have a newer version, and which sources moved on past your pin (also: a skill or a source)
skill-studio uses                 how often each skill was used in the last 30 days, and which were not (also: --days, --since, --until, --here, --agent)
skill-studio uses pdf             the same for one skill, with the last sessions that used it
skill-studio pulls                which skills ran before Claude Code or Codex made a pull request (also: --days, --since, --until, --here, --agent)
skill-studio advice               which skills to turn off or to set to ask, why, and the command for each (also: --limit)
skill-studio set pdf ask          only when I ask (also: auto, off; --agent codex; several skills; a source instead of a skill)
skill-studio find pdf             which skills skills.sh has for these words, with their installs (also: without a word the most installed ones, --limit)
skill-studio add ./pdf            put a copy of a skill's folder where every agent on this Mac has it (also: --here, for this repo)
skill-studio add owner/repo       which skills a git repo has (also: --pin, a folder in it, and NAME --preview to read one before you have it)
skill-studio add owner/repo pdf   put that skill on this Mac, and write down where it is from (also: --pin, --here, --trust)
skill-studio new pdf              the same for a new skill, from the text on standard input
skill-studio skill                install or refresh the guide for coding agents
skill-studio set pdf off --here   off in this repo alone, for the agents that can do that. The others are named (also: ask, auto)
skill-studio set tools@shop off   the same for a whole plugin of Claude Code: auto or off
skill-studio update pdf           bring a skill that `add` took from git to the newest commit (also: a source, --all, --pin, --newest, --here)
skill-studio update pdf --from me/skills   have it come from another source from now on, such as your fork
skill-studio update pdf --original   have it as the source has it, without what you edited
skill-studio update pdf --mine    keep what you edited where the new version changed the same lines, and take the rest
skill-studio own pdf              make a skill that an installer put here yours, so that no installer writes over your edits (also: --here)
skill-studio update tools@shop    bring a plugin to its newest version (also: --scope). There is no undo
skill-studio remove pdf           take a skill away for every agent, with its links (also: --here, for this repo's)
skill-studio remove <path>        the same for one copy, one link or a dead link
skill-studio remove tools@shop    take a plugin away (also: --scope). There is no undo
skill-studio apply                make the disk match your wants file
skill-studio limit claude         how much room an agent has for its list of skills, and what was cut (also: codex; then all, a value, default or for codex none to set it)
skill-studio agents               the agents on this Mac (also: agents hide pi, with --history only its history, agents show pi)
skill-studio history              what was changed, newest first (also: history pdf, --limit 5)
skill-studio undo                 take back the last command, or any one: undo ID (also: redo)
```

- The text answer is for people and for agents. That of `look` stays under 2 KB however many skills there are: counts, and the
  lines that need you. `list` has a row for each skill, and `--json` prints every answer for programs. `--preview` prints a change without making it.
- `--repo PATH` with any command is the same as running it in that folder. The program goes to the folder before it does anything else, so nothing else knows of it.
- A word or option the program does not know is an error, and nothing runs. It never does more than was asked.
- Run `skill-studio skill` to install the guide in the shared skills folder, then start a new agent session.
  Run it again after upgrading to refresh the command list. Refresh keeps the choices made with `set` and `apply`.
  It ignores Finder’s `.DS_Store` and refuses to overwrite local edits. One undo restores the previous version
  or takes back the install and its links.
- Each command is declared once. The help text, the check of its arguments and the shipped skill come from that.
  A window or a server that comes later starts this program and shows its answer.

## The job is kept

These are the 13 things the evidence calls essential, and where each one went.

| What people need | Here |
|---|---|
| One list of every copy, all agents | `skill-studio` |
| Does anything need me? | The second half of the same answer |
| Everything about one skill | `skill-studio pdf` |
| What each agent's skill list shows, and at another limit | The same answer: what was shown and what was cut. `limit claude all` makes room for everything |
| Uses per skill and agent, with "unknown" where history is missing | `skill-studio uses` |
| Which skills are broken or doubled, and for which agent | In the first answer |
| Only when I ask | `set pdf ask`. For one agent `set pdf ask --agent claude`, where it has a setting that no other agent reads |
| Off for every agent, and on again | `set pdf ask` frees every agent's list. `set pdf off` also hides it from you |
| Off for one agent | `set pdf off --agent codex`, where the agent has such a setting |
| Fix a dead link | `remove <path>` |
| Repair a bad header | `fix pdf`. Every answer about the skill names the file, the line and the agents that refuse it. See [What each agent makes of a header](#what-each-agent-makes-of-a-header) |
| History, and undo in one step | `history`, `undo` |
| Something agents can use | `--json` and the skill |

The owner's own words for the job also include installing, updating and keeping your own versions. The first
version leaves those to the installers. [Room for install and update](#room-for-install-and-update) shows where
they fit.

## The parts

Each part is one Blood package. The compiler checks the last column: a function that touches the disk must say so
in its signature.

| Part | What it does | May touch |
|---|---|---|
| `disk` | Two services. `Read` lists and reads. `Write` has two functions and no delete | files |
| `agents` | One row per coding agent: where it looks, how it is told, what it writes down | nothing |
| `facts` | Folders, settings, install records and the agents' own lists for one place, as flat tables, and what a text of one of them says | nothing |
| `scan` | Fills those tables from the disk, and names what cannot be read. Finds scripts that may hide code | `Read` |
| `uses` | Session logs to counts | `Read`, its own index |
| `sources` | The installers' records, and what the wants file says Skill Studio got: each source with its skills, and what no record names. One reader for each installer | `Read` |
| `tools` | Starts the person's own programs, `git` and `claude`, and `trash` and `curl` of macOS: no question, no input, always a time limit | processes |
| `fetch` | What a source has, by git: where a pin leads now, the files of a commit, which skills it offers, and how an installed skill stands to them | `Read`, `Tools`, the folder for temporary files |
| `store` | What skills.sh has for some words, or its most installed skills, by our own server | `Tools` |
| `links` | Which other skills a text names, and whether it starts them, reads their files or only mentions them | nothing |
| `view` | What each agent sees, why, and what is wrong | nothing |
| `wants` | What the wants file says, and the keys that make it say something else | nothing |
| `plan` | A request, or the wants file, to a change. Or a sentence saying why not | nothing |
| `change` | Saves a change, then settles it | `Read`, `Write` |
| `answer` | The one frame of every answer, printed as text or as [JSON](json.md) | `Read` |
| `app` | One file for each command, and the table they are read by | all of the above |

The hard rules live in `view` and `plan`. Both are plain functions from values to values, so they can be tested
without a disk:

```blood
pub fn scan.read(folder: str) -> Facts needs { Read }
pub fn see(facts: Facts, agent: Agent) -> Vec<Row>
pub fn plan(facts: Facts, skill: str, want: Want) -> Change fails { Refusal }
pub fn settle(change: Change, side: Side) -> Vec<u64> needs { Read, Write } fails { std.sys.IoError }
```

## Looking

### What is read

Facts are flat tables that point at each other by index. Nothing is worked out at this stage. What could not be
read becomes a row, not an error that stops the rest.

| Table | One row is |
|---|---|
| Place | A folder some agent looks in, with its real path after links are followed |
| Entry | One item in a place: a folder, a link or a file |
| Skill | One real folder with a `SKILL.md`: name, description, header, sizes, the skills its text names |
| Switch | One setting about one skill, found in an agent's own settings file |
| Listed | One line of the newest skill list an agent wrote down for this folder |
| Unread | Something that could not be read: its real place, the link that leads there, why, for which agents, and whether macOS keeps it closed |

An **entry** and a **skill** are different things. On the owner's Mac `~/.claude/skills` is itself a link to
`~/.agents/skills`, so one folder on disk is one entry that all five agents reach through two places. Places are
compared by real path. That single rule removes the special cases for linked folders.

Claude Code keeps skills of its own in `synced` inside `~/.claude/skills`. It does not load them from there, since it looks no deeper than one folder. OpenCode and Grok Build
look deeper and do load them, and so do Codex and pi where `~/.claude/skills` is a link to the shared folder. So `synced` is a folder like any other,
but for where its skills come from: `sources` says that Claude Code brings them itself, and not that they are made by hand.

**An agent's own folder can be somewhere else.** `agents.here(home, variables)` is the one place that knows it:

| Agent | What moves its folder, with skills, settings and sessions |
|---|---|
| Claude Code | `CLAUDE_CONFIG_DIR` |
| Codex | `CODEX_HOME` |
| OpenCode | `OPENCODE_CONFIG_DIR`, else `XDG_CONFIG_HOME`. Its sessions: `XDG_DATA_HOME`, and `OPENCODE_DB` for the name or path of the database. `OPENCODE_CONFIG` names one more settings file |
| pi | `PI_CODING_AGENT_DIR` |
| Grok Build | `GROK_HOME`, for its program for the terminal. Nothing moves the folders of its desktop app |

Only the agent itself follows its variable: the others that read `~/.claude/skills` go on reading it in the home folder. A run reads the variables once, and `scan.here(home, variables)`
works out from them, and from what the agents' own settings say about where they look, how every agent is set up. A change, its undo and the history go by that whole list, `Run.all`; what is shown, counted and newly
written goes by those of it that count, `Run.who`: see below. So a file is an agent's settings when it is one of its `settings`, moved or not, and undo asks what all of them say together. When a change wrote a file that is no agent's in
this run and it was edited since, `undo`, `redo` and `history` say which variable to set, with its value, or which one to leave out. The program knows the variables of the terminal it
is started in. The window gets none from a shell's settings, so it has to ask for them (step 27).

**Which agents count.** `counting` in `core/app/agents.blood` is the one place that decides it: those whose settings folder is there, such as `~/.cursor`, or whose history, without the ones the person hid with `agents hide`. No command asks for itself.
An agent that comes later counts from then on, and `look` then names the choices it does not have yet. The hidden ones are taken out first: when none of the others is found, all the others count, and a hidden one stays hidden. While the lists of hidden agents in the choices file cannot be read, or the file is of a later version, nobody is hidden and no history is read.
When those lists can be read they hold, whatever else in the file is wrong, such as a line about a skill: that keeps more private.
A command that writes, and a count, work it out once they hold their lock and what did not finish was sent back (`counted_now`), since either may have changed it.
Reading and writing are two things: a change is made, checked and taken back by all agents, so an older one that wrote for a hidden agent can still be undone, and `remove` takes a link in its folder with what the link leads to.
Where a change touches a file or a folder that a hidden agent uses too, one sentence at the end of the answer says so (`also_hidden`). The words of an older change in `history` stay as they were typed. A preview asks what its command asks, and of every agent: both go through `begun`.
A change also keeps which agents counted when it was made (`counted`). `redo` asks of those and of the ones that count now whether the change still does what it did. It does not ask that of every agent, since `add` takes a skill also when a hidden agent has another one of that name, and `redo` would then refuse it.
`update` asks its sources before it holds the lock, and works out once more under it who counts. The keys that a person's choices stand in inside a skill's own files go into the new version by the files (`kept_in`), so a hidden agent's choice there holds. What a person edited in a skill of their own is brought into the copy of the new version that was fetched (`merged` in `core/app/merge.blood`), before it is held against anything else, so all that follows is one road for every update. A new version that a hidden agent would not load any more is left out, as for one that counts. What an agent stands to otherwise, and what is asked for again from the choices file, is of those that count.
**The shared folder**, `~/.agents/skills` and that of a repo, belongs to no agent: it is always looked at (`Facts.shared`), also when no agent that counts looks there, as on a Mac with Claude Code alone. A skill there that no agent loads is in `list` and `show`, and `show` offers the `add` that makes the missing link.

**Claude Code's settings** count as a whole file or not at all. One value it does not know under `skillOverrides` (it knows `on`, `name-only`, `user-invocable-only` and `off`) or under `enabledPlugins`
(`true`, `false` and lists of texts) makes it skip that file: every other choice for a skill or a plugin in it, and its model too. The next settings file still counts. This was asked of Claude Code 2.1.358.
`facts.skips` alone says so, for skills and for plugins. How Claude Code stands to every skill is then "not known", a plugin stands as if the file were not there, and nothing is written into the file, since a write
that mends the value would turn on all the rest of it. Every refusal names the file and the value. Any file a change would write into is asked this in `planned` in `core/change/change.blood`, as are pi's and OpenCode's for what this program does not follow there, so the history offers no undo that would be refused for it.

**A repo's own settings** win over the person's in a session that starts in the repo, so every look from there goes by both, in this order, and the last one that fits a skill counts. `repo_settings` in the table of agents says which files, and
`scan.settings_files` puts them in order. This was asked of the agents themselves, with a stand-in for the model, and [repos.py](../checks/agents/repos.py) asks it again:

| Agent | What it reads in a repo |
|---|---|
| Claude Code 2.1.358 | `.claude/settings.json` and then `.claude/settings.local.json` of the folder it starts in, and last the `settings.local.json` at the top of the repo's main folder. A session in the home folder reads `~/.claude/settings.local.json` too |
| Codex 0.180.0 | Nothing about skills. A row by path in the person's own `config.toml` can be about a repo's skill |
| OpenCode 2.6.7 | `opencode.json` and `opencode.jsonc` of every folder from the top of the disk down to the one it starts in, and then the same two and the Markdown files of its own agents in `.opencode` of each of those folders |
| pi 1.12.0 | `.pi/settings.json` of the folder it starts in, and of none above. Its list is about the repo's skills alone, and the person's about all others. A folder that the repo's list names comes first, and the person's `!name` does not reach what is in it, also when it is `~/.agents/skills` |
| Grok Build 1.0.122 | Nothing about skills. `[skills] ignore` in the person's own `config.toml` can name a repo's skill, its folder or any folder above it. That is its program for the terminal: what its desktop app reads is not known, since it needs an account |

A setting from a repo has that folder in `Switch.repo`. Where one decides otherwise than asked, `can` leaves the choice out, and `set` and `apply` name the file and change nothing (`plan.stays_by`, `in_vain`). A change is
made again as it was made, so `redo` and the history ask that only for the folder the change was made in, and offer and do the same from everywhere. Where an agent in the folder `redo` runs in then stands otherwise than the change asks, by a repo's own copy of the skill or its
own settings, the answer and its preview are `Partial` and name the agent and the copy or the file (`otherwise` in `core/app/undo.blood`). What `undo` and `redo` say of a skill is so in the folder they run in. A file of a repo's that cannot be read, or that its agent skips, is named, and how that agent stands to every skill is not known there. An `undo` does not wait for it.
Where `set` of a global skill would be done from the home folder, the refusal has the whole command for it. OpenCode's rule for loading a skill and its key for starting one by itself are two settings, so a repo's rule that lets a skill load does not stand in the way of `ask`.

**A choice for one repo alone**, `set pdf off --here`, is a setting and never an edit of a skill. The repo is the top of the checkout one stands in, also from a folder below it, and outside git the folder itself. `repo_switch` and `repo_own` in the table of agents say where it goes:

| Agent | Where it is written | A skill for every folder | A repo's own skill |
|---|---|---|---|
| Claude Code | `skillOverrides` in `.claude/settings.local.json` of the repo's main folder | off, ask, auto | off, ask, auto |
| OpenCode | `permission.skill` in `opencode.jsonc` at the top when that file is there, else in `opencode.json` | off, auto | off, auto |
| pi | `!name` in `.pi/settings.json` at the top, only for sessions that start there | - | off, auto |
| Codex | A row by the path of the copy in the person's own `config.toml` | - | off, auto |
| Grok Build | The folder of the copy under `[skills] ignore` in the person's own `config.toml`. Its desktop app has no such setting, so where that is there is no off | - | off, auto |

- **Shared settings.** Before `set`, `limit`, `apply`, `update`, `remove` or `redo` writes an agent setting, [tracking.blood](../core/app/tracking.blood) asks `git ls-files` in the checkout that holds the actual file. This includes a tracked file missing from disk and the target of a link. A tracked file or a failed check stops the whole command until the person runs it with `--allow-shared`. Consent lasts for one command. Undo restores the old setting directly.
- **Only as far as the skill lets it.** `ask` and `auto` go by the skill's header, for Codex by its `agents/openai.yaml`, and for OpenCode by its own key in the header first. These hold in every folder. So `auto` takes our line out, or writes `on` or `allow` where the person's setting for every folder says off, and `ask` is only for Claude Code. An agent that stands as asked already counts as done.
- **An agent that cannot is named and left as it is**, and the answer is `Partial`. When none can it is `Failed`. The `set` for every folder is then offered, and never done instead.
- **A worktree** has a folder of its own, but Claude Code lets the main folder's file win in each of them. So its choice is kept with the main folder and holds in every worktree, which the answer says. For the others it holds in the one checkout.
- **Before it writes**, `asks_here` in `core/app/here.blood` reads the agent's settings with the new text in place. When another rule still decides, such as one in `.opencode`, nothing is written for that agent and the file is named.
- **A settings file that leads out of the repo**, by a link in its path, is not written: the choice would hold elsewhere too. `set`, `apply` and `can_here` leave that agent out, and the first two name where it leads.
- **Two folders of one repo.** Whose file a choice is kept in (`Kept.folder`) and from which checkout the skill is found (`Hope.repo`) are two things. `apply` looks for a skill that the main folder does not have in the repo's worktrees, and `redo` looks at each choice from its own checkout, wherever it runs.
  Of two such choices for one skill the older is held back only under a later one for the same agent and repo, or one that goes by the same line of the same file (`Hope.line`), also when that one was made in another worktree or found the line there already. Two repos do not stand in each other's way.
  Beside a plain `set` it goes by the name, as [all other changes](#one-function-to-settle-them) do.
- **What is remembered** is what a line of the agent's own holds: off always, `ask` for Claude Code, and on where a setting for every folder says otherwise. Where the skill's header or a setting for every folder makes it so already, nothing is written or recorded for that agent, and the answer names what holds it. A choice for all agents leaves the saved one of each agent that did not get it.
- **`can_here`** in the JSON, in `show` alone, goes by the same function. A plain `set` that a repo's setting stands in the way of is refused as before, and offers itself with `--here` where that would work.

**Trust.** pi and the program of Grok Build for the terminal leave out what a repo has for them until the person trusts it, and `show`, `list`, `look` and `add --here` say so. pi goes by the nearest folder with an answer in `trust.json`, beside its settings, and without one by
`defaultProjectTrust` there: only `always` trusts. A no for a folder inside the repo is named by that folder. Grok Build goes by `~/.grok/trusted_folders.toml`, where only the entry for the top of the repo's main folder counts, or outside git the one for the folder itself, and asks nothing with `GROK_FOLDER_TRUST=0` or `[folder_trust] enabled = false`.
Codex asks before the first session in a folder, and then offers the repo's skills whatever the answer on record is, so nothing is said of it. What an agent leaves out hides no other skill (`Facts.shut`, `scan.shuts`).
One entry that is not as the agent writes it spoils the whole file, also when it is about another folder: pi then does not start in any folder, the home folder too, nor with an empty file, and Grok Build trusts no folder. Such a file is named, and how that agent stands to every skill is not known.

**OpenCode's own agents** are `build`, `plan`, `general` and `explore`, and those a person adds: under `agent`, `mode` or `agents` in a settings file, or as a Markdown file in `agent`, `agents`, `mode` or `modes` beside one. Each can have rules of its own, which go before
those for all. A skill is off for OpenCode only when none of them loads it. When only some do, the answer names those and the setting. `explore` has no skill unless a rule gives it one, and it does not count as one that is without. The agents that OpenCode runs by itself load none.
The header of such a Markdown file ends above the first line that starts with `---`, whatever follows in that line, or with the file, and a text with a colon in it needs no quotes there: `facts.own_agent_in` reads it so.
`facts.own_agents` alone knows this. A rule with an answer that OpenCode does not know, `off` too, does nothing there, and nothing here (`facts.rule_in`).

**OpenCode's settings** are `opencode.json`, then `opencode.jsonc`, then the file in `OPENCODE_CONFIG`. In each: `tools`, then `permission`, then the newer list
`permissions`. The last rule that fits a skill counts, and `*` and `?` in a rule stand for any text and any letter. A rule is written into the last of its own two files that
is there, and into the list where the file has one. A rule a person wrote stays where it is: when it decides, only its answer changes, and when a later one does, ours comes
last. A rule in the file of `OPENCODE_CONFIG` comes after ours whatever is written, so where it decides otherwise `can` leaves that choice out, and `set` refuses and names it (`plan.stays_by`).
`auto` takes a rule out only when it is written as this program writes one. In the object a name stands only once, so there a rule that a later one overrules moves to the end.
Comments stay.

**pi's `skills` list** leaves skills out by patterns, which pi also holds against whole paths. This program matches names with `*` and `?`. For a pattern with `/`, `[`, `{`, `(` or `**`
pi's state is not known: `show` names the entry and the file, and a write for pi is refused.

An entry there without a sign names a folder: one of skills, or one skill's own, also by its `SKILL.md`, and one whose file is gone names nothing. `scan.here` puts those in `Agent.named`, and `Agent.folders()`
gives them before pi's usual `reads`, as pi goes through them. `look`, a change and the count of uses go by all of them. That pi's settings name a folder says who can reach it, never whose it is: one that lies
in the repo is the repo's, and one of pi's usual folders stays that. pi takes the first copy of a name, so one in such a folder goes before one in `~/.pi/agent/skills` or `~/.agents/skills`, and after one of the repo.
A `+path` or `-path` can be written from a folder: for a skill in a folder the list names that is the folder of the settings file, for any other the one above its folder of skills. So once
`~/.agents/skills` is named too, `-skills/x` no longer fits a skill in it, for pi and for this program. With `*` or `?` in an entry without a sign, pi picks from the folders it names, and its state is not known.

**Off has to come about.** With one copy of a skill off, pi takes the next one, and a `+path` keeps a copy on whatever `!name` says. So off for pi is held only when no copy is left, `can` leaves it out where such an
entry stands (`plan.stays_by`), and `set` and `redo` refuse before they write and name the entry. Every command that makes a change asks one function, `in_vain` in
`core/app/shared.blood`: whether the agents would stand as hoped, and for a plugin whether its key would count. `redo`, its preview and the offer of `redo` in the history ask it through `unwelcome` in
`core/app/undo.blood`, which also asks whether the wants file, as it would be then, asks something else for one of the change's skills. All of it is asked on a look with the edits made, before one is written.

**The installers' records** are read by `sources`, `show` and `outdated` alone, into tables of their own, see [json.md](json.md#sources).

| Installer | Its records | Where it puts a skill |
|---|---|---|
| dotagents | `agents.toml`, what is asked for, and `agents.lock`, what is installed: in `~/.agents`, or in the top folder of a repo | `.agents/skills` beside them. Only what `agents.lock` has is its own: a folder that `agents.toml` alone names is by hand |
| `npx skills` | `~/.agents/.skill-lock.json`, or `skills/.skill-lock.json` in `$XDG_STATE_HOME`; in a repo `skills-lock.json` | The shared folder, agents' own folders, or both. The record does not say which, so every folder with the skill's name counts, as it does for the tool itself |
| Claude Code | `~/.claude/plugins/installed_plugins.json`, or the same beside its settings where `CLAUDE_CONFIG_DIR` moved them, with `known_marketplaces.json` and each marketplace's own list for the address | The plugin's own folder. In a marketplace that is a folder on this Mac, Claude Code reads the plugin there and not its copy. |
| Codex | `plugins/cache/MARKETPLACE/NAME/VERSION` in `~/.codex`, or where `CODEX_HOME` says, and `[plugins."name@marketplace"]` in its `config.toml` | The plugin's own folder |

**The network** is used by `outdated`, and by `add` and `update` for a git repo, through the person's own `git`, and by `update` for a plugin, through `claude`. For `outdated`: one request for each source brings the newest commit and the installed one without the files in them; a second one brings
the text of the few files in which a setting may stand. Nothing is kept: what was fetched lies in a folder of the system's for temporary files and is deleted at the end. On the owner's Mac a run over 23
addresses takes 2.3 s and brings 0.7 MB, so a cache would cost more care than it saves. For `add owner/repo`: one request for the names of all files, and one for every SKILL.md. Measured on 30 December: 9 skills
took 1.2 s and 64 KB, 216 took 1.6 s and 1.3 MB. git itself then writes the files into the folder for temporary files, without the person's git settings and with the repo's own attributes off: no filter such as Git LFS is started, and each file has the hash it has in the repo.

`find` makes one request to our own server, `api.useskillstudio.com`, which holds the key for skills.sh. macOS's `curl` makes it, because Blood's own encryption is not audited.
  - It holds the words the person typed and the number of skills, and nothing else: no name of a skill, a repo or a path on this Mac, no cookie, no login, and `skill-studio` as the program. `DNT: 1` keeps it out of the server's measurements.
  - `curl` reads no settings of the person (`-q`), follows no redirect, takes only https, and gives up after 15 seconds or 1 MB. A proxy that the shell names is used. One that the person set with a login gets that login, as from `git` and `npx`.
  - What comes back is somebody else's text. A row whose name or source has a sign that steers a terminal, a second line or signs that cannot be seen is left out and counted, and only `owner/repo` on GitHub gets a command.
  - There is no cache here: the server keeps each answer for five minutes. An answer took 1.1 and 1.4 s on 30 December.
  - The variable `SKILL_STUDIO_SERVER` is there for the checks, and takes only a server on this Mac: `http://127.0.0.1:PORT`.

Which skills a plugin has follows one rule, asked of Claude Code 2.1.358 in 128 layouts, and the same for a live folder and for a copy. "The entry" is the plugin's own in the marketplace's list.

| The plugin | Its skills | New ones that come along |
|---|---|---|
| Is the marketplace's top folder (`source: "./"`), and the entry names skills of which any path is there | Those the entry names, and no others. `./` in that list stands for the top folder and `skills/` | Those in a folder the entry names |
| Any other: in a folder below, in a repo of its own, or without such a list | Those in `skills/`, those the entry names and those `plugin.json` names, together | All |
| Has none by either row, and a `SKILL.md` at its top | That one | All |
| Has a `plugin.json`, while the entry says `strict: false` and names `skills`, `commands`, `agents`, `hooks`, `outputStyles` or `themes` | Not known: Claude Code reports a conflict and does not load it | Not known |

`strict` changes nothing else.

**Its commands** Claude Code lists among the skills, as `plugin:abc`. They are the `.md` files in `commands/`, at any depth, with `:` for each folder. A folder there with a `SKILL.md` is one command, and a file with a space in its name is none. `commands` in
`plugin.json` stands in the place of that folder: a path, a list of paths, or an object from each name to its file. `commands` in the entry adds to either. The model gets no command whose header says `disable-model-invocation`.

**Whether it is on** is one key, `enabledPlugins["name@marketplace"]`, in the last of these files that has it, for a session that starts in one folder:

1. `~/.claude/settings.json`, or the one in `CLAUDE_CONFIG_DIR`.
2. `.claude/settings.json` in the folder itself. The one at the top of the repo does not count for a folder below it.
3. `.claude/settings.local.json` in the folder itself, and then the one at the top of the repo. For a worktree that is the top of the main checkout.
4. The administrator's `managed-settings.json` in `/Library/Application Support/ClaudeCode`. This one is from Claude Code's documentation and was not tried.

`true` is on. `false` and a list of versions are off, also an empty list, and a plugin that no file names is off. A file that Claude Code skips, see [its settings](#what-is-read), says nothing, and the files before it decide.
This program then names the value and writes no plugin's key there. All of this but the last file was asked of Claude Code 2.1.358 itself.

**Codex's plugins** (0.180.0) are on or off by the last `enabled` in their table, on when the table has none, and off without a table. The files are the person's own `config.toml`, and then `.codex/config.toml` in each folder from the top of the repo
down to the one the session starts in. Codex reads such a file only with `trust_level = "trusted"` in the person's own: for that folder, or else for the top of the repo, or else for the main checkout of a worktree. All of this was asked of `codex plugin list`. One that the person's account installed has a file `.codex-remote-plugin-install.json` beside its version, and only Codex knows whether it is on. Codex has no
command that turns a plugin on or off, so this program names what to do: `/plugins` inside Codex, `codex plugin marketplace upgrade` and `codex plugin remove`. The plugins of the other agents are not read.

### Changing a plugin

A plugin is meant by its full name, `tools@shop`, which no skill has. Its short name, or a skill or command of it, changes nothing, and the answer has the command for the whole plugin.

- **On or off** is an edit like any other, of the file that decides it now, as `claude plugin` does it too. When no file has the key, it is the one of the plugin's scope. Both the project and local settings can be tracked by Git. Like a skill switch, a plugin switch needs `--allow-shared` when Git tracks the file or cannot check it.
  No wish is stored for it, so `apply` does not put it back. One `set` takes one plugin and no skill with it: each has an undo of its own.
- **`set`, `redo` and the offer of `redo`** ask the same before anything is written. Is the plugin installed in Claude Code? The key of one that was taken away would make Claude Code install it again. And is the file with the key the one that decides in the folder
  of the change? If another one does, that one is named and nothing is changed, also when it says the same already: the key would do nothing there and turn the plugin on or off in every other folder.
- **`update` and `remove`** run `claude plugin`, in the folder and for the scope of that one install: elsewhere it takes another one. `update` first asks the marketplace again. If that fails, nothing is called up to date. What came of it is
  read from Claude Code's record and its settings, both before and after, and not from what the program said: it writes the settings first and may stop before the record. `remove` keeps the plugin's data, `~/.claude/plugins/data/tools-shop`.
- Before starting Claude Code, `remove` checks the file that holds the plugin entry for that install, even if another setting overrides it.
  For user scope this is the person's own settings file, for project scope the installed folder's `.claude/settings.json`, and for local scope
  the main checkout's `.claude/settings.local.json`, even from a worktree or subfolder. The shared settings check follows links and asks for consent before uninstalling.
- A marketplace may want to run a command on this Mac to make a plugin. `claude plugin` runs it again by itself while it is the one the person agreed to. A new or changed one it refuses, and this program never agrees: the answer shows it and what to type in a terminal,
  where Claude Code asks.

A record that is damaged, closed or of a newer version than this program knows is named. A skill that lies where its installer puts skills, and that no other record names, is then "not known" and not "by hand". The same holds for one in the folder of a marketplace, when its list or `installed_plugins.json` is the record.

A look does not hash files, count tokens or look for other projects. Hashing is needed only to say whether two
copies with the same name are the same, so only those copies are hashed.

### What cannot be read

A link has three states: it works, its target is missing, or it cannot be read. Only the second is a dead link, which `remove` may
take. The same holds for a folder, a `SKILL.md`, a settings file and a history: what is not there is nothing, and what may not
be read is named, with its real path and the reason. The rest of the answer is given, and it says that it is not the whole one.
macOS answers "not permitted" for what it guards for your privacy, such as Documents, and "denied" for file permissions. Only the first sends
you to System Settings.

**What stops a write.** A command that writes decides how some agents stand to a skill. It is stopped by what may hide a skill or a setting
from **one of those agents**, and by nothing else. The refusal names the path. The code is `Unread.bars` in `core/facts/facts.blood`.

| Command | The agents it decides about |
|---|---|
| `set --agent codex` | Codex |
| `set`, `apply`, `add`, `remove` | All |
| A preview, `undo`, `redo`, and settling a change that did not finish | Those that go by what the change writes: one agent for its settings file, Codex for its file beside a skill, OpenCode for its own key in a header, all for any other key there or a moved folder, and none for a plugin's key |

`undo`, `redo` and settling are also stopped by any file the change wrote that cannot be read now, the wants file included.

| Cannot be read | Hides | For |
|---|---|---|
| A folder of skills, a link in it, or a `SKILL.md` | Skills of any name, so it counts for every name | The agents that look there |
| A settings file, also one with something in it that this program does not follow or that Claude Code skips | How its agent stands to every skill | That agent |
| `agents/openai.yaml` beside a skill | How Codex stands to that skill. A setting goes by name and a policy can be shared through a link, so it stops every write that Codex would read | Codex |
| Any other file of a skill | Whether two copies are the same | None: never stops a write |
| A history or a log | What a model was given, and uses | None: never stops a write |
| An installer's record | Who put a skill here | None: never stops a `set`. What writes the record itself has to ask |

`set --agent` is stopped by one thing more, for any agent: by a closed folder of skills when the name you typed is only a folder's, and by one in this repo when
you are in a repo. Either may hold the skill you mean.

### What each agent sees

For each skill and each agent, `see` puts two things side by side and never mixes them:

```blood
/// What the rules say about the disk as it is now.
pub enum Rule {
    Offered                 // the agent may pick it by itself
    WhenAsked
    Off
    AgentOnly               // the agent may pick it, and the person cannot start it
    Hidden { by: str }      // another skill with the same name wins
    Broken { why: str }
    Unknown { why: str }    // what decides it cannot be read
}

/// What the agent gave its model at the start of its last session in this folder, by its own record.
pub enum Given {
    Described
    Shortened { kept: u64 }
    NameOnly
    Absent
}
```

- **The rule** always names the file or key that caused it. It is per agent: the same header loads in one and fails
  in another: see [What each agent makes of a header](#what-each-agent-makes-of-a-header).
- **What was given** comes with the time of that session. Without a session here, or for Grok Build, it
  is "not known", and never "no".

When the two disagree, the answer says which of three things happened: the skill changed after that session, the
list was full, or our rule is out of date. So a wrong rule shows itself on the user's machine.

**An agent's list holds more than your folders.** Claude Code's newest list on this Mac:

| From | Skills | Characters |
|---|--:|--:|
| The shared folder | 91 | 25,621 |
| Plugins | 72 | 31,295 |
| Built in | 16 | 6,559 |

A program that reads only skill folders shows half of what the model sees. Here the others get a row from the list
alone, and the first answer says what fills the list. On this Mac one plugin, `vercel`, takes a quarter of it.

**Why not work out the list ourselves?** Skill Studio does, with about 4,000 lines that copy the private rules of two
agents. Both changed in December. Claude Code began to shorten descriptions where it had dropped them. Codex
0.176 stopped giving descriptions at all, unless a setting says otherwise. The owner had just raised Codex's limit so
that whole descriptions fit ([dotfiles #42](https://github.com/sergical/dotfiles/pull/42)). Ten minutes later the
first session with bare names started, and all 70 sessions since then got nothing else. Codex wrote that down each
time. The released Skill Studio does not know it.

**What if the limit were higher?** That needs only a sum: the length of all names and descriptions, against the
list the agent wrote down. Claude Code wrote 266 lists on this Mac in a month. 150 were cut, and 147 of those were
within 1% of the limit; the other three ran in temporary folders. All 116 whole lists were below it. So the answer
is one command, `limit claude all`, for example for `"skillListingBudgetFraction": 0.026`. This is the question behind the one
documented decision ever made from Skill Studio's output.

### The limit of an agent's list

`limit claude` and `limit codex` say what the limit is, who set it, and what the last list took. `all`, a value, `default` or for Codex `none` after that writes one change into the person's own settings, with undo.
All of this was found out on 30 December 2026. "Asked" means in a throwaway home, with a stand-in for the model and no account.

| | Claude Code 2.1.358 | Codex 0.180.0 |
|---|---|---|
| Setting | `skillListingBudgetFraction`, a share of the model's context, 0.01 without one. Above 0 and up to 1; it ignores any other value (asked) | `max_context_tokens` under `[skills]`, whole tokens. It goes by 10,000 when there is more. With 0 it refuses its whole settings file (asked) |
| What that is | 3 characters for each token: at 0.01 a list of 30,000 characters for a context of a million tokens and 6,000 for 200,000 (asked, with six models) | Without a value 2% of the model's context, 5,440 tokens for most of its models, or 8,000 characters when it does not know the context (its code) |
| What a skill takes | Its characters in the list, `<` and `>` as four each (asked) | The bytes of its line and the line end, a quarter of that in whole tokens (its code, and asked) |
| What goes when it is full | Whole descriptions (asked), of the skills used least first (its documents). Names always stay (asked) | It shortens the descriptions evenly. When not even the names fit, skills are left out of the list (asked) |
| The most it gives of one description | 1,536 characters with `when_to_use`, or `skillListingMaxDescChars` (asked) | 1,024 characters (asked) |
| Whether it gives descriptions | Always | Since 0.176 only with `omit_skill_descriptions = false` under `[features]` (asked) |
| What goes before the person's own file | The administrator's files (its documents), the repo's `settings.local.json` and then `settings.json` (asked). Before all of these the variable `SLASH_COMMAND_TOOL_CHAR_BUDGET`, in characters, from the shell or a settings file's `env` (asked) | `.codex/config.toml` in a repo the person trusts (asked), and `/etc/codex/managed_config.toml` and `requirements.toml` (its code) |
| Not looked at | `--settings`, a macOS profile, and settings that Claude Code gets from its server | `--profile` and `-c` |

OpenCode 2.6.7 and pi 1.12.0 have no limit: each gave 300 descriptions of 1,000 characters whole (asked). Grok Build writes no list down, and whether it has a limit is not known.

- **`all` never makes a list worse.** When the last list in this folder was written with the settings of today, has every skill that the agent loads now, and no description was shortened or left out, the limit stays, whatever an estimate says. The settings
  are those of today when none of the agent's settings files was written after the list. Whether Codex gives descriptions goes by its settings alone, since another version may have written the list.
- Else it goes by an estimate. **A limit is a ceiling, not a cost**: a higher one only lets through what is there. So `all` needs no exact value. It takes what every skill's own file has, and from the last list only the skills without a file here,
  and adds a quarter. When the limit that counts in this folder holds that, there is nothing to change.
- **Claude Code** then gets the share that holds it on the smallest context its models have, 200,000 tokens, in whole hundredths. So it holds on a larger one too.
- **Codex** gets descriptions, and the most tokens it takes, 10,000. `model_context_window` counts only up to the most the model can have, which is 272,000 for some, so also with that setting a list that fits into 10,000 gets that limit.
- **A list of Codex that needs more than 10,000** has no limit that holds it. Without one, a model with more than 500,000 tokens of context has more room, and any other has less. Which model it will be is not known, so `all` then sets a limit only where the
  person has one already, or where the last list shows that it had less without one. When the limit is 10,000 already and the settings ask for a context of more than 500,000, `limit codex none` is offered. When they name no context, the answer only mentions it. It takes the limit out and keeps the descriptions, while `default` takes both keys out, which gives names alone.
- Whether everything came whole is what the next list shows. The report says of a list only what is in it, and that a count is not known where it is not. A name without a description in a list that was far from full is not the limit's doing, nor is one
  the person's settings ask for, nor one of Codex while its descriptions are off. After a change of the settings that is known only of those the person asked for.
- Codex leaves whole skills out when not even the names fit. At least how many is known only with the settings of today, and when they set a limit or the names fit into the least it has, 2,000 tokens. Those that came with Codex are not counted.
- **What goes before the person's own file is named, and nothing is written**, since it would not count.
- The cost is about what the whole list takes more than the last one in this folder, in tokens. Claude Code itself takes 3 characters for one.
- Accepted: the limit is the person's own and holds in every repo, so 10,000, which helps a model with a small context, can be less than the default of one with more than 500,000 tokens. `limit codex all` says so when it writes the number.
- Accepted: with `skills.config = []` as a dotted key in Codex's settings the edit is refused, with its reason.

### How the rules are checked

The rules about agents are a table. Each value names the agent version it was checked with, the date, and how: asked,
read in the vendor's code or documents, or a guess. "Not known" is a legal value.

A new version of an agent is checked by asking it, not by reading about it. A script makes a throwaway home with a
handful of test skills, starts the agent there and compares. All five answer without an account, Grok Build by its program for the terminal, and the
three that were timed took half a second or less. Codex prints everything it would tell its model in 145 ms
(`codex debug prompt-input`).

### What each agent makes of a header

Asked of the agents themselves on 29 December 2026, by [checks/agents/e2e.py](../checks/agents/e2e.py), cases `headers`, and of OpenCode again on 30 December: Claude Code 2.1.358, Codex 0.180.0, OpenCode 2.7.0, pi 1.12.0 and Grok Build 1.0.122, each in a
home of its own, with a stand-in for its model. The desktop app of Grok Build needs an account and was not asked: that it refuses nothing is a guess.

- **refuses**: neither its model nor the person gets the skill.
- **by hand**: the person can start it, and its model is never told of it. For us that is `ask`, with the reason.
- **deaf**: it loads the skill and goes by nothing in the header, also not by `disable-model-invocation: true`.

No list in the program says which fault an agent minds. [readers.blood](../core/facts/readers.blood) does what each agent's own code does with a header, and looks at the result. Each takes the lines between two fences and reads them as YAML. When that fails:

- **Claude Code** puts the text of each line `key: text` at the start of a line in double quotes when it has one of `` {}[]*&#!|>%@` `` or `: ` in it, and reads again. When that fails too, it is deaf. Its header ends at the next `---`, also inside a text.
- **Grok Build** does the same. When that fails, it still picks the name and the description from their lines. With a line in it that is `---` behind spaces it finds no header at all.
- **Codex** puts a text in single quotes, at any depth, when it has `: ` in it, or starts with `[`, `{`, `@` or a backquote and is no YAML alone. When that fails, it refuses. It wants a description, `metadata` with keys below it, and at most 64 characters in the name.
- **OpenCode** makes the text of each line at the left edge that is no YAML alone a block, and so one with more behind its closing bracket. Without a second `---` it mends nothing. When it cannot read the lines, it refuses. The name and the description have to be texts.
- **pi** mends nothing and refuses. It wants a description that is a text.

Who may start a skill is also for the readers to say, with each agent's own words, asked on 30 December. What is none of them is no:

| | Yes | `disable-model-invocation` with yes | `user-invocable` with no |
|---|---|---|---|
| Claude Code | `true`, `yes`, `on`, `1`, in any case and in quotes too | only when asked | not by hand |
| OpenCode | the same | only when asked | not read |
| Grok Build | `true`, `True`, `TRUE`, and `"true"` | only when asked | not by hand |
| pi | `true`, `True`, `TRUE` | only when asked | not read |

Codex reads neither, and for the desktop app of Grok Build a plain `true` is a guess. `set` leaves an author's word for `user-invocable` alone when every agent takes it as wanted. Any other gives way to a plain `true` or `false`, and stays in a comment above it, so that `auto` brings it back.

The YAML is read by Blood's library. What an agent's own library does otherwise is in one place there, `parsed_by`. The five do not agree on these:

| The header | Claude Code | Codex | pi | OpenCode | Grok Build | `fix` |
|---|---|---|---|---|---|---|
| A text with `: ` in it, or that starts with `[x] `, `{x} `, `@` or a backquote | loads | loads | refuses | loads | loads | yes |
| The same with a comment on the line or in the next one | loads | loads | refuses | loads | loads | what to write |
| `[x] text: more`, `[a, b`, or `[Read, Bash(git: *)]` | loads | loads | refuses | refuses | loads | yes |
| A text that starts with `*`, `&`, `%`, `>` or `\|` | loads | refuses | refuses | loads | loads | yes |
| A text that starts with `- `, ends in `:`, or has a colon in its first line and goes on in the next | deaf | refuses | refuses | loads | deaf | what to write |
| A text over lines with a colon only below the first | deaf | refuses | refuses | refuses | deaf | what to write |
| `: ` or `[x] text` in a line below a key, such as `  note: when: needed` | deaf | loads | refuses | refuses | deaf | what to write |
| A quote not closed or closed too early, a line that is no key, `description:text`, spaces before a key | deaf | refuses | refuses | refuses | deaf | what to write |
| A tab as indentation | loads | refuses | refuses | loads | deaf | what to write |
| `metadata: author: Jane` | loads | refuses | refuses | loads | loads | what to write |
| `metadata:` with a text or a list | loads | refuses | loads | loads | loads | what to write |
| `name`, `description` or `metadata` twice | loads | refuses | refuses | refuses | loads | what to write |
| Another key twice, or a number as the description | loads | loads | refuses | refuses | loads | what to write |
| No description | loads | refuses | refuses | by hand | loads | what to write |
| `description:` with nothing after it, or a list | loads | refuses | refuses | refuses | loads | what to write |
| `name:` with a number or nothing after it | loads | loads | loads | refuses | loads | what to write |
| No header | loads | refuses | refuses | by hand | loads | what to write |
| Empty line above the first `---` | deaf | refuses | refuses | by hand | loads | what to write |
| Space before the first `---` | deaf | loads | refuses | by hand | loads | what to write |
| Space before the second `---` | loads | loads | refuses | refuses | deaf | what to write |
| `----` or `--- text` in the place of the second `---` | loads | refuses | loads | loads | loads | what to write |
| No second `---` | deaf | refuses | refuses | refuses | deaf | what to write |
| A byte order mark, a sign that no editor shows, at the start | loads | refuses | loads | loads | deaf | what to write |

All of them load a header that is valid YAML with `&name`, `*name` or `!!str` in it, with spaces after either `---`, with Windows line ends, without a name, with a name unlike the folder's, with `allowed-tools` as a list, with any keys below `metadata`, and
with a description of more than 1024 characters.

On 30 December 16,200 headers made of pieces that people write were read by our readers and by the real parsing code of Codex, OpenCode and pi, and 1,200 of them by Claude Code and Grok Build themselves. Known to stay wrong: a date alone as the description, which OpenCode refuses;
a last quote with a backslash before it, with which pi loads the skill; `description:[x]: text` beside a second description, with Codex; a text that starts with `! `, where Grok Build shows the text of the skill; `set` with `ask` for a `user-invocable:` with nothing after it, which it refuses; a person's `true` or `false` in the place of the one that `set` wrote over a word that agents take in two ways, such as `yes`, which `auto` and `update` take for our own; and Windows line ends with a fault, where Claude Code is deaf to some of them.

[faults.blood](../core/facts/faults.blood) says in words what Blood's strict reader minds, line by line, and how a person mends it. A fault belongs to each agent that still minds the header when all the others in it are mended. It stops at 20. `fix` writes only when nothing is wrong but that texts need quotes, none of them the name, and when by the same readers
every agent then loads the skill, and each that loaded it before has the same name and description after. So it leaves `Read: it # soon` alone, where some agents have the comment in the text, and `metadata: author: Jane`, which Codex refuses in quotes too.

Where the header ends is for `fences` in [keys.blood](../core/keys/keys.blood) to say, for reading, `show`, the preview and writing alike. A fence is a whole line `---`, with only spaces after it. With an indented `---` or a `----`
above the next one, agents do not agree, so neither `fix` nor `set` writes in that file. No byte below the header changes.

`list`, `show`, `look`, `set` and `fix` go by one plan, `repair` in [fix.blood](../core/app/fix.blood). They offer `fix` for a copy just when its own preview would do it. Only a copy with a fault costs that time, 16 ms each among 230 skills.
A repair is worth making when at least one agent that refuses the skill has it after, on or off, and no agent loses the copy it has now or gets another one in its place. One that has another copy first keeps that.
`redo` of a `fix` asks what `fix` would ask now, by the same `repair`, so it also mends one that is off by now, and refuses what is another's by now. It writes nothing when other agents
would have the skill by it now than did then, since only those it is recorded for may lose it again when it is stopped halfway, and offers `fix` for how it is now. From a repo with a copy of its own `redo` is `Done` too, and tells how it stands there.

One `fix` mends one header. In a repo a name means the repo's own copies, and the global ones only when it has none, as for `set`; `fix PATH` reaches each. Where an agent refuses more than one of those copies, `fix NAME` writes nothing, names each copy, and offers `fix PATH` for each one that it would mend. After one is mended, the other is only when an agent gains it by that.
`fix` mends what lies in a folder where an agent looks, or that settings name, but nothing behind a link on the way there, also when they name the skill or its file itself: that is another's. The home folder, the repo and a folder at the top of the disk, as `/var` on macOS, may be links.

With both `disable-model-invocation: true` and `user-invocable: false`, Claude Code and Grok Build have no way to start the skill. Codex goes by neither line, and OpenCode and pi still have it in the person's own list.

### What needs you

The second half of the answer is a list. Each line names the command that settles it, or says why there is none.

| Line | Shown when |
|---|---|
| Broken | An agent refuses it for its header. One line for each fault, with the agents, the line of the file and `fix`, or `show`, which says what to write |
| May hide code | A script in the skill's folder has, close together, calls that unpack text and that run text as code. It names the file and the line, and asks the person to read it. Or a script was not looked at, and why |
| Nobody can start it | Its header keeps the agents from it and the person too, and no agent on this Mac has it all the same |
| Not what you wanted | The disk differs from the wants file, for example since the last install |
| Agents disagree | Only when I ask for one agent, automatic for another, and you did not say so |
| Doubled | Two different skills have one name, and one hides the other |
| Did not fit | An agent cut its description or left it out. The line gives the setting that shows everything |

Which skills are not used is not in this list. `skill-studio advice` names those that are worth turning off or setting to `ask`, by the rules in [usage.md](parity/usage.md#what-advice-says). It never advises to remove one, and says nothing of a skill
whose description an agent cut. A skill the model never saw described cannot be blamed for not being picked.

**Code that may be hidden.** The malware of December 2026 in skills kept its code as compressed text in a helper script, unpacked it and ran it. `scan.scripts(folder)` in [hidden.blood](../core/scan/hidden.blood) looks for that shape and is the one
place that knows it. It takes a folder and no more, so it can be asked about one that is no skill yet. A script is named when the names of a call that unpacks and of one that runs text as code stand within 400 bytes of each other. That can be a comment too, so the warning says what the line may do. Decoding base64 is no unpacking unless the script holds a block of 1,000
characters of it. Large honest scripts do both, but far apart. Every copy counts, also a plugin's when the skill has its own, and whatever lies in `node_modules`. Only plain files are opened, and no link is followed. In one skill at most 2,000 files are looked at and 16 MB of scripts read, those nearest to its folder first, and the answer says where that ended. No warning does not mean safe.

Only `look`, `show` and `list --problems` read the scripts. For 347 copies with 520 scripts, 10 MB, that takes `look` from 29 to 73 ms, and from about 155 to 250 to 300 ms when nothing of it is in memory yet. One skill with 12,009 scripts, 74 MB, adds 38 ms and not 240, thanks to the limits. `list` and `set` take as long as before.

## Counting uses

**One use is one session in which the skill was typed by you, called by the agent, or read as a file.** The
three kinds are shown apart. A session counts once, however often it reads the file, and a sub-agent belongs to
its parent's session. A session continued from another one starts with a copy of its lines. Claude Code marks those
lines (`forkedFrom`), and they are skipped. Three tools once gave 24, 134 and 29 for one skill because each counted
something else.

- **Typed** counts only if the name is a skill's: `/compact` is a command of the agent. That is decided when the log is read, for the place where the session ran: the log says that a skill
  was loaded for the name, or a skill of that name lies where the agent looks from there. Where you ask from changes nothing.
- **Read as a file** means that the agent opened the `SKILL.md` it can see from that folder, or printed it with a
  command such as `cat` or `sed -n`. A command that only names the file, such as `ls` or `git diff`, is not a use.
  Neither is reading a copy in a source repo.

Reading has to count: on this Mac one skill was never typed or called in the last 30 days, and it was read in 20
sessions. The rule has to be exact, too. It finds 12 such shared skills. Counting every command that names the file
finds 26.

The answer has three possible values:

- a number
- *no use found*, with the day from which that holds
- *not known*, when no agent that can load the skill left a history of that time, or some of one could not be read

**Which days.** `uses` shows the last 30 days, because agents keep their logs for different times. Days are the person's own, by the Mac's
clock. The record keeps each time a session used a skill, not only the last one: a session can go on for days, and the period is cut before sessions are counted.

**Since when an agent is known.** Agents delete the logs that did not change for longest, and none that changed in the last 30 days. So all uses since the oldest log left last changed are
still there, and in any case those of the last 30 days. Another log of that first day can be gone already, so an agent is known from the day after it. When a log began says nothing: a session can go
on for weeks, while others that ran beside it are deleted. A use from before that day is shown, but its day is not called whole. OpenCode deletes nothing, and is known since its
first session, or for the last 30 days when that is more.

The record keeps, for each agent, from when to when it is covered. A count covers from that day until now. An earlier stretch goes on in it when it ended after that day, or less than 30 days
ago, also when no log is left now. Otherwise the earlier stretch stays beside the new one, and the days between them are not known. A count that could not read some of an agent's history covers
nothing for that agent: when that log is gone, its days stay not known.

**Which repo.** `--here` counts a repo with all its worktrees: more than half of the sessions in repos on this Mac ran in one. The record keeps the main folder of the
repo with each use, as it was when the session was first counted: agents remove their worktrees, and make one of another repo at the same path. For a worktree that was gone before the first count, the repo is not known.

A session started in a temporary folder outside the home is a test run and does not count.

**Reading.** The program searches the raw bytes for the few markers that can mean a use, and decodes only the lines
that match. A log with the same size and time as in the last run is skipped. One that changed is read again from its
start, which is fast enough: the prototype reads 1.9 GB in 0.15 seconds once the files are in memory. Logs are looked
for at any depth, because the sub-agents of a workflow keep theirs two folders deeper. Only `uses` reads the logs. The
first answer shows the counts of the last run, with their date.

**The index is a record, not a cache.** Claude Code deletes a session after 30 days. The rows stay, so after a
year the program can say "none in a year". A newer version that reads logs in a new way reads all of them again, and
only **adds** what it finds. It never takes a saved use away, because the line it came from may be gone: the log was
deleted, cut or written again. A version that must correct a count that was too high brings a step of its own for that.
Reader 21 has one: when the model leaves out the name of a plugin, Claude Code's log has the call as `lint`, and only the line with the skill's text, which names the
call (`sourceToolUseID`) and the skill's folder, tells that it was `tools:lint`. Up to reader 20 that was saved as a use of `lint`. When the log is read again and has a use of `tools:lint` at that same moment, the
saved one goes. Without the log nobody can tell, so there it stays a use of `lint`.
What the trials before the first release wrote counts as not there.

The index is one small file per machine in one folder, and the program adds up every file it finds there. Put
that folder in a synced place and the counts cover all your Macs. Only one count runs at a time: a second one waits, so
it cannot save an older result over a newer one. Showing the counts does not wait.

OpenCode keeps its history in SQLite. The system's own `sqlite3` reads it, read-only.

**Every folder a session was started in** is kept too (`met`), with the time of its last session, also when that session used no skill: by the main folder of its repo as it was at the count, since worktrees go. `repo` and
`list --all-repos` go by this and read no log. For a repo, only the uses of its own skills are looked up: 20 repos of 10 skills beside 200 global ones take about 0.13 s, and a plain `list` 0.04 s.

**When each skill was first found** is kept too (`skills`), by its folder, for global skills. A count that no longer finds one drops it. `advice` goes by it.

**Agents whose folder moved.** The record keeps every way in which an agent was set up when it was counted (`places`): where its sessions
are, and which folders of skills it reads. Each count adds how the agent is now, as `scan.here` says, and how it is without any variable. All of them are read, so sessions from before a move count, and so does a moved folder when the app is started without the terminal's variable. A session that lies in two places counts
once, because a log goes by its session's name and not by its path. Places are compared folder by folder: two profiles of Codex can share their sessions by a link and have an archive each.

- A session can have used a skill of any of the agent's folders, moved or not, wherever its log lies. So each agent has one set of skill folders, over all its places.
- A log can name a folder of skills that no count knew yet. So when `places` gets a new entry, every log is read again, once. The app, which has no variables, and the terminal then go back and
  forth without that.
- An agent cleans up only the place it writes to now. So it is known only from the day from which each of its places is.
- An older count says nothing of a place that it did not read. When one is found, the days before its own logs are not known any more, for the whole agent.

**Grok Build** keeps a folder for each session, `sessions/<working folder>/<session>`, with `summary.json` and the log `updates.jsonl`. This is what versions 0.1.220 and 1.0.122 write:

- Each line has an `eventId`, the session's id and a number. A fork starts with a copy of the lines of the session it was made from. The copies keep that session's id and time there, while the
  line's own `timestamp` is that of the fork. So a copied line is the same use as the first one, and still there when that session is gone.
- One tool call is on three lines. Only the second has its whole input, with a `variant` such as `ReadFile` or `Bash`, and only that one is read.
- A prompt that starts with `/` can name several skills. `chat_history.jsonl` has a line for each prompt, with its number (`prompt_index`) and the file of each skill loaded for it. That line decides: a
  skill that is off is not in it. The disk is asked only when the line is gone. When the file cannot be read, the session is one that cannot be read. A line with `hostTurn` is an echo or a command of
  Grok Build.
- The folder `subagents` of a session names its helpers. Their sessions lie beside it, and count for it.

## Changing

### What you want

```toml
# ~/.agents/wants.toml
form = 1

[skills]
code-review = "ask"
pdf = { all = "ask", codex = "off" }
tax = { from = "owner/repo", path = "skills/tax", at = "3f2c9e1…", pin = "v1" }

[options]
added_repos = ["~/src/new"]
hidden_repos = ["~/src/old"]
hidden_agents = ["pi"]
agents_without_history = ["grok"]
read_agent_history = true
```

One word is for every agent. In a table `all` is for every agent, and an agent's short name for that one. `from`, `path`, `at` and `pin` say where `add` got the skill: the source, its folder there, the whole commit, and the pin
that was asked for. `before` is the source it came from before `update --from` moved it, and `tree`, for a skill that `own` took from a record without a commit, the hash git gave its folder. They are never agents. `add`, `own`, `update` and `remove` write them, in the same change as the folder, and a choice on the line stays. For a repo they stand under `[repos."~/src/shop"]`.

| Value | Meaning |
|---|---|
| `auto` | The agent may use it by itself |
| `ask` | Only when I ask. Its description leaves every agent's list |
| `off` | Not even when I ask |

- A skill is named by the name in its header. A line under the name of its folder counts too.
- A skill without a line is left as its author made it.
- `set` reaches every global copy, except those inside plugins.
- If the file is a link, the program edits what it points to. So it can live in a dotfiles repo and reach every Mac.
- A line for a skill that is not on this Mac is reported and changes nothing. So is a choice for an agent this version does not know: the rest is followed.
- Each choice is a key of its own in the file, also where one word stands for a table with `all` alone. So `undo ID` takes one agent's choice back while another's, made later, stays.
- Comments, and keys this version does not know, stay as they are. `from` and `at` are never agents, whatever they hold.
- `form` is the form the file is written in. A file without it has form 1, as those of earlier versions. The program writes the line into a file it makes. A higher form than it
  knows is left alone: `set`, `apply`, and an undo of a change that wrote the file are refused, with "Update Skill Studio".
- `[skills]` covers global skills. In a repo, `set` without `--here` edits that repo's copy and stores no wish, because git remembers it.
- **For one repo alone**, `set --here` writes a table with the same kind of lines, under the folder of the checkout: `[repos."~/src/shop"]` and `pdf = "off"`. It goes before `[skills]` there. `apply` puts back every repo's lines, from whatever folder it runs in. A repo that is not there now
  is named, its lines stay, and the rest is done. A program from before step 7b reads the file and leaves these tables alone.
- **`[options]`** has the repos that `repo add` and `repo hide` wrote, by their main folders. `apply` does nothing for them: they say what is listed, and change no skill. And the agents that `agents hide` wrote, by their short names: those that do not count, and those whose history alone is not read. A choice for one of them under `[skills]` stays there, and waits.
- **`read_agent_history`** is the one switch for searching session logs and counting uses. Off keeps earlier counts on disk. On still leaves out hidden agents and those in `agents_without_history`. A command in a terminal keeps its old behaviour until this choice is made. The window starts each command with `SKILL_STUDIO_HISTORY=ask`, so a missing choice means off even after Undo. With `off` after a failed first run, it reads no history even if the saved choice says yes. The window asks again at the next launch if no choice was saved.

`set` writes the line and makes the edits, as one change. `apply` compares every line with the disk and makes the
edits that are missing. It is repeatable: a second run does nothing. It also carries an author's "only when I
ask" to agents that cannot read it: Codex ignores the header key, so it gets its own.

Before `ask`, `off` or `remove`, the answer names the skills whose text still tells an agent to do what then does not work: with `off` and `ask` those that start this one, and with `remove` also those that read its files. It stops nothing. `show` names every skill whose text sends an agent to this one. That matters: 138 of the
owner's 180 skills are named by another skill.

### Why the wish and the setting are in two places

An installer replaces the skill's folder on every update, and a setting inside it goes too. That is why the owner
wrote 143 lines of Ruby that run after each install. Skill Studio keeps the only copy of the choice there, so an
update either loses it or takes it for an edit of yours ([#1047](https://github.com/sergical/skill-studio/issues/1047)).

Here the choice lives in your file. The key in the skill's folder is only its effect, and `apply` can make it again
at any time. The key has to be there, because for `ask` there is no other place: only Claude Code also has a
setting for it, and the other five read the skill's folder.

### For one agent

`set pdf ask --agent claude` writes only what no other agent reads: a setting of the agent's own, or a key in the skill's folder that it alone knows. Where the header is the only way, `set`
changes nothing, says which others would change with it, and gives the command for every agent. `can` in the JSON goes by the same function, `refusal` in `core/app/can.blood`, and the
table of what each agent can have alone is `alone` in `core/agents/agents.blood`. Why `set` is about another copy than the one asked for is `elsewhere`, beside it. A choice for one repo has its own way, `set_here` in `core/app/here.blood`, and asks neither of the two.
`refusal` runs seven times three for each skill in `list --json`, which is cheap because a look keeps, for each skill, the row of each agent (`Look.rows`): 31 ms for 227 skills, with writing the JSON.

- **A choice for one agent is stored only when that agent can be kept so**, whatever the author's next version says: by a setting or a key that no other agent reads. For another one, such as `auto` for
  pi, there is nothing to keep. When the header says so already, `set` says that and stores nothing, and it takes out a choice that agent had of its own, such as its off. Else it refuses.
- `apply` judges a skill by the header it will have. A header that no agent needs written stays as its author made it, as for a skill in the folder of one agent that has settings of its own.
- An agent cannot have `ask` alone when the author wrote `user-invocable: false` and the agent obeys that: nobody could start the skill there. `set pdf ask` for every agent makes it `true`.
- `set` for every agent asks each one for what it would really stand to: with `ask`, one that is off by a choice of its own stays off, and a pattern a person wrote about it is not in the way.
- Claude Code cannot have `auto` alone while the header says ask: its own setting can only take away (asked, 2.1.358).

### How each agent is told

**Grok Build is one agent with two programs**: one for the terminal, `grok`, and the desktop app, whose [documents](https://docs.grok.com/build/agents-window/skills) call its window the Agents Window. Every answer has one row
for it, called Grok Build, with the short name `grok` (`grok-build` is taken too, and `cursor` in the lists of agents in the choices file). The two differ, by the vendor's documents, the real `grok` 1.0.122 and the code of the app 3.37.9:

| | For the terminal | The desktop app |
|---|---|---|
| Is on this Mac when this is there | `~/.grok`. Beside the folders `build-desktop` or `agent-host-daemon`, which the app makes there, also its sessions, settings or skills | `~/.cursor` |
| Folders of skills | `.grok/skills`, `.agents/skills`, and `.claude/skills` and `.cursor/skills` unless `[compat]` says no | the same four and `.codex/skills`, whatever `[compat]` says |
| In a repo | also the folders above, and nothing until the person trusts the repo | the folder it has open. It asks for no trust |
| Off for one skill | `[skills].disabled` and `[skills].ignore` in `~/.grok/config.toml` | no setting. It does not read those two |
| The header | obeyed | obeyed |

So the row goes by the programs that are here (`Agent.programs`, `scan.here`, `view.of_both`):

- **While one of them has a skill, Grok Build has it.** Where they differ the row says which one has it and what keeps it from the other: "only in its desktop app (in its program for the terminal: off by [skills].disabled in .grok/config.toml)". It is off only when it is off in both.
- **Off for Grok Build alone** is written where only the terminal is here. Where the app is here it is refused, also with `--here`, since the app ignores that setting. The refusal offers off for every agent, and ask.
- **Off for every agent** writes `[skills].disabled` and the two header lines, and holds in both.
- **Uses** of both count as Grok Build's, from `~/.grok/sessions` and `~/.cursor/projects`.
- **`agents connect grok`** adds the server to each program that is here, since each keeps servers of its own, and says so of each. `Served.Here` is when all of them have it.

| Agent | `ask`, for every agent that reads the copy | For this agent only | Checked |
|---|---|---|---|
| Claude Code | header `disable-model-invocation: true` | `skillOverrides` in `settings.json`: `user-invocable-only` for `ask`, `off` | live |
| Codex | `agents/openai.yaml` in the skill: `policy.allow_implicit_invocation: false` | `ask` and `auto`: the same key, which no other agent reads. Off: `[[skills.config]]` in `config.toml`, by name | live |
| OpenCode | the same header, unless `metadata["opencode/autoinvoke"]` says otherwise | `ask` and `auto`: that `metadata` key, which no other agent reads. Off: `permission.skill` in `opencode.json`, for the model alone, you can still type it | live |
| pi | the same header | Off alone: `!<name>` in the `skills` list of `settings.json` | live |
| Grok Build | the same header | Off alone: `[skills].disabled` in `config.toml`, where its desktop app is not on this Mac | live, and the app by its documents and code |

Live means this Mac shows it. Of the 89 skills set to `ask` here, none is in the newest lists that Claude Code
2.1.354 and Codex 0.179.0 wrote down, and all 91 automatic ones are.

### Off goes by name

**The rule.** An agent gets exactly the names by which its own settings know the copies it could load, and no other
name. The code has them in one table, `Facts.names`: writing, reading and undo all use it.

| Agent | The name its settings go by |
|---|---|
| Claude Code, OpenCode, pi | The name of the copy's folder |
| Codex | The name in the header |
| Grok Build | The name in the header. When it has several copies with that name, only the first one it reads has it, and each other one goes by its folder's name. Links to one folder are one copy |

`off` for all agents writes the setting of every by-name agent that is on this Mac. One that does not have the skill
today gets the name it would use for the copies that are there. So a skill stays off when it is installed again under
the same name, is updated, or comes from a repo. Under another folder name it is on again for the agents that go by the
folder; `apply` then says that the choice is not met, and writes the new name. The code is `known` in
`core/plan/plan.blood`.

- The by-name agents are Claude Code, Codex, OpenCode, pi and Grok Build. The desktop app of Grok Build has no such setting: it gets two lines
  in the header of the skill itself, so a reinstall takes them away and `apply` puts them back.
- An agent is on this Mac when its settings folder or its history exists. One that is not, or that is hidden, gets no
  setting: `apply` gives it one once it counts.
- Two skills that one agent knows by the same name cannot be told apart in its settings. Then `set` changes nothing and
  names both. When the agent has only the other one of the two, `ask` and `auto` leave its setting alone, and `off`
  is refused.
- `show`, `set` and the wants file find a skill by the same function, `named`, so a name means one skill everywhere.
- `auto` is a choice like the others: it is kept in the wants file, so `apply` keeps it after a reinstall, whatever the
  author's header says. `undo` takes that line back.
- `auto` for every agent gives back what the author wrote for `user-invocable`. `off` writes `false` there, and `ask` writes `true` over an author's `false`, but neither writes over a word that every agent takes so already, such as `False` for `off`. Right above the key the program then leaves a
  comment line that says what was there before: `# Before Skill Studio, user-invocable was not set`, or `was false`, or `was true`. `auto` puts that back and takes the line out.
  - The fact stands in the file it is about, so a new edition of the skill takes it away with everything else, and is taken as it is. Another Mac reads it too.
  - A key without that line is the author's or a person's, and `auto` leaves it. So is a value below the line that the program does not write there: it counts, and the line goes.
  - The line has no colon, so a reader that goes line by line does not take it for a key. Claude Code, Codex, OpenCode, pi and Grok Build were asked with it in the header, and all read the header as
    before. The code of Grok Build's desktop app (2026.12.23) was read: its YAML library skips comments, and so does each way it falls back on for a header that is not valid YAML.
  - `outdated` leaves the line out, as it does the settings themselves: it is no edit.

**Undo of a setting** goes by what happened to the file since:

| The settings file | What undo does |
|---|---|
| Is as the change left it | Exchanges it with the kept file, so every old byte is back |
| Changed, but the list the entry is in did not, to the byte | Puts back the whole list as it was, in the old order. Order counts: Codex goes by the last row, OpenCode by the last rule |
| Changed, and that list too, if only its spacing | Takes back only this change's entries, and reads the new text as every look does. It is written only when this skill is as it was before the change and no other skill differs from now. Else nothing changes, and undo says what to put back by hand |

When the kept file cannot be used, undo says why and changes nothing. The same when the path of a settings file leads to another
file than the one the change wrote, as when a person moved their settings and the link with them: undo names both and writes neither.

**A person's comment** on a line this program takes out is never lost. It stays, on a line of its own where the key or entry
began one. A row of Codex's that has a comment in it stays and says `enabled = true`. A rule of OpenCode's with a comment inside
is left alone, and undo says what to take out by hand.

One rule holds this for every format, `keeps` in the package `keys`: a text without one of the comments the old one had is not written. An object or list
that this program made goes only as a whole and only without a comment, also between its key and its value. Else it stays, and only the entries go.
The comment line about `user-invocable`, see "Off goes by name", is this program's own and goes with the key. Once a person wrote more in that line, it is theirs and stays.

A JSON object that the change had to make, such as `skillOverrides`, stays there, empty, when the file was written since. No agent reads anything into it.

### Two edits

```blood
/// What is at a path. An empty folder counts as nothing.
pub enum Print {
    Nothing
    Link { target: str }
    File { hash: str }
    Folder { hash: str }
}

pub enum Edit {
    /// Set one key in a text file. `None` means the key is not there.
    SetKey { file: str, at: str, was: Option<str>, now: Option<str> }
    /// Exchange what is at two paths. `was` and `other` say what each held before the change.
    Swap { live: str, spare: str, was: Print, other: Print }
}
```

| You ask | Edits |
|---|---|
| `set pdf ask` | The line in the wants file, the header key, and Codex's key |
| ... and Codex's file does not exist yet | It is written into the change's folder and swapped in |
| `set pdf off --agent codex` | The line in the wants file, and the key in Codex's settings |
| `set pdf ask --agent opencode` | The line in the wants file, and `opencode/autoinvoke` under `metadata` in the header |
| `set pdf notes lint off` | All of that for each skill, as one change |
| `fix pdf` | The whole header of the one copy that an agent refuses, as one key of the file: only the lines at fault are otherwise |
| `remove ~/.cursor/skills/pdf` | Swap that path with nothing |
| `remove pdf` | The same for each link to the skill, and then for its folder. `remove pdf notes` is one change of both |
| `add ./pdf` | Put a copy of the folder at `~/.agents/skills/pdf`, and a link to it in the skills folder of each agent on this Mac that does not look there |
| `add owner/repo pdf` | The same with the folder that was fetched, and the line in the wants file that says where it is from |

In the code the kinds are `Keys`, `Swap` for what is put aside, and `Put` for a folder or a link that comes in place of nothing or of what was there. What `Put` places is made in the change's folder first,
flushed, and compared with what it was made from. Then one move puts it in place, with the folders above it when they are not there yet. So a power cut leaves all of it or nothing, and `undo` takes those
folders away too.

A key edit changes one line and leaves every other byte alone. An undo
also works after an agent wrote into its own settings since, and never drops that: see the table above. A header the program cannot edit safely is refused, with the line to add by hand.

`disk.Write` offers two functions: `swap`, and `keep`, which writes a new file and refuses a name that is taken. A
key edit uses both. It keeps the new text in the change's folder, with the permission bits of the old file. Then it
swaps that with the live file, which is the real one behind any link. After each swap the program looks at what came
out. If that is not what it had read, another program wrote in between, so it swaps back and says so.

### One function to settle them

`settle(change, side)` puts every edit on the *before* or the *after* side. For each edit it looks at the disk:

- already on the wanted side: skip it
- on the other side: flip it
- on neither side: something else changed it, so report it and leave it alone

| Action | Is |
|---|---|
| Apply | save the change, then `settle(change, After)` |
| Undo | `settle(change, Before)` |
| Redo | `settle(change, After)` |
| Clean up after a crash | `settle(change, Before)` |
| Preview | print the change and do not settle it |

A change is a folder, and its name says how far it got:

```
changes/20261225T073102-114.making/   being made right now, or stopped there (also: .undoing, .redoing)
changes/20261225T073102-114/          in effect
changes/20261225T073102-114.undone/   taken back
changes/20261225T073102-114.dropped/  did not finish, and was taken back: it did not happen
changes/20261225T073102-114.let-go/   did not finish, and was closed as it was
    change.json                       who asked, for what, and the edits
    turn.0.kept turn.1.kept           one record for each time it was made, undone or redone, with when
    0.0 1.0                           what was put aside
    skill-studio-trash/pdf (kept by Skill Studio, 20261225T073102-114)/0.0/pdf
                                      the same, on its way to the Trash
    skill-studio-sent-to-trash        that it was sent there once, and on which day
```

A turn is over once its record has its ending, `.kept` or `.back`. A command killed between that and the folder's new name
finished its work: the change counts as what its record says, and the next command only gives the folder its name.

`history` reads these names and records, and writes nothing. It names the skills a change's edits are about, not every choice an
`apply` looked at. Whatever else lies in the folder of changes is not looked at. What
stands in the way of its undo is worked out each time, by the same code `undo` starts with.

Every writing command follows one recipe:

1. Take the lock. There is one, for the whole program. The system frees it if the process dies.
   A command that finds it taken waits 2 s, and then says so.
2. Take back a change that did not finish. It did not happen. This is done only where the disk is exactly as the change's
   record says. Else the change stays open, and the command goes on if it writes something else.
3. Look, and plan.
4. Save the change, with the hash of each folder that will move, which a look does not take. Flush it, and the folder
   it is in.
5. Settle it. Each flip is one system call: an exchange of two paths, or, when one side is empty, a rename that the system refuses if something came there meanwhile. So a file is
   never half-written or missing.
6. **Look again, and answer from that.** Ten bugs in Skill Studio had one shape: it reported what it had asked for,
   not what was on the disk.

More rules:

- One command is one change, however many skills it names. Undo takes back the whole command.
- Undo takes back each edit that is in effect by a turn of this change, whichever turn made it. What an undo found taken back already, and somebody
  put there again, is not this change's.
- An `undo` or `redo` that was stopped, and that the clean-up cannot take back because an agent wrote its settings since, is gone on with when the same
  command comes again: in the same record, which keeps the exchanges the stopped run had made and gets the new ones. So a stop in between loses none.
- A change records what it hopes for only of the skills it writes for. `apply` looks at every choice there is, and one that stood already does not stop its `redo` later.
- `undo` takes back the newest change in effect, and `undo ID` any one. Those before and after it stay.
- **One rule says when a later change stands in the way: the name.** Every change records the names of the skills it is about, and for whom it is, one agent or all. A `set` records every skill that was
  named, also one that stood right already. `apply` is for all, about the skills it wrote for, and `remove` for all, about what lay in what it moved. An undo is refused while a later change in effect shares a name
  with it and is for the same agent, or one of the two is for all, and it names the newest such change. Choices for two different agents, or two different names, do not stand in each other's way, nor do most of those for [one repo alone](#what-is-read).
  `redo` goes by the same rule, a change that did not finish holds others by it, and a preview and the history ask it too.
- No path is asked for that. Agents go by a skill's name in every folder, and a folder may be a link, or another one by then. So two repos with a skill of one name get in each other's way now and then.
  That is safe, and the answer names the newer change.
- So whatever the order, the newest choice still in effect wins, for every agent and in the choices file. The rule refuses more than it has to: `ask` for all under a later `off --agent claude`
  could go, but "take the later one back first" is easy to follow, and `set` is always there.
- What a person wrote since where the change wrote is never written over either.
- A command that finds everything as asked makes no change, so there is none to name: an undo of an older one is judged by the changes that were made.
- Each key a change writes is kept with the name of the skill it is for. The history of a skill goes by that.
- When something else has put back all that a change made, the change is still in effect in the history, and the rule above goes by it. `undo` then writes no agent's file, says there
  was nothing to take back, and ends the change, so the next `undo` is about the one before it.
- `redo` makes the change again that was taken back last, unless a new one was made since. So undo, undo, redo, redo ends where
  it began, in whatever order the changes were made, and after a new command there is nothing to redo. Which change `undo` and `redo` are
  about is asked in one place, `to_undo` and `to_redo`, by the history, a preview and the command. A change that stopped in the middle of
  a turn counts there as what it is once that turn is taken back.
- Asked to stop, by Ctrl-C or SIGTERM, a command ends before the first edit or between two, takes back what it made and says so.
- Undo gives back the bytes and the permission bits. The file's time is new.
- Undo checks every edit before touching any. If one was changed since, it stops, names it, and offers to do the rest.
- An unfinished change that cannot be taken back holds only what is about the same, by the rule above, and what lies in, at or above a folder it moved.
  Everything else keeps working, and each command that writes names the two ways out:
  - `undo ID` takes it back with less proof than the clean-up asks for: key by key, in the files as they are now.
  - `undo ID --let-go` closes it. This renames the change's folder and does nothing else: no saved byte goes, no file of
    an agent is written, and the answer says what stays as it is. It asks for no proof, so it works on any stuck change.
- A change whose record cannot be read is named in the history. It holds nothing, since nobody can say what it wrote. A command
  that needs that record says so.
- The program has no code that deletes. Change folders are plain folders. Remove them when you like. You lose
  the undo for those changes and nothing else.
- **The newest 20 changes that keep a whole folder keep it, and older ones hand theirs to the Mac's Trash** (`trim` in `core/change/kept.blood`). Settings changes keep everything. A removal keeps a folder while it is in effect, and an `add` once it is taken back.
  The newest is the one that was turned last, so what `redo` is about does not go. It runs when a turn that keeps a folder has ended, under the same lock, and never in a preview.
  - All folders of a change go in one parcel, by one move: a folder in the change's folder whose name begins with that of the skill, so a person knows it in the Trash, and ends with the ID of the change, so two versions of one skill have two names. Each one keeps its own name in it.
  - Where the folders are is asked of the disk each time (`spare_of`). While they are at their places or in the parcel the change is kept in every way: `history` offers its undo, and it holds older ones back. Undo and redo put them back at their places first (`unpack`).
    So a stop at any point, a refusal and "Put Back" in the Finder need nothing of their own.
  - Only when they are in neither, `history`, `show` and `undo ID` say on which day they went and how to have the skill again: one line that moves the parcel back and `undo ID`, which then brings back every copy, link and place. An `add` that was taken back has no such undo: its folder passes `add` again. Then the change holds nothing back, and `undo` and `redo` without an ID step over it.
  - Before the tool is called the day is noted in `skill-studio-sent-to-trash`, and a change with that note is never sent again. So a Trash that refuses costs one try for each change, and what a person put back stays.
  - A change that did not finish, or was let go of, is not touched and not counted, and the one just made stays whatever the clock says. No other change needs a folder that goes: each keeps what it needs in its own folder.
  - `/usr/bin/trash` does it, which macOS has since version 15, and no other program of that name. The variable `SKILL_STUDIO_TRASH` names another one in its place. It is there for the checks: they must never reach the Trash of the person who runs them.
  - A home folder without a `.Trash` keeps everything. The tool goes by the account and not by `HOME`, as far as its manual tells, so a check in a temporary home would else fill the person's own Trash.

### When the answer is no

| Case | Answer |
|---|---|
| The file is generated by chezmoi | The exact line, and the source file it belongs in. One call lists every such file, in 14 ms |
| A settings file is read-only or has comments the program would lose | The exact line to add by hand |
| `off` for Grok Build alone, where its desktop app is on this Mac | The app has no such setting and ignores that of the terminal. `set pdf off` hides it there by two header lines, and `--agent grok off` is refused, because other agents obey those lines too |
| A skill from a plugin | Claude Code's own switch does not work for it (asked, 2.1.354). The answer is the command that turns the whole plugin off, `set tools@shop off` |
| A name that means two different skills | Both paths, and the command with a path |
| `fix` of a header that has more than one reading, or lacks something only a person knows, such as a description | What to write, and where |
| `fix` of a skill that a link leads to outside the agents' folders, or of a plugin | Who has to mend it. One that settings name, with no link on the way, is the person's own, so `fix` mends it there, though `remove` leaves it |
| `fix` where only an agent that waits for the person's trust would refuse the header | That agent, and that the trust comes first. Nothing offers `fix` until then |
| `fix` while a settings file cannot be read, also one of the repo it runs in | The file |
| `fix` of a name whose header an agent refuses in more than one copy, of the repo or else of the global ones | Each copy by its folder, with `fix PATH` for each that it would mend, and why not the others |
| `fix` where the mended copy would hide another that the agent has now | Both copies. Take one away first |
| Two disks | The swap needs both paths on one disk. The answer says which folder is on another |

### Changes of the earlier app

The app that this program takes the place of kept its history in a database with a folder for each change, in `~/.local/share/skill-studio/history` or below `XDG_DATA_HOME`. `core/app/earlier.blood` reads both places and
writes in neither, so that app finds its history as it left it.

Taking such a change back is a new change of this program: what was saved goes to its path by the edits that every command uses, so a preview, a stop halfway, undo and redo work as for any other. Which ones were taken back is known
from this program's own changes. It is offered for a removal, an update, a mended header and who may start a skill, each for the whole Mac and for one copy, and only when all of this agrees:

- what is at the path now has the hash that the record has for after the change (`disk.earlier_hash`), and so has the file beside it for Codex. It is asked once more when the edits are ready, so a file saved meanwhile stays;
- what was saved has the hash that the record has for before it;
- the path is the folder of that skill, where an agent looks. What was removed is put back only where no link lies on the way, since the record does not say where one led then;
- the record of `npx skills` is of version 3 and says what it said after the change;
- the record itself does not mark the change as one that cannot go back, and both histories can be read;
- no later change of either program for the same skill stands, under the name of its folder or the one in its header.

Anything else in a record, a word that is not known too, makes the change one to look at, and `why` says what does the same where something does. A review date has nothing to go back to, since none is kept here.
[earlier.py](../checks/earlier.py) runs all four on records that version 0.5.6 wrote.

## What is stored

Everything is in `~/.agents/skill-studio/`, beside the skills, because a swap needs both paths on one disk. The
wants file is one level up, where you will find it.

| Kept | Why it cannot be worked out | If it is lost |
|---|---|---|
| The wants file | Only you know what you want | You write it again |
| The index of uses | Agents delete old logs | Counts start at the oldest log that is left |
| One folder per change | It holds what was put aside | No undo for that change |

Nothing else. Whether a skill is broken, doubled, hidden or not what you wanted is worked out from the disk each
time, so it cannot disagree with the disk. The history of changes is for undo and for reading. It is never asked
what state a skill is in.

## Speed

| Question | Budget | Why it is reachable |
|---|---|---|
| What each agent sees, new process | 100 ms | The prototype does it for the global folders of all the agents in 8 ms. A C test over 2,006 folders and 432 skills took 49 to 93 ms |
| The lists the agents wrote down | in the same 100 ms | The newest session of a folder is found in 0.4 ms for Claude Code and 4 ms for Codex, and the list mostly sits in its first 100 KB |
| New uses since last time | 100 ms | Listing 782 logs took 17 to 25 ms. Only logs that changed are read |
| Which skills are worth changing | 150 ms | Measured: 109 ms for 440 skills of which 397 are worth it, since the text of every skill is read for links. The first look takes as long as before, 50 ms there |
| First read of 3.8 GB of logs | 5 s, once | 1.9 to 3.7 s in a C test on 6 threads |
| `set` for one skill | 300 ms | Measured: 240 ms with 200 skills and 200 choices, off for all agents. That is four looks at the disk and 34 flushes, on a busy Mac |
| `set` for a source with 50 skills | 1 s | Not measured. About 100 key edits and 200 flushes, if each folder is flushed once |

The budgets are part of the design, because being fast is what removes code. Skill Studio has 14 caches. They
exist because one look there also finds every project, locks each one, hashes every file and counts tokens, which
takes 1.3 to 1.8 seconds. This design asks for less, so it needs none.

No budget covers the network. `outdated` gives each source 30 seconds, `find` 15, and `claude plugin` has 180 to ask a marketplace and 300 for the rest.

## How we know it works

| Claim | Check |
|---|---|
| Each command does its job | One run of the real program for each command, in a temporary home on a real disk |
| A crash leaves the old state or the new one | Run `settle` on Blood's simulated disk, cutting the power before and after every write |
| `set` does what it says, `undo` restores every byte, a second `apply` does nothing | For random libraries: set, settle, look again, compare |
| Uses are counted right | A second program counts the same logs in another way, and the numbers are compared |
| The rules about agents are true | Every look compares them with the agents' own lists. Each new version is asked |
| It is better than doing it by hand | Skill Studio's own benchmark (`tools/agent-bench`): agents do a job with and without the program, and what is on the disk afterwards is scored |

There are no tests that two implementations agree, because there is one implementation.

## Working inside Blood's limits

- A failed run-time check ends the process and skips clean-up. So no step relies on clean-up code, and no process
  lives long.
- The ownership checker still accepts some unsafe programs. So tables hold indexes instead of borrowed views, a
  value is never read and changed in one expression, and tests also run with the memory checker on.
- Blood's network encryption has not been audited, and a skill is text that an agent obeys. So the first version
  opens no connection at all.
- With Blood's own SQLite packages, reading another program's database can lose a row that program saved. So they are
  not used.
- All file access goes through the standard file service, which is what makes the simulated disk honest. It counts a
  new folder as saved at once, so no test notices when the flush of the folder above is missing. That flush is checked
  by reading the code.
- The language changes weekly. So the program is small, uses the standard library and one package (TOML), and pins
  its compiler.

## Room for install and update

A line in the wants file says where `add` got a skill and which version you accepted, see [What you want](#what-you-want).

Later `apply` fetches a folder that is missing or has another version, and swaps it in like any other edit.
Installing is adding a line, updating is moving `at`, removing is deleting the line, and your own version is a
source that is your own folder. It needs no new kind of edit, no new record and no new undo. A skill that an installer's record already names stays with that
installer, until the person asks for it with `own`: then that record lets go of it, and the line here takes its place. No skill has two owners.

That part of `apply` is not in the first version, because the evidence points elsewhere. The owner's list of sources in git already
drives an installer. All 53 update checks logged on this Mac reported an error, 51 of them because of one source that
needs its own sign-in. In Skill Studio's own benchmark, updating showed almost no gain over doing it by hand.

## What is not carried over

**Not needed any more.** The job these did is done another way, and they should not come back.

| Dropped | Why |
|---|---|
| Parking, splitting, copies per agent | They exist to turn a skill off by moving folders. The installer puts the folder back. "Off" was redesigned six times in six weeks |
| Imitating an agent's skill list | It is right for one version of another company's program. The agents write the real list down |
| Undo data for each kind of change, crash plans, repair passes | The list of edits is the preview, the crash record and the undo |
| The simulated disk behind dry run | The same list is printed |
| Event database | The change folders |
| Scan caches, refresh scheduler, watchers, partial answers | A full look is fast enough |
| Searching for projects | A question has a place |
| A second answer format, and one tool per function | One program, one answer per command |
| Packs as a thing of their own | Skills are grouped by source. `set` accepts a source |
| A lock for each project | One lock for the program |

**Left out for now.** Each fits this design, and each waits for someone who needs it.

| Left out | Why now | What would bring it back |
|---|---|---|
| Install, update, remove, your own versions | See above | Someone without an installer, or the owner replacing theirs |
| The desktop app | The first version has to be right before it is pretty. Blood cannot yet build a Mac app well | The terminal answer is used every week. Then a small Swift app that starts this program and shows its JSON |
| Was the skill followed, and does it still help? ([#1017](https://github.com/sergical/skill-studio/issues/1017), [#1018](https://github.com/sergical/skill-studio/issues/1018)) | It needs model calls and is another program | It can start from `uses --json`, one row per session |

**Another job.** Store and search, plugin install, trust prompts, review dates, editing skills, sessions browser.

## What would change this design

- **A look takes over 200 ms in Blood** on this library. Then decision 1 fails and a cache comes back.
- **An agent stops writing its list down.** Then its column says "not known", and the program asks the agent.
- **People without an installer start using it.** Then install and update come first.
- **Someone needs `off` where only `ask` exists.** Then moving folders has to be thought about again.
- **Blood breaks this code on most releases.** The design does not depend on the language. The same seven decisions
  fit in Rust, where the crash simulator and the checked "may touch" column would have to be built.

## Order of work

1. **Look**, on the real home, read-only. Compare the rules with the agents' own lists.
2. **Uses.** Compare the counts with a direct search of the logs.
3. **`set ask`, `set auto`, `apply` and `undo`**, first on the simulated disk with power cuts, then in a temporary
   home. This is where the program replaces the owner's Ruby script.
4. **`away`**, for one copy. `remove` has replaced it.
5. **`off` and single agents.** These write agents' settings files, which is where Skill Studio had the most trouble.

Then stop and use it for a month before adding anything.

The first version has a budget of 5,000 lines without tests. A part that goes over is a sign that a rule is in the
wrong place.

## What a prototype has to prove

These are the claims the design would fall with, riskiest first.

1. **The rules agree with the lists Claude Code and Codex wrote down**, for the owner's real skills. A skill the
   rules call offered is in the list, and no other is. Every difference is explained by name.
2. **A look at the real home stays under 100 ms**, process start included.
3. **`set <skill> ask` survives a power cut at every step**, on the simulated disk. It is two key edits and the line in
   the wants file. After `undo`, every byte is back.
4. **`apply` puts a lost setting back** after the skill's folder was replaced by a fresh copy, and a second run
   changes nothing.
5. **Uses counted as sessions match a direct search** of the logs for a few skills.

Turning a skill off by moving its folder is not one of them. The design does not do that.
