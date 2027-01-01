# What a command answers as JSON

The contract between the Blood program and everything that reads it: the window, the MCP server, scripts. Step 3 of the
[build order](parity/plan.md) built the frame, step 9 the skills in it, and the window already reads it.
It may change freely until the first release. After that, `form` goes up when a field changes its meaning or goes away.

## The frame

One JSON document, alone on stdout, for every `--json` run that ends by itself.

| Field | Holds |
|---|---|
| `form` | 1 |
| `error` | Present for a [reported source refusal](#reported-sources) as `reported_source`, or when a change needs consent for [shared settings](#shared-settings) as `shared_settings` |
| `shared_settings` | Only for [settings that Git tracks or could not check](#shared-settings) |
| `command` | The command that answered, such as `set`. A reader refuses an answer to another command |
| `end` | `Done`, `Failed`, `WrongUse`, `Busy` or `Partial` |
| `said` | One or more whole sentences for a person. Shown as they are, never taken apart |
| `next` | What the person can do now, each `{ "say": "…", "args": ["apply"] }`. `args` run the program; it is empty when a person must act |
| `undo` | The ID of the change this command made, for `undo ID`, or null |
| `confirm` | Only in a preview of `add`, `fix`, `update`, `own` or `remove` that would change something: the words that do exactly what it told. They end in `--as-previewed HASH`, and are `Failed`, with nothing changed, once the files, the settings or the source would make it another change. A plugin's preview has none, as Claude Code changes that itself |
| `data` | The command's own part, or null |

| `end` | Exit | Means | `data` | `undo` |
|---|---|---|---|---|
| `Done` | 0 | All of it holds now, also when nothing had to change | yes, or null: see below | if something changed |
| `Failed` | 1 | Nothing changed, also when `set` asks for what is not in `can`, or `apply` can follow no choice at all. `said` tells why | null, but for an `update` that [`overlaps`](#updates) stand in the way of: `left` has them | null |
| `WrongUse` | 2 | The words after the command are wrong. Nothing changed | null | null |
| `Busy` | 3 | Another run holds the lock, also after a wait of 2 s. Nothing changed | null | null |
| `Partial` | 4 | Some of it holds, some does not. `said` names both | what holds now, or null: see below | the part that changed |

- `end` and the exit number always agree. If they do not, or the exit is another number, or stdout is not one document,
  the program broke. After a command that can change something, or `list`, the reader **does not know** what is on the disk, and
  looks again before it shows any state as true. A broken `show` spoils only its own page.
- **`data` is null, whatever `end` is, when a command that changes something cannot name everything that changed**: it first settled an earlier
  change that was left open, it could not take back all it made, or it turned a plugin of which a skill cannot be read. So a reader asks for the
  whole list again whenever `data` is null, but for `WrongUse` and `Busy`, which change nothing.
- Stopping a run (Ctrl-C, or SIGTERM from the window) ends it after the edit it is making, never inside one. It then answers
  like any other run: `Failed` when it took back what it had made, `Partial` when it could not, and `Done` when the last edit was
  already made. One that waits for the lock ends at once, as `Failed`. A command that changes nothing about skills simply ends. A run that was killed leaves no answer; the next run settles its change.
- A reader runs one change at a time. It may kill one that does not end after SIGTERM, and then looks again.
- `set` for all agents where one of them stays as it was is `Partial`, and `left` names that agent. With `--here` that is usual, since few agents have a setting for one repo. It is `Failed` when no agent can do it, and `next` may hold the `set` for every folder: that is another
  choice, so a reader asks the person first. So is a `redo`, and its preview, that runs in a folder where a repo's own copy or its own settings keep an agent from what the change asks: the change is made all the same. A `set` of what holds already is
  `Done` with no `undo`: it made no change. `set` takes several names, as in `["set", "pdf", "notes", "off"]`, and makes one change of them with one `undo`. When one of
  them is wrong or cannot stand so it is `Failed`, `said` names each such one with its reason, all at once, and nothing changed. `apply` ends as `Partial` in the same way, and stays `Done` when the choices file names a skill that is
  not on this Mac, since it may be meant for another one.
- `add`, `new` and `skill` are `Failed`, with nothing written, when something else has the name or the place, or the skill is not one every agent would load. `said` gives the reason and what to do. They are `Partial`, as a preview and
  `redo` of one are, when an agent's own skills folder is a link to elsewhere: nothing is written through it, and `left` names the agent and the link to make. `new` reads the text of the skill from standard input. `skill` generates the guide from the public commands and keeps recorded settings when refreshing a copy it installed. `undo` is `Failed` once the skill was edited.
- `undo ID` takes back that change, also when it is not the newest, and leaves those before and after it. While a later change in effect is about
  a skill of the same name and for the same agent, or one of the two is for all, it is `Failed`: `said` names the newest such change, and `next` takes that one back. Two changes that are both for one repo alone, made with `--here`, stand in each other's way only where both go by the same line of one file. It is `Failed` also when a person's own edit wrote the same setting since. For one that is taken back already, or that something else has put back, it is
  `Done`, and offers `redo ID` while that makes this change again. When `undo` is not null, `next` holds "Take it back" with that same ID. An `undo` that is `Done` has none: its `next` holds `redo ID` when the [history](#history) offers it too.
- After a `Partial` that could not take back what it made, the change is still open. `undo ID` settles it, as any next command that writes does.
- **A change that did not finish** and cannot be settled holds only what is about a skill of the same name and the same agent, or the folders it moved: everything else goes on. A `--preview` of `set`, `add`, `new`, `skill`, `apply` or `remove` is `Failed` where the command would be for that reason. While there is one, `next` of every
  command that writes offers `undo ID` and `undo ID --let-go`. The second closes the change and keeps what is on the disk: it writes to no file of an agent, has no
  `undo`, and `said` names what stays and how.
- `uses` waits for another count for as long as that takes, and is never `Busy`.
- Without `--json`, `said` and `next` are printed as text: `Done` and `Partial` to stdout, the others to stderr.
- `--repo PATH` with any command is the same as running it in the folder PATH, and so is the answer. A reader that runs an entry of `next` adds the same `--repo`. When PATH is no folder, the answer is `WrongUse`.
- `--help` and `--version` answer as the commands `help` and `version`. With no command, the answer is that of `look`.

### Shared settings

`set`, `limit AGENT VALUE`, `apply`, `update` and `redo` check the agent settings they would edit, including when removing a rule.
This includes `set --here` and switching a Claude Code plugin with `set tools@shop off` or `auto`.
Before removing a Claude Code plugin, `remove` checks the settings of the selected install. Its confirmation command
includes `--scope` so it keeps that choice. Show the warning that plugin removal has no undo even after consent.
Their preview, refusal and completed change include `shared_settings` when a file needs consent.
Each entry has an absolute `path` (the target for a link) and `tracked`, either `true` if the path is in the Git index or `null` if the check failed.
Untracked files and files outside Git need no consent. With no such warning the field is absent.

A preview still returns the planned result and names the edits in `said`. Without consent a write returns
`Failed` with `error` set to `shared_settings`, null `data` and null `undo`. It makes no change.
Show the warning and ask before running the command in `next` with `--allow-shared` in the same folder.
Declining takes no command. Permission lasts for one run. Undo needs no extra option.

### Reported sources

- `add`, `update NAME`, `update SOURCE` and `update NAME --from SOURCE` can fail before any fetch,
  including during preview. The frame has `end: "Failed"`, `error: "reported_source"`, null `data`
  and null `undo`. Never retry automatically. Only explicit permission for this request allows
  `--allow-reported-source`. The separate `--trust` check still applies.
- A Claude Code plugin is marked if either its marketplace or its own source is reported.
  If a marketplace refresh reveals a reported source, the same error stops the plugin update.
  In that case `said` explains that the marketplace was already refreshed.
- In `update --all`, `data.skipped_reported` lists the skill names skipped for this reason.
  The field is absent when none were skipped. These skips alone leave `end` at `Done` and
  `left` empty, even if every skill was skipped. Preview uses the same rule.
- A source in `sources`, `show` or `outdated` and a skill's `record` in `list` or `show` include
  `reported_source: true` when marked. Otherwise the field is absent. In `outdated` the source's
  `newest` and `moved` are null and `why` explains why it was not contacted.
- `look` includes a problem of kind `reported-source` with the installed copy's ID.
  `list --problems` includes these copies too. See [how to refresh the list](parity/install.md#sources-reported-for-malware).

## Tools for agents

`skill-studio mcp` offers the commands to an agent as tools, over MCP on standard input and output. There is one tool for each command but `help`, `version` and `mcp`, from the same table as the help. A tool's answer is the document of its command with `--json`, as an object and as text.

- **Arguments:** a word of the command goes by its name in small letters, with an `s` when it takes several: `set` takes `names` and `state`. An option goes by its name with `_` for `-`: `allow_shared`. `new` takes the skill in `text`. Every tool takes `repo`, and without it answers from the folder the
  server was started in, or from the home folder when that is `/`. An argument a tool does not have is refused, and nothing runs. So is a value of another kind, null and an empty list too, as taking it for left out could make a change wider. `--confirm-tree` asks in a terminal, so no tool has it.
- **A long answer** of over 40,000 characters has null for `data`, and `cut` says how to ask for less. `said` still has it in words, or its beginning where that is too long as well, and `next` then has only its first entries: `cut` says both.
- **An error** (`isError`) is an answer whose `end` is not `Done` or `Partial`.
- **Started from the Dock,** an agent lacks what the person's shell sets. The first call asks that shell once, for at most 10 seconds, in a session of its own. When the shell does not tell, the call is an error, nothing runs, and the next call asks again. A server started with `SHELL=/bin/sh` asks that one. Variables that move an agent's folder are taken from it only where they are not set, and an empty one counts as set. The folders of its `PATH` come after those that are there.

## Skills

`list`, `show` and every command that changes a skill use the same shape, so a reader has one way to keep it.

```json
{
  "agents": [{ "id": "codex", "name": "Codex" }],
  "skills": [{
    "id": "…", "name": "pdf", "about": "…", "folder": "~/.agents/skills/pdf", "path": "/Users/me/.agents/skills/pdf",
    "repo": null, "mark": "9f2c…",
    "all": { "state": null, "why": "The agents differ.", "can": ["auto", "ask", "off"] },
    "header": null,
    "each": [{ "agent": "codex", "loads": true, "refuses": false, "state": "ask", "why": null, "can": ["auto", "ask", "off"] }]
  }],
  "unread": [{ "path": "/Users/me/Documents/team", "why": "~/.agents/skills/team leads there. macOS does not let this program read it.", "agents": ["codex", "pi"], "privacy": true }]
}
```

- **`id`** names one copy of a skill, also when two folders hold the same name, and stays the same between runs. Readers do not
  look inside it. `set`, `show` and `remove` take an ID wherever they take a name. `show ID` is about that copy alone. `set ID` is about the skill that copy is of, with all
  its copies, because a choice goes by name. It does only what `can` has in that copy's own row, and is `Failed` with the `why` of that row for anything else. A person may write a path to the folder too, as `library/pdf`.
- **`mark`** changes whenever any byte of SKILL.md does, the header included, also when SKILL.md or its folder is a link. It is null when the file cannot be read. A reader that shows the text asks `show` again when it changes.
- **`repo`** is the root of the repo whose own skill this is, or null for a global one. For a plugin's skill it is the repo the plugin was installed for. `set` goes by the same rule: a skill in a repo that
  is only linked to from the home folder is global.
- **`loads`** says whether this agent can see this copy at all. Counts per agent use it, so that no reader works it out.
- **`refuses`** is true when the agent looks at this copy and cannot load it for a fault in its header. `loads` is then false.
- **`header`** is null when no agent refuses the copy for its header. Else it is `{ "faults": [{ "line": 3, "why": "…", "to_do": "…", "agents": ["pi"] }], "can_fix": true, "why": null }`. `line` counts from the top of SKILL.md, `why` says what is
  wrong, and `to_do` what a person would write instead. **`can_fix` is exactly whether `fix` with this ID mends it**, by the plan that `fix --preview` shows, and when it is false `why` says why not. What the agents make of each fault is in
  [architecture.md](architecture.md#what-each-agent-makes-of-a-header).
- **`state`** is what the agent does with the skill now: `auto`, `ask`, `off`, `agent-only` (only the agent may start it) or null
  when it does not load it or, under `all`, when the agents differ. With `loads` true it is null when it is not known, because the agent's
  settings cannot be read, or hold a pattern this program does not match: a reader then shows `why`, and no state.
- **`can`** is exactly what `set` accepts for that row: under `all` for every agent, in `each` with `--agent`. A button, a menu and a shortcut use it alike. It is always a list, and
  empty where nothing can be chosen: the agent does not load the skill, something it depends on cannot be read, the choices file cannot be followed, a repo's own copy
  goes before this global one here, the skill is a plugin's, a repo's own settings decide it here, or, for `off` or for one agent, the skill is a repo's own.
  Whether a file can be written shows only when `set` tries: one that is read-only, or in a form this program does not edit, is still `Failed`.
- **`can_here`** stands beside `can` in the answer of `show` alone, not of `list` or of a command that writes, since it costs more to know. It is the same for `set --here`, the choice for this repo alone. Under `all` it has what at least one agent can do: `set --here` is then `Partial` when another cannot, and `left` names each of those. It is empty in the home folder.
  Outside git the folder one stands in counts as the repo. Asking for what the header or a setting for every folder makes so already is `Done` with no `undo` when no agent needs a line of its own for it, and `said` names what holds it. No `why` goes with it: a reader that wants one asks `set --here --preview`.
- **`why`** is a sentence when something needs one: why the agent does not load it, such as a repo that the person does not trust in it yet, why a choice is missing in `can`, or which of OpenCode's own agents alone load it.
- **A plugin's skill** is in `list` and `show` as `tools:lint`, one row for each folder. Its own agent stands to it as the plugin and the skill's header say, and for every other `loads` is false. Its `can` is empty: `set tools@shop` switches the plugin as a
  whole. A plugin's commands are in [Sources](#sources), and those that Codex and Claude Code have built in are in no answer.
- **`agents`** has the agents that count: found on this Mac, and not hidden with `agents hide`. With none of them found, all that are not hidden count. No other one is in an answer, but for one sentence in `said` when a change touches files that a hidden agent uses too. `--agent` with another one is `Failed`, and for a hidden one `next` holds `agents show`.
- **Order.** `skills` go by name, without regard to upper and lower case, then by path. `agents` and `each` keep one fixed order.
- **`unread`** holds what could not be read and may hide a skill or a state. **What the answer says of skills and their states is complete exactly when it is empty.** What was not looked at in a skill's scripts is in [`not_looked_at`](#scripts-that-may-hide-code) alone. A reader does not
  count a skill that lies there as gone. `path` is the real place: a folder that holds skills, a skill's folder, or a file in one such as its SKILL.md. So an entry is about a
  skill when one of the two paths is the other or lies below it. `agents` are those that may see
  more, or stand otherwise, than the answer says, for example because a copy in its own closed folder wins: for any other agent it is complete. `privacy` is true when macOS keeps the program out: only that can be allowed in System Settings >
  Privacy & Security, and `next` says so. File permissions never are. In `list` and `show` it also holds a record of an installer, and the count of uses when that cannot be read.
- **A dead link**, whose target is gone, is no skill and not in `unread`. A link whose target cannot be read is in `unread`, and never called dead.

What each command adds:

| Command | `data` |
|---|---|
| `list` | All of the above, and what is said in [List](#list). Without a filter it is the whole truth of one moment: a skill that is not in it is gone, but for what `unread` may hide |
| `set`, `undo`, `apply` | `agents`, every changed skill whole in `skills`, `gone`: the IDs of the skills that are no more, never null, `plugins`: see [Plugins](#plugins), and `left`: what a `Partial` did not do, one entry for each copy and agent, each `{ "id": "…", "agent": "codex", "why": "…" }`. `agent` is null when it concerns all of them, or one this version does not know, and `id` when it is about a plugin, or about a choice for a skill that is not on this Mac |
| `apply --here` | The same as `apply`, plus `restores`, one row per missing skill with destination `name`, the skill name in its `header`, destination `path`, `source` (the package name for a bundled npm skill), `installer` (`npx-skills` or `dotagents`), `commit` (empty if unrecorded), new `links` by path (per skill or to the whole directory), `trust` reasons and `scripts` as for `add`. `skipped_local` lists names from local paths. `skipped_sources` gives the `name` and `kind` of other skipped entries (`well-known`, `download`, or `node_modules` for an npm package that is not installed, cannot be read or differs from the lock). Empty skip lists are omitted. Preview has the same rows, with `undo` null. A repeat with nothing missing has an empty list and no Undo |
| `show` | One skill, a row for each copy, with `text`: SKILL.md without its header, `scripts`: see [Scripts that may hide code](#scripts-that-may-hide-code), `links`: see [Links between skills](#links-between-skills), `record` as in [List](#list) but for all known time, and `size`: `{ "files": 3, "bytes": 2048 }`, or no `size` when a folder in it cannot be read. And where it comes from: `sources`, `by_hand` and `not_known`, see [Sources](#sources). `changes` has the newest three changes to it, and older ones that did not finish, and for a plugin's skill to its plugin, as in the [History](#history), and is null when they cannot be read. `commands` are the plugins' commands of that name: `{ "plugin": "tools@shop", "name": "abc", "file": "…", "text": "…" }` |
| `show SOURCE` | The same fields. `skills` is empty, and `sources` holds the source, once for each record that has it. A name that is both a skill and a source is the skill |
| `sources` | `sources`, `by_hand`, `not_known` and `unread`, see [Sources](#sources) |
| `outdated` | See [Newer versions](#newer-versions) |
| `show --diff` | How the copies differ, see [Copies](#copies) |
| `add`, `new`, `skill` | The same as `set`. `skills` holds each skill at its new place, also when it was there already with the same files: then `end` is `Done` and `undo` null. `left` names each agent on this Mac that did not get it, and why |
| `add SOURCE` for a git repo | The skills it has, see [Skills of a git repo](#skills-of-a-git-repo). Nothing is written, so `undo` is null |
| `find` | See [Skills of skills.sh](#skills-of-skillssh) |
| `fix` | The same as `set`. It mends one copy: the one with this ID, or with a name the one that an agent refuses, in a repo its own copy first. When no agent refuses one, `end` is `Done` and `undo` null. When it cannot be mended it is `Failed`, nothing is changed, and `said` has what to write. When agents refuse more than one copy of the name it is `Failed` too, and `next` has `fix` with the ID of each copy that it mends |
| `own` | The same as `set`. When every skill is the person's already, `end` is `Done`, `undo` null, and `skills` empty |
| `redo`, `update`, `remove` | The same as `undo`, see [Remove](#remove) |
| `update` for skills | The same as `set`, and `updates`: see [Updates](#updates). `left` names each skill that was asked for and not updated, and why. With `--preview`, `updates` is what would be done, `undo` is null, and `next` has the command that does it |
| `look` | `agents`, each with its number of skills, a plugin's too, that are `auto` (`agent-only` among them), `ask`, `off`, `hidden`, `broken`, `unknown` and `untrusted` (left out until the person trusts the repo in that agent), and how many of them all lie `here`, in this folder. `needs`: every line of what needs the person, also those the text has no room for. `problems`: the same for a window, see [What needs the person](#what-needs-the-person). And `unread`. When an agent's list had no room for every description, the frame's `next` holds the command that makes it, `limit claude all`, or `limit claude` where that alone does not do. The same goes for `show` of a skill that lost its description |
| `uses` | See [Uses](#uses) |
| `pulls` | See [Pull requests](#pull-requests) |
| `advice` | See [Advice](#advice) |
| `limit AGENT` | See [Limit](#limit) |
| `limit AGENT VALUE` | The same as `set`, with every list empty: no skill changed. A reader asks `limit AGENT` again |
| `repo` | See [Repos](#repos) |
| `agents` | `agents`: those that count, as in every other answer, each with `skills`, how many `list --agent` has, `last`, the day it last used one, or null, `history`, whether its history is read, and `why` its uses are not known, or null, in the words `uses` has for it. `hidden` and `absent`: those a person hid, and those not found on this Mac, each with `id` and `name`. `counted`: when uses were last counted, or null. And `unread` |
| `agents settings` | Detects agents without reading session logs or saved counts. `history` is true, false or null if unanswered. Each row of `agents` has `id`, `name`, `found` on this Mac, `shown` (not hidden), `excluded` (history excluded by name even with the switch on) and `server`: whether its MCP server `skill-studio` starts this program (`here`), something else (`elsewhere`), is not there (`none`) or cannot be known (`unknown`). |
| `agents connect [AGENT…]` | Answers like `set`, with no `undo`: each agent’s own command writes its settings. With exit number 4 some were connected and others not. An agent that is hidden, or whose entry `skill-studio` has settings of its own such as `env`, is left as it is, and `said` says so. |
| `agents settings on\|off\|keep [hide=AGENT…] [show=AGENT…]` | One change like `set`. Set or keep history permission and change only the named agents’ visibility. Per-agent history exclusions stay. Ask for a new list after saving or undoing. |
| `agents hide`, `agents show` | `show` takes an agent out of both lists, the hidden ones and those whose history is not read, so `--history` is for `hide` alone: with `show` it is `WrongUse`, and `next` has the `show` without it. Else the same as `set`, with the agents that count from now on in `agents`. Every row has another `each` then, so `skills` holds them all, and `gone` those that only a hidden agent has. After it, and after `undo` or `redo` of one, a reader asks `list` again: the uses in every `record` and what `list` says of plugins go by the agents that count, and no answer of a command that writes has those |
| `repo add`, `repo hide` | The same as `set`, with every list empty: no skill changed. A reader asks `repo` and `list --all-repos` again |
| `history` | See [History](#history) |
| `help`, `version` | Their own rows, as the structs in [core/app](../core/app) name them. The steps that need them settle them here. `hashes` and `paths` are for our own checks alone, and not in `--help` |

## Remove

`remove ID` takes that one copy, or for a folder outside every agent's own, the links to it. When it is the only one of its name it is `Failed`, and `next` holds `remove NAME`, which takes the skill for every agent. For a plugin's skill it is `Failed`
too, and `next` holds the command for the whole plugin of Claude Code; `said` has that of Codex.

After `remove pdf`, where pi's settings name a folder with an original in it, `data` holds:

```json
{
  "skills": [],
  "gone": ["/Users/me/.agents/skills/pdf"],
  "plugins": [],
  "left": [{ "id": "/Users/me/library/pdf", "agent": "pi", "why": "It still has pdf, at ~/library/pdf" }]
}
```

- **A reader brings its list up to date** after every command that writes, by dropping what is in `gone` and putting in what is in `skills`. The two say what changed in the list of the folder the command ran in, also when `undo` or `redo` is of a change made in
  another folder. `said` is about that folder too: only of a skill or a plugin that is not found there it tells how it stands where the change was made, under that folder's name. A skill is in `skills` also when only what can be chosen for it, or the reason, is another.
- **`record`** is never in the answer of a command that writes. A reader keeps the one it has. Uses are counted by name. So when an ID in `skills` is new to the reader or comes with another name than it had, or an ID it had is in `gone`, it asks `list` again for the `record` of every skill
  with those names, old and new. When `plugins` is not empty it asks for the `record` of every skill, as each may name a plugin as its source. An ID can come with another name: a plugin's skill is `lint` while a person's own link to it is there, and `tools:lint` without that link.
- **`gone`** has a skill also when only links went and its folder stays, as in a repo's own `skills/`: no agent finds it any more. The skill of a plugin, to which a person's own link went, is not gone: it is in `skills` as `tools:lint`, with the same ID.
- **`left`** has each agent that still has the skill from a folder `remove` does not touch, and `end` is `Partial`. The preview, `redo` and the preview of `redo` say the same.
- `show NAME` of a skill that is gone is `Failed`. When a `remove` in effect took it from an agent, in the home folder or in the repo one stands in, `said` tells when, and `next` holds the `undo`, or `said` why it cannot be taken back.

## List

`list [TEXT]` with any of `--agent`, `--not`, `--state`, `--problems`, `--not-used`, `--days`, `--source`, `--here`, `--sort`, `--limit` and `--all-repos`. It reads, and counts nothing. Beside `agents`, `skills` and `unread` it has:

```json
{
  "repo": null,
  "found": 230,
  "history": ["codex"],
  "counted": { "from": "2026-11-30", "to": "2026-12-29", "at": "2026-12-29T14:03:22+01:00", "agents": [{ "id": "codex", "name": "Codex", "since": "2026-11-30", "why": null, "may_have_more": false }] },
  "watch": ["/Users/me/.agents/skills", "/Users/me/.codex/config.toml", "/Users/me/.grok"]
}
```

and in each row of `skills` a `record`: `{ "sources": ["owner/repo"], "used": { "sessions": 2, … }, "by_agent": [ … ] }`

- **`repo`** on the list is the folder `repo add` and `repo hide` use, even when there are no skills. It is the main Git folder for a subfolder or worktree, the current folder outside Git, and null at home or with `--all-repos`. Keep the original working folder for commands, since agents can see different skills there.
- **`record`** is only in `list` and `show`. A command that changes something leaves it out, because it did not look: a reader then keeps what it has.
- **`record.sources`** are the names of the entries of [Sources](#sources) the copy comes from. It is empty for one made by hand, and null when that is not known.
- **`record.used`** is what `uses` says of the skill of that name, in the shape it has [there](#uses), so all copies of one name have the same. **Null is not known, and never "not used"**: so it is too when a folder of an agent's logs was closed at the last count. With `--agent` only that agent's uses count.
- **`record.by_agent`** is only in `list`, without `--agent`: `[{ "agent": "codex", "used": { "sessions": 1, … } }]`, one for each of `agents`. `used` is what `list --agent codex` has there, so null is not known. It is left out while `counted` is null. A reader that lets a person choose an agent needs no other question.
- **`history`** names the agents whose logs may be read. When empty, the window clears Activity and skips `uses`. In this case `counted` is null even if there was a count before. No command suggests `uses` while reading history is off for all selected agents.
- **`counted`** is the period of those numbers and the time of the last `uses` on this Mac, whose day is the last one. It is 30 days without `--days`. With history allowed, it is null when `uses` never ran here: then every `used` is null too, and `next` holds `uses`. It is null as well when the count is there and cannot be read: then `unread` has its file, and `next` does not hold `uses`.
- **`watch`** is where a change can change this answer, but for its uses: at one of these paths, or anywhere below. They are what this look read, so a reader that follows them needs no rule about agents. A path may be a file, a folder or
  nothing yet, and stands by its real place too, as macOS names that one. One that is a link stands for the link alone: where it leads is not to be followed as a whole. The logs of agents, and what this program keeps for itself, are never among them. For a skill linked from another checkout, the watch includes the sibling files it needs there, even before they exist.
  A reader takes the paths of each new answer, since they change with what is there.
- **`found`** is how many rows there are, also when `--limit` leaves some out.
- **An agent has a skill** when it loads it and it is not off. `--agent codex` gives those, also where the state is not known, and `--not claude` takes out each name that Claude Code has. `--problems` includes copies that [need a missing skill](#missing-skills), copies from [reported sources](#reported-sources), copies that an agent refuses for their header, and those whose state is not known for an agent that can see them, and those with a [script that may hide code](#scripts-that-may-hide-code) or one that was not looked at. With `--state` it is that state, for the agent or for any: `auto`, `ask`, `off`, `agent-only` or `unknown`.
- **`--not-used`** gives the skills with 0 sessions, and none whose `used` is null: `said` tells how many those are.
- **`--source`** takes a source by any name that `show` takes for it, or `by-hand`.

### Every repo

`list --all-repos` has the skills of the home folder, as `list` gives them there, and for each repo of [`repo`](#repos) the rows that `list --here` gives in it. It does not matter where it runs.

- **Each row of a repo has it in `repo`**, and a command about that row takes `--repo` with it. There is one row for each `path` and `repo`: a plugin's skill that two repos have lies in one folder, and can be on in one of them and off in the other.
- Every other option works on all rows, before `--sort` and `--limit`. `--not claude` goes by what Claude Code has in the folder the row is from. `--here` leaves out the home folder.
- **`unread`** has what cannot be read in any of them. One closed repo hides no other.
- **`watch`** has the paths of all of them, also those where a repo without skills would have its first one.
- Before `uses` ran here or while history is off, only added repos are known. `said` says so and `next` holds `uses` only when history is allowed.

## Repos

`repo` answers which repos `list --all-repos` looks at. It reads no log of an agent.

```json
{
  "repos": [{ "repo": "/Users/me/src/shop", "folder": "~/src/shop", "skills": 12, "added": false, "last": "2026-12-29" }],
  "empty": ["/Users/me/src/new"], "hidden": ["/Users/me/src/old"], "unread": [], "counted": "2026-12-29T14:03:22+01:00"
}
```

- **A repo is known** when a session was started in it or below it, as the last `uses` found, or when it was added. `last` is the day of the last session, or null, and `added` whether `repo add` put it there.
- It is in `repos` while it is there and has a skill of its own, in a folder where some agent looks in any repo, such as `.claude/skills`. `skills` is how many. Those of plugins, and those that only pi's settings lead to, do not count. An added one that is gone or has none is in `empty`, and one that cannot be read is in `unread`. While the choices file cannot be read, or is one of a later version, it is not known which repos are hidden: then `repos` is empty, and `unread` has that file.
- **A worktree** is no repo of its own: its main folder counts. Outside git the folder itself does. The home folder is never one, nor is a folder for temporary files outside it.
- **`hidden`** are those that `repo hide` took out. They stay out after new sessions, until `repo add`.
- **`counted`** is the time of the last `uses` on this Mac, or null when history is off or it did not run here since this program keeps where sessions were started. Then `next` holds `uses` only when history is allowed.
- `repo add PATH...` leaves out each folder that has no skill of its own, and `said` names it: so `repo add ~/src/*` works. It is `Failed` when none is left, or when a path is not there.

## Scripts that may hide code

Each row of `show` and of `list --problems` has `scripts`, what a look at the JavaScript, TypeScript and Python files in that copy's folder found:

```json
{
  "may_hide": [{ "file": "node_modules/helper/index.js", "line": 2, "why": "This line may run text that is unpacked beside it. Read the file before anything runs it." }],
  "not_looked_at": [{ "file": "lib", "why": "It is a link to a folder outside the skill." }]
}
```

- **It is a warning to read that file, and does not say that it is malware, nor that the line does what it may do.** The rule finds the names of calls that unpack and that run text close together, also in a comment. It changes nothing and stops no command. An agent that reads it does not run the script.
- **Both lists empty means that nothing was found, not that the skill is safe.** A script can hide code in ways this program does not know.
- **`not_looked_at`** is never the same as fine: a file or folder that cannot be read, a script of more than 16 MB, a pipe or the like with the name of a script, and a link out of the skill, to a folder or to a script. No link is followed.
- **At most 2,000 files are looked at in one skill, and 16 MB of scripts read**, those nearest to its folder first. When there is more, `not_looked_at` has the file where the look ended, and `why` says how many files of that folder and how many folders are left out.
- **Every other answer leaves `scripts` out**, because it did not look: `list` without `--problems`, and each command that writes. `look` has the same warnings as lines in `needs`, one for each copy.

## Missing skills

When no agent loading a copy can reach a skill it needs, `show` and `list --problems` include `missing` on that copy.
There is one entry per target. Ordinary `list` and copies without warnings omit this field.

```json
{
  "missing": [{
    "skill": "forms", "how": "reads", "file": "references/steps.md", "line": 2, "agents": ["codex"],
    "why": "Codex cannot find ../forms/SKILL.md from this skill."
  }]
}
```

- `reads` checks the relative path to a sibling's SKILL.md or to another file of a known sibling.
  It checks both the real folder and the paths by which the agents reach this copy.
- `starts` checks an explicit Skill tool call against the skills of each agent loading the copy, including plugins.
  A copy installed only for a different agent cannot satisfy the call. A copy set to `ask` counts only when that agent can start it without the person asking.
  An unreadable installer record can hide who installed a skill. It does not hide whether an agent can start it.
- One reader that can reach the target is enough. Agents absent from this Mac and copies they have off do not count as readers.
  An intentional off, an optional reference, a code sample or a name alone gives no warning.
- `file` is relative to the referring copy. `line` counts from one, including the header.
  The scan uses the main page and up to 16 MB of supporting Markdown in the [script walk](#scripts-that-may-hide-code), up to 2 MB per page.
  An unreadable page gives no evidence.

## Links between skills

Each row of `show` has `links`: which other skills the text of that copy names, and which name it.

```json
{
  "to": [{ "skill": "docx", "ids": ["/Users/me/.agents/skills/docx"], "how": "reads", "file": "SKILL.md", "line": 12, "text": "Read `../docx/SKILL.md` first." }],
  "from": [{ "skill": "report", "ids": ["/Users/me/.agents/skills/report"], "how": "starts", "file": "SKILL.md", "line": 8, "text": "Call the Skill tool with \"pdf\"." }],
  "not_known": [{ "id": "/Users/me/.agents/skills/manuals", "why": "it has more than 1000 Markdown files" }]
}
```

- **`how`** is `starts`: the text has the agent start the other skill, by a call of the Skill tool or by a verb right before its name, as in "Use the `pdf` skill", `reads`: it has the agent read a file in the other's folder, or a link in its folder leads into that one, or `mentions`: all else. **The first two mean that it needs the other skill.** One that only `reads`
  still works while the other is off, since off moves no folder.
- **`skill` and `ids`** say which skill is at the other end: in `to` the one that is named, in `from` the one whose text it is. A text names a skill, never one copy of it, and which copy an agent then takes is for that agent. So `ids` in `to` are all copies of that name, and
  **with no `ids` no copy is found from this folder**: it may lie in another repo. In `to` that is only so for one that is needed, by a path to its SKILL.md, a call of the Skill tool, or a line that calls it a skill, as "Invoke the `pdf` skill". A name that is merely mentioned and that no skill has is left out. In `from` they are the copies with this same line.
- **`file`** is the path from the folder of the skill whose text it is. `line` counts from the top of the file, and `text` is that line, at most 200 letters of it. Both are null for a link on the disk. Of several lines the first of the strongest kind is given: `starts`, then `reads`, then `mentions`.
- **`to` is null when it is not known**, never empty: not all the Markdown files of this copy could be read, or there are more than 1,000, or they lie more than 16 folders deep. Then `not_known` says why, under the ID of this copy.
- **`not_known`** also has each other skill of which that is so, and each skill or folder of skills in `unread`, by its path there without `/SKILL.md`. When it is not empty, `from` may leave one of these out.
- **Order.** The needed first, then by name.
- **Every other answer leaves `links` out.** When the text of another skill tells an agent to do what works before a `set … off`, `set … ask` or `remove` and not after it, for the folder the command runs in, `said` names that skill, in the preview too, and `end` stays what it is. Of more than five it names five, says how many more there are, and `show` has them all.

## Copies

`show pdf --diff` compares the copies that `show pdf` has, a plugin's too: every other one with the one in the shared folder, or with the first by its path. `show ID --diff` compares that one copy alone with it, and with the ID of
that first one all the others.

```json
{
  "name": "pdf",
  "old": { "id": "…", "folder": "~/.agents/skills/pdf", "path": "/Users/me/.agents/skills/pdf", "files": [] },
  "new": [{
    "id": "…", "folder": "~/.claude/skills/pdf", "path": "/Users/me/.claude/skills/pdf",
    "files": [
      { "path": "SKILL.md", "state": "changed", "why": null, "lines": [{ "kind": "same", "old": 4, "new": 4, "text": "---" }, { "kind": "removed", "old": 5, "new": null, "text": "Use pdf." }] },
      { "path": "read.py", "state": "removed", "why": null, "lines": null }
    ]
  }],
  "unread": []
}
```

- **`files`** are those that differ, SKILL.md first. Two copies with none are the same. `new` is empty when there is one copy, or when no other could be read.
- **`state`** is `changed`, `added` for a file that only the new copy has, or `removed` for one that only the old copy has.
- **`lines`** are all lines of a changed file, `kind` being `same`, `added` or `removed`. It is null for the other two states, and where there is no text to compare. A link is compared by where it leads.
- **`why`** says what no line shows, and calls `old` the first and `new` the other: the file is not text or longer than 2 MB, only one of the two may be run as a program, only one has the line ends of Windows, only one has a line end after its last line, or the line ends differ in another way. With one of the last three all `lines` can be `same`.
- **`unread`** has the shape it has above: another copy may be there, and `said` never says that there is only one while it is not empty.
- When a file in a copy cannot be read the command is `Failed`: it never calls two copies the same that it did not read.

## Sources

Who put a skill here, and which others came with it, as the installers wrote it down. A reader joins it with `list` by `path` and `folders`.

```json
{
  "sources": [{
    "installer": "dotagents", "name": "owner/repo", "address": "https://github.com/owner/repo", "repo": null, "scope": null,
    "records": ["/Users/me/.agents/agents.toml", "/Users/me/.agents/agents.lock"], "takes": { "inside": null, "but": ["old-pdf"] }, "folder": null,
    "at": { "pin": "main", "commit": "3f2c9e1…", "version": null },
    "skills": [{ "name": "pdf", "inside": "skills/pdf", "at": { "pin": "main", "commit": "3f2c9e1…", "version": null }, "installed": true, "folders": ["/Users/me/.agents/skills/pdf"] }],
    "id": "source-3f2c9e1a:owner/repo"
  }],
  "by_hand": [{ "name": "notes", "folder": "/Users/me/.agents/skills/notes" }],
  "not_known": [],
  "unread": []
}
```

- **One entry of `sources`** is one source in the records of one installer, for the Mac or for one repo. A repo that is spelled in two ways is one source. A
  skill that two records name stands in both.
- **`installer`** is `dotagents`, `npx-skills`, `claude-plugin`, `codex-plugin`, `claude-code` or `skill-studio`. The last one is for the skills that `add` got from a git repo: `records` is the wants file, also for a repo. `claude-code` is for the skills that Claude Code brings itself and keeps in `synced` below its own skills: `records` is empty, and nothing but Claude Code renews them. **`records`** are the files that say so: an installer's own files, to be changed by it alone.
- **`name`** is the source as the record spells it, without an `@` in front of a short name, `tools@shop` for a plugin. **`address`** is what git or a person can open, or the folder on this Mac, and null
  when the record gives none, or when the list of a plugin's marketplace cannot be read. Nothing in the answer holds a password, a query or a fragment of an address, or a user other than the one ssh needs, as in `reader@host:repo.git`. A user with a `%` in it is dropped too.
- **`id`** means this entry and no other, for `show`, `update`, `remove` and `list --source`, with `--here` when `repo` is not null. Its name or its address can fit a second one too: of another installer, of another folder in the repo, or on another host. It stays the same while the installer, the folder of the records and the address do, but the name in it may come to be spelled in another way: what stands before the `:` is what counts.
- An `address` that is null for a repo with a short name says that the host is not known: an old record of dotagents may not have it, and what short names mean may have changed since. Nothing is looked up for it.
- **`repo`** is the folder whose record it is, or null for the whole Mac. For a plugin it is the repo it was installed for; one
  that was installed for another repo is not in the answer. **`scope`** is then `project`, for all who work in the repo, or `local`, for one person; a plugin installed in both
  is two entries, each with its own version and folder. For the whole Mac it is `user`, and for the other installers null.
- **`plugin`** is null for a source that is no plugin, see [Plugins](#plugins).
- **`skills`** is null when it is not known which skills a plugin has, because Claude Code itself does not load it as it stands. `unread` then has the reason, by the path of its `plugin.json`.
- **`takes`** says which skills come along with the next install when they are new in the source: all below the folder `inside`, or in the whole source when that is null,
  except those named in `but`. It is null when the record asks for its skills by name, and when `skills` is null.
- **`at`**: `pin` is what the record asks for, a commit, branch or tag, and null when it asks for the newest. `commit` is what is installed, and `version` a number
  that a plugin or an npm package has. For a source each is null when its skills differ. A plugin that is read live has the version its files have now, and no `commit`.
- **`inside`** is the skill's folder in the source, `.` for its top folder, and null when the record does not say.
- **`tree`** is the Git hash of the skill folder at installation when recorded. For a subfolder, `npx skills` can record both a tree and a commit. When the commit is missing, `own` keeps the tree.
- **`computed_hash`** is the SHA-256 digest of the folder in a project or global `npx skills` record when available. It uses the [installer’s file rules](parity/install.md), so it cannot replace a Git tree.
- **`before`** of a skill is there only when `update --from` moved it: the source it came from until then, as `--from` takes it. Only Skill Studio's own record has it.
- **`folders`** are the real folders where the skill lies. It is empty when the skill lies in no folder Skill Studio looks in. That is not the same as gone: `npx skills` also
  installs for agents Skill Studio does not know. **`installed`** is false for a skill that
  `agents.toml` asks for and `agents.lock` does not have. Its `folders` are empty, and a folder of that name is in `by_hand`. For `skill-studio` it is false when the folder is gone: `remove` with the source then takes out its line. It is null when `agents.lock` cannot be read. It is null when a folder that could hold it, or the record that says it was installed, cannot be read. While `unread` is not empty, `folders` may lack a copy. **`folder`** of a source is that of a plugin's files, and null when they are gone, and for the other installers.
- **`by_hand`** holds the skills that no record names. **`not_known`** holds those that no record names either, where a record that may name them is damaged, closed or newer than Skill Studio knows.
- **`unread`** has the shape it has above, and also holds each such record. For a record, `agents` is empty: every agent sees the skills as before.

### Sharing a source

For `show SOURCE`, `data.share` is the one line a recipient can run in a terminal. When there is no line,
`data.cannot_share` explains why. Both fields are absent on a skill's page and from `sources`.
Only the line is meant to leave this Mac. It contains the git address and one `add` per installed
skill with its header name, full `--pin` commit and the Git folder hash after `--confirm-tree`. The commands
are joined with `&&`. Do not run the line automatically.

`show` contacts no source. It withholds the line if it cannot read a skill or source record, if copies
with the same header name disagree or if a saved folder hash shows a local change. This includes
`computed_hash` and the upstream Git tree saved in update history before merging local changes.
Those hashes may be unavailable. On the receiving end a different hash is always `Failed` before installation.
Each command requires a separate trust decision in the terminal. Neither a pipe nor `--json` can
approve it. With `--preview` the [usual offer](#skills-of-a-git-repo) includes the trust reasons
and the install command keeps the hash. Combining `--confirm-tree` with `--trust` or `--allow-reported-source`
is `WrongUse`.

## Export

`export FOLDER NAME...` writes a [pack](parity/install.md#sharing-skills). `--here` selects copies
from this repo. `--preview` reads the same files without writing anything.

```json
{
  "folder": "/tmp/pack", "preview": true,
  "skills": [{ "name": "notes", "from": "/Users/me/.agents/skills/notes", "files": 1 }],
  "files": ["skills/notes/SKILL.md", "README.md"],
  "install_command": "skill-studio add ./skills/notes"
}
```

- `folder` and each `from` are absolute. `files` lists paths relative to the pack. The count
  per skill excludes the README. Run `install_command` inside the pack after reviewing the files.
- Export checks every name and reads the whole selection before writing. The limits are 16 MB
  per file, 10,000 files and 256 MB in total. A missing skill, invalid header, repeated name, parent
  and nested skill selected together, reported or `not_known` source, or outside link is `Failed`.
  An unread record that may claim a skill blocks export even if another installer names it too.
  Occupied destinations and folders where agents find skills are also refused, including the
  targets of links to groups of skills.
- The pack has no history entry and `undo` is null. A new folder appears in one move. In an existing
  empty folder, if only the skills could be placed, the result is `Partial` with null `data` and
  `said` names what was written.

## Opening a skill

`open NAME` gives the skill's SKILL.md to the app that the Mac opens Markdown files with, and answers `{ "file": "/Users/me/.agents/skills/notes/SKILL.md" }`. Of a name with several copies it opens none: each of `next` opens one. It is no tool over MCP, since it puts an app on a person's screen.

## Testing a skill

`eval NAME FOLDER` makes a folder for [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals), which
runs each test case with the skill and without it. Nothing is started, sent or paid for.

```json
{
  "folder": "/Users/me/greet-test", "preview": false,
  "skill": { "name": "greet", "from": "/Users/me/draft", "files": 2 },
  "cases": ["bye", "hello"], "models": ["opus", "sonnet"], "runs": 3, "total": 24,
  "commands": ["claude plugin eval /Users/me/greet-test --model opus --runs 3 --ablation with-without --no-publish"],
  "files": ["skills/greet/SKILL.md", "skills/greet/scripts/hi.sh", "evals/hello/prompt.md", "evals/hello/graders/a.md", ".claude-plugin/plugin.json"]
}
```

- `NAME` is an installed skill, or the folder of any skill when it has a `/`. The whole skill is copied but its
  `evals` and the folder of `--cases`, which the agent under test must not see. The cases come from the one or the other, without their `results`.
- `runs` is for each case, each model and each side. `total` counts both sides, and no graders that ask a model.
- `commands` has one line for each model. Without `--model` there is one, and `models` is empty.
- `FOLDER` has to be new, and the limits and refusals are those of [export](#export). There is no history entry, and `undo` is null.

## Plugins

A source that is a plugin says in `plugin` how it stands for a session that starts in the folder the command was run in:

```json
{ "state": "off", "can": ["auto", "off"], "by": "/Users/me/.claude/settings.json", "why": null, "commands": [{ "name": "abc", "file": "/Users/me/.claude/plugins/cache/shop/tools/1.4.0/commands/abc.md" }] }
```

- **`state`** is `auto` when the plugin is on and `off` when it is not. Its agent loads all of a plugin or nothing of it, so there is no `ask`. It is null when it is not known, and `why` says why.
- **`can`** is what `set tools@shop` accepts. It is empty for a plugin of Codex, for one that the Mac's administrator decides, and when the state is not known. `auto` is missing when Skill Studio cannot turn it on from this folder, and `why` says why.
- **`by`** is the file that decides it, for Codex also a repo's `.codex/config.toml`, and null when none that counts says a word of it: then it is off. When the state is not known, `by` is the file that could not be read.
- **`commands`** are those that Claude Code lists among its skills, as `tools:abc`, with `:` for each folder: `sub:deep`. It is null when they are not known, and always for Codex. `file` is null when the command's text stands in the plugin's own list. The skills of
  a plugin are in `skills` of the source, as for any other one.
- **`set`, `undo`, `redo`, `update` and `remove`** name each plugin they changed in `plugins` of their `data`, by what changed in the list of plugins of the folder the command ran in: `{ "before": …, "after": … }`, each a whole entry of [Sources](#sources). `before` is null for one that was not there, and `after` for one that is taken away.
  The skills that changed with it are in `skills` and `gone`, as after any other command.
  In the [history](#history) a plugin stands in `skills` by its full name, `tools@shop`.
- **`update` and `remove` of a plugin have no undo.** `undo` is null, `said` says so, and so does the answer to `--preview`, which a program shows before it asks the person. As text they also say it on stderr before they start. `Failed` means that the record
  of the plugin and its key in Claude Code's settings are as they were. `Partial` means that Claude Code's program did not finish and one of the two is otherwise all the same: `said` names what is and what is not, and `next` holds the command that goes on.
- **`set` takes a plugin alone.** With more than one name, of which one is a plugin or belongs to one, it ends as `Failed` and changes nothing. `next` holds the command for each plugin.
- When a plugin is installed more than once here, the two need `--scope user`, `project` or `local`. Without it they end as `Failed`, and `next` holds the command for each.

## Newer versions

`outdated [NAME]` asks each source for its newest commit, with the person's own git and logins, and compares folders. It needs the network and stores nothing: `checked` says when it was true. With a
name it asks only for that skill or that source.

```json
{
  "checked": "2026-12-29T14:03:22+01:00", "newer": 1, "moved": 1,
  "sources": [{
    "id": "source-3f2c9e1a:owner/repo", "installer": "dotagents", "name": "owner/repo", "address": "https://github.com/owner/repo.git", "repo": null, "scope": null,
    "pin": "3f2c9e1…", "commit": "3f2c9e1…", "newest": { "commit": "77ab012…", "tag": null }, "moved": true, "why": null,
    "skills": [{ "name": "pdf", "inside": "skills/pdf", "folders": ["/Users/me/.agents/skills/pdf"], "state": "newer", "inside_now": "skills/pdf", "edited": false, "why": null }]
  }],
  "unread": []
}
```

- **One entry of `sources`** is a source of [Sources](#sources) at one pin and one commit. A source whose skills are held at different ones has an entry for each. A skill that is only asked for is in none.
- **`newest`** is where the source is now: the newest commit of the branch or tag that `pin` names, of the default branch when `pin` is a commit or null, and for a version such as `v1.2.0` the
  highest version tag of that kind. `tag` is the tag it was found by, and null for a branch, a commit or the default branch. `newest` is null when it is not known.
- **`moved`** is whether `newest` is another commit than the one installed. It is null when either is not known. It says nothing about a skill: a source moves for many reasons.
- **`state`** of a skill compares its own folder in `newest` with the one that was installed: `same`, `newer` when any file in it differs, `gone` when the source has no such skill there any more, and null
  when it is not known. **`inside_now`** is its folder in `newest`: another one when it moved there, and null when it is gone for good or not known. A folder that already
  held a skill in the installed commit is no such place, and without that commit none is named. Nor is one that may as well be the new place of another skill, or that is one of two new folders of its name.
- **`edited`** is whether the files on this Mac are others than those installed. What `set` writes into a skill is no edit, and neither is a file that `npx skills` leaves out, `metadata.json`. It is null when it is not known.
  `false` promises that an update loses nothing. So it is also `false` when the source has lost the installed version and the files are those of the newest one.
- **`turned`** has a row for each agent for which the newer version makes it otherwise who may start the skill, or one inside it: the same rows as in [Updates](#updates). It is left out when there is none, for a skill that was edited here,
  and for an agent whose state is what the person chose, here or for every folder, since an update keeps that too. When the choices file cannot be read, or a source does not give the new files, it is left out too, and `said` says so.
- **`why`** says why something is null, as a sentence: no network, no git, no login that may read the source, no answer in time, a file here that cannot be read. It is that source's alone, and the command still ends as `Done`.
- **`newer`** counts the skills on this Mac with a newer version, a folder that two records name once. **`moved`** counts the sources that moved, an address that several entries have once. **`unread`** is that of [Sources](#sources).
- **Which addresses are asked:** those with `https`, `http`, `ssh` and `git`. A path and a `file:` address are a folder on this Mac, and nothing is fetched from them. One of another kind is not known.
- **A plugin** follows its marketplace. When the marketplace names a commit for it, `newest` is that commit, as the list on this Mac has it. When that is the installed one, `moved` is null and `why` says that the list may be old: `update` asks for it
  again. This tells what the source has, not whether Claude Code would update the plugin: that goes by the plugin's version and needs `claude`. Codex's plugins are in none of the entries, because Codex does not write down their commit.

- **`next`** has the `update` commands for the skills that may be updated, whoever installed them, and for a pinned one those that move it. For one that was edited and that an installer writes over it has `own`, with the reason in `say`. A commit in dotagents' `ref` is no pin: dotagents writes one for nearly every source.

## Updates

```json
"updates": [{
  "id": "/Users/me/.agents/skills/pdf", "name": "pdf", "source": "acme/kit",
  "from": "3f2c9e1…", "to": "77ab012…", "pin": null,
  "files": [{ "path": "SKILL.md", "state": "changed" }],
  "scripts": { "may_hide": [], "not_looked_at": [] }, "trust": [], "came": [], "went": [],
  "turned": [{ "name": "pdf", "agent": "claude", "was": "ask", "now": "auto" }]
}]
```

- **`updates`** has one entry for each folder, so a skill that `npx skills` copied into two folders has two.
- **`from` and `to`** are whole commits, `from` is empty when the record of `npx skills` has only a hash of the files, and **`pin`** is what the skill follows after it, for dotagents also a commit. **`files`** are as in [Copies](#copies), the old version first. It is empty when only the pin changed.
- **`scripts`** has only what is new in this version, and **`trust`** why it takes `--trust`, both as in [Skills of a git repo](#skills-of-a-git-repo).
- **`came` and `went`** name the skills inside this one that the new version has and the old one had not, and the other way round.
- **`turned`** has each agent that counts and stands to the skill, or to the one inside it that `name` says, otherwise after the update than before, in the words of `state`, and null for one that does not load it. The preview has it too.
- **`before`** is there only for a skill that `--from` moves: the source it came from until then. `from` is a commit of that one, and `to` one of `source`.
- **`given_up`** is there only with `--original`: the files that the person had edited, added or deleted, by their paths in the skill, which are the source's from then on. It is empty for a skill that was not edited, and not there when it is not known which files were. The preview has it too.
- **`kept`** is there only for a skill that the person edited and `update` merged: the files in which their edits stay, by their paths in the skill. It is empty when the new version has each of them, byte for byte. The preview has it too.
- **`overlaps`** are the places that the person and the new version both changed, each otherwise. A skill with one is not updated: they stand in its entry of `left`, also when `end` is `Failed` because nothing else was asked for. With `--mine` they stand in `updates`, and the person's are in those places. The field is not there when there is none.

```json
"overlaps": [
  { "path": "SKILL.md", "why": null, "here": { "from": 7, "lines": ["Mine."] }, "there": { "from": 7, "lines": ["Newer."] } },
  { "path": "run.sh", "why": "you deleted it, and the new version changed it.", "here": null, "there": null }
]
```

  `here` is what the person has and `there` what the new version has, each with the number of its first line. Without `lines` the lines that stood before `from` were taken out. What the person chose is written into both, so a number in `there` may be higher than in the source by those lines. Both are null for a file that cannot be put together line by line, and `why` says what each did.

## Skills of a git repo

`add SOURCE` lists what a repo has, and `add SOURCE NAME --preview` shows one skill whole, before it is on this Mac. Both only read. `add SOURCE NAME` puts it on this Mac and answers as in the table above. With several names all of them go in one change with one `undo`, or none does: `--trust` and `trust` are then for all of them together. `--pin` names a branch, a tag or a whole commit. How a source can be spelled is in
[install.md](parity/install.md#what-add-does-with-a-git-repo). A word that is a path on this Mac is no source: `add` then answers as in the table above, which has `agents` and no `source`. Its preview also has `offered`: the skill in that folder, as a row of `skills` below with its files, its text and its scripts.

```json
{
  "source": { "name": "owner/repo", "address": "https://github.com/owner/repo", "pin": "main", "commit": "3f2c9e1…", "inside": "." },
  "skills": [{
    "name": "pdf", "about": "…", "inside": "skills/pdf", "can_add": true, "why": null, "here": [{ "folder": "/Users/me/.agents/skills/pdf", "same_source": true }],
    "skill_md": "---\nname: pdf\n…", "files": [{ "path": "SKILL.md", "bytes": 2048, "link": null }], "scripts": { "may_hide": [], "not_looked_at": [] }
  }],
  "trust": ["new-source"],
  "left_out": [".claude/skills/release"], "helpers": ["agents/reviewer.md"],
  "unread": []
}
```

- **`source.name`** is what `add` takes for it: `owner/repo` on GitHub, else the address. Where a path here has that short name, take `address`: the commands in `next` do. `pin` is null for the default branch, and else a branch, a tag or a whole commit, `commit` is the one that was read, and `inside` the folder that was looked in, `.` for all of it. With `/tree/fix/it/skills` in an address, `pin` is `fix/it` when the repo has that branch.
- **`skills`** go by their path. `name` is that of the header, or of the folder when the header has none. Two may have one name: `inside` tells them apart, always counted from the top of the repo, and `add` takes it as NAME, with `./` before it when it has no `/`.
- **`can_add`** is about the skill's own files: it is false when `add` would refuse them wherever they go, and `why` then says why. A list goes by the header alone. A preview has all files, so it also knows of a link that leads out of the skill, and of a file kept in Git LFS, which is not fetched. What is in the way on this Mac is in `here`, and changes nothing about `can_add`.
- **`here`** are the skills of that name on this Mac. It is empty when there is none, unless `unread` is not. `same_source` is false only when a record names another source for that one, and null when none names any, as for a copy made by hand.
- **`skill_md`, `files` and `scripts`** are there only in a preview of one skill. `skill_md` is the whole file with its header, unlike `text` of `show`, but no more than its first 2 MB: `files` has its full size, and `said` tells it. `link` is where a link leads. `scripts` are those of [Scripts that may hide code](#scripts-that-may-hide-code), and both lists empty does not mean safe. It is left out when a link leads out of the skill: then no script was looked at.
- **`trust`** says why `add` would take `--trust`, in a preview for that skill and in a list for the source alone: `new-source`, no skill from it is on this Mac by the person's own records; `bare-commit`, the pin is a commit by its hash, which GitHub also gives when it is from somebody's copy of the repo; `may-hide-code`, the lines are in `scripts.may_hide`; `not-looked-at`, the files are in `scripts.not_looked_at`. Empty means that it takes none, as when the files are here already and only a link is made, or when something is in the way. A window asks the person, and then sends `--trust`.
- **`blocked`** is there only in a preview, when something on this Mac keeps `add` from putting the skill here, such as another skill of the name: the sentence for the person. `next` then has the way out, and else the command that adds it, with `--trust` when it takes that and `--here` when that was asked.
- **`left_out`** are the folders of skills that are not meant to be picked, by the rule in install.md. Each can be read by its folder. **`helpers`** are files of helper agents, which Skill Studio does not install.
- It is `Failed` when the source cannot be read, has no such pin, folder or skill, when a skill to preview has more than 2,000 files or 50 MB, or when several have that name: `next` then holds the preview of each. `said` has the reason and never a login.

## Skills of skills.sh

`find WORDS` gives what skills.sh has for these words, in its order, and `find` its most installed skills. `--limit` is 10 without it, and at most 100. It needs the network and stores nothing.

```json
{
  "words": "pdf",
  "skills": [{
    "name": "pdf", "source": "owner/repo", "address": "https://github.com/owner/repo", "installs": 260238,
    "here": [{ "folder": "/Users/me/.agents/skills/pdf", "same_source": true }]
  }],
  "left_out": 0, "unread": []
}
```

- **`words`** is what was sent, and empty for the most installed ones. `skills` is empty when skills.sh has none, and that is `Done`.
- **`address`** is null when the source is no repo on GitHub, such as a web site: then `add` cannot take the skill. Else `add SOURCE NAME --preview` shows it whole, and `next` has that for the first three that are not here from the same source. skills.sh gives no description in a list.
- **`installs`** counts what `npx skills` told skills.sh, and is null when the answer has none.
- **`here`** is as in [Skills of a git repo](#skills-of-a-git-repo), and worked out on this Mac. For a skill from a web site `same_source` is also null when the record names something else at that host, such as a git repo.
- **`left_out`** counts the rows that cannot be shown as they are, because the name or the source would change the line it stands in, or is none.
- It is `Failed` without a network, when there is no answer in time, when the answer is not a list, and when there were too many requests. `said` has the reason, with how long to wait when the server says that.

## Uses

`uses [NAME]` for a period, an agent (`--agent`) and a repo (`--here`). With a name, only that skill is in `skills` and `uses`.

```json
{
  "from": "2026-11-30", "to": "2026-12-29", "here": null, "counted": "2026-12-29T14:03:22+01:00",
  "agents": [{ "id": "codex", "name": "Codex", "since": "2026-11-30", "why": null, "may_have_more": false }],
  "skills": [
    { "name": "pdf", "used": { "sessions": 2, "typed": 0, "called": 1, "read": 2, "agents": ["codex"], "since": "2026-11-30", "last": "2026-12-28T09:15:00+01:00" } },
    { "name": "notes", "used": { "sessions": 0, "typed": 0, "called": 0, "read": 0, "agents": [], "since": "2026-11-30", "last": null } },
    { "name": "deploy", "used": null }
  ],
  "uses": [{ "skill": "pdf", "agent": "codex", "session": "0198…", "folder": "/Users/me/shop/web", "repo": "/Users/me/shop", "at": "2026-12-28T09:15:00+01:00", "kinds": ["called", "read"] }],
  "unread": []
}
```

- **`counted`** is null when no selected agent allows history. In that case `uses` reads no sessions or saved counts and leaves any previous count untouched.
- **Days and times are local**, each time with its own distance to UTC, also over a change of the clock. The first ten characters of a time are its day. `from` and `to` are both
  counted. `from` is null for all known time. The last row of `uses` then has the day of the first use.
- **`used` is null when it is not known**, never 0: no agent that can load the skill left a history for that time, or some of one could not be read. With 0 sessions
  no use was found. A number above 0 may be too low while an agent has a `why` or `unread` is not empty.
- **`since`** of a skill is the first day from which its number is whole for every agent that can load it or used it and left a history, or null when that is not known. Agents keep logs for different times,
  so it can be later than `from`. `since` of an agent is the first whole day from which all its uses are known, by its logs and our own record, and null when that is none.
  It is never later than 29 days ago for an agent with a log. A use from before it is still shown.
  `why` says what is missing there, as words to put after the agent's name: `it left no history on this Mac.`
  **`may_have_more`** is true when the agent left a history that could not be read, or not all of it, or one of other days alone: then no number of its uses is whole, on any day. With `since` null and `may_have_more` false
  it left no history here, and takes nothing from the numbers of the others. What another Mac could not read is not in it: only that Mac's own answer says so.
  An agent whose folder was moved by a variable such as `CODEX_HOME` is one agent here, with the sessions of both folders.
  A log that the agent deleted or moved to its archive after it was counted changes none of this.
- **`skills`** are those used in that time, and those an agent sees from this folder, a plugin's as `tools:lint`. A use of `tools:lint` is never one of another skill called `lint`, also when the model left out the name of the plugin. With `--agent`, only what that agent used or can load, so with a name too the list can be empty. Most used first, then the ones not used, then the ones not known.
- **`uses`** has one row for each skill, session and local day, newest first, so a day's number is its count of rows, and a session that used a skill on two days has two rows. `sessions` counts it once. `at`
  is the last use on that day. A session of a helper counts as the one that started it.
- **`kinds`** is how the session used the skill: `typed` when the person named it in a message, as `/pdf`; `called` when the agent started it with its own tool for skills; `read` when the agent opened its `SKILL.md`, also with a command such as `cat`. One row can have several.
- **`folder`** is where the session was started, `repo` the main folder of the repo it is in, the same one for all worktrees, as it was when the session was first counted. Each is null when it is not known. `here` is the repo or folder that `--here` asked for.
- Sessions started in a temporary folder outside the home are left out: they are test runs.

## Pull requests

`pulls` answers which skills a session had used when Claude Code or Codex tried to make a pull request, for a period, an agent (`--agent`) and a repo (`--here`). It counts the uses first, as `uses` does.

```json
{
  "from": "2026-12-02", "to": "2026-12-31", "here": null, "counted": "2026-12-31T14:03:22+01:00",
  "agents": [{ "id": "codex", "name": "Codex", "since": "2026-12-02", "why": null, "may_have_more": false }],
  "made": 2, "failed": 1, "unknown": 0,
  "skills": [{ "name": "review", "pulls": 2 }],
  "tries": [{ "agent": "codex", "session": 1, "at": "2026-12-30T09:15:00+01:00", "outcome": "made", "skills": ["review"] }]
}
```

- **A try** is a call of `gh pr create`, or of a tool of an MCP server that makes a pull request: T3 Code's or GitHub's. A copy of a call in a fork is not another one. Newest first.
- **`outcome`** goes by what the agent was told: `made` with the address of a pull request, `failed` with an error or when there was one already, else `unknown`. It is `unknown` too when another `gh` may have printed the address. GitHub is not asked.
- **`skills`** of a try are those its session used up to then, the first one first. The list of the whole answer says before how many of the `made` ones each was used.
- **`session`** is only a number: 1 is the agent's session with the latest try. No address, title, command, folder or ID of a session is in the answer. So there is no `unread` as in `uses`: a log that could not be read shows in `why` of its agent.
- **A number may be too low**: a script can hide a call, and a log that the agent deleted tells nothing. A log of Codex that does not note finished calls, as older versions wrote, has none.
- `counted` is null as in `uses`, and then nothing was read. `--agent` with any other agent is `WrongUse`.

## What needs the person

`look` has it as text in `needs`, and in `problems` as one entry for each skill and reason, the worst first:

```json
{
  "problems": [{
    "kind": "refused", "say": "Cannot be loaded by pi", "why": "The text after description: in line 3 of its SKILL.md has a colon in it, and no quotes around it.",
    "name": "notes", "ids": ["/Users/me/.agents/skills/notes"], "at": ["~/.agents/skills/notes/SKILL.md"], "agents": ["pi"],
    "next": [{ "say": "Mend it", "args": ["fix", "/Users/me/.agents/skills/notes"] }]
  }]
}
```

- **`kind`**, in the order of the list: `reported-source` for a copy from a [reported source](#reported-sources), `claimed`, a skill that is the person's own is still in an installer's record, so its next run writes over it; `refused`, an agent cannot load it; `nobody`, its header keeps it from the person and the agents; `choice`, it does not stand as the person chose or cannot, or a line in the file of choices stops them all; `copies` with different content, or that could not be compared; `link`, one that leads nowhere;
  `missing-skill` for a copy that [needs an unreachable skill](#missing-skills), with each file and line in `why`,
  `script`, one that [may hide code](#scripts-that-may-hide-code) or was not looked at; `unread`, something that could not be read, or not in full, and what may be missing for it; `list`, an agent's newest list had no room for all.
- **`say`** is the same for every skill with the same reason, so a reader can show those as one with their number. **`why`** is what there is to say of this one. These can include a word from the header, a skill name or a relative path from an instruction.
- **`name`** is null when it is about no skill, and a dead link's own name. **`ids`** are its copies, as in `list`, and empty for a dead link. **`at`** are the files or folders, and `agents` those it is about, empty when that is all or none in particular.
- **`next`** has only commands that change something. `fix` names the copy by its ID. One without `args` is something to do in System Settings. It is empty when only the person can say what to write.
- A full list is found also when it is from another folder than this one, as `limit` does, and is left out once the limit was made high enough, while `needs` and the frame's `next` are about the list of this folder.
- Every line of `needs` that stops something, or that the person has to mend, is in it. These lines are not, as nothing is stopped and nothing is broken:
  - an agent that has a skill in another state than the others, which can be on purpose;
  - a skill changed since an agent's session, and a list that does not fit our table of agents: the next session, or a later version of this program, settles it;
  - a description longer than the agent gives, and a Codex that gives every skill by name: each skill can still be used;
  - copies with the same content;
  - a choice for a skill that is not on this Mac, or for an agent that does not load it: it waits, and stops no other.

## Advice

`advice` gives the skills worth changing, each with the command. It reads, and counts nothing: it goes by the last `uses`. The rules are in [usage.md](parity/usage.md#what-advice-says).

```json
{
  "advice": [{
    "name": "pdf", "ids": ["/Users/me/.agents/skills/pdf"], "reason": "unused", "typed": 0, "chars": 312, "agents": ["claude", "codex"],
    "why": "nobody used it in the 30 days to 2026-12-30. Its description, 312 characters, is in every session of Claude Code and Codex.",
    "next": { "say": "Turn it off", "args": ["set", "pdf", "off"] }
  }],
  "left_out": [{ "names": ["notes"], "why": "Another skill names it and may need it. skill-studio show NAME says which." }],
  "counted": { "from": "2026-12-01", "to": "2026-12-30", "at": "2026-12-30T09:12:44+01:00", "agents": [] }
}
```

- **`advice`** has all of them, what fills the most sessions first, also those that the text leaves out without `--limit`. `reason` is `unused`, or `only-typed`: the person started it in `typed` sessions, and no agent did by itself.
- **`next`** is the command that does it. `set` accepts it as the answer was made, and after it the same advice is not given again. `why` goes after the name of the skill.
- **`ids`** are all copies of that name: a choice goes by name. **`agents`** are those that have it on their own now and left a history here, and `chars` is the length of its description, in characters.
- **`left_out`** are the skills that no agent started by itself either, and that nothing is advised for, by the reason. Not in it are those the person chose something for with `set`, those of plugins, and those no agent has on its own.
- **`counted`** is as in [List](#list). An agent in it that left no history is taken as not used. It is null when nothing was counted, or not in the last 7 days. Then both lists are empty and `next` holds `uses` only when history is allowed.

## Limit

`limit claude` and `limit codex` say how much room that agent has for the list of skills it gives its model. They change nothing. How each agent counts is in [architecture.md](architecture.md#the-limit-of-an-agents-list). Any other agent is `Failed`, and `said` tells why.

```json
{
  "agent": { "id": "claude", "name": "Claude Code" },
  "value": "0.005", "unit": "fraction", "room": "0.005 of the model's context, set by ~/.claude/settings.json", "set_by": "/Users/me/.claude/settings.json", "descriptions": true,
  "list": { "at": "2026-12-30T16:01:12.840Z", "version": "2.1.358", "in_folder": true, "skills": 75, "whole": 34, "size": 14974, "cut": 0, "capped": 0, "by_name": 41, "not_by_limit": 0, "missing": 0 },
  "takes": 31273, "longest": [{ "name": "deck", "id": "/Users/me/.agents/skills/deck", "size": 1532 }], "all": "0.08", "costs": 5434, "why": null
}
```

- **`value`** is the limit that counts now, as text, and null for the agent's default. `unit` is `fraction` (of the model's context), `characters` or `tokens`. **`set_by`** is the file, or the variable, that sets it, and null for the default. **`room`** is all of this in words, also for the default.
- **`descriptions`** is false when Codex's settings have it leave every description out, as it does without one. It says nothing of the last list.
- **`list`** is the newest list the agent wrote down, in this folder, or with `in_folder` false in another one. It is null when there is none. `size` is what it took, in characters, and for Codex in tokens.
  Of its `skills`, `whole` came with all of their description. `cut` descriptions were shortened, and `capped` ones are longer than the agent gives of any, whatever the limit. `by_name` skills came without one, `not_by_limit` of them for another reason than the limit. At least `missing` ones were left out for want of room: one that came with the agent is not counted. For the last two null means that it is not known, and never 0.
- **`takes`** is about what the list takes with every description, in the same measure as `size`. When the last list came whole with the settings of today it is what that took. **`longest`** are the five skills that take the most of it, in the same measure, whatever the last list gave of them. `id` is null for one of which no file is known here, as for one that came with the agent.
- **`all`** is the value that `limit claude all` sets, null when that changes nothing or would not count. When Codex's limit stays and only its descriptions come, it is that limit, or `none`. **`costs`** is about how many tokens more each session then begins with, null when that is not known. **`why`** says why a value of the person's own would not count.
- **`next`** has the button: `limit claude all` whenever `all` is not null, `limit codex none` when the highest limit Codex allows may be what cuts its list and the settings ask for a context of more than 500,000 tokens, and `limit claude default` when the person's own file has a value.

## History

`history [NAME]` holds the changes, newest first: with a name those of that skill, with `--limit N` the newest N of them, and with those every older one that is `unfinished`. It reads, and settles nothing.
Each change takes a few milliseconds to judge, so ask with a limit where only the newest are shown.

```json
{
  "changes": [
    { "id": "20261228T081502-114", "at": "2026-12-28T09:15:02+01:00", "asked": "set pdf ask", "skills": ["pdf"], "agents": ["claude", "codex"], "state": "in-effect", "why": null,
      "next": [{ "say": "Take it back", "args": ["undo", "20261228T081502-114"] }] }
  ]
}
```

- **`state`** is `in-effect`, `taken-back`, `unfinished` or `let-go`. It is worked out from the change's own records each time. A change that something else put back is `in-effect` until `undo` ends it, which then writes nothing.
- **`next`** is what can be done with this change now, in the shape of the frame's `next`: a button for each. It is empty when nothing can, and then **`why`** says why,
  as a whole sentence to show in the place of Undo. An unfinished change has both `why` and `next`. When it was `redo` that stopped, `next` holds `redo ID` too.
- **Only the newest 20 changes that keep a whole folder can be taken back or made again**: a removal, and an `add` that was taken back. The folder of an older one went to the Mac's Trash. Its `state` stays, `next` is empty, and `why` says on which day it went, under which name, and how to have the skill again.
- **At most one change offers `redo ID`**: the one that `redo` without an ID takes, also while a change is unfinished. With its ID the command makes that change again and no other, asked again while no other run writes: when another one is next by then, or a change was made since, it is `Failed` with the words of `why`, and nothing is changed. So a reader runs `next` as it is, however old the answer. None does where the check below refuses it, or where a plugin is not installed any more, another setting decides it now, or the wants file asks something else, and `why` then says why.
- Undo and redo are offered when the records, the settings files and the folders the change wrote allow it. A newer change to history permission blocks both for an older change to that permission, even if it also hid or showed an agent. What only a whole look at the disk can tell is asked when the command runs, so it may still
  say no. It then changes nothing.
- **`at`** is when the change was made, in local time with its distance to UTC.
- **Changes that the earlier Skill Studio app made** stand among the others by their time, with its IDs of 26 digits and capitals. `asked` has them in the words of this program's commands where there is one,
  else in that app's own, as `park pdf`. `undo ID` takes one back by a new change of its own, whose `asked` is `undo ID`, so its `next` and `undo` are those of that one. Else `why` says what to do. `undo` without an ID takes none of them.
- **`asked`** is null when the record cannot be read, and `skills` and `agents` are then empty. Such a change is in the answer also when a name was given, since it may be about that skill.
- **`skills`** are the names of all that a `set` named, also one that stood right already, of those an `apply` wrote something for, and of what lay in what a `remove` moved. For a `limit` it is that command, `limit claude`, which no skill can be called. The change keeps that itself.
- **`agents`** are those the change was made for. It is empty for one that moves a folder, which counts for every agent that reads it.
