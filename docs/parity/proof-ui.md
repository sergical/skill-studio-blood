# Can Blood draw the Skill Studio window?

Yes, for the main job. A real Mac window with the sidebar, the skill list, the detail pane and the
Automatic / Only when I ask / Off switch works on the real skills of this Mac, in 573 lines of Blood
plus 69 lines of tests. It starts in about a third of a second.

It is not ready to replace the shipped app. Text cannot be selected, a paragraph cannot hold bold words
or a link, VoiceOver gets wrong states and roles, and there is no easy long-text editor.
**Pick for the app we ship: a thin Swift window over the Blood program**, as
[shell.md](shell.md) says. Look at this again when the first four gaps below are closed.

Checked on 28 December 2026 with Blood 0.0.26 on macOS 27.2. "Read" below means found in Blood's source or
issue list and not tried here.

![Dark](../../explore/ui/shots/dark.png)
![Light](../../explore/ui/shots/light.png)

The pictures are of the open window. The 24 skills in them are made up.

## What was built

[explore/ui](../../explore/ui) reads skills with the same `facts` and `view` packages as the command.
What you change in the window stays in its memory. It writes nothing.

```sh
./explore/ui/run.sh test    # 3 tests, no window
./explore/ui/run.sh open    # add --light or --dark to choose
```

It is not in `workspace.blood`, so nobody else's checks build it: `blood check` prints the same text with
and without the folder. `run.sh` works in a copy under `out/ui`, which git ignores.

| Seen working | How it was checked |
|---|---|
| Sidebar with counts, list, detail, both themes | Pictures of the open window, looked at |
| Switch for one agent or all | A press sent through the Mac's accessibility interface to the open window: Claude Code went to Off, the sidebar counts and the line that counts changes followed. Also a test |
| Filter field (Cmd+F, Escape), arrow keys | Tests without a window. Each of the 3 tests failed when the code it covers was broken on purpose |
| Cmd+1, 2, 3 for the three states; Cmd+Shift+T for the theme | Written, not pressed |
| `SKILL.md` as headings, text, bullets, tables and code | Pictures. The parser is Blood's `md`; drawing the blocks is our code |

Fixed after looking: chosen rows were far too bright, because see-through colours are mixed differently from a
browser; tables were missing; code had no background.

## Measured

The Mac was busy with other work (load 20 to 30), so times are on the slow side.

| | Result |
|---|---|
| Program start to first drawn window | 0.30 to 0.60 s in 4 starts, plus 7 to 114 ms for the Mac to start the program |
| Part of that spent reading 219 real skills | 48 ms; 263 ms the first time |
| Memory, 219 real skills, idle for 4 s | 68 and 83 MB; 194 MB at the highest while starting |
| Program size | 2.9 MB. The installed Rust app is 53 MB |
| Scrolling 300 rows, 600 steps, 3 runs | Half the steps took under 4.4 ms, 99 of 100 under 7.7 ms, the slowest 11.4 ms. Drawn off screen. A 60 Hz screen allows 16.7 ms, a 120 Hz screen 8.3 ms |
| Tests | 5.6 s; 18 s with the copy and first set-up |

The Rust app was not running and was not started, so there is no memory or start time to compare with.

## What the app needs

All linked issues were open on that day.

| Need | Blood 0.0.26 | Way round |
|---|---|---|
| **Select and copy shown text** | Missing ([#477](https://github.com/anomalyco/blood/issues/477)); no mouse selection in fields either ([#3124](https://github.com/anomalyco/blood/issues/3124)) | Copy buttons |
| **Bold, links, code words in a paragraph** | Missing ([#3273](https://github.com/anomalyco/blood/issues/3273)); no ready Markdown view ([#176](https://github.com/anomalyco/blood/issues/176)) | Plain words, as here; "Open in editor" |
| **VoiceOver** | Names, rows, chosen row and presses work. But every item says it can open and is closed, and the switch parts have no radio role ([#3000](https://github.com/anomalyco/blood/issues/3000)), both seen here. Rows out of view cannot be reached ([#8732](https://github.com/anomalyco/blood/issues/8732)) | Wait; a patch is attached to #3000 |
| **Edit a long text** | Editor exists, but not in the ready-made app loop ([#2249](https://github.com/anomalyco/blood/issues/2249)) | Own event loop, or open the person's editor |
| Code view, compare view | Data only: `syntax` for 13 languages, `diff`. No view (read) | Draw the lines ourselves |
| Own items in the menu bar | Only the standard menus ([#4132](https://github.com/anomalyco/blood/issues/4132)) | Keys and buttons in the window |
| Context menus | Drawn in the window (read); a Mac one is missing ([#8742](https://github.com/anomalyco/blood/issues/8742)) | Use the drawn one |
| Tooltips | In the kit (read); cut off inside scrolling areas ([#6876](https://github.com/anomalyco/blood/issues/6876)) | Avoid them there |
| Follow light and dark | Missing ([#2553](https://github.com/anomalyco/blood/issues/2553)) | Used here: ask `defaults` once at the start. A change while open is missed |
| Scroll bars | Missing ([#485](https://github.com/anomalyco/blood/issues/485)) | Used here: a few lines of ours draw one. It cannot be dragged |
| Several windows | Yes (read) | |
| Links and images | Opens links in the browser; shows PNG and SVG (read) | |
| Drop a folder on the window | Missing ([#166](https://github.com/anomalyco/blood/issues/166)); dragging out too ([#167](https://github.com/anomalyco/blood/issues/167)) | "Choose folder" dialog, which exists |
| Web view, menu bar icon | Missing ([#9194](https://github.com/anomalyco/blood/issues/9194), [#169](https://github.com/anomalyco/blood/issues/169)) | We do not need them |
| App icon, `.app`, signing | No command. [Blood's own terminal app](https://github.com/anomalyco/blood/blob/v0.0.26/apps/bterm/scripts/package-mac.sh) has a script that does all three (read) | Adapt it. Sending it to Apple for approval is ours to add |
| Updates inside the app | Missing | Write one, or update through npm |

Smaller faults to know: wrapped text can lose its last line after `/`, `-` or `?`
([#3865](https://github.com/anomalyco/blood/issues/3865)), which matters for paths; dragging a control in the top
bar also moves the window ([#4131](https://github.com/anomalyco/blood/issues/4131)).

## Three ways to make the window

The skill rules live in Blood in all three. Only the first was tried here; the other two are judged from the code
and from what Swift and Tauri are known to offer.

| | Blood window | Swift window over Blood | Today's React and Tauri over Blood |
|---|---|---|---|
| Screens to write | All | All | Few: 36,800 lines of screens and styles exist, but many show things we now drop |
| Languages | 1 | 2 | 3: TypeScript, Rust and Blood |
| Link to the rules | Direct calls, same types | JSON between two programs | JSON; the 110 commands Rust offers the screens need a Blood answer or must go |
| Mac behaviour | The gaps above | All there | Mostly there, as today |
| Text, Markdown, compare | Weakest | Good; compare is ours to draw | Best: ready packages in use |
| Update, sign | By hand | Usual tools | Works today |
| Tests | Whole window in seconds, no screen | Slower, needs Xcode | As today |
| Size | 3 MB | Small | About as today, 53 MB |
| Main risk | Young toolkit: a fault there is ours to wait for or patch | Two programs must agree on the JSON | We keep most of what the rewrite should remove |

- **Swift** is the pick for the shipped app: it fills every gap above, and the rules stay in Blood.
- **Blood** is the pick for a private trial now. It is the least code and the fastest to change and test.
- **React and Tauri** is right only if reaching today's screens soon matters more than a smaller codebase.
