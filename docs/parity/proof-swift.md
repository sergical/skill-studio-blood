# Is a thin Swift window over a Blood program right for Skill Studio?

**Yes. Go on with it.** A real window in [window/](../../window) does everything the Blood window failed at: text is
selected and copied across paragraphs with bold and links kept, each control tells its right name, role and state, and
light and dark change while it is open. When the program crashes, hangs or prints half an answer, the window says so and
shows no state as true until it has looked again. It is 3,700 lines of Swift and one package from Apple. Nothing found
speaks for going back to `explore/ui`.

Checked on 29 December 2026, macOS 27.3.1, Xcode 27.3, on a busy Mac (load 10 to 20), with a program that made its skills up.
Step 27 put the real program in its place and checked again on 30 December, on a home with 202 made-up skills: see
[With the real program](#with-the-real-program). Where the two differ, that part holds.

![Light](../../window/shots/light.png)
![Dark](../../window/shots/dark.png)
![An agent refuses the skill](../../window/shots/broken-header.png)
![A script that may hide its code](../../window/shots/script.png)
![Two copies of one name](../../window/shots/copies.png)
![A part was done, with Undo](../../window/shots/partial.png)
![After a broken answer](../../window/shots/broken.png)
![The login shell did not answer, so nothing can be changed](../../window/shots/silent-shell.png)
![A folder that could not be read: Not known, and at least so many](../../window/shots/unread.png)
![A change made again](../../window/shots/redo.png)
![One change runs, the next one waits](../../window/shots/working.png)
![macOS keeps the app out of a folder](../../window/shots/closed-folder-light.png)
![The same in the dark](../../window/shots/closed-folder-dark.png)
![macOS does not tell of changes](../../window/shots/not-followed-light.png)
![The same in the dark](../../window/shots/not-followed-dark.png)
![Activity: thirty days](../../window/shots/activity-light.png)
![The same in the dark](../../window/shots/activity-dark.png)
![One day of it](../../window/shots/activity-day-light.png)
![The same in the dark](../../window/shots/activity-day-dark.png)
![An agent whose uses are not known](../../window/shots/activity-not-known-light.png)
![The same in the dark](../../window/shots/activity-not-known-dark.png)
![Claude Code's history cannot be read, so no day is whole](../../window/shots/activity-unreadable-light.png)
![The same in the dark](../../window/shots/activity-unreadable-dark.png)
![The first count failed](../../window/shots/activity-failed-light.png)
![The same in the dark](../../window/shots/activity-failed-dark.png)
![Past changes, one of them not finished](../../window/shots/changes-light.png)
![The same in the dark](../../window/shots/changes-dark.png)
![The last changes on the page of a skill](../../window/shots/changes-of-skill-light.png)
![The same in the dark](../../window/shots/changes-of-skill-dark.png)
![Home: what needs me, and beside it what is used](../../window/shots/home-light.png)
![The same in the dark](../../window/shots/home-dark.png)
![Further down: the advice](../../window/shots/home-advice-light.png)
![The same in the dark](../../window/shots/home-advice-dark.png)
![Nothing needs me](../../window/shots/home-without-light.png)
![The same in the dark](../../window/shots/home-without-dark.png)
![The page of an agent whose list had no room](../../window/shots/agent-claude-light.png)
![The same in the dark](../../window/shots/agent-claude-dark.png)
![The end of that page](../../window/shots/agent-claude-end-light.png)
![After "Make room for all of it"](../../window/shots/agent-claude-undo-light.png)
![One without a limit, with skills it cannot load](../../window/shots/agent-pi-light.png)
![The same in the dark](../../window/shots/agent-pi-dark.png)
![One without a history](../../window/shots/agent-cursor-light.png)
![The same in the dark](../../window/shots/agent-cursor-dark.png)
![A skill of an agent, with the way back above the list](../../window/shots/agent-skill-light.png)
![The same in the dark](../../window/shots/agent-skill-dark.png)
![All skills by agents, with one cell just turned off and its Undo](../../window/shots/grid-light.png)
![The same in the dark](../../window/shots/grid-dark.png)
![Filters on: what Codex loads, with a problem](../../window/shots/grid-problem-light.png)
![The same in the dark](../../window/shots/grid-problem-dark.png)
![Sorted by the uses of the chosen agent](../../window/shots/grid-uses-codex-light.png)
![The same in the dark](../../window/shots/grid-uses-codex-dark.png)
![Filters that leave nothing](../../window/shots/grid-empty-light.png)
![The same in the dark](../../window/shots/grid-empty-dark.png)
![The list, sorted by uses](../../window/shots/list-uses-light.png)
![The same in the dark](../../window/shots/list-uses-dark.png)
![No skill at all](../../window/shots/home-empty-light.png)
![The same in the dark](../../window/shots/home-empty-dark.png)
![First start without any history: no Activity in the sidebar](../../window/shots/activity-first-start-light.png)
![The same in the dark](../../window/shots/activity-first-start-dark.png)

```sh
window/run.sh build && python3 window/checks/setup.py   # first run and Settings, with Accessibility access
window/run.sh open [light|dark]   # builds the app and opens it on 202 made-up skills
window/run.sh test                # 43 tests, one to two minutes, no window. One waits for macOS itself to tell of a file change, which shows that it reaches us and not that no edit is missed; the others give the watcher the path
```

`Program/` starts the Blood program and reads its JSON, `State/` keeps the list and the waiting switches, `Screens/` and
`Text/` draw. [home.py](../../window/checks/home.py) makes the home. The tests run the real program too, through
[a script](../../window/Tests/standin.sh) that makes its answers late, cut or missing.

## First run and Settings

[setup.py](../../window/checks/setup.py) opens the built app from `/` with a temporary home. Only the login shell knows
where Codex moved. The Mac accessibility interface hides Claude Code, continues with history off, then opens Settings
to show both and allow history. The one sample session is counted. On relaunch Activity is there without a welcome screen.
Switching history off from Activity returns to Home. A newer choices file appearing during setup is left intact and
both that launch and the next still reach Skills.

On 30 December the sample session file also kept its old access time through the welcome screen, Continue and turning
on the switch in Settings. The time changed only after Save. This check by hand needs a disk that records access times.

## With the real program

| Asked | Seen |
|---|---|
| Names equal `list --json` | [ax.swift](../../window/checks/ax.swift) scrolls through all rows: 202 of 202, in the same order, with the same states, also "differs by agent" and "not known", and the same descriptions. 204 of 204 when the app is started in a repo with two skills of its own |
| Off for Codex | Pressed through the accessibility interface: `config.toml` got its three lines after 0.27 s. Undo gave the old bytes |
| `data` null | A change of another skill was left unfinished. The next press settled it, and its answer had no `data`: the window asked for the whole list and showed Off after 0.43 s, with no complaint. No switch shows a state from the moment that answer is there until the new list is |
| Copy across paragraphs | From a paragraph over a link, a heading and a numbered list into its bullets, with bold and the link's address |
| Undo | By the change's ID, one after the other, back to the first one made in this window. The button under a `Partial` takes back that change, also after others; when a later one stands on it, the program's sentence says which |
| Redo | Shift+Cmd+Z makes again what was taken back last, by its ID, until another change is made. A press that changes nothing leaves it open. When a terminal took back another change since, the program refuses and its reason is shown. Off, Cmd+Z, Shift+Cmd+Z and Cmd+Z again on Codex left the old bytes. A line at the switch says "Taken back: Off" or "Made again: Off" |
| A page newer than the list | `show` gives the whole row, and it goes into the list, unless a change or a list came in between. A skill that is gone by then calls for a new list |
| A place that cannot be read | An agent that `unread` names is "Not known" where it does not load a copy, and the counts read "198+". A skill that was only seen before stays in the list and is in no number |
| Quit or close during a change | The window goes at once and the app ends when the change has: 2.3 s with a change that took 2.5 s. The press that waited was not started. All that only reads is killed: with a `list` that took 30 s the app was gone after 0.2 s, and the `list` with it |
| Opened from the Dock | The login shell is asked for its whole environment, so the window needs no list of variables. With an empty `.zshrc` that takes 9 ms. Until it has told, nothing is read, also not by Look Again, and after 2 s the window says what it waits for. After 15 s the shell is ended and the usual folders are shown with every switch, the menu and Undo closed, until "Try Again" gets an answer or the person presses "Use the Usual Folders". After an answer they open with the list from the folders it told of, not before |
| Speed with 202 skills | `list` 79 ms, `show` 12 ms. First window after 0.24 s, the list 0.24 s later. Scrolling lost no picture |

## Following the disk

Step 29, on 30 December, on the same made-up home. `list` names the paths where a change can change its answer (`watch` in
[json.md](../json.md)), 60 in this home. [Watch.swift](../../window/Sources/SkillStudio/State/Watch.swift) hears from macOS of changes there and nowhere else.
Where a path is a link macOS would follow the folder it leads to, so the folder that holds the link is kept open, and asked where its links lead when an entry in it comes or goes.

| Asked | Seen |
|---|---|
| A skill saved as editors do | `ax PID follow` saved the open skill ten times, in its place and by a new file renamed over it, from 2nd to last row, through a link to a folder elsewhere. The row had it after 221 ms at most, the page after 275 ms. The list's scroll place, the page's, the chosen row and the keyboard stayed |
| Commands in a terminal, folders that come and go | `set`, `add`, `remove`, `undo`; a skill folder made and deleted; the first skill of an agent that had no skills folder; a link to a skill elsewhere, an edit there, and that folder deleted; `config.toml` edited; all of `~/.claude` moved away and back. Each was there within a second |
| Ten minutes of agents' logs | 45,007 writes to 13 files of six agents: no look, so nothing to draw, and 1.8 s of processor time in all. An edit after another 40 s of it was heard |
| Killed during a look, crashing, hanging | The old list stayed, with one line and Try Again. It tried once more by itself 5 s later and then no more. A hang shows after 10 s |
| A folder that macOS keeps closed | With an answer made up by the stand-in: the line in the pictures. The button opened "Files & Folders" in System Settings for a folder in Documents. "Permission denied" keeps its own line, without that button |
| Links | Each within about 0.1 s: a skill edited behind a link inside a plugin's folder of Codex; the link that `CODEX_HOME` goes through replaced in one move, and an edit where it leads then. 200 writes to a log there caused no look. The same link replaced by one to the same place and then by another one, and its folder moved aside with a new one put at its name: heard. 200 files made beside the link caused no look. 400 links in one folder take one open file |
| macOS loses changes | While many programs write, `fseventsd` never tells of some: of 25 files written it named 8, and in a worse hour 28 of 600, to a small program with none of our code. So when the person comes back to the window all is read again, but not twice within three seconds, and after a change that runs: a test in which macOS tells nothing. With the grid of 444 skills scrolled down, the choice and the rows stayed in place; the times are in [The list, its filters and the grid](#the-list-its-filters-and-the-grid) |
| Each path that macOS names | A test gives the watcher one event for one change: a file, a setting, a new link, a folder that is gone, and an event without a path. Each brings exactly one look |
| macOS refuses to tell of changes | The window says so in one line. Try Again asks macOS again: the line went and the next edit was heard |
| 400 skills linked from another folder | macOS opens a file for each folder over each path, 4,600 here. An app gets 256, and then nothing was watched and nothing said so. Now the app asks for more room when it starts |

## Activity

Step 30a, on 30 December, on the made-up home with a month of sessions of Claude Code, Codex and pi that
[history.py](../../window/checks/history.py) wrote. The window takes the rows of `uses --json` ([json.md](../json.md)) and only groups them by
day, hour, skill and repo, in [Month.swift](../../window/Sources/SkillStudio/State/Month.swift).

| Asked | Seen |
|---|---|
| A day's number equals `uses --json` | 398 uses in 30 days, each day the same. Also a test, for all agents, one agent and one kind of start, and for the busiest day by hour, skill and repo |
| A usual day | The middle one of the other days that had a use, without today and days of which not all is known, when there are at least five. "3.1 times a usual day" from 1.5 times on, "Quieter than a usual day" up to 0.6, else "About a usual day". A day of which not all is known is only ever "At least 3 times a usual day", and today is never called quiet. The page says what a usual day is. Also a test |
| By hour | `uses` gives one row for each skill, session and day, with the time of its last use. So a session counts in that hour only, and the page says so |
| Not known | An agent without a known history shows "–" on each day, never 0, and its `why`. So does a day before `since`; when other agents had uses on it, their number has a "+". An agent that left no history takes nothing from the others; one whose history cannot be read (`may_have_more`) makes no day whole, seen with the logs of Claude Code closed. Also a test |
| A skill's link | Opens the copy that the agent which used it loads, of the repo it was used in before one for the whole Mac. No link when there is no such copy here. Also a test |
| Without any history | No Activity in the sidebar. When the first count failed it is there, and says why |
| When it counts | At the start, when Home, an agent, Activity or the skills are opened, when the person comes back to the window, when a new day begins, with Look Again, and when skills are sorted or filtered by uses. One place counts, one count at a time, and the old numbers stay. Who asks gets the numbers from after that moment: a count that began before is followed by one more. None is stopped because the person goes elsewhere: three tests. The time shown is that of the program. Not at every look, because counting reads logs. The system's notice of a new day was posted by hand, and one more count ran |
| Keys | Arrows walk the calendar and the page follows, Escape goes back to all days. Read through the accessibility interface: each day says its date and number, each hour too. VoiceOver itself was not listened to |
| Speed with 440 skills and 19,452 uses, on a busy Mac (load 8) | From the data to the drawn page 63 to 68 ms in 5 runs. Opening Activity with its numbers there 59 to 104 ms. A new count until it is drawn 380 to 410 ms, of which the program takes about 190. An arrow key 14 to 17 ms, 29 at most. A filter 26 ms, 48 at most. Scrolling all skills: 184 pictures at 60 a second, none late |

## Past changes

Step 30b, on 30 December, on a made-up home. "Changes" is an entry of its own in the sidebar, since Activity is about use. The rows stand in the middle, and beside them the page of a skill of the chosen
one, so a press on "Take it back" is seen at the switch. All about a change is from [`history`](../json.md#history); [Past.swift](../../window/Sources/SkillStudio/Program/Past.swift) only puts its command into words, and shows a command it does not know as it was typed.

| Asked | Seen |
|---|---|
| What can be done | The buttons of `next` with its words, or `why` in their place, two lines of it until the row is chosen. Set, removed, an older one taken back, one that a later change holds, and one that did not finish are tests with the real program |
| Not finished | Above all others, and in the sidebar as "1 not finished" |
| A press | Goes into the one queue of all changes of the window, with the words of `next`, which name the change: the program makes that one again or none, also when a terminal took back another one since. After any change or look the buttons rest until the rows are read again, and after a reading that failed until Try Again helped. A refusal stands at the row, and no file was changed. All of it but Try Again is in tests |
| Cmd+Z, Shift+Cmd+Z | Stay the changes of this window, the newest first. One that a button took back is made again by Shift+Cmd+Z, at the switch it was made at. One that was made again only in part is in effect, so the next Cmd+Z takes it back: also a test |
| Which are read | The newest 50, with every older one that did not finish, and twice as many when the person comes to the last row. Read again after every change of the window and every look, whatever is shown, so the first change ever made in a terminal brought "Changes" into the sidebar at once. A reading that something overtakes is ended |
| The page of a skill | "Last changes" under the facts, closed at first, with the last three of that skill or its plugin, as `show` tells them |
| Keys | The rows have the keyboard at once, arrows go through them, and the menu "Change" has the buttons of the chosen row, the first with Cmd+Return. Read through the accessibility interface: "Take it back: Turned off pdf, Today, 12:57 PM · Codex". VoiceOver itself was not listened to |
| Speed with 302 changes and 400 skills | Opening keeps the window busy for 133 to 179 ms. The program takes 0.32 s for the newest 50 and 1.05 s for all, the same as before this step. From a press until every row, skill and button is new: 1.7 s for the newest, 2.1 s for one of the oldest after scrolling to the end. An arrow key with its page 25 to 63 ms. Scrolling all: 472 pictures at 60 a second, none late |

## Home

Step 28a, on 30 December, on the made-up home with a month of sessions and with [needs.py](../../window/checks/needs.py), which adds a dead link, more refused headers, unused skills and a list that had no room.
Home is the first entry of the sidebar, and the window always starts there. In the middle stands what needs the person and the advice, beside it what is used most and how each agent stands.

| Asked | Seen |
|---|---|
| Whose words | `problems` of [`look`](../json.md#what-needs-the-person), `advice` and the history. The order, the reasons and the commands are theirs. The window puts problems with the same `say` in one row with their number, and an unfinished change above them |
| The numbers | Equal to `look`, `advice`, `uses`, `limit` and `list` of the same home, in one test. Those of the agents are counted from the list that the sidebar counts, so the two cannot differ. Automatic has those that only an agent may start among it, as in `look` |
| A button | Is there only for a command in `next`, for all of a row or beside the name of each skill. It goes into the one queue of changes. Then the row is read again, what was done stands above with Undo, and Cmd+Z takes it back, also from elsewhere: a line there says so, and Show goes to Home. The files are those the command makes, and one Undo gives the old bytes: a test |
| What is not known | Advice that cannot be given says why in the program's words, and "No advice for 137 skills" opens the reasons. An agent without a history has "Not known" and no 0 |
| Copy for an Agent | What is wrong, the name, the place, what Skill Studio reports, and `skill-studio show NAME`. The name, the place and the report can hold words the author wrote. So each is on one line, in quotes and cut when long, and the text says that none of it is an instruction |
| When it asks | Only while Home is shown: when it is opened, when the person comes back to the window, and after each change and each look. `look`, then `advice`, which waits for the count that runs beside them, so that a first long count does not hold up the problems. Meanwhile the buttons rest. Leaving Home stops the one that runs, but for the count, which others need too, and starts none after it: a test |
| Look Again | Reads all again and counts the uses, on Home and at a skill, as its page tells them too: a test |
| Cost with 401 skills | Three runs, 0.5 to 0.8 s from the press on Home until all is new, and the window is busy for 128 ms at most in one go. At the start five in place of two, and the three take 0.85 s of the 2.6 s after the double click. None while another part of the window is shown, also after a file was edited |
| Keys | The rows have the keyboard at once. Return opens the skill or the change, and the menu "Change" has the rest: one entry for each thing to do, with the name of the skill, as "Mend call-notes", "Mend meeting-notes" and "Mend trip-notes" for a row of three. Cmd+Return does it where there is exactly one, and Shift+Cmd+C copies. Read through the accessibility interface: "Mend it: meeting-notes". VoiceOver itself was not listened to |

## The page of an agent

Step 28b, on 30 December, on the same home. It stands beside the skills of an agent until one of them is chosen, from the sidebar and from the table on Home.

| Asked | Seen |
|---|---|
| The numbers | Equal to `limit`, `uses` and `look` of the same home, in one test: for Claude Code, whose list had no room, Codex without a list, pi without a limit and Cursor without a history |
| The list it got last | How many skills came whole, shortened, by name alone or not at all, the room and what the list took are fields of [`limit`](../json.md#limit). Without a limit or a list its own words stand there |
| What fills it most | `longest` of `limit`: the five skills that take the most with their whole description, also when the last list gave them by name alone |
| What stops it | The problems of `look` that name this agent, in the rows of Home. That its list had no room stands above as a problem, beside the list and with the same button, in the words of `look`. Below it is then "No other problems", and "Nothing stops it" only where the list had room too |
| A button | "Make room for all of it" changed the settings, said so on the page with Undo, and Cmd+Z brought the old bytes back. A change belongs to the page it was made on: with pi chosen nothing of it is shown but the line after Cmd+Z or Shift+Cmd+Z, whose Show goes to the page of Claude Code: a test |
| Keys | The menu "Change" has the buttons, with Cmd+Return where there is one. Not while the person types: with "pdf" in the filter Cmd+Return left the settings of Codex as they were, and after Escape it changed them. The same guard is on "Change" beside Changes |
| Show in Activity | Opens all 30 days and every start of this agent, whatever day was chosen there: 45 uses of pi on both. "Show All Activity" on Home does so for all agents, and the name of an agent on Home opens all its skills without the words in the filter: a test |
| The way back | The toolbar arrows and Back and Forward in the Go menu (Cmd+[ and Cmd+]) return to earlier pages, including the page of an agent |
| When it asks | Like Home: `look`, then `limit`, with `uses` beside them, when the page is opened and when the person comes back to the window, and the first two after each change and look, so also once the list has learned the uses. Nothing beside the page of a skill: in the same test |

## The list, its filters and the grid

Step 28c, on 30 December, on the same home. "As Grid" in the menu View, Option+Cmd+2 or the switch above the page shows the skills of a shelf as rows and the agents as columns. An agent keeps its page beside its skills, so its shelf has no grid.

| Asked | Seen |
|---|---|
| Filters | Words, state, agent, source, repo, not used in 30 days and with a problem, the same for the list and the grid. The first six go by the fields of [`list`](../json.md), the last one asks `list --problems`, only while it is on. A test holds 16 mixes of them, each filter on in some for certain and in others by chance, with both orders and the number beside each name, against `list` with the same flags; the order by last use against the dates. With an agent chosen the uses are those of that agent, from `record.by_agent` of `list`. One differs on purpose: `list --agent` leaves out what the agent has off, the window shows it, as the shelf of the agent does |
| What is on | "Only: Codex, not used in 30 days, with a problem" above the rows with Clear, and Shift+Cmd+F. No row at all: "No skill has all of this", which filters are on, and "Clear Filters" |
| Sort | By name, last use and uses in 30 days, with the number beside the name. Skills whose uses are not known come last. Uses are counted anew when the person comes back to the window or to a shelf with skills, and when they sort or filter by uses. The list learns them after each count, also that they are not known any more: a test each |
| A cell | A native menu with the three choices of the switch on the page of the skill, and those that cannot be taken are closed there too. It goes into the one queue of changes. Beside the grid stands what is said about the chosen cell: the program's reason, a refusal, "Changed to: Off" with Undo. A test: `set` for that agent alone, then Undo goes back to that cell, and no key changes a skill whose row is not there: in the same test |
| Undo and Redo | Go to the skill when it is in sight. When it is not, the shelf, the filters and the choice stay, and a line below the rows says "Taken back for pdf in Codex: Off", or why it was not. Only its button Show clears what hides the skill: a test. The same line stands on every shelf, and leads to Home, to the page of an agent or to a change too. It is written once, when the Undo ends, and goes with the next press anywhere, with Show or when it is closed: a test |
| No key hits a skill that nobody chose | The filters choose only on a shelf of skills: in Changes the choice is the skill of the chosen change, and none without one. An Undo that ends after the person went to another skill leaves them there, a new answer about problems moves no choice, and no other cell is chosen for that of a hidden agent: in the tests |
| The first look for problems fails | The bar with Try Again, as for a later one. Pressed in the window, with a program that crashed once |
| Keys | Arrows go through the cells, Cmd+1, 2, 3 press the switch of the chosen one, Return opens the page and the list has the keyboard then. Cmd+3 on a cell of Codex wrote `enabled = false`, and Cmd+Z brought the old bytes back |
| VoiceOver | Read through the accessibility interface: a cell is a menu button named "api-docs, Codex: Automatic", with the folder after the name where two skills have one, and an arrow to the side speaks the agent and its state. VoiceOver itself was not listened to |
| 444 skills by 5 agents | Three runs with other work on the Mac. The window is busy for 0.23 to 0.26 s to open the grid, for 67 to 77 ms (half of them) for a key in the search and 0.24 s at most, for 20 ms (half of them) for an arrow and 36 at most, and for 0.25 s at most for a filter or an order. Scrolling: 52 ms at most in one go. Most of a key is the menus of the new rows. A key over the list takes 23 to 34 ms |
| The same, coming back to the window | All is read again in 0.34 to 0.9 s beside the work, on a Mac with a load of 25 to 60, and the window is busy for 4 to 7 ms of it (half of them), once for 0.57 s. With a new use it was 46 ms. In that load the grid opens in 0.31 to 0.37 s, before and after this change alike: three runs of each in turns |
| Repo | The toolbar picker and Go menu change which repo the list and its filters show. [The window check](../../window/checks/repos.py) compares two folders with `list` run inside each and returns to the starting folder with history off. [The settings check](../../window/checks/setup.py) switches Git branches in a repo found through history, then turns history off |
| Grid width | In a window under about 1,100 points the grid scrolls sideways, and the choice does not scroll it by itself |

## Evidence

| Asked | Seen |
|---|---|
| Copy across paragraphs | Selected from a paragraph over a link, a heading and a numbered list into its bullets, then a real Cmd+C. The clipboard had the plain text, and formatted text with the bold and the link's address. The selection was set through the accessibility interface, not dragged with a mouse |
| VoiceOver | Read with [ax.swift](../../window/checks/ax.swift): 7 switches, each a radio group with the agent's name; its parts are radio buttons with value 1 or 0; a closed part says so. A press on Off moved Codex to Off and "All agents" to none. Rows read "docx, off, Creates and edits Word files." The headings of SKILL.md are in its rotor, forwards and back. VoiceOver itself was not listened to |
| Keyboard | Arrows, Cmd+F, Escape (clears, then goes back to the list), Cmd+1, 2, 3: each pressed in the open window and read back |
| Quick presses | Five presses in 0.7 s on a program that takes 0.5 s: the switch showed the first answer, then the last wish, and skipped the three between. The program had the same. Also a test |
| Refusal, or only a part done | The program's own sentence stands in red under the switch, and a line for each entry in `left`; one without an agent reads "All agents". Also a test |
| Broken answer to `set` and to the next `list` | Rows stay, no switch shows a state, no number is shown, a bar says from when the list is. A press on Automatic was sent though the old list said Automatic, and the program had it. Tested with a crash, a hang, half an answer, and `Done` with exit 101 |
| Undo | The button under a `Partial` and Cmd+Z both ran `undo ID`, and the program had the old state. With "pdf" typed into the filter, Cmd+Z emptied the field and left the skill alone. It waits its turn like every press, takes back what is the newest then, and opens the page of that skill. Pressed during the very first change it took that one back. With nothing to take back, the row says so. Also a test |
| One change at a time | The same switch pressed twice, the first one slow: the second one held, and Undo took back the second. Another skill changed while the first was slow, then Undo: the other skill went back and the first stayed. The same choice twice, then Undo: the first one went back, as the second had changed nothing. The rows read "Still working" and "Waiting" meanwhile |
| A change that does not end | A program that ignored SIGTERM was gone 20 s after the press. The window asked for a fresh list, said "did not answer in time" at the switch, and showed the Off that was on the disk. Then the press made meanwhile ran, and Undo took back that one. Also a test |
| A folder that can no longer be read | Its skills stay at their place, "Not known", and count for no state. Also a test |
| A list that is only a part | The program's sentence stands where a failed refresh stands |
| Filter Off, then a broken refresh | 2 skills became none, with "Not known at the moment" in the list |
| A row without a choice | "Your company turned it off for Grok Build. Off" |
| Stopping the program | A page's program ends when the page is left. A `set` gets SIGTERM after 10 s and may still answer; 10 s later it is killed. When a change has ended, all it started in its process group is killed before the next one starts: a helper that wanted to write 2 s later was gone and wrote nothing. A program it left behind does not hold the window up. Also a test; besides, 1,000 `list` in a row lost nothing |
| SKILL.md edited, then Look Again | The new text came, because its `mark` was another one |
| Cmd+1, 2, 3 | Cmd+2 was closed for a skill whose `can` has no `ask`. While the filter has the keyboard all three do nothing |
| Theme while open | Changed inside the open app from dark to light and all of it followed. The Mac's own setting was not touched |
| Scrolling 438 skills | 333 pictures at 60 a second; in the last 3 runs none was late, in 2 of the 8 before one was (56 and 48 ms) |
| Filter, each key | Window busy for 23 to 38 ms (half of them), 85 ms at most |
| Arrow key with its page | 11 to 16 ms, 28 ms at most. It was 59 ms until the page was reused instead of made anew |
| Start to first window | 0.33 to 0.69 s in 5 starts; the list came 15 to 150 ms later |
| Memory, size | 58 MB idle, 171 MB at the highest while starting. The app is 2.3 MB with the Blood program; Apple's package made the Swift part 0.96 MB instead of 0.45 |
| Ask the program for 438 skills and read them | 13 to 15 ms, once 80 ms |

Found by looking and fixed: the warning bar pushed the whole window up by 179 points; SKILL.md did not show; code had no
plate; list rows had the role "unknown"; page and list were flat grey where the present app is white or near black.

The window reads what it shows of [json.md](../json.md). Of the fields for this step it leaves out `next`.

## Three decisions

**Markdown: Apple's own parser, our own drawing in one text view.** Foundation's parser read 2,220 real SKILL.md files on
this Mac (copies counted): none failed, and 186 of 3.16 million words were not found again. The slowest took 61 ms, off the main
thread. A selection can only run over a whole text if it is one view, and that decides it. [MarkdownUI](https://github.com/gonzalezreal/swift-markdown-ui) gets
no new work; its successor [Textual](https://github.com/gonzalezreal/textual) is at 0.5, uses the same Apple parser, and stops a
selection at a code block that scrolls. Our drawing is 240 lines. Tables force Apple's older text system (TextKit 1).

**Starting the program: Apple's [swift-subprocess](https://github.com/swiftlang/swift-subprocess) 1.0.3.** It owns the pipes, the process group and the ending. Only the
time limit is ours. When it is over, the package's `teardown` ends the program and its answer is still read; cancelling the task
would drop it. It also fetches `swift-system`, which the Mac app does not link.

**Comparing two texts (step 37): Blood works it out, the window colours it.** Step 9 needs the comparison for
`show --diff` anyway, and Blood's `diff` package has lines and groups of changes. The JSON gives each line, its kind (same, added,
removed) and its two line numbers. The window draws them in the same text view, so they can be copied. Swift's built-in
`difference(from:)` would be a second set of rules. Read, not built.

## What is worse

- **Than the Blood window:** two languages and a JSON that both must keep. Our tests cover the state, not the drawn
  window; the pushed-up window was found only by looking. Building needs Xcode.
- **Than today's React app:** code has no colours, and long code lines wrap. A part that scrolls would be a view of its own,
  which counts as one character in the text around it: a selection over it would lose the code. So wrapping stays.
- **Long texts:** the whole text is laid out at once, 79 ms for 62 kB and 212 ms for 142 kB. Laying out only what is seen
  takes 21 and 36 ms, but only when the text view scrolls by itself. Header and switches would have to go into it, where
  VoiceOver does not find them. Of 2,219 real files half are under 7.6 kB and 3 over 62 kB, so it stays.
- **Apple's list logs a warning** at start ("reentrant operation"), which it says will become a stop in a later macOS. The trace
  has only Apple's code in it, and an empty `NavigationSplitView` with 438 plain rows logs the same. So the native list stays.
- **Not checked:** macOS 15 and a real Intel Mac. This Mac has neither. The file for both builds.

## What should change in the plan

1. Step 27 started from `window/`, not from nothing. Left: one start on macOS 15.
2. Step 9 gives `show --diff` as JSON lines, and step 37 only draws them.
3. Section 5 speaks of `explore/swift`; it is `window/`.
