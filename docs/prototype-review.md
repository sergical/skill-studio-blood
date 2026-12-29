# Review of the prototype

The prototype was written in the thread
[skill-studio-blood: Fable prototype of the redesigned core](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:launch:9007bc6066837eb2767790cd2c7827f6a21fca61a4f9db974dc6a77a8adf7ae1),
on the local branch `feat/blood-prototype`. This page holds it against [the design](architecture.md). It describes
commit `e8f612e`. On that branch, `docs/prototype-notes.md` has the thread's own notes and measurements, and
`docs/blood-exploration.md` has its log of the language.

## Verdict

**It is the rethink, not a port. It is also only the first half of it.**

- Nothing of Skill Studio's modules, commands or file layout came back. It has eight small parts, 1,097 lines
  without tests. One plain function decides what each agent sees and names the reason. One function applies, undoes,
  redoes and cleans up after a crash.
- It proves the two claims that worried me most: a look is fast, and a change survives a power cut.
- It was started from the first draft of the design. So the parts that the design is now about are missing: your
  stored wish and `apply`, "only when I ask", the agents' own lists, and the current folder.

## The five claims it had to prove

| Claim | Result | What I saw |
|---|---|---|
| 1. The rules agree with the agents' own lists | Yes for your folders. They are half of the list | Claude Code's five newest lists and Codex's newest one hold all 91 skills the rules call offered, and none of the 89 others. But Claude Code's list has 179 names and Codex's 124. The rest come from plugins, from projects, or are built in, and the prototype does not show them |
| 2. A look at the real home takes under 100 ms | **Yes** | 8 ms, the middle of 11 runs, with starting the program. The first run took 74 ms |
| 3. `set <skill> ask` survives a power cut | Half | The method is proven for moving folders: after each of 1,248 simulated crashes the skill was wholly on or wholly off. `set ask` is not built, because there is no edit yet that sets a key |
| 4. `apply` puts a lost setting back | Not built | |
| 5. Uses match a direct search | **Yes** for what it counts | All 36 numbers equal my own count of the same 523 logs, made by a separate script. It takes 0.15 seconds for 1.9 GB. Skills read as a file are not counted, and the answer says so |

The thread also timed the released Skill Studio 0.5.5 on a copy of the same library. By the clock, the prototype was about
seven times faster, both to look and to count uses. That is not a fair race: a scan by Skill Studio does more, and in daily
use its count reads only new logs. The thread's notes list what is unfair in each direction. I did not repeat it.

## Where the old product comes back

1. **Off is a folder that moves.** `plan.blood` moves the skill to `~/.agents/skills-parked`, and `facts.blood` has a
   `parked` field. The installer puts the folder back on its next run. The design has dropped this.
2. **The answer is worked out, not looked up.** The prototype sums 25,214 characters of names and descriptions for
   Claude Code. The list Claude Code really gave its model has 63,474, and half of that comes from plugins. This is
   Skill Studio's most expensive habit, in a small form.

## What to keep as it is

- Facts as flat tables that point by index, with nothing worked out while reading.
- Each answer names its cause, such as "`disable-model-invocation` in its SKILL.md".
- The service that writes has two functions, `swap` and `keep`, and nothing that deletes.
- The name of a change's folder says how far the change got.
- The text answer is 1 KB. The full data (`--json`) is 231 KB, which is right for programs and too much for an agent.
- The check that runs the real program in a temporary home and compares every file, link, mode and time.

## What to change next, in this order

1. **Read the lists the agents wrote down**, and show them beside the rules. This finds the other half of the skills,
   and shows by itself when a rule is out of date.
2. **Look at the current folder**, not only at the home folder.
3. **Add the edit that sets a key, then `set ask`, the wants file and `apply`.** Take out parking.
4. **Count a skill that was read as a file**, by the rule in the design. `testing` was typed or called in 29 sessions,
   and read as a file in 38 more. 12 shared skills that nobody typed or called were read this way.
5. **Bring the table of agents up to date.** It uses facts of 1 October. Since then: OpenCode names a skill by its
   folder and accepts one without a name, pi has a setting that turns a skill off, and Codex keeps both skills when two
   have one name.

## Two faults in undo and redo

Both are small and sit in `core/app/app.blood`. The design did not say which change `undo` and `redo` pick. Now it does.

- **After two undos, `redo` makes the wrong change again.** I turned off `a`, then `b`, and took both back. `redo` then
  turned off `b`. It should have been `a`, which was undone last.
- **The names of changes do not always sort by time.** The milliseconds have no leading zeros, so `-87` sorts after
  `-104`. When a script made two changes and then one undo, it took back the wrong one 12 times in 400.

Nothing is lost in either case. But the answer names a change only by its time, so you may not notice which skill it was.
It should repeat what was asked, such as "set b off". The change has that saved.

## What building it changed in the design

- A flip is an exchange of two paths only when both hold something. When one side is empty, it is a rename.
- Undo gives back every byte, but not the file's time.
- The cost of a change grows with the number of paths, so a source with 50 skills has a budget of its own.
- The hash of a folder that will move is taken when the change is saved, because a look does not take it.
- No test notices when the flush of the folder above a new change is missing. The thread took it out, and all tests
  still passed.
- "Read as a file" has an exact rule now. My own count had been too high: 26 skills, where the rule finds 12.

## Rare cases, left alone

- When one side of a swap is empty, the program renames. If another program creates that same path in the same instant,
  its file could be replaced.
- A file that cannot be read is left out when a folder is compared. Two copies could then be called the same.
- Logs are mapped into memory. If an agent shortened a log while it is being read, the program would stop.

None of these can lose a skill by itself, because nothing is deleted.

## How it was checked

I read all of `core/`. I built the commit from a fresh copy and ran its own checks there: 3 of 3 tests pass, also with the
memory checker, and so does the flow check. On the real home I ran only the commands that read. I ran `set`, `undo` and
`redo` only in a throwaway home. The scripts I compared it with read the agents' lists and the session logs in their own
way. I changed nothing in the prototype's folder.
