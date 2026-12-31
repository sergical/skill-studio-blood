# Skill Studio in Blood

The rewrite of [Skill Studio](https://github.com/sergical/skill-studio) in the Blood language: a command-line program with all
the rules, and a thin Mac window in Swift that shows its JSON.

## The goal

Sergiy asked on 29 December 2026 to work through the whole of [the build order](docs/parity/plan.md): review with Codex's
astra model, one thread for each part, everything checked end to end, "use best practices and build what is best, not a
hacky workaround". The aim is all that the Rust app does today. Nothing is left out unless the plan names it.

Skill Studio has no users yet, so commands, files and formats may still change.

## Rules that do not change

- **Turning a skill off moves no folder.** Moving made undo expensive, and installers put the folders back. Sergiy agreed to
  drop it on three conditions: the skill is sure to turn off, the change is tracked, and it can be taken back. Use each
  agent's own setting, by name. How: "Off goes by name" in [architecture.md](docs/architecture.md).
- **One command with options and short names for them**, not a command for each kind of off.
- Every rule about skills is in Blood. The window only shows [the JSON](docs/json.md) and starts commands.

## How a step is run

1. One step of the plan is one branch and worktree from `beta`, and one thread that builds it. Link `.toolchain` in a new worktree
   to the one in `beta`'s.
2. Start threads with T3 Code's `delegate_task`. They come back after T3 Code restarts; a Workflow run did not.
3. Astra reviews it until nothing is left that must or should be fixed, at most three rounds.
4. Merge it into `beta`, and run the whole check once on the merged result before `beta` is pushed: see below.

## Which checks, and when

`checks/flow.sh` ends with `checks/cuts.py`, which stops every writing command at every call that changes the disk. That part
guards people's files and Undo, and it is nearly all of the time: the rest takes about a minute, the whole took 85 and 132
minutes on 30 December, and more when two ran at once. So it runs whole once for each push to `beta`, and in part before that.

- **Who builds a step** runs the package tests, the step's own file in `checks/`, and
  `CUTS_ONLY="fix update" sh checks/flow.sh PROGRAM` with the commands the step changed. `CUTS_ONLY=list` names the words;
  `undo` and `redo` are words too. A step that changes nothing that writes runs `CUTS_ONLY=none`.
- **A command that writes and has no word**, as `limit`: when it writes by the same change as another command, run that
  command's word, usually `set`. When it writes in a way of its own, the step adds a case to `CASES` in `cuts.py`.
- **Shared code**, which more than one writing command uses, such as `core/change` (the record and Undo) and `core/disk`
  (the writes): name every command that uses it. When that is all of them, the builder runs the whole check, once, on the
  step's last commit.
- **Who reviews** reads the diff and the builder's output, and runs no whole check. One case, to show a finding, is fine.
- **Who merges** runs `sh checks/flow.sh PROGRAM` with no `CUTS_ONLY` once on the merged result, with the other checks, and
  only then pushes `beta`. Steps merged together need one run, not one each. A whole run counts for the files it ran on:
  when `git rev-parse HEAD^{tree}` is the same as then, it is not run again. A commit that changes only `docs/` or `window/`
  needs none.
- Never two of them at a time on one Mac. On a busy Mac, `CUTS_WORKERS=3`.
- A whole run takes hours, so give it `CUTS_KEEP=FILE`, a file outside the checkout. When the run is cut off, the same command with the
  same file runs only the cases that had not passed. It holds for the very same program, `cuts.py` and built library: after any
  change to them every case runs again. Build the program once and keep it: a new build is another program.
- A part says "A part, not the whole check" at its end and prints one `ok` line less. Never report it as the whole.

## Take care

- This repo is public: https://github.com/sergical/skill-studio-blood. Push your branch each time you commit, with no secret, no name of the owner's skills or repos and no path of their home in a commit. **Ask Sergiy before** a release, before any code goes into sergical/skill-studio, and before a run that costs more than
  about a dollar.
- Whatever writes runs in a temporary home. Reading the real home is fine, except OpenCode's database
  (`~/.local/share/opencode`): work on a copy, because opening it already touches its files.
- No skill names, paths or texts from the owner's Mac in files, pictures or commits.
- `. ./env.sh` first, then `blood check`, `lint`, `test` or `build`. One build at a time for each agent.

## Research

Reports, timing scripts and the proof with real agents are in `~/.t3/projects/skill-studio-blood/research/`, which has its own
README. They are not in git, because they hold details of the owner's Mac.
