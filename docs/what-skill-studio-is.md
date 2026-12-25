# What Skill Studio is, and what happened to it

This is the evidence behind [the new design](architecture.md). It describes
[Skill Studio](https://github.com/sergical/skill-studio) 0.5.5, as it was on 23 December 2026
([d97520b0](https://github.com/sergical/skill-studio/commit/d97520b0)). "My reading" marks a conclusion that no
source states. The [last section](#how-far-to-trust-this) says how all this was gathered.

## The job

A skill is a folder with a `SKILL.md` file that teaches a coding agent something. People who use several agents
collect more skills than they can keep track of. Each agent looks in its own folders, follows its own rules, and
shows its model only as many descriptions as fit a limit.

**Skill Studio tells you, for each skill, which agents see it, whether it was used and what is wrong with it. Then it
helps you, or your agent, change the few that need it, and take that back.**

The owner's own words, in the thread
[Harness config: one place to add a harness](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:0337941f-2c54-4b34-a0e3-4f81dfd1d012)
on 26 November:

> the goal is to understand, optimize and clean up your skill usage. understand what gets used and what doesnt and
> why. clean up things you dont need, fix thnings that are broken, maintain thnings that are out of date. create your
> opwn versions. install new and manage exisxting skills withn ease.

The loop is: look, decide from evidence, change a few skills, undo if it was wrong, look again after the next install.

**Who uses it.** There is evidence of one person, the owner, and of the agents that work for them. All 334 issues
come from the owner or from bots. A release gets one to six update downloads, and that includes the owner's Macs.

## What is really used

- **The looking half.** On the owner's Mac the history of changes holds 0 entries since 23 November. The app's log has
  almost 53,000 commands in 29 days. None is a park, a turn-off, a fix, a skill update or an undo. The dialogs for
  turning off, parking and removing were opened seven times and never confirmed.
- **The agents do not call it.** Its MCP server is connected in no agent on this Mac.
- **The owner manages skills in git.** A list in their dotfiles names 12 pinned sources, which install 104 skills. A
  git hook applies the list on each Mac. A script of 143 lines puts "only when I ask" back after every install.
- **One decision is on record as made from its numbers.** On 20 November the owner raised Claude Code's list limit:
  "At 0.01 Skill Studio showed 49 skills described and 107 name only; at 0.02, 124 and 32" (dotfiles commit
  `dcf7b60`).
- **It is good at what is hard to do by hand.** In
  [its own benchmark](https://github.com/sergical/skill-studio/blob/d97520b0/tools/agent-bench/METHODOLOGY.md) an agent
  with Skill Studio said which skills were used 5.8 times faster, and was right 100% of the time instead of 78%. For
  finding old copies the gain was 1.5 times and no more correct. "Undo the last change" failed 6 of 6 times.

My reading: "make sure the right skill is seen and used" is closer to the real job than "have fewer skills". The
owner's library grew from 378 to 559 skills while they built the product. They raised limits and parked nothing.

## What happened

| When (2026) | What |
|---|---|
| 17 January | [First commit](https://github.com/sergical/skill-studio/commit/d4e0eb79): "Agent Studio", an editor for all Claude Code settings. Nothing from February to 21 August |
| 22 August | [Cut down to skills](https://github.com/sergical/skill-studio/commit/b27d12a1), 17,190 lines removed |
| 26 August | Update, fork, trials, [park with per-agent switches](https://github.com/sergical/skill-studio/commit/c9c8a7cd) and [packs](https://github.com/sergical/skill-studio/commit/38ba0e24), all in four hours |
| 9 to 17 September | Claude and Codex build two rival cores. 62 pull requests are closed unmerged in one day, and [the rest is joined](https://github.com/sergical/skill-studio/commit/544d8659) |
| 30 September | Version 0.1.0 |
| 3 October | [Per-agent switches deleted](https://github.com/sergical/skill-studio/pull/392), 8,521 lines. Moving folders becomes the only "off" |
| 10 and 11 November | Three pull requests to park skills of another installer ([#485](https://github.com/sergical/skill-studio/pull/485), [#487](https://github.com/sergical/skill-studio/pull/487), [#491](https://github.com/sergical/skill-studio/pull/491)) are closed at 10,903 added lines |
| November, December | 447 merged pull requests, half of them within 37 minutes of being opened |
| 11 December | [Per-agent switches come back](https://github.com/sergical/skill-studio/pull/998) |
| 24 December | Version 0.5.5 |

## Where it got stuck

In one sentence (my reading): it turned skills off by moving folders that other programs own, and answered each thing
that went wrong with one more guard.

**1. Turning a skill off.** It was redesigned six times between 26 August and 7 October. The agents' own switches were
deleted because they "behaved differently per agent"
([#385](https://github.com/sergical/skill-studio/issues/385)). After that, "off for Codex" meant a separate copy for
each agent, and those copies "stopped getting updates". Nine pull requests in three days of December tried to keep
them in step. Then [#998](https://github.com/sergical/skill-studio/pull/998) went back to one line in the agent's own
settings: 89 ms instead of 430, and "no file moves".

**2. Files that belong to other programs.** The rule is that the program that owns a file writes it. It has six
documented exceptions, and the code has at least two more. Installers also do more than expected:
[`npx skills remove`](https://github.com/sergical/skill-studio/issues/382) deletes a skill for about 46 agents, and
[`dotagents install`](https://github.com/sergical/skill-studio/issues/389) brings back what you turned off.

**3. Two pieces of code for one question.** The app came first and the shared core later, and both kept their rules.
The clean-up of this, ["One owner writes each state"](https://github.com/sergical/skill-studio/issues/572),
was closed as finished on 6 December. An audit on 25 December
([Skill Studio: history into evals and invariants](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:launch:feddea60dcf0f25a4059048cda00471f3b48f5e8bb8b344e10d806ef9866314c))
still found nine questions with two answers.

**4. Undo.** Each kind of change writes its own undo data by hand. The function that reads it all back grew from 175
to [1,188 lines with 103 `if`s](https://github.com/sergical/skill-studio/blob/d97520b0/crates/skill-studio-core/src/ops.rs#L6725-L7912).
The same audit confirmed 30 broken promises in 0.5.5. The core does have one lock, and a plan that is saved before a
change runs. But [only some changes use the plan](https://github.com/sergical/skill-studio/blob/d97520b0/docs/spec-event-store.md).
Parking does not. It
[deletes the links first and moves the folder after that](https://github.com/sergical/skill-studio/blob/d97520b0/crates/skill-studio-core/src/ops.rs#L8889-L8924),
so a crash in between can leave the skill hidden from some agents.

**5. Too many ideas.** Park, split, fork, pack, convert, independent copy, listing, harness. The Home page was drawn
about 16 times in five days. The owner, looking at it: "What are all these? Like, I don't understand what we're trying
to showcase here."

**6. Answers that say more than is known.** Ten bugs had one shape: the app reported what it had asked for, not what
was on the disk. For example, [a remove that said it worked and deleted nothing](https://github.com/sergical/skill-studio/issues/15).
"Unused" was as shaky: one skill had
[24, 134 or 29 uses](https://github.com/sergical/skill-studio/issues/1016), depending on who counted. When the product
proposed to park a group of unused skills, the owner answered: "those emil skills are pretty important, why would we
want to park them? does codex not invoke them?"

**7. Imitating the agents.** About 4,000 lines copy the private rules by which Claude Code and Codex build their skill
lists. Both changed in December. Since version 0.176 Codex gives its model
[no descriptions at all](https://github.com/openai/codex/issues/67374) unless a setting says otherwise. That version came
to this Mac on 10 December, and all 70 Codex sessions since then show it. Skill Studio 0.5.5 does not know.

Two habits made all of these worse: a new guard for each rare case, and new things placed beside old ones that stayed.
The owner named the first one on 10 November, in the thread
[Make App State Machines Explicit](t3-thread://v2/e35fa213-c93b-440b-bf75-0b70654aa129/c5ce6ab3-ffe3-40df-a336-faafc68ebc22),
when eight pull requests were in review rounds 4 to 8:

> how do you justify: 1. so many retries 2. so many failed tests 3. so many fixes on top of fixes instead of making sure
> it works right away?

The agent answered "No, I can't justify it", and gave the causes: "The reviews never end", "We patch one case at a
time", and "We started coding before we agreed on what 'safe' means". The next day brought a rule: stop at about 500
lines, or when "a fix needs a fix" ([#532](https://github.com/sergical/skill-studio/pull/532)). 136 of the 391 pull requests
merged after it added more than that. What ended each chain was a simpler approach, never one more guard.

## What kept growing

Lines of product code, without tests:

| Design | 17 September | 9 October | 23 December |
|---|--:|--:|--:|
| Every answer described again for each reader: app, terminal, agents, two formats | 4,692 | 8,041 | 26,767 |
| Updates and packs that predict what an installer will do | 2,776 | 6,956 | 13,021 |
| Undo and crash recovery, by hand for each kind of change | 5,075 | 6,848 | 12,051 |
| The same rules in the app and in the core | 7,062 | 7,852 | 10,814 |
| "Off" and "my version" kept as a layout of folders | 2,625 | 7,504 | 10,548 |
| Counting uses, reading sessions | 3,569 | 3,958 | 7,765 |
| Telemetry and feedback | 516 | 1,312 | 4,902 |
| Imitating the agents' skill lists | 0 | 0 | 4,083 |
| Preview, by running the change on a pretend disk | 0 | 0 | 3,025 |

**The weight is product code, not tests.** The shared core grew by about 45,000 lines between 9 October and
23 December, and its tests by about 19,000.

**One missing thing explains half of the table** (my reading). Before a change runs, the program has no single list of
what it will do. Preview, crash recovery, undo and "what did the installer change?" are four readers of that missing
list, and each was built by itself.

**The two draft pull requests of 25 December show the same.**

- [#1077](https://github.com/sergical/skill-studio/pull/1077) adds 905 lines, of which 890 are tests and 6 are product
  code. **It is mostly a symptom.** It found two small, real bugs. But 8 of its 11 tests guard something the design
  itself makes fragile, such as a total kept in two places. The other 3 guard input that other programs write, and
  should stay.
- [#1078](https://github.com/sergical/skill-studio/pull/1078) deletes 21,051 lines of what "protects nothing". Two
  thirds of that is documents and recorded data. The product code in Rust falls by 274 lines, or 0.2%. Lines go away
  only when a design goes away.

## Where speed was treated as not mattering

The team did measure, and fixed a lot. These are the places where slowness was seen and left, or not seen.

- **The target was missed by 27 times, and the work moved on.** The first timing of the owner's own library was 2.7
  seconds against a target of 100 ms: "I did not chase it because it is outside the unit's done-when"
  ([#144](https://github.com/sergical/skill-studio/issues/144)).
- **The follow-up was closed with numbers from a made-up home**: 77 ms
  ([#224](https://github.com/sergical/skill-studio/issues/224)). The same day the real one took 1.79 seconds
  ([#555](https://github.com/sergical/skill-studio/pull/555)).
- **The made-up home was too small.** It held 2.2 MB of session logs. The owner's had
  [7,732 MB](https://github.com/sergical/skill-studio/blob/d97520b0/docs/perf/launch-2026-12-02/README.md).
- **The right rule was written and not followed.** "Queries read an index, not the whole disk"
  ([#604](https://github.com/sergical/skill-studio/issues/604)) is closed. Every question still reads the whole disk.
  There are 14 caches, and none holds the two facts every command needs: which projects and which skills exist.
- **Nobody noticed the app working all day.** A full look took 15 to 20 seconds, and the app was in one most of the
  time ([#689](https://github.com/sergical/skill-studio/pull/689)). On this Mac it worked out the skill list more than
  28,000 times in 29 days, which is 5 hours of work. 3 of those hours were on one day, 14 December, from a fault that was
  fixed that evening ([#1013](https://github.com/sergical/skill-studio/pull/1013)). It still does it: 1,743 times in
  the eight hours before this was written.
- **A preview is ten times slower than the change**: 8.7 seconds against 0.9 for parking 100 skills
  ([#1006](https://github.com/sergical/skill-studio/issues/1006)).
- **Counting uses took 23 to 56 seconds** per question from an agent in version 0.5.1. Each one read all history again
  whenever the app's saved counts came from another version, and threw the result away
  ([#1025](https://github.com/sergical/skill-studio/pull/1025)).

The cause is mostly what a look has to do, not how fast the code runs. One look finds every project, locks each one,
hashes every file and counts tokens. Reading one skill takes about 50 ms.

## What worked, and is kept

- Showing the list an agent itself wrote down, with evidence for each claim and "unknown" as an honest answer.
- One answer for a whole job, so that an agent does not have to count, sort or compare.
- Every change ends with the one command that takes it back.
- Checking an agent's rules by running the real agent, as [#998](https://github.com/sergical/skill-studio/pull/998) did.
- A benchmark that compares the product with doing the job by hand.
- Counting work, such as files read, instead of time in the automatic checks.

## How far to trust this

Nine agents (Opus) each read one topic: the repository, its pull requests and issues, past threads, and this Mac's
logs. A second round that would have checked every citation was cancelled. Instead I checked what this page uses: the
commits, the size and state of each pull request, the counts of issues, the quotes from issues and pull requests, and
the counts from the app's log. I counted the split between product code and tests again with a second script. The two
counts put the core at 72,282 and 75,342 lines, and agree on its growth to within 1%.

The thread that wrote the prototype read the same history on its own, with reviewers. I compared their 90 verdicts with
this page, and checked at the source each point that changed it.

I did not check the other rows of the growth table a second time. Use was measured on one Mac for one month, and the
owner's second Mac was not read. Skill Studio was only read, never built or run.
