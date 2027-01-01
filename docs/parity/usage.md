# Parity: uses, sessions, costs, MCP

> The column "Blood today" says how it was on 28 December 2026, before most of it was built. What is still missing now
> is in [the plan](plan.md#what-is-still-missing).

What a person can do today in the Rust app with the logs that agents write, and what the Blood version should do.
"Rust" is the original program. "Blood today" is branch `beta`, 28 December 2026, Blood 0.0.26.

A **use** is one session in which a skill was typed by the person, called by the agent, or read as a file.
Sizes: S is under 150 lines, M is up to 500, L is more.

## The answer

- Counting is the strongest part of the Blood version: all five agents are read, and the counts outlive the logs.
- Tried on a small temporary home, it **missed six kinds of real use and counted one that was not a use**. See
  [Wrong today](#wrong-today). Fix these before any screen is built on the numbers.
- **One thing cannot wait: a recorded use has no project folder.** Claude Code deletes a log after 30 days, so each
  day without that field loses the answer to "in which project?" for good.
- The Rust program shows the same uses through three commands (`usage`, `library`, `sessions`) and four MCP tools. One
  command, `uses`, can replace them.
- One question is for Sergiy: whether to keep an [MCP server](#the-question-for-sergiy).

## What a person can do

### Counting

| What | Decision | Blood today | Size |
|---|---|---|---|
| See how often each skill was used, by whom, and how it started (`usage`, `library`; MCP `usage`, `skill_usage`, `library`) | Keep, as `uses` | Done, except the cases in [Wrong today](#wrong-today) | S |
| Same for Grok Build | Keep | Done, by what the real Grok Build writes. `checks/uses/grok.py` asks it | - |
| Choose a period (`--days`, `--since`, `--until`) and "top N" | Keep. Show the last 30 days first, all known time on request | Done, without "top N": the list has the most used first | - |
| See uses of one agent or one project | Keep, as `uses --agent X` and `uses --here` | Done. All worktrees of a repo are one project | - |
| Read the counts as JSON | Keep, as `uses --json` | Done, see [json.md](../json.md#uses) | - |
| Counts are fresh without asking (the app watches the logs; every command reads what is new) | Merge into `uses` and `show`: read what changed first | Partly. `look` and `show` print the last count and its date | S |
| See which skills nobody used | Keep, inside `uses` | Done, with "not known" where no reader left history | - |
| Know which history could not be read, and that the count may be low | Keep | Done. It wrongly warns while a session is being written | S |
| Stop the program from reading one agent's history (Settings switch) | Keep, as one line in the settings file. It is about privacy | Missing | S |
| Counts of several Macs together | Keep. New in Blood | Done | - |

### What to do about a skill

| What | Decision | Blood today | Size |
|---|---|---|---|
| Compare agents: who uses a skill, who ignores it, whose list cuts its text, and one piece of advice with its reason (`usage --compare`, Home "Review skills") | Keep. The advice becomes a `set` command | Done for off and ask, as `advice`: see [What `advice` says](#what-advice-says). Raising the list limit is `limit claude all` | - |
| "Not enough evidence" for a skill that is new, or in a repo others share | Keep. Part of the same advice | Done: `advice` names those it says nothing about, with the reason | - |
| Findings from sessions: listed nearly always but never used; used by name only; not in a folder the agent reads; no description now | Merge into `show` and the advice | Partly. `show` says what the newest list gave, not over many sessions | M |
| "Possibly missed": a guess that a session needed a skill and did not use it | Keep, last, always called a guess. On 194 labelled sessions it was right 63% of the time and found 29 of 66 | Missing. It also needs the first message of each session | M |
| Set a date to look at a skill again (`review set`, `due`, `clear`) | Drop. No review file exists on this Mac, and the advice above answers "is it time?" each time | Missing | - |

### What `advice` says

`skill-studio advice` names the skills that some agent has on its own and that no agent started by itself in the 30 days up to the last count. It is a command and not a part of the first look: that answer stays under 2 KB, most of which the lines about each agent and what is broken can fill, and it stays as fast as it was.

| Reason | Advice |
|---|---|
| Nobody used it | `set NAME off`, or `ask` where off cannot be |
| Only the person started it, and no agent called or read it | `set NAME ask` |

Of the length of a description it says how many characters every session gets. It promises no saving.

It says nothing of a skill that the person chose something for with `set`. So `set NAME auto` keeps one as it is and ends the advice. It names, with the reason, each skill it advises nothing about although no agent started it by itself:

- **Its uses are not known for all 30 days**, by rule 23, the one `list --not-used` goes by: the history of an agent that can load it is closed, not read or read in part, or starts later. `agents hide` takes an agent out that is not used.
- **No agent that has it on its own left a history.** An agent without any is taken as not used: it neither proves nor stops an advice, and the answer names it, so that the person can object.
- **It may be here for less than 30 days.** Two things prove that it was here: `uses` writes down when a count first found each skill's folder, or nothing came into or went from that folder, and no link to it was made, since the period began. The second goes by the time macOS calls the change time, which no program can set
  back. The time a folder was made is no proof: unpacking an archive, `cp -p` and `touch` give a new folder an old one. Of the installers' records only that of `npx skills` has days, so none is asked. What `add` or `new` put there within the 30 days, by the history of changes, is perhaps new whatever those say: `remove` and `add` can put another skill at the same path.
- **It is a skill of the current repo**, where others decide too: its `repo` in the JSON is not null. A skill in the home's folders is the person's own, also when those are kept in git.
- **An agent did not give its model the whole description** in its newest list, of whatever folder, or no list of it was found. Grok Build writes none, so of it that is not known.
- **Another skill names it**, by the rules of step 11. The skills of every repo that `repo` lists are asked too, because the advised `set` is for every folder. Then the reason names the repo.
- **The person chose how it stands in one repo**, with `set --here`, whichever repo that is.
- **`set` would refuse it.**

Left out on purpose: off for one agent alone while others use the skill (few agents can do that for one skill, and the counts of a month are small), and a guess that a session needed a skill. A doubled skill is in the first look already, and a plugin is turned off as a whole.

Accepted, because it is rare:

- `dotagents install` writes every skill it lists again. Until `uses` has run for 30 days, those count as perhaps new.
- A skill that was off, by hand or by a change taken back within the 30 days, can be called unused for all of them.
- A skill that is linked from a home folder to a project's repo counts as the home's. The advised `set` may write into its folder there, as `--preview` shows.
- What another tool puts at the same path between two counts, without this program, keeps the age of what was there.
- A read through a link that has another name than the skill counts under the link's name.
- A skill whose description an agent cut can be advised about once that is edited, before a session has had the new one.
- A plugin's own folder that was linked by hand into the shared one is advised about as a skill of its own.
- While the choices file cannot be written, an advice stands. The advised command says why it cannot be done.
- When the files of another skill cannot all be read, the advice stands, and the answer says that this one may name it.
- The advice goes by a count that may be 7 days old. It gives the days.
- With two Macs that share this record, one whose count is current is enough. What the other one did since its own last count is not known here, and nothing says so. It would otherwise stop all advice for good once a Mac is given away.
- A skill that only a repo's own pi settings lead to is not asked, from another folder, whom it names. The skills in the folders where agents look are.
- A skill that an update brought into the folder of another one, in place of one of another name, has the age of that folder.
- A change in the history that cannot be read is not asked what it put where. `history` names it.

### Looking at sessions

| What | Decision | Blood today | Size |
|---|---|---|---|
| Browse recent sessions per agent: project, time, skills used, first message (`sessions`; app: Agents, What it used) | Merge: `uses pdf` names the last sessions that used it, and the app gets a list per agent. No separate command | Done in the terminal, without the first message of a session. The app can take its list from `uses --json` | M |
| Read the exact skill list one old session got | Merge into `look`, which shows the newest list for this folder. Drop reading older ones | Done for Claude Code, Codex, pi and OpenCode. Grok Build writes no list | - |
| Calendar of 30 days, a day by hour, by skill, by agent, by project (app: Activity) | Keep, in the app. The data comes from `uses --json` | Yes, in the window (step 30a) | Done |
| Uses on the skill page and in the skill table, with a sort (app) | Keep. Same JSON | Partly: `show` prints them | S |

### Costs

| What | Decision | Blood today | Size |
|---|---|---|---|
| See how much of an agent's list the skills fill, and the largest ones (`doctor`, `listing`) | Merge into `look`. Measure the list the agent wrote down, do not predict it | Partly. `look` reads the lists | S |
| Try another limit before setting it (`listing --claude-fraction`) | Merge: one command that fits everything, with the tokens it costs each session | Done: `limit claude`, `limit codex`. No money cost of a use is shown in the Rust app | - |

### Learn, evals, MCP servers

| What | Decision | Blood today | Size |
|---|---|---|---|
| Read what the words mean (app: Learn) | Keep as one page of text in the app, and in the shipped skill. Write it again: parking and splitting are gone, the three states are new | Missing | S |
| Evals | `eval` prepares one for Claude Code and starts nothing, as the Rust command does since [pull request 1324](https://github.com/sergical/skill-studio/pull/1324). The store page only marks a skill that ships its own. `tools/agent-evals` tests how agents work on the Rust repo. `tools/agent-bench` scores agents doing skill jobs. Use the second to judge the Blood version | - | - |
| See hooks, MCP servers and instruction files per agent, names only (`extras`) | Keep, late. It changes nothing a person decides about a skill | Missing | M |
| List the skills a running local MCP server offers (`served-skills`, Settings) | Drop. It reads names from one address the person types, and nothing can be done with them | Missing | - |
| Let an agent do these jobs (MCP server, 52 tools; `mcp`) | **Ask Sergiy**, below | Missing by design. The plan is one shipped skill that names the commands | M |
| Connect that server to an agent with one click, or a prompt to paste (Settings) | Follows the answer. Without a server: `skill-studio` installs its own skill, S | Missing | S |

## The question for Sergiy

**Should the first Blood version have an MCP server?**

- The person's outcome is "my agent can tidy my skills". All five agents can run a command, so a shipped skill and
  `--json` give the same outcome with no server.
- No agent on this Mac is connected to the server. I looked in the settings of five agents on 28 December; Grok Build
  has no settings file here.
- But the server is public: the homepage, the docs and the setup prompt all offer it.
- Cost if yes: about 300 lines. Blood has a package `mcp.stdio`, marked "early". I have not tried it.

Pick: **no server in the first version.** If one comes later, publish about six tools that call the same functions as
the commands (look, show, uses, set, undo, history), not 52.

## Wrong today

Checked by running the built program on a temporary home, with a plain `cat` of the same file as a control. The
controls counted. All are in `core/uses/uses.blood`.

| Case | What Blood does | What Rust does | How often here | Size |
|---|---|---|---|---|
| **OpenCode: the agent calls a skill in a message that started before the last count** | Never counted. The query asks for messages *created* since then (line 545), but a message grows after it is created | Asks for rows *updated* since then, less 60 seconds | Any message being written while `uses` runs | S |
| `sed -n '1,9p;20,30p' .../SKILL.md` | Missed: it cuts the command at the `;` inside the quotes (line 263) | Cuts it both ways and joins the results | 30 lines in the logs of this Mac | S |
| `bash -c "cd x && cat .../SKILL.md"` | Missed | Counted, by the same rule | Not counted | S |
| Codex runs commands from a small script (`custom_tool_call` named `exec`) | Missed when the log has no `CommandExecution` line for it | Reads every text in the script | 8 of 369 Codex logs name a skill file only there | M |
| Codex calls its own `skills.read` tool | Missed | Counted as called by the agent | None in 30 days | S |
| pi writes a tool's input as text instead of an object | Missed | Reads both | Not measured | S |
| `/name` ran as a command of Claude Code, not as the skill of the same name | Counted as typed | Taken back, because a later line says it was a local command | 27 such lines, any name | S |
| A log whose last line is still being written | Says "not every log could be read" | Waits for the end of the line | Any session that is open | S |

### What happens to saved uses

A saved use stays, also when its log is deleted, moved, cut or written again. A later version may read logs in a new way.
It then reads every log and OpenCode's whole database again and adds what is new. It takes nothing away. If a version has to correct
a count that was too high, it brings a step for that. An index from a trial before the first release counts as not there, and is
counted afresh from the logs. Reader 22 began to keep every folder that sessions were started in, so the first count by it reads all logs once more; of logs that are gone, the folders of the saved uses are taken. When OpenCode's database is there but cannot be reached, its saved uses stay and `uses` says why.

### Still not counted right

Rare cases that are left as they are, known since 29 December 2026:

- **A command of Claude Code whose result line is later cut from its log.** `/name` is taken back when a later line says that it ran as a command of Claude Code. If the log is
  counted for the first time after that line was cut, `/name` counts as a typed skill of the same name.
- **The desktop app of Grok Build reads a skill by a relative path in a project that is gone, and no record of the app names its folder.** The read is not counted, because the path has nothing to start from.
- **A read in a very long command that also holds a script, or in a script of Codex that builds its commands from parts.** 2 of 5,619 reads and calls in 32 days of logs. Both sessions read the
  same skill again on the same day, so no number was wrong.
- **A fork of a Codex session whose log was gone before it was ever counted.** Only the copies in the fork are left, and two forks can hold different parts. One use can be missing or have the time of the fork.
- **A typed skill whose folder and header have different names.** Its uses go by the header's name where the skill can be loaded from the folder you ask in, and by the typed name elsewhere.
- **History that another Mac could not read.** That Mac's own answer says so, but an answer here that adds up both does not.
- **One line that cannot be decoded.** It makes the agent's skills "not known" also for days before that line, because the line may belong to any day of its log. Once the agent has deleted that log, its days count as known.
- **Grok Build's background service.** By its documents it can keep sessions in `~/.grok/daemon/run` for a person with an account. It could not be tried without one. When that folder holds something, `uses` says
  that these sessions are not read, and no period of Grok Build counts as whole.
- **Grok Build's `Skill` tool.** Its code has one, and a call of it counts as called. In the runs without an account no version offered it to the model, which read the file instead.
- **A log of Grok Build without `eventId`.** Neither version tried writes one. `uses` then says that not every log could be read.
- **A chat history of Grok Build that is closed.** The reads and calls of that session are not counted either until it can be read. The answer names the file.
- **A prompt of Grok Build that the person took back.** Its number goes to the next prompt, and what that one loaded counts for both.
- **A second profile, or a moved folder, that was not read before.** Days before its own oldest log become not known for that agent, also those that an older count called whole.
- **A copy of a Claude Code session made in the moment before a built-in command wrote its answer.** The copy has `/name` without the line that says it was a command, and it can count as a typed skill of that name.
- **An OpenCode database put back from a backup at the same path.** Only rows that changed since the last count are asked for, so its older sessions are not counted until a new version reads all again.
- **An agent's try to read a `SKILL.md` that is not there.** It counts as a read, for every agent.
- **A plugin of Claude Code that is used from a marketplace folder on this Mac** and has no `plugin.json` of its own, or whose `SKILL.md` is only read as a file there. Its use counts for the skill's name without the plugin, or not at all, so `list --not-used` may name it.
- **A session of Claude Code that goes on after such a marketplace folder was moved or deleted.** Its earlier calls are counted once with the plugin's name and once without.
- **A log deleted within 30 days of its last change**, by hand or by an agent set to clean up sooner. If it was not counted before, the record still calls those days known.

Not tried, but seen in the code: Codex logs packed as `.jsonl.zst` (Blood has Zstandard in `std.compress`), a second OpenCode
database (`opencode-next.db`), and tools that newer OpenCode builds keep in a table of their own (`session_part`). None of these
holds data on this Mac. An agent's folder moved by a variable such as `CODEX_HOME` is read, and so is the usual one: see `checks/uses/moved_cases.py`.

## Behaviour worth keeping

Paths are in the Rust repo. `core` is `crates/skill-studio-core/src`, `host` is `crates/skill-studio-host/src`.

**What counts as a use**

1. A typed or read name counts only if a skill has that name. A name the agent called counts always. `plugin:name` counts for `name`. `core/skill_uses.rs:236`, `:250`
2. One session gives a skill one use. Typed or called wins over read; of equals, the first in the period. `host/usage_report.rs:591`
3. Cut to the period **before** counting once per session. Else a session used inside the period and again after it is lost. `host/usage_report.rs:591`, test `:1232`
4. A command that writes to a `SKILL.md` is not a read, also with `>>`. A path with `$`, `*` or `{` names no skill. `core/skill_uses.rs:469`, `:428`
5. A quote with no partner, such as an apostrophe in a comment, quotes nothing. Else the rest of the command is lost. `core/skill_uses.rs:494`
6. A person's skill in Codex or pi arrives as a message that *starts* with `<skill>`. Many other lines have that word in the middle. `core/skill_uses/codex.rs`, `core/skill_uses/pi.rs:22`

**Copied and helper sessions**

7. A resumed Claude Code session repeats old records in a new file. The key is session *and* record id; the same id in two sessions is two uses. `host/skill_uses.rs:2451`, `:2478`
8. A Codex fork copies its parent's lines. Skip them, but keep them aside: when the parent's log is gone they are the only record. Siblings share one parent, so take one copy. `host/skill_uses.rs:181`, `:2147`
9. Not every line of a Codex fork has a number. Without one, count lines. `host/skill_uses.rs:210`
10. Claude Code keeps logs of a workflow's helpers two folders deeper, and old helper logs as `agent-*.jsonl` beside the parent's. `host/skill_uses.rs:500`, `:362`. (Rust counts a helper as its own session, Blood with its parent. Keep Blood's.)

**Grok Build**, corrected on 29 December 2026 by what versions 0.1.220 and 1.0.122 write

11. A session exists only once `summary.json` is there. A fork copies lines with new times. Rust skips all up to `forked_at`, which is in whole seconds and also drops the fork's own lines of that second. Blood goes by the `eventId`, which keeps the first session's id. `host/skill_uses.rs:966`, `core/skill_uses/grok.rs:239`
12. One tool call is on several lines with one `toolCallId`: count it once, also over two runs. Blood reads only the line with the `variant`, of which there is one. `core/skill_uses/grok.rs:263`
13. Skip `hostTurn: true` (an echo) and any method starting `_x.ai/`. In Rust's samples the skill's name can be in the title, `Skill: pdf`; no real log had that. A prompt can name several skills: `/pdf x /notes y`. Which of them it loaded, its line in `chat_history.jsonl` says. `core/skill_uses/grok.rs:53`, `:106`

**OpenCode's database**

14. Opening it read-only can still create two files beside it. Open it as unchangeable, except while both files are there, because then new rows are only in them. `host/opencode_db.rs:101`
15. There can be several databases, and rows are copied between them. The same row counts once. `host/opencode_db.rs:28`, `host/skill_uses.rs:2115`
16. If the newest time in it goes back, it was replaced: read it all again. `host/skill_uses/opencode.rs:57`
17. A call with status `error` is not a use. `core/skill_uses/opencode.rs`

**Reading logs**

18. An agent that has no folder is normal, not a gap. A folder that cannot be listed is a gap, and must not erase what was known. `host/skill_uses.rs:508`, `:1744`
19. A log can be rewritten at the same size. Look at its time too. `host/skill_uses.rs:1794`
20. The desktop app of Grok Build writes no time. Use the file's time, and move the old uses when the file grows. `host/skill_uses.rs:1703`
21. If the program watches OpenCode, ignore `-shm`: its own reading touches that file and would start it again for ever. `host/skill_uses.rs:439`
22. A very long line that holds no marker is not a gap. `host/tests/usage_history.rs:452`

**Saying "not used"**

23. Unused needs proof: an agent *that can load the skill* left readable history, and none of those agents has a gap. Else the answer is "not known". The record of another Mac proves nothing for the days after it was made. `core/agent/skill_facts.rs:468`
24. All agents get the same 30 days, because Claude Code deletes older logs. Else a count shows how long an agent keeps logs. `core/skill_uses.rs:37`
25. A period that is empty, or starts before the history, is refused, not answered with "all unused". Allow five minutes: an agent works out "30 days ago" and asks a little later. `host/usage_report.rs:155`, `:166`
26. Never advise turning off a skill that is new (under 30 days), that another skill names, whose text an agent cut, or that sits in a shared repo. `core/agent/usage_compare.rs:287`
27. A few sessions are not proof. The page drops "unused" when the 30-day count has a use. `apps/desktop/src/components/Sessions/SessionsView.tsx:89`

**Sessions and lists**

28. Leave out sessions that ran in a temporary folder: they are test runs, not the person's work. Blood does the same, for counts too. `core/skill_sessions.rs:891`
29. Two plugins can have a skill of one name. Match a bare name to a `plugin:name` only when one fits. `core/skill_sessions.rs:1206`
30. The skill list of Codex counts only from the *developer* message: people paste that text too. `core/skill_sessions.rs`, test `:1655`

**If an MCP server is kept**

31. Refuse an argument a tool does not take. Ignoring one made `pack_remove` remove a whole source. `apps/mcp/src/arguments.rs:24`
32. Codex rejects a schema with `$ref` or without `properties`. `apps/mcp/src/lib.rs:1489`
33. Claude Code shows its model only the structured answer, Gemini CLI only the text. Send the same JSON in both. `apps/mcp/README.md`
34. When the client goes away, finish the write that is running before leaving. `apps/mcp/src/lib.rs:297`
35. Mark names and texts from skills as data, first in the answer, because clients cut long answers at the end. `apps/mcp/src/lib.rs:61`, `:68`
36. Add the server with the agent's own `mcp add`, from the home folder. Claude Code and Grok Build refuse a name that exists, so remove it first. Download before connecting: Codex waits 10 seconds. `apps/desktop/src-tauri/src/skills/skill_mcp_connect.rs:17`
37. `opencode.json` can hold two shapes at once, `mcp.<name>` and `mcp.servers.<name>`. `core/extras.rs:14`

## Order

1. Store the project folder with each use, and fix the eight cases above. The index then has to be read again once.
2. Period, agent, project and JSON for `uses`, and "not known" where no reader left history.
3. The advice, with the `set` command that carries it out.
4. The app's calendar and session list, from the same JSON.
