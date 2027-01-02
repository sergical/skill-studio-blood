<!-- Draft. Takes the place of README.md in sergical/skill-studio with the first release of this app. -->

# Skill Studio

See every skill your coding agents can load, which ones you use, and switch any of them on, off or "only when I ask". For Claude Code, Codex, OpenCode, pi and Grok Build. Every change can be taken back.

A Mac app, a command and an MCP server. All three give the same answers.

[Website](https://useskillstudio.com) · [Docs](https://useskillstudio.com/docs/) · [Download for Mac](https://github.com/sergical/skill-studio/releases/latest/download/Skill-Studio.dmg) · [Coming from 0.5?](docs/coming-from-0.5.md)

## Install

**App:** download [Skill-Studio.dmg](https://github.com/sergical/skill-studio/releases/latest/download/Skill-Studio.dmg). One file for Apple silicon and Intel, macOS 15 or later. It updates itself when you say so.

**Command:**

```sh
npx skill-studio          # once
npm install -g skill-studio
```

**For your agent:** `skill-studio agents connect` adds the MCP server to every agent on your Mac. `skill-studio skill` installs a short skill that teaches them the commands instead.

## What it does

```sh
skill-studio                        # what each agent sees here, and what needs you
skill-studio list --not-used        # skills without a use in 30 days
skill-studio show pdf               # one skill: who has it, why, its uses, its source
skill-studio set pdf ask            # agents start it only when you ask for it
skill-studio set pdf off --agent codex
skill-studio undo
```

- **Three switches.** `auto` lets agents start a skill by themselves, `ask` only when you ask, `off` not at all. No folder moves. Your choice is kept in `~/.agents/wants.toml`, and `skill-studio apply` puts it back after any install.
- **Uses.** How often each skill was typed, called or read, from the logs your agents keep on this Mac. `advice` lists the skills that no agent starts by itself.
- **Repairs.** `fix` mends the header of a skill that an agent refuses, with the smallest change that makes it load.
- **Install and update** from any git repo, and search [skills.sh](https://skills.sh). `update` keeps your own edits and merges what is new.
- **Undo and redo** for every change to a skill, by name or ID. `history` lists them.
- **Share.** `show` prints a line that installs the same files for a teammate, and `export` copies skills into a folder.
- **Test.** `eval` prepares a comparison of Claude Code with and without a skill, and tells how many paid runs it takes before you start any.

`skill-studio help` has every command. Each takes `--json`, and each that changes something takes `--preview`.

## What goes online

Nothing about you or your skills: no account, no tracking. The app asks GitHub for new versions. `find` sends your search words to our server, which asks skills.sh. `add`, `update`, `outdated` and `apply --here` ask the git servers your skills come from.

Crash reports are off until you switch them on in the app's Settings. One holds the place in our code where it stopped, the versions of Skill Studio and macOS, and the kind of chip. No message, path or skill name is in it. It goes to Sentry.

## License

[MIT](LICENSE)
