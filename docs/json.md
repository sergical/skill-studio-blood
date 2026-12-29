# What a command answers as JSON

The contract between the Blood program and everything that reads it: the window, the MCP server, scripts. Step 3 of the
[build order](parity/plan.md) builds the frame, steps 6 and 9 the skills in it, and the window already reads it.
It may change freely until the first release. After that, `form` goes up when a field changes its meaning or goes away.

## The frame

One JSON document, alone on stdout, for every `--json` run that ends by itself.

| Field | Holds |
|---|---|
| `form` | 1 |
| `command` | The command that answered, such as `set`. A reader refuses an answer to another command |
| `end` | `Done`, `Failed`, `WrongUse`, `Busy` or `Partial` |
| `said` | One or more whole sentences for a person. Shown as they are, never taken apart |
| `next` | What the person can do now, each `{ "say": "…", "args": ["apply"] }`. `args` run the program; it is empty when a person must act |
| `undo` | The ID of the change this command made, for `undo ID`, or null |
| `data` | The command's own part, or null |

| `end` | Exit | Means | `data` | `undo` |
|---|---|---|---|---|
| `Done` | 0 | All of it holds now, also when nothing had to change | yes, or null: see below | if something changed |
| `Failed` | 1 | Nothing changed, also when `set` asks for what is not in `can`, or `apply` can follow no choice at all. `said` tells why | null | null |
| `WrongUse` | 2 | The words after the command are wrong. Nothing changed | null | null |
| `Busy` | 3 | Another run holds the lock, also after a wait of 2 s. Nothing changed | null | null |
| `Partial` | 4 | Some of it holds, some does not. `said` names both | what holds now, or null: see below | the part that changed |

- `end` and the exit number always agree. If they do not, or the exit is another number, or stdout is not one document,
  the program broke. After a command that can change something, or `list`, the reader **does not know** what is on the disk, and
  looks again before it shows any state as true. A broken `show` spoils only its own page.
- **`data` is null, whatever `end` is, when a command that changes something cannot name everything that changed**: it first settled an earlier
  change that was left open, it could not take back all it made, or a skill went away that has no ID yet (until step 9). So a reader asks for the
  whole list again whenever `data` is null, but for `WrongUse` and `Busy`, which change nothing.
- Stopping a run (Ctrl-C, or SIGTERM from the window) ends it after the edit it is making, never inside one. It then answers
  like any other run: `Failed` when it took back what it had made, `Partial` when it could not, and `Done` when the last edit was
  already made. One that waits for the lock ends at once, as `Failed`. A command that changes nothing about skills simply ends. A run that was killed leaves no answer; the next run settles its change.
- A reader runs one change at a time. It may kill one that does not end after SIGTERM, and then looks again.
- `set` for all agents where one of them stays as it was is `Partial`, and `left` names that agent. A `set` of what holds already is
  `Done` with no `undo`: it made no change. `apply` ends as `Partial` in the same way, and stays `Done` when the choices file names a skill that is
  not on this Mac, since it may be meant for another one.
- `undo ID` takes back that change only when it is the newest one; step 8 adds the others. For one that is taken back already it is
  `Done`, and offers `redo` while that makes this change again. When `undo` is not null, `next` holds "Take it back" with that same ID. An `undo` that is `Done` has none: its `next` holds `redo`.
- After a `Partial` that could not take back what it made, the change is still open. `undo ID` settles it, as any next command that writes does.
- `uses` waits for another count for as long as that takes, and is never `Busy`.
- Without `--json`, `said` and `next` are printed as text: `Done` and `Partial` to stdout, the others to stderr.
- `--help` and `--version` answer as the commands `help` and `version`. With no command, the answer is that of `look`.

## Skills

**Null for now:** in the answers of `show`, `set`, `apply`, `away`, `undo` and `redo`, `can` is null until step 6 and `id` until step 9, also in
`left`. Until step 5, a skill that only the agent may start reads `auto`.

`list`, `show` and `set` use the same shape, so a reader has one way to keep it.

```json
{
  "agents": [{ "id": "codex", "name": "Codex" }],
  "skills": [{
    "id": "…", "name": "pdf", "about": "…", "folder": "~/.agents/skills/pdf", "path": "/Users/me/.agents/skills/pdf",
    "repo": null, "mark": "9f2c…",
    "all": { "state": null, "why": "The agents differ.", "can": ["auto", "ask", "off"] },
    "each": [{ "agent": "codex", "loads": true, "state": "ask", "why": null, "can": ["auto", "ask", "off"] }]
  }],
  "unread": [{ "path": "/Users/me/Documents/team", "why": "~/.agents/skills/team leads there. macOS does not let this program read it.", "agents": ["codex", "pi"], "privacy": true }]
}
```

- **`id`** names one copy of a skill, also when two folders hold the same name, and stays the same between runs. Readers do not
  look inside it. `set` and `show` take an ID wherever they take a name.
- **`mark`** changes whenever any byte of SKILL.md does, the header included, also when SKILL.md or its folder is a link. It is null when the file cannot be read. A reader that shows the text asks `show` again when it changes.
- **`repo`** is the root of the repo whose own skill this is, or null for a global one. `set` goes by the same rule: a skill in a repo that
  is only linked to from the home folder is global.
