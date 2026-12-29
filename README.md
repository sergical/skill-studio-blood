<img src="assets/icon.svg" width="64" height="64" alt="">

# Skill Studio, rewritten in Blood

**This is unfinished. To use Skill Studio today, get it from [sergical/skill-studio](https://github.com/sergical/skill-studio).**

Skill Studio shows every skill your coding agents can load, and turns one on, off or "only when I ask" for all of them or for one. This repo is a rewrite of it in the Blood language, with a window in Swift. When it can do all that today's app does, it replaces that app there. There are no releases here.

- [docs/parity/plan.md](docs/parity/plan.md): the steps, and which are finished
- [docs/architecture.md](docs/architecture.md): how it is built, and why
- [docs/json.md](docs/json.md): what the commands answer with `--json`

The work is on the branch `beta`. To build the command, source `env.sh` in a shell that has the toolchain in `.toolchain/`, then run `blood build app.main -o out/skill-studio --release`.

MIT license.
