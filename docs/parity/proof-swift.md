# Is a thin Swift window over a Blood program right for Skill Studio?

**Yes. Go on with it.** A real window in [window/](../../window) does everything the Blood window failed at: text is
selected and copied across paragraphs with bold and links kept, each control tells its right name, role and state, and
light and dark change while it is open. It also stays right when the program crashes, hangs or prints half an answer.
It is 1,157 lines of Swift, without any package. Nothing found speaks for going back to `explore/ui`.

Checked on 29 December 2026, macOS 27.3.1, Xcode 27.3, on a busy Mac (load 10 to 20). All skills shown are made up.

![Light](../../window/shots/light.png)
![Dark](../../window/shots/dark.png)

```sh
window/run.sh open [light|dark]   # builds the app and opens it on 438 made-up skills
window/run.sh test                # 3 tests, 1.3 s, no window
```

`Program/` starts the Blood program and reads its JSON, `State/` keeps the list and the waiting switches, `Screens/` and
`Text/` draw. The [stand-in program](../../window/standin/main.blood) is written in Blood, so the JSON is what Blood really writes.

## Evidence

| Asked | Seen |
|---|---|
| Copy across paragraphs | Selected from a paragraph over a link, a heading and a numbered list into its bullets, then a real Cmd+C. The clipboard had the plain text, and formatted text with the bold and the link's address. The selection was set through the accessibility interface, not dragged with a mouse |
| VoiceOver | Read with [ax.swift](../../window/checks/ax.swift): 7 switches, each a radio group with the agent's name; its parts are radio buttons with value 1 or 0; a closed part says so. A press on Off moved Codex to Off and "All agents" to none. Rows read "docx, off, Creates and edits Word files." VoiceOver itself was not listened to |
| Keyboard | Arrows, Cmd+F, Escape (clears, then goes back to the list), Cmd+1, 2, 3: each pressed in the open window and read back |
| Quick presses | Five presses in 0.7 s on a program that takes 0.5 s: the switch showed the first answer, then the last wish, and skipped the three between. The program had the same. Also a test |
| Refusal | The switch stays, and the program's own sentence stands under it in red |
| Crash, hang, bad JSON | Each made in the open window: 438 rows stay, a bar says what happened and from when the list is, "Try Again" brings it back. A hang is ended after 10 s. Also a test |
| Theme while open | Changed inside the open app from dark to light and all of it followed. The Mac's own setting was not touched |
| Scrolling 438 skills | 333 pictures at 60 a second; in 4 of 5 runs none was late, in one run one was (56 ms) |
| Filter, each key | Window busy for 27 ms (half of them), 55 ms at most |
| Arrow key with its page | 13 to 16 ms, 24 ms at most. It was 59 ms until the page was reused instead of made anew |
| Start to first window | 0.33 to 0.69 s in 5 starts; the list came 15 to 150 ms later |
| Memory, size | 58 MB idle, 171 MB at the highest while starting. The app is 1.7 MB with the Blood program; the Swift part for both kinds of Mac is 0.9 MB instead of 0.45 |
| Ask the program for 438 skills and read them | 13 to 15 ms, once 80 ms |

Found by looking and fixed: the warning bar pushed the whole window up by 179 points; SKILL.md did not show; code had no
plate; list rows had the role "unknown"; page and list were flat grey where the present app is white or near black.

## What the JSON must have (for steps 3 and 9)

The plan names `form, command, end, said, next, undo` and `data`. The window also needs:

1. **`data` may be missing.** A refusal has no data, so `data` is an `Option`, or left out unless `end` is `Done` or `Partial`.
2. **`said` is a whole sentence for a person** at every `end`. The window shows it as it is.
3. **The JSON is printed at exit 0 to 4**, one document, alone on stdout. Every other exit is a crash (Blood's own is 101).
4. **`undo` as arguments or a change ID**, not only a line to print. The window must not take a sentence apart.
5. **`agents`: `id` and `name`.** Today a row names its agent by its place in a list; use the `id`.
6. **`skills`: `id`, `name`, `about`, `folder`, `repo`.** `set` and `show` take the `id`, because two folders can hold one
   name. `folder` starts with `~`; step 32 needs the full path too, to open it.
7. **For each skill and agent: `agent`, `state`, `why`, `can`.** `state` is `Auto`, `Ask`, `Off` or nothing. `why` is a
   sentence: why the agent does not load it, or why a part is closed. `can` lists what `set` would accept.
8. **The same four for all agents together**, so that "the agents differ" is not worked out twice.
9. **`set` answers with every skill it changed, whole**, in the shape of the list. Then one answer is enough to redraw.
10. **`show` gives `text`: SKILL.md without its header.** Then only Blood reads headers and files.
11. **`Busy` only after a short wait** (say 2 s), as a terminal and the window may write at the same moment.
12. **A new state raises `form`.** "Only the agent may start it" (step 5) must have its value before form 1 is fixed.

## Two decisions

**Markdown: Apple's own parser, our own drawing in one text view.** Foundation's parser read 2,220 real SKILL.md files on
this Mac (copies counted): none failed, and 186 of 3.16 million words were not found again. The slowest took 61 ms, off the main
thread. A selection can only run over a whole text if it is one view, and that decides it. [MarkdownUI](https://github.com/gonzalezreal/swift-markdown-ui) gets
no new work; its successor [Textual](https://github.com/gonzalezreal/textual) is at 0.5, uses the same Apple parser, and stops a
selection at a code block that scrolls. Our drawing is 240 lines. Tables force Apple's older text system (TextKit 1).

**Comparing two texts (step 37): Blood works it out, the window colours it.** Step 9 needs the comparison for
`show --diff` anyway, and Blood's `diff` package has lines and groups of changes. The JSON gives each line, its kind (same, added,
removed) and its two line numbers. The window draws them in the same text view, so they can be copied. Swift's built-in
`difference(from:)` would be a second set of rules. Read, not built.

## What is worse

- **Than the Blood window:** two languages and a JSON that both must keep. Our tests cover the state, not the drawn
  window; the pushed-up window was found only by looking. Building needs Xcode.
- **Than today's React app:** long code lines wrap instead of scrolling, and code has no colours. Headings inside SKILL.md
  look like headings, but VoiceOver cannot jump between them. Apple has an interface for that (`NSAccessibilityCustomRotor`); add it in step 27.
- **Apple's list logs a warning** at start ("reentrant operation"), which it says will become a stop in a later macOS. The trace
  has only Apple's code in it. If it does, the list has to be written with the older `NSTableView`.
- **Not checked:** macOS 15 and a real Intel Mac. This Mac has neither. The file for both builds.

## What should change in the plan

1. Step 3 fixes points 1 to 5, 11 and 12 above; step 9 fixes 6 to 8 and 10; step 6 fixes 9.
2. Step 27 starts from `window/`, not from nothing. Left: the real program in place of the stand-in, `list --json` compared with
   the names in the window, headings for VoiceOver, and one start on macOS 15.
3. Step 9 gives `show --diff` as JSON lines, and step 37 only draws them.
4. Section 5 speaks of `explore/swift`; it is `window/`.