- **`loads`** says whether this agent can see this copy at all. Counts per agent use it, so that no reader works it out.
- **`state`** is what the agent does with the skill now: `auto`, `ask`, `off`, `agent-only` (only the agent may start it) or null
  when it does not load it or, under `all`, when the agents differ. With `loads` true it is null when it is not known, because the agent's
  settings cannot be read: a reader then shows `why`, and no state.
- **`can`** is exactly what `set` accepts for that row. A button, a menu and a shortcut use it alike.
- **`why`** is a sentence when something needs one: why the agent does not load it, or why a choice is missing in `can`.
- **Order.** `skills` go by name, without regard to upper and lower case, then by path. `agents` and `each` keep one fixed order.
- **`unread`** holds what could not be read and may hide a skill or a state. **The answer is complete exactly when it is empty.** A reader does not
  count a skill that lies there as gone. `path` is the real place: a folder that holds skills, a skill's folder, or a file in one such as its SKILL.md. So an entry is about a
  skill when one of the two paths is the other or lies below it. `agents` are those that may see
  more, or stand otherwise, than the answer says, for example because a copy in its own closed folder wins: for any other agent it is complete. `privacy` is true when macOS keeps the program out: only that can be allowed in System Settings >
  Privacy & Security, and `next` says so. File permissions never are.
- **A dead link**, whose target is gone, is no skill and not in `unread`. A link whose target cannot be read is in `unread`, and never called dead.

What each command adds:

| Command | `data` |
|---|---|
| `list` | All of the above. It is the whole truth of one moment: a skill that is not in it is gone |
| `set`, `undo`, `apply` | `agents`, every changed skill whole in `skills`, `gone`: IDs that no longer exist, and `left`: what a `Partial` did not do, each `{ "id": "…", "agent": "codex", "why": "…" }`. `agent` is null when it concerns all of them |
| `show` | One skill, with `text`: SKILL.md without its header |
| `show --diff` | `lines`, each `{ "kind": "same", "old": 4, "new": 5, "text": "…" }`, with `kind` `same`, `added` or `removed` |
| `away`, `redo` | The same as `undo` |
| `look` | Until `list` comes in step 9: the tables the text is made from (`agents`, `facts`, `view`, `uses`, `counted`). Not fixed, so nothing should read it |
| `uses` | See [Uses](#uses) |
| `history`, `help`, `version` | Their own rows, as the structs in [core/app](../core/app) name them. The steps that need them settle them here. `hashes` and `paths` are for our own checks alone, and not in `--help` |

## Uses

`uses [NAME]` for a period, an agent (`--agent`) and a repo (`--here`). With a name, only that skill is in `skills` and `uses`.

```json
{
  "from": "2026-11-30", "to": "2026-12-29", "here": null, "counted": "2026-12-29T14:03:22+01:00",
  "agents": [{ "id": "codex", "name": "Codex", "since": "2026-11-30", "why": null }],
  "skills": [
    { "name": "pdf", "used": { "sessions": 2, "typed": 0, "called": 1, "read": 2, "agents": ["codex"], "since": "2026-11-30", "last": "2026-12-28T09:15:00+01:00" } },
    { "name": "notes", "used": { "sessions": 0, "typed": 0, "called": 0, "read": 0, "agents": [], "since": "2026-11-30", "last": null } },
    { "name": "deploy", "used": null }
  ],
  "uses": [{ "skill": "pdf", "agent": "codex", "session": "0198…", "folder": "/Users/me/shop/web", "repo": "/Users/me/shop", "at": "2026-12-28T09:15:00+01:00", "kinds": ["called", "read"] }],
  "unread": []
}
```

- **Days and times are local**, each time with its own distance to UTC, also over a change of the clock. The first ten characters of a time are its day. `from` and `to` are both
  counted. `from` is null for all known time.
- **`used` is null when it is not known**, never 0: no agent that can load the skill left a history for that time, or some of one could not be read. With 0 sessions
  no use was found. A number above 0 may be too low while an agent has a `why` or `unread` is not empty.
- **`since`** of a skill is the first day from which its number is whole for every agent that can load it or used it and left a history, or null when that is not known. Agents keep logs for different times,
  so it can be later than `from`. `since` of an agent is the first whole day from which all its uses are known, by its logs and our own record, and null when that is none.
  It is never later than 29 days ago for an agent with a log. A use from before it is still shown.
  `why` says what is missing there, as words to put after the agent's name: `it left no history on this Mac.`
  A log that the agent deleted or moved to its archive after it was counted changes none of this.
- **`skills`** are those used in that time, and those an agent sees from this folder. With `--agent`, only what that agent used or can load, so with a name too the list can be empty. Most used first, then the ones not used, then the ones not known.
- **`uses`** has one row for each skill, session and local day, newest first, so a day's number is its count of rows, and a session that used a skill on two days has two rows. `sessions` counts it once. `at`
  is the last use on that day. A session of a helper counts as the one that started it.
- **`folder`** is where the session was started, `repo` the main folder of the repo it is in, the same one for all worktrees, as it was when the session was first counted. Each is null when it is not known. `here` is the repo or folder that `--here` asked for.
- Sessions started in a temporary folder outside the home are left out: they are test runs.
