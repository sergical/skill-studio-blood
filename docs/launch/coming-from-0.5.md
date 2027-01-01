<!-- Draft. Goes to docs/ in sergical/skill-studio with the first release of this app. -->

# Coming from Skill Studio 0.5

Version 0.6 is a new app. Your skills stay where they are, and it reads the history of the old one.

- **Parking is gone.** A skill that is off now stays in its folder, and each agent is told not to load it. Version 0.5.7 asks about your parked skills before you move to 0.6.
- **Changes from 0.5** show in `skill-studio history`. Removals, updates, repairs and mode changes for your whole Mac can still be undone when nothing touched those files since. For others it says why not.
- **The app needs macOS 15.** On macOS 13 and 14, 0.5.7 goes on working.
- **Agents that are connected** go on working: the server is still `npx -y skill-studio@latest mcp`. Its tools have new names, which agents see by themselves. Change any prompt of yours that names an old tool.

An old command tells you the new one, where there is one:

| 0.5 | 0.6 |
|---|---|
| `status`, `doctor`, `diagnose` | `look`, or `skill-studio` alone |
| `scan`, `library` | `list` |
| `conflicts` | `look`, and `show NAME --diff` |
| `links` | `show NAME` |
| `usage`, `sessions` | `uses` |
| `listing` | `limit AGENT` |
| `park`, `unpark` | `set NAME off`, `set NAME auto` |
| `turn-off`, `turn-on` | `set NAME off --agent AGENT`, `set NAME auto --agent AGENT` |
| `invocation` | `show NAME`, and `set NAME auto` or `set NAME ask` |
| `fork` | `own NAME` |
| `pack` | `sources`, and the name of a source in `add`, `update` and `remove` |
| `events`, `restore` | `history`, `undo ID` |
| `recovery` | `history`, and `undo ID` or `undo ID --let-go` |
| `eval DRAFT --prepare FOLDER` | `eval ./DRAFT FOLDER` |
| `add`, `update`, `outdated`, `remove`, `fix`, `undo`, `mcp` | the same names |
| `review`, `extras`, `served-skills`, `telemetry`, `feedback`, `report-problem` | gone |

`--json` answers have another form: see [json.md](json.md).
