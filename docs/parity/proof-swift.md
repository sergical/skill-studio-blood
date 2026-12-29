# Is a thin Swift window over a Blood program right for Skill Studio?

**Yes. Go on with it.** A real window in [window/](../../window) does everything the Blood window failed at: text is
selected and copied across paragraphs with bold and links kept, each control tells its right name, role and state, and
light and dark change while it is open. When the program crashes, hangs or prints half an answer, the window says so and
shows no state as true until it has looked again. It is 1,366 lines of Swift and one package from Apple. Nothing found
speaks for going back to `explore/ui`.

Checked on 29 December 2026, macOS 27.3.1, Xcode 27.3, on a busy Mac (load 10 to 20). All skills shown are made up.

![Light](../../window/shots/light.png)
![Dark](../../window/shots/dark.png)
![After a broken answer](../../window/shots/broken.png)

```sh
window/run.sh open [light|dark]   # builds the app and opens it on 438 made-up skills
window/run.sh test                # 5 tests, 6 s (they wait for a program that hangs), no window
```

`Program/` starts the Blood program and reads its JSON, `State/` keeps the list and the waiting switches, `Screens/` and
`Text/` draw. The [stand-in program](../../window/standin/main.blood) is written in Blood, so the JSON is what Blood really writes. It follows [json.md](../json.md).

## Evidence

| Asked | Seen |
|---|---|
| Copy across paragraphs | Selected from a paragraph over a link, a heading and a numbered list into its bullets, then a real Cmd+C. The clipboard had the plain text, and formatted text with the bold and the link's address. The selection was set through the accessibility interface, not dragged with a mouse |
| VoiceOver | Read with [ax.swift](../../window/checks/ax.swift): 7 switches, each a radio group with the agent's name; its parts are radio buttons with value 1 or 0; a closed part says so. A press on Off moved Codex to Off and "All agents" to none. Rows read "docx, off, Creates and edits Word files." The headings of SKILL.md are in its rotor, forwards and back. VoiceOver itself was not listened to |
| Keyboard | Arrows, Cmd+F, Escape (clears, then goes back to the list), Cmd+1, 2, 3: each pressed in the open window and read back |
| Quick presses | Five presses in 0.7 s on a program that takes 0.5 s: the switch showed the first answer, then the last wish, and skipped the three between. The program had the same. Also a test |
| Refusal, or only a part done | The program's own sentence stands in red under the switch, and a line for each agent in `left`. Also a test |
| Broken answer to `set` and to the next `list` | Rows stay, no switch shows a state, a bar says from when the list is. A press on Automatic was sent though the old list said Automatic, and the program had it. Tested with a crash, a hang, half an answer, and `Done` with exit 101 |
| Stopping the program | A page's program ends when the page is left. A `set` gets SIGTERM after 10 s, is never killed, and its late answer still counts. A program it left behind does not hold the window up. Also a test; besides, 1,000 `list` in a row lost nothing |
| SKILL.md edited, then Look Again | The new text came, because its `mark` was another one |
| Cmd+1, 2, 3 | Cmd+2 was closed for a skill whose `can` has no `ask` |
| Theme while open | Changed inside the open app from dark to light and all of it followed. The Mac's own setting was not touched |
| Scrolling 438 skills | 333 pictures at 60 a second; in 6 of 8 runs none was late, in two runs one was (56 and 48 ms) |
| Filter, each key | Window busy for 27 to 38 ms (half of them), 85 ms at most |
| Arrow key with its page | 13 to 16 ms, 28 ms at most. It was 59 ms until the page was reused instead of made anew |
| Start to first window | 0.33 to 0.69 s in 5 starts; the list came 15 to 150 ms later |
| Memory, size | 58 MB idle, 171 MB at the highest while starting. The app is 2.3 MB with the Blood program; Apple's package made the Swift part 0.96 MB instead of 0.45 |
| Ask the program for 438 skills and read them | 13 to 15 ms, once 80 ms |

Found by looking and fixed: the warning bar pushed the whole window up by 179 points; SKILL.md did not show; code had no
plate; list rows had the role "unknown"; page and list were flat grey where the present app is white or near black.

## What json.md does not say yet

The window reads all of it but `next` and `path`. Open points, each with what the window or the stand-in does now:

1. **`set` to a state that is not in `can`:** `Failed` or `WrongUse`? The stand-in says `Failed`, with `why` in `said`.
2. **A broken answer to `show`:** json.md wants a new look after every broken answer. The window does that for `set`, and
   after a broken `list` when the person asks. For `show`, which writes nothing, it only says so on the page.
3. **`left` when the undone part belongs to no agent**, such as a file of the skill: may `agent` be null? The window needs a string.
4. **`mark` after `set`:** if turning a skill off writes into the header of SKILL.md, is that "the text"? The window only asks once more.
5. **Order of `skills`:** the window shows them as they come, and puts a skill that `undo` brings back at the end until the next look.

## Three decisions

**Markdown: Apple's own parser, our own drawing in one text view.** Foundation's parser read 2,220 real SKILL.md files on
this Mac (copies counted): none failed, and 186 of 3.16 million words were not found again. The slowest took 61 ms, off the main
thread. A selection can only run over a whole text if it is one view, and that decides it. [MarkdownUI](https://github.com/gonzalezreal/swift-markdown-ui) gets
no new work; its successor [Textual](https://github.com/gonzalezreal/textual) is at 0.5, uses the same Apple parser, and stops a
selection at a code block that scrolls. Our drawing is 240 lines. Tables force Apple's older text system (TextKit 1).

**Starting the program: Apple's [swift-subprocess](https://github.com/swiftlang/swift-subprocess) 1.0.3.** It owns the pipes, the process group and the ending. Two things
stay ours: the time limit, which it does not have, and the SIGTERM for `set`, because it throws the output away when its task is
cancelled. It also fetches `swift-system`, which the Mac app does not link.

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

1. Steps 3, 6 and 9 settle the five open points above.
2. Step 27 starts from `window/`, not from nothing. Left: the real program in place of the stand-in, `list --json` compared with
   the names in the window, and one start on macOS 15.
3. Step 9 gives `show --diff` as JSON lines, and step 37 only draws them.
4. Section 5 speaks of `explore/swift`; it is `window/`.
