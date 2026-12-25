# Review of the prototype

The prototype was written in the thread
[skill-studio-blood: Fable prototype of the redesigned core](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:launch:9007bc6066837eb2767790cd2c7827f6a21fca61a4f9db974dc6a77a8adf7ae1),
on the local branch `feat/blood-prototype`. This page holds it against [the design](architecture.md). It describes the
program as built on 25 December at 03:02.

## Verdict

**It is the rethink, not a port. It is also only the first half of it.**

- Nothing of Skill Studio's modules, commands or file layout came back. It has eight small parts, about 1,100 lines
  without tests. One plain function decides what each agent sees and names the reason. One function applies, undoes,
  redoes and cleans up after a crash.
- It proves the two claims that worried me most: a look is fast, and a change survives a power cut.
- It was started from the first draft of the design. So the parts that the design is now about are missing: your
  stored wish and `apply`, "only when I ask", the agents' own lists, and the current folder.

## The five claims it had to prove

| Claim | Result | What I saw |
|---|---|---|
| 1. The rules agree with the agents' own lists | Yes for your folders. They are half of the list | Claude Code's five newest lists and Codex's newest one hold all 91 skills the rules call offered, and none of the 89 others. But Claude Code's list has 179 names and Codex's 124. The rest come from plugins, from projects, or are built in, and the prototype does not show them |
| 2. A look at the real home takes under 100 ms | **Yes** | 8 ms, the middle of 11 runs, with starting the program. The first run took 79 ms |
| 3. `set <skill> ask` survives a power cut | Half | The method is proven for moving folders: after each of 1,248 simulated crashes the skill was wholly on or wholly off. `set ask` is not built, because there is no edit yet that sets a key |
| 4. `apply` puts a lost setting back | Not built | |
| 5. Uses match a direct search | **Yes** for what it counts | All 41 numbers equal my own count of the same logs, made by a separate script. See below for what it leaves out |

## Where the old product comes back

1. **Off is a folder that moves.** `plan.blood` moves the skill to `~/.agents/skills-parked`, and `facts.blood` has a
   `parked` field. The installer puts the folder back on its next run. The design has dropped this.
2. **The answer is worked out, not looked up.** The prototype sums 25,214 characters of names and descriptions for
   Claude Code. The list Claude Code really gave its model has 63,474, and half of that comes from plugins. This is
   Skill Studio's most expensive habit, in a small form.
3. **Sub-agents count as sessions of their own**, "like Skill Studio does". The design counts one session once:
   `emil-ui-review` was used in 23 sessions, not 30.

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
4. **Count all uses.** Three things are missing:
   - Skills read as a file. `testing` was typed or called in 29 sessions, and read as a file in 39 more. 26 shared
     skills that it lists as "not used" were read this way.
   - 178 of 522 logs. They belong to agents started by a workflow and lie two folders deeper. The answer does not say
     that it left them out.
   - A check that a typed name is a skill. `/usage`, `/compact` and `/context` are listed as if they were.
5. **Bring the table of agents up to date.** It uses facts of 1 October. Since then: OpenCode names a skill by its
   folder and accepts one without a name, pi has a setting that turns a skill off, and Codex keeps both skills when two
   have one name.

## Rare cases, left alone

- When one side of a swap is empty, the program renames. If another program creates that same path in the same instant,
  its file could be replaced.
- A file that cannot be read is left out when a folder is compared. Two copies could then be called the same.
- Logs are mapped into memory. If an agent shortened a log while it is being read, the program would stop.

None of these can lose a skill by itself, because nothing is deleted.

## How it was checked

I read all of `core/`. I ran a copy of the built program on the real home, only for the commands that read. I ran its
own tests and its flow check on a copy: 3 of 3 tests pass, and so does the flow. The two scripts I compared it with
read the agents' lists and the session logs in their own way. I changed nothing in the prototype's folder.
