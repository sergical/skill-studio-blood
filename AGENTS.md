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
4. Merge it into `beta`, and run the checks there again.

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
