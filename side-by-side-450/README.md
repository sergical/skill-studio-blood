# The rewrite as it is, on a home with 450 skills

Pictures of the window and answers of the command and the MCP server, to lay beside those of today's Skill Studio. They show `beta` at commit
[`815aaa7`](https://github.com/sergical/skill-studio-blood/commit/815aaa7278255a937d36596dc9c8540d40e7b20b) on 2 January 2027. Nothing was mended or drawn again for them.
Everything in the home is made up: skills, repos, sources, sessions. The real program added, set, updated and counted in it.

## What is here

- `pictures/900x600`, `1200x800` and `1600x1000`: 16 screens each, dark, as lossless WebP at twice the size. The smallest window the app allows is 860×480.
  `skills` is the list, which opens the first skill by itself. The pages are `skill-healthy`, `skill-broken` and `skill-two-copies`. `filter-*` are the three rows below "How agents may use it".
- `pictures/loading-1200x800`: the first seconds after the start, when uses were never counted. The name says how long after the start, by this Mac's clock.
- `answers/01` to `19`: the text output, with the command as the first line. They ran in this order on one home, so each sees what those before it did.
- `answers/mcp-tools.md`: the 26 tools as an agent receives them, and the whole answers as JSON.
- `home.py`, `pictures.py`, `loading.py`, `answers.py`, `size.swift`: how it was made, to make it again.

## The shape

| | Asked for | Here |
|---|---|---|
| Skills | 450 | 450 names. The program counts copies and says 517 |
| Read by each agent | about 440 | Claude Code 450, Codex 444, OpenCode 448, pi 438, Grok Build 448 |
| Broken, no description | 4 | 4. Codex and pi refuse them, the other three load them |
| Warnings | about 80 | 77 in the window and the JSON, the 4 broken ones among them: 60 skills whose copies differ, 6 more that pi cannot read, 3 dead links, 2 with a script that may hide code, 1 that Grok Build leaves out, and Claude Code's full list |
| Newer version at the source | about 45 | 45, from four git repos |
| More than one copy | 67 | 67 |
| Repos with skills of their own | about 90 | 90, with one skill each |
| Not used in 30 days | about 270 | 270 |
| Sessions | a few hundred a day | 7,349 in 30 days, about 300 on a weekday and 90 on a day of the weekend. 85 of 100 are in 135 worktrees of three repos, one in ten used a skill |

## What is otherwise, or could not be made

- The window was behind others, so its three buttons and its title are grey. Nothing else depends on that.
- The sources look like GitHub repos, and git was led to copies on the same Mac. So "look for newer versions" was faster here than over a network.
- 356 skills are made by hand and 160 come from git. Other shares give other pages in Sources.
- `add` takes the folder of one skill on this Mac, not a whole git repo there: answer 15 is the refusal, 16 the way that works. A whole repo works by its address.
- Uses of OpenCode and Grok Build are not known: no history was made for them.
- All changes are from the same minute, as the home was made at once.
- Not pictured: Settings, a repo's own view, and the confirmations before a change.

## Seen on the way, and left as it is

- The command counts what needs you in another way than the window: 84 lines in answer 02, and 77 in the window and the JSON.
- Answer 02 gives the time of the last count in UTC and says it is this Mac's, five hours from the time in answer 03.
- The window and `list` say 517 skills where a person has 450, because each copy counts.

## How long it took, on an M3 Pro

The list shows about 1 second after the start and Home is whole after about 3. Commands that only read answer within half a second, a switch in 1.6 s, `update` of one skill in 1.9 s,
`update --all` of the 44 others in 10.7 s, and its undo in 2.2 s.
