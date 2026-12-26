# Notes on the prototype

The prototype is the code under `core/` on the local branch `feat/blood-prototype`. These notes say what it covers,
what it leaves out, what was measured, and what building it showed that the design should know. They describe the
build of 25 December 2026, 03:30 Eastern time. The first eight sections say what was added on 26 December by 23:30,
by 21:30, by 19:40, by 19:00, by 13:10 and by 12:30, and on 25 December by 23:10 and by 22:30.

The design is in three pages by the architecture thread: `architecture.md`, `blood-fit.md` and
`prototype-review.md`. They are in `docs/` on the local branch `docs/architecture`. I did not edit them.
The language log is in [blood-exploration.md](blood-exploration.md).

## The ninth part, built on 26 December, 23:30 Eastern

A sixth review said the eighth part was still not ready. This part adds no local patches: the change engine
was rewritten around three records, and the TOML value check was made smaller to pay for it. Where this
section disagrees with the sections below, this section is right.

**What changed in how the program works**

- **An edit records where it writes, three ways.** The path the command named, the real file or folder
  behind it at that moment, and the real folder it must stay inside: the skill's own folder for a file of a
  skill, the repo for a folder that `away` moves in a repo. A turn writes only while the named path still
  leads to that same real place inside that folder. So a link that was there from the start is refused when
  it leads out of the skill's folder or out of the repo, and a settings link that leads to another file
  later stops undo, which then writes neither file.
- **A change records which skill it was made for.** Each hope holds the name in the skill's header. A folder
  that holds another skill later stops undo, redo and recovery.
- **Each turn's record carries its ending.** `turn.N` holds the turn and its edits, and is renamed to
  `turn.N.kept` or `turn.N.back` when the turn ends, before the folder is renamed. Undo and redo run only when
  the records agree with the folder's name: the last kept turn made the change for undo, and undid it for
  redo. A record that is gone or damaged stops the command and touches nothing. Nothing falls back on an
  older record.
- **A change with anything left stays open.** If one file could not be put back, or somebody else changed
  it, the change keeps its turn's name, history calls it not finished, and every path it writes, as named
  and as real, is held against other changes. An unfinished change whose record cannot be read holds
  everything: no command writes until its folder is moved out of the changes folder.
- **The file itself goes back.** What a turn wrote over stays in the change's folder, and when the live file
  is that file with only the edit made, a later turn moves that very file back: same bytes, time, permission
  bits and owner. A file that was not there before a turn is marked for that turn, so only a turn that made
  the file takes it away again.
- **A wish that cannot be read is not rewritten.** `set` on a global skill refuses while the wants file has
  a line it cannot read, and leaves the file byte for byte.

**Limits kept on purpose**

- A header or Codex file that is a link out of its skill's folder is refused, also when it leads to a
  private file of the person's own. Earlier parts edited through such a link.
- TOML dates, times and numbers written in hex, octal or binary are valid TOML that the reader refuses:
  a settings file that holds one is reported as unreadable and not written.
- A skill is known by the name in its header. Another skill with the same name in the same folder counts as
  the same skill.
- A file written anew, where the old one does not fit, belongs to whoever runs the program.
- An undo that stopped is finished without the look at the outcome that a normal undo gets.
- The record's form is 5: records of earlier builds are named and kept, not read.
- The view still holds an agent's setting as the word from its file.

**Checked**

| Check | Result |
|---|---|
| `blood check core/app/app.blood` | ok |
| `blood build app.main -o out/skill-studio --release` | ok |
| `BLOOD_NO_VERDICT_CACHE=1 blood test` on each `core/*/*_tests.blood` | 31 of 31: keys 6, change 12, plan 3, facts 4, uses 4, view 2 |
| `bash checks/flow.sh`, six runs | 13 of 13 lines each time, with an eleventh part for this review's cases |
| `checks/toml_cases.py` | 184 files: none read that `tomllib` refuses, the same keys under the same tables and rows |
| Lines in `core/` without tests | 4,930, and 4,995 with the package files |

## The eighth part, built on 26 December, 21:30 Eastern

A fifth review said the seventh part was still not ready: 7 new blockers and 10 smaller findings, again in
cases the checks did not cover. This section says what was rebuilt. Where it disagrees with the sections
below, this section is right.

**What changed in how the program works**

- **Every TOML entry belongs to the table or row that holds it.** The reader keeps one list of what each name
  is (a table, a value, a list of rows) and gives each row of a list its own name, `#0`, `#1`, in the path of
  everything under it, a list of rows inside a row too. A Codex row that has anything of its own below it is
  not taken out: it is set to `enabled = true`. After a write the file is read again, and every other entry
  must still be under the same table or row with the same text. `skill-studio paths FILE` prints that reading,
  and `checks/toml_cases.py` holds it against Python's `tomllib` on 184 short files: the same files accepted,
  and the same keys under the same tables and rows.
- **The value grammar no longer takes the letter `d` for a digit**, and a table in braces cannot be added to
  by a later dotted key. A wants file whose `skills` is a list is not read as wishes. Codex rows that do not
  name a file and say `true` or `false`, or a `config` that holds something else, make the file unreadable.
- **A change writes only the file or folder it recorded.** Every edit's path is recorded as the real path,
  with no link in it, for moved folders (`away`) as for keys, and `away` in a repo records the repo's folder as
  its bounds. Before any turn writes, the path must still be its own real path inside those bounds. A link
  put in its place, to a global folder or to another skill in the same repo, is named and not followed.
- **A turn's record says which turn it is, and what a turn wrote over shows what it made.** `turn.N` holds
  the turn (make, undo, redo) and the edits it set out to make. The file a turn wrote over stays in the
  change's folder as `EDIT.N` (a mark where there was no file). Taking a turn back reverses an edit only when
  that is there, so a wish somebody wrote after a crash, with the same text, stays. Undo takes back the edits
  that the last making or redo made, not ones the person made again by hand before it.
- **Settling an unfinished change never puts a skill aside.** A change that stopped while it was made, or
  made again, is taken back. An undo that stopped is finished. Both lead to the side before the change, where
  every copy is in place. A turn record that is missing, damaged, another turn's, or names an edit the change
  does not have is reported, the change stays open, and its files are not built on. Nothing traps.
- **Redo is checked like apply.** It refuses while an agent's settings or the wants file cannot be read, and
  it is taken back when any skill of the change is then against what the wants file asks now, whether or not
  that skill was against it before.
- **Settings that cannot be read are said by `show` too**, and JSON settings with one name twice in an object
  are unreadable, also when the last of the two already says what was asked.
- **Closing the history** touches the changes folder, each change's folder, and the `change.json` and
  `turn.*` files in it, and nothing that is a link. A record in this build's form that is not a change is
  called damaged. Only another form is called an earlier build's.

**Limits kept on purpose**

- **Undo no longer writes through a link that took a file's place.** The seventh part followed such a link, so
  a settings file moved into a dotfiles folder and linked back could still be undone. That is the same thing
  as a link to another skill's file, which must not be followed. Now undo names the file and stops. A change
  made after the link is there records the real file and is undone as before.
- The record's form is 4. Records of earlier builds, the seventh part's included, are named and kept but not
  read. An old unfinished change stops no new one, because its record does not say which paths it holds.
- An undo that stopped is finished without the look at the outcome that a normal undo gets.
- TOML still has one reader in the program. What covers it now: the reader keeps owners, the pass after each
  write compares owners and text of every other entry, and the checks compare the reader with `tomllib` on
  syntax and on owners, and read every file the flow leaves behind with outside parsers.
- The view still holds an agent's setting as the word from its file, and the history's states are read from
  folder names in two places. Typing both did not fit under 5,000 lines with the rest of this part.
- The limits of the seventh part still hold, except where this section says otherwise.

**Checked**

| Check | Result |
|---|---|
| `blood check core/app/app.blood` | ok |
| `blood build app.main -o out/skill-studio --release` | ok |
| `BLOOD_NO_VERDICT_CACHE=1 blood test` on each `core/*/*_tests.blood` | 31 of 31: keys 6, change 12, plan 3, facts 4, uses 4, view 2 |
| `bash checks/flow.sh` | 12 of 12 lines, with a tenth part for this review's cases |
| `checks/toml_cases.py` | 184 files, no difference from `tomllib` in what is accepted or where a key is |
| Lines in `core/` without tests | 4,930, and 4,995 with the package files |

## The seventh part, built on 26 December, 19:40 Eastern

A fourth review said the sixth part was still not ready: 7 new blockers and 8 smaller findings, all in cases
the checks did not cover. This section says what was rebuilt. Where it disagrees with the sections below, this
section is right.

**What changed in how the program works**

- **A name is one name however it is written.** TOML keys and strings are decoded once (`plain` in
  `core/keys`): quotes, escapes such as `\u0064`, strings in three quotes. JSON names are decoded by the
  library, also where the writer looks for the bytes to change. After every read, a key the file holds twice
  at the place asked for refuses the file.
- **TOML is checked by its grammar.** A value that is no string must be a real number, date, time, `true` or
  `false`. A table, a key or a list of rows may not stand where TOML forbids it: under a name that holds a
  value, a list or a table in braces. So a `[[skills.config]]` row is never added to a file that already has
  `config = []`: the command is refused and the file stays as it was.
- **Codex's rows are read in both spellings**, under `[[skills.config]]` and as tables in a list. A row that
  does not say `enabled = true` or `false` makes the file one the program reports as unreadable, as Codex
  itself refuses it. While an agent's settings file cannot be read, no writing command builds on it.
- **A change carries its scope.** The record holds the folder the command ran in and, for a repo's skill, the
  repo's folder. Undo, redo and recovery look at the outcome from that folder, wherever they run, and also
  from the home folder, so a repo's copy cannot stand in for the last global one. A file that a link now leads
  out of the repo is not written by any turn.
- **A turn takes back only what it did.** Before a turn touches anything, the edits it will make are written
  into the change's folder (`turn.N`). A refused outcome and a recovery after a crash reverse those edits and
  no others: a wish the person wrote again by hand stays.
- **A file that cannot be read is said.** A settings file that is no longer TOML, JSON or YAML stops undo,
  redo and recovery with its name. It is never taken for a file without the key. What an unfinished change
  left behind is printed also when the command after it fails.
- **Redo is held against the wants file as it is now.** A redo that would leave a skill against its wish is
  taken back, with the advice to run `apply`.
- **History is closed at every start**, by every command, for the folder, each change's folder and each
  record. A new change's folder is made for its owner alone. A record cut short is called damaged, one in
  another form is called an earlier build's.

**Limits kept on purpose**

- Records written by earlier builds, the sixth part's included (form 2), are named and kept but not read:
  the record now holds the scope, which the old ones lack. This is a break of compatibility in a prototype.
  An old unfinished change stops no new one.
- The TOML reader refuses four valid forms: a time without seconds, a trailing comma or a line break inside
  a table in braces (all newer than TOML 1.0), and the `\U` escape. It reads no file Python's `tomllib`
  refuses, on the 160 short files in `checks/toml_cases.py`.
- TOML has one reader in the program, so a TOML write is checked by that reader's second pass and, in the
  checks, by `tomllib`. JSON and YAML writes are checked in the program by the library parsers.
- A comment on a line of its own after a row can stay behind when the row goes.
- The limits of the sixth part still hold.

**Checked**

`blood check` and the release build are clean. 30 of 30 unit tests pass without the verdict cache (keys 6,
change 11, plan 3, facts 4, uses 4, view 2). `checks/flow.sh` prints eleven `ok` lines: the nine parts, the
comparison of the TOML reader with `tomllib`, and a pass of `tomllib`, `json` and Ruby's YAML over every
settings file left in the homes. `look` on the real home takes 0.04 s. `core/` holds 4,798 lines without
tests (4,863 with the package files), the tests 926, the flow 923 and its TOML cases 34.

## The sixth part, built on 26 December, 19:00 Eastern

A third review said the fifth part was still not ready: 14 new blockers and 11 smaller findings. It named the
causes: settings files were still read by line patterns, the writer checked itself with the same reading, redo
and recovery skipped the command's checks, and failures were dropped. This section says what was rebuilt. Where
it disagrees with the sections below, this section is right.

**What changed in how the program works**

- **Every settings file is read by its structure.** JSON and YAML go through the library's parsers. TOML has
  its own reader in `core/keys`: table headings with quoted and dotted names, rows of tables, strings in one or
  three quotes, lists and inline tables over lines, comments. Each file becomes a list of items with the full
  path of each. A place is found by that path. A file the reader cannot follow (a bare word, a key or table
  twice, a JSON list where an object is needed) is refused, not guessed at.
- **A write is accepted only after an independent second reading.** `keys.set` writes by the item's position,
  reads the result again, and takes it only when the place holds what was asked and every other item of the
  file is as before. The flow checks the same files with Python's `tomllib` and `json`.
- **A turn of a change is a type.** `change.Turn` is `Make`, `Undo` or `Redo`, and the folder's ending says
  which one is under way, so a stopped run is finished in the right direction and a redo is not lost. The
  record holds what the command hoped for, by agent key. Make, undo and redo all end in the same check
  (`checked` in the app): look again, no agent may lose the last copy of a skill, the hopes must hold, else
  the turn is taken back.
- **What could not be put back is said.** Recovery returns the paths changed by someone else, the paths that
  could not be written, and the records it cannot read, and every writing command prints them first.
- **A repo's border holds for every file a command writes**, Codex's policy file included, by its real path.
- **History is private, also when an earlier build made it.** The folder, each change's folder and each
  record lose group and other access at every start. A record in the earlier build's form is named as one
  this build does not read. It stops no later change.
- **Agents are told apart by an `Id` type**, not by their display names. A setting value the program does not
  know makes the skill broken, not on.

**Limits kept on purpose**

- A YAML mapping written in braces is refused; the program writes block form only.
- A table left empty after its last key went stays in the file.
- Codex refuses a settings row without `enabled` (checked with Codex 0.180.0: "missing field `enabled`"). So a
  row that holds a comment or other keys is never removed and never loses the key: turning the skill on again
  writes `enabled = true` there. Only a row that holds nothing but the path and `enabled` goes whole.
- `apply` ends with exit code 1 when a wish asks off for an agent that does not load the skill, and names it.
- Undo is checked for lost skills and prints how the skill stands, but does not demand the old states.
- Undo refuses a file its owner may not write. A link that took a made file's place stays.

**Checked**

`blood check` and the release build are clean. 29 of 29 unit tests pass without the verdict cache (keys 6,
change 10, plan 3, facts 4, uses 4, view 2). `checks/flow.sh` prints eight `ok` lines; the eighth holds one small
home per finding of the third review. Real Codex 0.180.0, in a throwaway home, agrees with the program on: the
last of two rows counts, a row inside a three-quote string is no row, and a row with other keys made to say
`true` lists the skill again. `look` on the real home takes 0.04 s. `core/` holds 4,530 lines without tests,
the tests 866, the flow 802.

## The fifth part, built on 26 December, 13:10 Eastern

A second review of the fourth part by the same model said it was still not ready: 12 of the earlier findings only
partly fixed, 12 new blockers, 17 smaller ones. It named two causes: what a command asks for was compared as text,
with a catch-all that let unknown cases pass, and a change that could not be taken back said nothing. This
section says what was rebuilt for that. Where it disagrees with the sections below, this section is right.

**What changed in how the program works**

- **A setting has a place, and one part of the program knows places.** The new part `core/keys` names a key by
  where it stands: a top-level key of a skill's header, a key under a top-level key of a YAML file, a member of a
  JSON object at a path, an OpenCode rule (where order counts), a string in a JSON or TOML list, a key of a TOML
  section, Codex's row for one file. `keys.get` reads the key there and `keys.set` writes it there. Text that
  only looks like the key elsewhere (another section, a prompt's text, the header's metadata, a comment, the
  body of a Markdown file) is never the key. The look's readers of Codex's and Grok Build's settings, the
  planner and the change engine all use it. The old line matcher, the planner's own JSON, TOML and YAML
  writers and the wants-file writer are gone.
- **A change is a list of keys with their old and new values** (`change.Edit.Keys`), which is the design's
  `SetKey`. To make it or take it back, the program reads the file as it is then and sets those keys. Whatever
  else was written into the file since stays, and never blocks. The record holds no other line of the file. The
  folder of changes is made for its owner alone.
- **What a command asks for is a type.** `agents.Want` is `Auto`, `Ask` or `Off`. `view.state` turns a rule into
  one of them, or into nothing for a skill the agent does not load, in a match the compiler checks for every
  rule. A hope holds only when the agent loads the skill and stands to it exactly so. A wish in the wants file is
  a `plan.Wish` with the same type, and a line that says something else is marked, named by the look and
  refused by `apply`.
- **`set` and `apply` go by one rule** (`fulfil` in the app): for each agent that loads the skill, the wanted
  state gives the header's key, Codex's key and that agent's own off setting. An agent that does not load the
  skill, or has it hidden or broken, gets no key.
- **A change stays open while its outcome is looked at.** `change.begin` makes it and leaves its folder named
  `.open`. The command looks at the disk and then calls `change.end`, or `change.take_back`. A program that
  stops in between leaves it open, and the next command takes it back. Only a kept change ends the offer to
  redo an earlier undo.
- **Taking back reports.** After every flip the engine looks at the disk. An edit that did not take is put back
  with the ones before it, judged by what the disk holds, not by whether the call returned. `Settled` and `Left`
  name the paths that changed since, that failed, and that could not be put back. A change with a path that
  could not be put back stays open and blocks only that path.
- **A file moved into a new folder is flushed with every folder that got a new name**, so the power-cut test for
  a first settings file passes.

**The findings of the second review**

"unit" is a test under `core/`, "flow" a case of the seventh part of `checks/flow.sh`, named by its small home.

| Finding | Now | Shown by |
|---|---|---|
| N1. Rollback changed the tools list of Grok Build, or a YAML example in a skill's body | A key is found only at its place | unit: keys "a key is the key only at its place", change "a change is made and taken back by its keys"; flow: "section" |
| N2. Redo appended a second JSON object or a second `[skills]`; undo claimed success after a comment was added | Redo sets its keys in the file as it is; the result is parsed in the flow. A comment does not hide a key. Undo and redo check the disk after each flip | the same change test; flow: "redo" |
| N3. A private file's lines were copied into a `0644` record | The record holds keys only; the kept copy has the file's bits; the folder of changes is `0700` | unit: the first change test; flow: "private" |
| N4. Crash for a skill only Cursor reads; crash for a home or a skill with `ô` | No indexing of an empty list; no slicing inside a character | flow: "cursor-only", "hôme"; the real Codex in a home called `hôme` |
| N5. A folder that cannot be flushed left Codex changed and the history wrong | The failing edit is put back too, by what the disk holds | flow: "flush" |
| N6. The look came after the change was marked done; a refused rollback was not said | The change is open during the look; what could not be put back is named | unit: "a change stays open while its outcome is looked at" |
| N7. A hidden OpenCode skill turned the visible one off; a wish moved to another skill in a folder of the same name | Hidden means no key, and the command is refused. A wish under another name is the same wish only when it leads to the same copies | flow: "hidden", "twonames" |
| N8. A repo's header that links to the global header changed the global skill | Refused, with both paths | flow: "outside" |
| N9. `away` took the only copy an agent can load, or a copy with a skill inside | After the move the look runs again: if an agent lost a skill, it is taken back | flow: "lastcopy" |
| N10. A single-quoted name got a second line; a path with a quote broke the TOML | One reader of keys and quotes; a path is escaped | unit: keys "a key is found however the person wrote it"; flow: "quoted", also read by the real Codex |
| N11. A prompt over several lines was edited; `set auto` took a key out of the header's metadata | Places again | unit: keys, first test; flow: "place" |
| N12. Records of an older reader were lost for a log that cannot be read; an unreadable index was replaced by an empty one | The old record stays, marked to be read again; an index that cannot be read stops the count | flow: "alias" |
| A. Undo refused after the model line changed | Only the change's keys count | flow: "redo" |
| B. A rejected command ended the offer to redo; a failed one was offered for redo | Only `end` drops older undos; a failed change is `.dropped` | unit: "a change that fails on the way", "a change stays open" |
| C. pi's off by name was not taken out and success was said; missing, hidden and broken rows passed | The same settings the view counts are the ones taken out; a hope holds only for a loaded skill | flow: "held" |
| D. An author's ask beside OpenCode's own key made every `apply` roll back | Carrying an ask to Codex hopes for Codex only | flow: "held" |
| E. A folder's name for two different skills picked the first | Refused, naming both | flow: "folder" |
| F. `set auto` changed Codex's policy in a skill Codex does not read | No row, no key | flow: "policy" |
| G. Off for Cursor made other agents ask-only without saying so | The answer says so, and lists every agent that reads the skill | flow: "held" |
| H. `pdf = {` crashed `look` and `apply`; `pdf = "auto"` was ignored | Named and refused; `auto` is a wish, and such a skill's ask is not carried to Codex | unit: plan "a wish reads back"; flow: "wants" |
| I. A Grok Build list over several lines and a single-quoted Codex path were not found | Both are read and edited | unit: keys; flow: "lists" |
| J. A header with Windows line ends was broken for three agents | It is a header; a new line ends as the others do | flow: "lists" |
| K. A comment after a key was lost | A value is replaced where it stands; the blanks and the comment stay | unit: keys |
| L. Uses under a link's name and the folder's name were two skills; `show` left out an agent with another name for the skill | Every name leads to the header's name before sessions are counted; `show` lists every agent's row of the skill | unit: uses "a skill's sessions are counted once"; flow: "alias" |
| M. A hidden link and a skill too deep below a link were counted | The look's skip and depth rules, with the link as one level | unit: uses, nested test |
| N. `cat` with a quoted path with a blank was missed | Words end at a blank outside quotes | unit: uses, printing test |
| O. "since" was a log's last change, later than the first use | The first use found | flow: "alias" |
| P. An empty `agents` folder with mode `0700` was replaced | No folder is swapped in any more: the file is made in the folder that is there | flow: "place" |
| Q. The power-cut tests moved a folder | They cut the power at every step of the settings-based off, its undo, `set ask` and `away` | unit: four change tests |
| The 12 partly fixed | Each is one of the rows above: N7 (another agent's skill), N1 (Grok Build), N9 (`away`), N11 (prompt), N10 (wishes and quotes), C (false success), N5 (partial change), A (undo after other writes), M (depth and hidden), L (link's name), N12 (lost records), Q (crash test) | |
| The nit at `facts.blood:176` | The comment is gone | |

**Limits, on purpose**

- Undo of a change names the file whose key was given another value since, and does nothing. The design's
  "offers to do the rest" is not built.
- When a change that is being taken back finds a key that someone else set in between, that key is theirs: it
  is left, named, and the change is closed. (Design: "neither side: report and leave alone".)
- When a change makes an agent's first settings file, undo takes the file away and leaves its empty folder. An
  object or list made for a key (`"skillOverrides": { }`, `disabled = []`) stays behind empty when other things
  were written into the file since; when nothing was, undo puts the very same file back.
- A skill without a header is not edited. The answer gives the three lines to add by hand. (Design: "A header
  the program cannot edit safely is refused, with the line to add by hand".)
- OpenCode's own key `metadata["opencode/autoinvoke"]` is read, not written. `set ask` on such a skill is
  refused with OpenCode's row as the reason.
- Off for Cursor is the header's key, so every agent that reads the header asks first. The answer says so.

**How it was checked, 26 December, 13:10**

| Check | Result |
|---|---|
| `blood check core/app/app.blood`, `blood build app.main --release` | Clean |
| `blood test` on the six parts, with `BLOOD_NO_VERDICT_CACHE=1` | 26 of 26: keys 4, change 9, plan 3, facts 4, uses 4, view 2. Four of them cut the power at every step |
| `bash checks/flow.sh` | 7 of 7 parts |
| The real Codex 0.180.0, in a throwaway home called `hôme` | Off for a skill called `français` and for one in a folder `a "b"`: Codex lists neither. `set notes ask`: not listed. Three undos: all listed again, and the settings file and the wants file are gone |
| Read-only on the real home | `look` 43 ms, 1,973 bytes. `uses`, every log again with reader 12: 5.1 s, 6,346 MB of history; `testing` 195 sessions |

**Lines**

| What | Lines |
|---|--:|
| The nine parts under `core/` | 4,221: app 1,026, uses 727, facts 715, keys 663, change 338, view 301, disk 202, plan 139, agents 110 |
| Tests | 762 |
| The flow check | 672 |

## The fourth part, built on 26 December, 12:30 Eastern

A review of the third part by another model (Codex, `gpt-6.3-astra`) said it was not ready: 12 blockers, 16
smaller findings and 2 notes. This section says what was changed for them. Where it disagrees with the sections
below, this section is right.

**What changed in how the program works**

- **A change to a file is a change to its lines.** Before, the program swapped in a whole new file and undo swapped
  the old one back. Now the change record holds the lines that go and the lines that come
  (`change.Edit.Lines`). To make or take back the change, the program reads the file as it is then, replaces
  those lines, keeps the new text in the change's folder and exchanges it with the file. So a line another
  program wrote into the file in the meantime stays, on the way in and on undo. If the lines of the change
  itself were rewritten, the change is refused and the file is named. When nothing else touched the file, undo
  still puts the very same file back, with its time. This is the design's key edit ("A key edit changes one line
  and leaves every other byte alone. It is undone by setting the key back").
- **After each exchange the program looks at what came out.** If that is not what it had read, another program
  wrote in between, so it swaps back and says so. A change that fails on the way is taken back whole.
- **After each command the program looks at the disk again and answers from that.** Each command says what it is
  for, per agent and skill. If the disk does not hold that afterwards, the change is taken back and the answer
  says which agent still sees what. The answer of a command that worked lists each agent's rule as read back.
  `apply` also plans a second run: if that would change anything, the first is taken back.
- **One name per agent, taken from the view.** A setting is written under the name in the view's row for that
  agent and skill, and for no agent without such a row. So the reader and the writer cannot disagree about what
  an agent calls a skill, and a command for one agent cannot reach a skill that agent does not load.
- **One reader for each settings format, shared by the look and the writers**: a line without its comment, a
  `key = value` pair, Codex's rows, a key in a section. Tabs, Windows line ends and comments read the same in
  both.
- **A file that is there and cannot be read stops the command.** It is no longer taken for an empty file.
- **Permission bits are kept exactly**, by copying the file and writing into the copy. A file its owner may not
  write is refused.

**The findings**

| Finding | Now | Shown by |
|---|---|---|
| Two wishes for one skill, under its folder's name and its header's, made `apply` alternate | `apply` refuses them when they ask different things, names both, and changes nothing. Two that ask the same are one wish. `look` names them too | flow: "wishes" |
| A setting under the wrong name (Claude Code's link name given to OpenCode, a nested skill's own name given to Claude Code, a folder's name given to Grok Build) | The name is the view's row name for that agent | flow: "names" |
| A command for one agent reached skills that agent does not load | No row, no write. For one agent it is refused: "Cursor does not read solo from here" | flow: "reach" |
| Codex: another skill's row was removed because a comment held this skill's path | A row is this skill's when its `path` value is the file | unit: "a setting is found however the person spelled it" |
| Grok Build: the list of another section, or one in a comment, was edited | Only `disabled` under `[skills]`, line by line | the same unit test, and flow: "spell" |
| A linked private header or Codex file became an ordinary file | The file behind the link is edited. The link and the mode stay | flow: "modes" |
| Settings that could not be read were replaced | The command stops, the file keeps content and mode | flow: "modes" |
| A change by another program while the command ran was overwritten | The lines are replaced in the file as it is at that moment | unit: "a change and its undo keep what someone else wrote" |
| `away` took a folder no agent reads, and the link to a skill's only copy | Only an item the look knows: a dead link, or a copy of a skill that has another copy | flow: "away" |
| `away` with a path from the current folder was undone into another folder | The path is made whole before it is saved | flow: "away" |
| Codex's key inside a quoted prompt was edited instead of the real key | Only a line that starts with the key, or `policy: { ... }` | the same unit test |
| A wants line with a value the program does not know got a second line; a quote in a name gave a broken file | The line's key says which skill it is about; quotes and backslashes in a name are escaped | unit: the two wants tests (the 300-seed one now has such names), flow: "wishes" |
| Success was said without looking | The look after the change, above | flow: "truth" |
| OpenCode's one-word `"skill": "deny"` was not read; `metadata["opencode/autoinvoke"]` was ignored | Both are read. The second is from the design, not asked of OpenCode | unit and flow: "spell" |
| Codex spellings with tabs, Windows line ends, a comment after the heading | The shared reader | unit and flow: "spell" |
| pi: an entry that names the skill's file was shown as off and not taken out | Either spelling is taken out | unit and flow: "spell" |
| Two folders with one header name: `set` edited one copy and `apply` the other; a folder's name that is another skill's header name changed both | A name in a header comes first. A command by a folder's name is for every copy of that skill | flow: "reach" |
| Permission bits only partly kept; a read-only file was edited | Kept exactly; refused | flow: "modes" |
| A failed command left a part done and held up the next | Taken back whole | unit: "a change that fails on the way", flow: "modes" |
| A command stopped while it wrote the change down left a change that `redo` could not make | It is written into `<id>.draft` and named `.undone` only when it is whole. `history` and `redo` do not see a draft | unit: the last change test. flow: a draft folder put there by hand, not a kill at that moment |
| Undo refused after another setting was added to the file; undo loosened permission bits that were tightened since | Undo takes the change's lines out and keeps the rest and the bits | flow: "merge", also asked of Codex 0.180.0: after the undo it lists the skill again and the added table is still in its file |
| Reads were counted seven folders deep, in hidden folders and `node_modules` | The read rule uses the look's own depth and skip rule | unit: the nested-read test |
| A read of the real folder was counted under that name while the link's name was listed as unused | A skill's uses are found under any of its names | flow: "names" |
| A log that could not be read for a while lost its counted uses | The old record of that log stays | flow: "names" |
| "no use since 1970" with no history | It says no agent left a history | flow: "truth" |
| The last use in a session was the first one's time | The latest counts | flow: "names" |
| The power-cut test staged one file; the flow's snapshot left out the wants file and three agents' settings | The test stages what `set ask` stages: the header, a new wants file, Codex's file with its folder. The snapshot holds all of them | unit, flow |
| A link to nothing with an absolute target was not read as dead (found while fixing `away`) | It is | flow: the first `away` case |
| Two notes: a comment said links are not looked into; `needs_name` was false for every agent | The comment is right now; the field is gone | |

**Still not as the design says**

- Undo "offers to do the rest" when one edit was changed since. It stops and names the file, and does nothing.
- An unfinished change that cannot be taken back blocks every writing command, not only its own paths. With line
  edits this needs a crash and then someone rewriting the very lines of the change.
- A line edit is as wide as a line. Settings in JSON on one line are one line: another program's change to that
  line, between a change and its undo, makes undo refuse.
- When a change makes an agent's first settings file, undo takes the file away and leaves its empty folder.
- Not edited, and said so by the look after the change: a Grok Build list over several lines, a TOML path in
  single quotes, a skill without a header (the answer gives the lines to add by hand).
- OpenCode's `metadata["opencode/autoinvoke"]` is read as the design says. OpenCode itself was not asked.

**How it was checked, 26 December**

| Check | Result |
|---|---|
| `blood check`, `blood build --release` | Clean |
| `blood test` on the five parts, with `BLOOD_NO_VERDICT_CACHE=1` | 25 of 25: change 8, facts 4, plan 7, uses 4, view 2. Three of them cut the power at every step of turning off, undo and `set ask` |
| `bash checks/flow.sh` | 6 of 6 parts. The sixth holds one small home per group of findings |
| The real Codex 0.180.0, throwaway home | `set pdf off --agent codex` hides pdf; a table added to its file, then `undo`: pdf is back and the table stayed; `set notes ask` hides notes; `set notes auto` brings it back |
| Read-only on the real home, from the Skill Studio repo | `look` 30 ms, 1,897 bytes. `uses`, every log again with the new read rule: 6.3 s on a busy machine. Claude Code called 226, read 262, typed 92; Codex read 512 (514 before: reads in hidden or too deep folders went), typed 8; Cursor read 47; OpenCode called 202, read 64; pi read 5 |

**Lines**

| What | Lines |
|---|--:|
| The eight parts under `core/` | 3,944: app 1,005, facts 813, uses 703, plan 501, change 342, view 289, disk 186, agents 105 |
| Tests | 639 |
| The flow check | 509 |

## The third part, built on 25 December, 23:10 Eastern

This section says what was added after the second half below, on the same branch. Where they disagree, this
section is right.

**What is new**

- **`set NAME ask` also tells Codex.** Codex does not read the header key. For each copy of the skill that Codex
  reads, the program writes `policy.allow_implicit_invocation: false` into the skill's `agents/openai.yaml`, keeping
  what the file already holds. A file, or an `agents` folder, that was not there is made inside the change's folder
  and swapped in, so `undo` takes it away again. `apply` does the same for an "ask" wish, and also for a skill whose
  author made it only-when-asked (it says how many). Checked with Codex 0.180.0 itself, see below.
- **`set NAME auto` turns a skill back on for every agent.** It takes out the header key, sets Codex's key to true,
  takes the skill out of Claude Code's `skillOverrides`, Codex's `[[skills.config]]`, OpenCode's
  `permission.skill`, pi's `skills` list and Grok Build's `[skills].disabled`, and drops the wish from the wants
  file, also a wish for one agent. An off setting that names the skill through a link is found too. It is one
  change, so `undo` puts all of it back.
- **Folders above the current one.** From `repo/packages/web`, a skill in `repo/.claude/skills` is seen, for the
  agents that look there. The table of agents holds, per agent, which project folders it also looks for in the
  folders above, whether it stops at the repo's root, and whether it finds skills that lie deeper than one folder.
  The evidence is in the next list.
- **A read counts only where the reading agent can load the skill.** Its own global folders, the real folder behind
  a link in one of those, its own project folders in the session's folder or above, and its plugins. Another
  agent's project folder counts only when one of its own folders is a link to it. Below any of these, a skill
  that lies deeper counts by the agent's own rule for nested skills: never for Claude Code, inside grouping folders
  but not inside a skill for OpenCode and pi, anywhere for Codex. Another
  agent's project folder still counts only when one of its own folders is a link to it (the Skill Studio repo links
  `.claude/skills` to `.agents/skills`). For Cursor, which writes no folder for a session, the project is told by
  the name of the folder its transcript is in, which has to match exactly.
- **`look` says more of what needs you.** "Not what you wanted" names the skills for which the wants file asks more
  than the disk has, with the command that fixes it. "Agents disagree" names a skill one agent offers on its own
  while another holds it back. The answer stays under 2 KB: lines that do not fit are counted, and `--json` has all.
- **`history`** lists every change with what was asked and whether it is in effect. **`--preview`** on `set` and
  `apply` prints the files and lines that would change. On `away`, `undo` and `redo` it names what would be moved
  or which change would be taken back or made again. A preview writes nothing.
- **The wants file keeps the person's comments and line order** inside `[skills]` when the program writes it.

**Which agents look in the folders above, and how that is known**

| Agent | Folders above the current one | Nested skills | How it is known |
|---|---|---|---|
| Claude Code 2.1.358 | `.claude/skills` in every folder up to the repo's root | no | Its documents (code.claude.com/docs/en/skills). Its logs here agree: `~/src/.claude/skills`, which is above three repos and outside them, is in none of their lists |
| Codex 0.180.0 | `.agents/skills` and `.codex/skills` up to the repo's root | six folders deep, also inside another skill and behind a link | Asked: `codex debug prompt-input` in a throwaway home, from `repo/packages/web`, listed the skill in `repo/.agents/skills` and the one in `~/.agents/skills/team/lint` |
| OpenCode 2.6.6 | all four of its project folders, up to the top of the disk | inside grouping folders, six deep | Its documents (opencode.ai/docs/skills). Not asked: it prints its skills only to a model |
| pi 1.11.0 | `.agents/skills` up to the repo's root; `.pi/skills` only in the current folder | inside grouping folders, not inside a skill | Its `docs/skills.md` and its code. The same code puts project skills before global ones, which the table now says |
| Cursor | none | no | A guess. Its documents page moved and its command-line agent is not on this Mac |
| Grok Build | none | no | A guess. It is not on this Mac |

**Asked of Codex 0.180.0** in a throwaway home with the skills pdf, notes, `team/lint` and a repo's skill `top`,
from `repo/packages/web`. After each command, `codex debug prompt-input` listed: The same was asked again after
the review fixes, with a link to a group of skills (`team/lint`) and a skill inside a linked skill (`outer/child`):
both are listed by Codex and shown by the program, an off setting written by hand through the link is taken out by
`set lint auto`, and `set child ask` hides `child` from Codex.

| After | Codex lists |
|---|---|
| nothing yet | lint, notes, pdf, top |
| `set pdf ask` | lint, notes, top |
| `undo` (the `agents` folder is gone again) | lint, notes, pdf, top |
| `set notes off --agent codex` | lint, pdf, top |
| `set notes auto` | lint, notes, pdf, top |
| `set pdf ask`, then `set pdf auto` (the key now says true) | lint, notes, pdf, top |

**Measured on this Mac, 25 December 23:07**, from the Skill Studio repo, read-only, 6.3 GB of history:

| Command | Time by the wall clock | Answer |
|---|--:|---|
| `look` | 30 to 50 ms | 1,897 bytes |
| `look --json` | 30 ms | 509 KB, 1,323 rows, 137 from a list alone, 241 skill folders, 15 of them nested |
| `show testing` | 30 ms | |
| `uses`, nothing changed | 70 to 90 ms | |
| `uses`, every log again: 658 Claude Code logs, 282 Codex, 12 pi, 17 Cursor, 1 OpenCode database | 1.7 s on a quiet machine, 5.5 to 6.3 s with a load average near 9 | |

The stricter rule for reads changed the counts on this Mac like this: Claude Code 281 reads to 261, Codex 511 to 514
(three new sessions), Cursor 48 to 47. The 20 that went are Claude Code sessions in the readily repo opening
`.agents/skills/verify-readily/SKILL.md`: that repo has no `.claude/skills`, so Claude Code cannot load that skill.

**How it was checked**

| Check | Result |
|---|---|
| `blood build`, `blood check` | Clean |
| `blood test` on the five parts | 21 of 21: change 6, facts 4, plan 5, uses 4, view 2. The newest: a skill inside a linked skill is read only by an agent that looks inside skills (it counted for pi before). Before that, 20 of 20. New: the settings round trip (off, then on, for five agents), Codex's key, and the wants file's comments |
| `bash checks/flow.sh` | 5 of 5 parts. New cases: Codex's key and its undo, `set auto` after `set off` for every agent, an off setting through a link, a cut skill that was turned off, OpenCode sessions that left its database before a reader change, a repo's skill seen from a folder below, a nested skill, a read by an agent that cannot load the skill, `--preview`, `history`, "Not what you wanted", comments in the wants file |
| The real Codex | The table above |
| Read-only commands on the real home | The table above |
| A review by another model (Codex, `gpt-6.3-astra`), four rounds | Round four, on the nested read fix: the fix and its test were confirmed, and 7 more findings were fixed without another review: a wish written under a folder's name is now the same wish as one under the header's name, Claude Code and OpenCode are told the name of the folder or link they reach a skill through, OpenCode's later rule wins when reading and writing, a Cursor read through a linked project folder counts, and a Codex row written without spaces is found and takes no comment of the next section with it. Round three: 5 findings, all fixed, and those fixes were not reviewed again: a Codex row with its lines in another order or with a comment, a wish kept under one name when a skill's folder and header differ, OpenCode's `"*": "deny"`, read counts for a skill inside a linked skill, and a heading with a comment. Round two: 11 findings about the fixes and about links to groups of skills, all fixed. Round one: 15 findings, all fixed. Among them: taking a skill out of a JSON settings file now stays inside the right object (OpenCode's `permission.bash` kept an entry of the same name), `set ask` after `set off` takes the off settings out, a new settings file keeps the permission bits of the old one, only Codex's `agents` folder comes and goes with a change, a copy in a folder above the repo is not written by `apply`, a preview writes nothing, and Cursor's project must match exactly |

**Decided, with the reason**

- In a repo, `set NAME ask` edits the repo's copy only, as the design says. When a global skill has the same name,
  the answer now says that it was left alone and how to change it.
- `apply` does not touch a repo's skills. Carrying an author's "ask" to Codex there would edit files the repo owns.
- A list or section the program made for one skill (`"skillOverrides": { }`, `disabled = []`) stays behind, empty,
  after `set auto`. Taking it out could take a person's comment with it. `undo` restores the file exactly.

**Still missing or not known**

- OpenCode's, Cursor's and Grok Build's rules were not asked of the agents themselves. See the table.
- pi goes on to the top of the disk when the folder is in no repo. The program stops at the current folder then.
- A repo's skill that Claude Code reaches through a link from `.claude/skills/NAME` to a folder that is no agent's
  folder (`repo/skills/NAME`): a read of the real file is not counted. Global links of that kind are.
- A read in a project that is gone from the disk cannot be checked, so it counts.
- An "ask" wish ends an off setting for the skill, also one the person wrote into an agent's settings by hand.
  To keep it, the wants file has to say so: `pdf = { all = "ask", codex = "off" }`.
- A wish in the wants file cannot say "ask for every agent but Codex".
- OpenCode's rules are read for a skill's own name and for `*`. A pattern such as `internal-*` is not.
- Two lines for one skill in a wants file written by hand, one under its folder's name and one under its header's:
  see "The fourth part". `apply` now refuses them when they differ.
- Not seen on this Mac, so not verified: a typed skill in OpenCode, and a Codex call through a `skills` tool.
- Wishes saved by the first build in `desired.json` are not read. That build never ran on a real home.

**Lines**

| What | Lines |
|---|--:|
| The eight parts under `core/` | 3,567: app 865, facts 735, uses 691, plan 499, view 290, change 200, disk 180, agents 107 |
| Their package files | 58 |
| Tests | 552 |
| The flow check | 366 |

## The second half, built on 25 December, 22:30 Eastern

Everything below this section describes the first build of 03:30. This section says what was added since, on the
branch `feat/blood-off-by-setting`. Where the two disagree, this section is right.

**What is new**

- **The agents' own lists.** `facts` reads the newest skill list each agent wrote down for the current folder:
  Claude Code's `skill_listing` record, Codex's `<skills_instructions>` message, pi's `<available_skills>` section
  and OpenCode's `instruction_blob` rows (through the system's `sqlite3`, opened read-only). `view` keeps two answers
  per agent and skill: `rule` (what the rules say about the disk) and `given` (described, shortened to N characters,
  name only, absent, or not known when the agent wrote no list). A skill of a plugin or a built-in one is a row from
  the list alone, with no rule. The text answer says what fills each list, in characters, and where rule and list
  disagree: the skill or the settings changed after that session, the list was full (with the
  `skillListingBudgetFraction` line that makes room), or nothing changed, so a rule in the table of agents is wrong.
- **Skills of the current folder.** The folder the program is started in is read beside the home folder, by each
  agent's own project folders and order. `set NAME ask` on a repo's skill edits the repo's copy and stores no wish.
  `set NAME off` on a repo's skill is refused, because off lives in an agent's global settings.
- **The wants file.** `~/.agents/wants.toml` holds a `[skills]` section: `pdf = "ask"`, `pdf = "off"` or
  `pdf = { all = "ask", codex = "off" }`. `apply` makes the disk match it again, and a second run does nothing.
- **Uses by every agent, typed, called and read apart.** A session counts as a read when the agent opened the
  `SKILL.md` it can see with its own tool, or printed it with `cat`, `head`, `tail`, `nl`, `less`, `more`, `bat` or
  `sed -n`. "Can see" means the file is in a skill folder under the home folder, under the session's folder or a
  folder above it, or in a plugin the home folder holds. A command that only names the file (`ls`, `git diff`,
  `rg`, `find`, `stat`, `wc`) does not count, and neither does a copy in a source repo or in another repo. Readers exist for Claude Code, Codex, pi and Cursor logs and for OpenCode's
  database. An agent with no history is reported as unknown. The index is a record, one file per machine under
  `~/.agents/skill-studio-blood/uses/`: a log is read again only when its size or time changed, and a log that is
  gone keeps its uses. `look` and `show` print the last counts without reading a log.
- **The table of agents**, checked on 25 December. Each row says the version, the date and how it was checked.
  Codex 0.180.0 was asked with `codex debug prompt-input` in a throwaway home: it keeps both skills that share a
  name. OpenCode names a skill by its folder and needs no name in the header. pi's settings are in
  `.pi/agent/settings.json`.
- **Undo and redo.** A change's name has three digits of milliseconds, so names sort by time. `redo` makes again the
  change undone last, so undo, undo, redo, redo ends where it began. A new change sets older undone ones aside
  (`<id>.dropped`), so they cannot come back by surprise. Both commands say what they took back or made again.

**Measured on this Mac, 25 December**, 183 skill folders seen from the Skill Studio repo, 6.2 GB of history:

| Command | Time | Answer |
|---|--:|---|
| `look` from the Skill Studio repo | 47 to 58 ms by the wall clock, on a busy machine. It reads every Claude Code log of the folder that changed after the newest list | 1,952 bytes |
| `look --json` | 16 ms | 440 KB, 1,280 rows, 152 of them from a list alone |
| `show testing` | 16 ms | |
| `uses`, nothing changed since the last run | 45 to 65 ms | 171 skills |
| `uses`, from an empty index: 651 Claude Code logs, 270 Codex, 12 pi, 17 Cursor, 1 OpenCode database | 3.2 s, and 4.4 s with a load average of 13 | |

The times of the first three rows are the wall clock less about 20 ms that the timing script itself takes.

**Do the answers agree with the logs?**

- Claude Code's list for the Skill Studio repo: 182 skills in 64,684 characters, of which 91 global (25,621), 3 of
  the folder (1,209), 16 built in (6,559) and 72 from plugins (31,295). That is the design's table, to the
  character. No rule disagrees with that list.
- Uses, against a second program in Python that parses every line whole, reads Codex's commands from the model's own
  calls instead of the finished-command events, and has its own copy of the rule: Claude Code typed 92, called 205,
  read 265 and Codex typed 8 are equal for every skill and session. Codex read is 474 in the program. The script
  misses four of those, which are real: the model built a `cat` command from variables, so only the finished
  command names the file. The script also counted 7 paths whose name is a shell variable or a pattern, such as
  `$s`, which the rule leaves out.
- Not compared: OpenCode (266 uses), Cursor (48) and pi (5) have no second count.

**How it was checked**

| Check | Result |
|---|---|
| `blood build`, `blood check` | Clean |
| `blood test` on `core/change`, `core/facts`, `core/plan`, `core/uses`, `core/view` | 17 of 17: 6, 4, 2, 3 and 2. One is a round trip of the wants file over 300 random sets of wishes |
| `bash checks/flow.sh` | 5 of 5 parts, in a throwaway home with a repo inside it and the histories of five agents |
| A review by another model (Codex, `gpt-6.3-astra`), three rounds | 12 findings, then 8 and 5 about the fixes. Fixed, except: wishes saved by the build of this morning in `desired.json` are not read (accepted by the reviewer, that build never ran on a real home), and the three open ones under "Still missing" |
| Read-only commands on the real home | The table above |

**Still missing or not known**: see the list in "The third part" above. It replaces the one that stood here.

**Lines**

| What | Lines |
|---|--:|
| The eight parts under `core/` | 2,988: app 815, facts 721, uses 551, view 286, change 191, disk 178, plan 146, agents 100 |
| Their package files | 58 |
| Tests | 430 |
| The flow check | 292 |

## The answer

- **What it is.** One program of 1.0 MB, written in Blood, in eight small parts and 1,097 lines. It says which coding
  agent sees which skill and why, counts how often Claude Code used each skill, and turns a skill off and on again.
  One function makes a change, undoes it, redoes it, and cleans up after a crash.
- **It is the first half of the design.** The design changed while I built. Its second half is not started: the edit
  that sets one key, "only when I ask", the file that stores what you want, `apply`, the skill lists that agents write
  down, and skills of the current folder. See [What it does not cover](#what-it-does-not-cover).
- **It is fast enough to need no cache.** On the same real library, a full look takes 16.7 ms against 120 ms for
  Skill Studio 0.5.5, and counting uses takes 166 ms against 1,104 ms. See [Measurements](#measurements) for what
  makes that comparison unfair in each direction.
- **A change survives a power cut.** In 1,248 simulated power cuts during "turn off" and "undo", the skill came out
  wholly on or wholly off every time.
- **I have no disagreement with the design's seven decisions.** [For the architecture thread](#for-the-architecture-thread)
  lists nine things that building it showed. Two of them say a sentence in the design is stronger than the code can be.

## Try it

```sh
. ./env.sh                                            # the project's own Blood 0.0.22
blood build app.main -o out/skill-studio --release    # 2 seconds
blood test core/change/change_tests.blood             # 3 tests, 2.6 seconds
sh checks/flow.sh out/skill-studio                    # the real program in a throwaway home folder

out/skill-studio                 # who sees what, and what is broken or doubled
out/skill-studio show pdf        # one skill: what each agent makes of it, and why
out/skill-studio uses            # Claude Code sessions that typed or called each skill, last 30 days
out/skill-studio set pdf off     # turn it off for every agent
out/skill-studio undo            # take that back (also: redo)
out/skill-studio --json          # every row, for programs
```

It reads the home folder named by `HOME`. Point `HOME` at a copy to try the commands that write.

## What it covers

| Part | Lines | What it does | May touch |
|---|--:|---|---|
| `core/disk` | 150 | Two services. `Read` looks. `Change` swaps two paths or keeps a new file, and cannot delete. Also the hash git gives a file or a folder | files |
| `core/agents` | 63 | One row per agent: Claude Code, Codex, OpenCode, pi, Cursor, Grok Build | nothing |
| `core/facts` | 232 | Reads folders, links, headers and Claude Code's settings into flat tables | `Read` |
| `core/view` | 102 | For each agent and skill: what the agent makes of it, and the cause | nothing |
| `core/plan` | 46 | "Turn this skill off" as a list of paths to move, or a sentence saying why not | nothing |
| `core/change` | 125 | Saves a change, then settles it. Undo, redo and crash clean-up are the same function | `Read`, `Change` |
| `core/uses` | 169 | Session logs to counts | `Read` |
| `core/app` | 210 | The commands, as text and JSON | all of the above |

**Looking.** A folder that an agent reads is compared by its real path, so `~/.claude/skills`, which is a link to
`~/.agents/skills` on this Mac, is read once. Each skill gets one of five answers per agent: on its own, only when
asked, off, hidden by another skill with the same name, or broken. Every answer names its cause, such as
"`disable-model-invocation` in its SKILL.md". Two folders with one name are listed as the same or different, by the
hash git would give them.

**Counting uses.** One use is one Claude Code session in which a skill was typed by you or called by the agent. A
helper agent counts inside its parent's session. Logs are read at any depth. A typed name counts only if a skill has
that name, so `/compact` is not listed. A session that was continued from another starts with a copy of the other's
lines, and those copies are not counted again. The program searches the raw bytes for two markers and decodes only
the lines that hold one.

**Changing.** A change is a list of edits, saved in its own folder before any edit is made. The folder's name says
how far the change got: `<id>.undone` when it is not in effect, `<id>.open` while it is being made or after a crash,
`<id>` when it is done. To settle a change on a side, the program looks at each edit: already there, skip; on the
other side, exchange the two paths; on neither, something else changed it, so report it and touch nothing. Every
command that writes takes one lock and first takes back any change that did not finish.

## What it does not cover

**The second half of the design**, in the order the review gives:

1. The skill lists that agents write down. Without them the program shows only half of what Claude Code gives its
   model: skills from plugins and built-in ones are missing.
2. Skills of the current folder. It reads the home folder only.
3. The edit that sets one key, `set <skill> ask`, the file that stores what you want, and `apply`. The only command
   that writes is `set <skill> off`, and it works by moving folders. The design has dropped that way of turning a skill
   off, because an installer puts the folder back.
4. Uses counted when a skill is read as a file. Uses by the five agents other than Claude Code. The record of old
   counts that outlives the logs.
5. The table of agents is from 1 October. The review names three rules that changed since.

**Smaller things the design asks for:**

- After a change, the answer comes from what the settle function did, not from a second look at the disk.
- `undo` stops when one path was changed by something else. It does not offer to do the rest.
- Logs are mapped into memory whole. The design reads them in pieces.
- `set <skill> auto`, `away <path>`, `history`, `--preview`, `--agent`.
- A typed name of a skill from a plugin is dropped, because the program cannot see plugins yet.

**Left out on purpose, and not planned here:** installing and updating, lock files, the server for agents, the
window, and repairing a damaged header.

## Where it differs from the design

The review looked first at the build of 03:02 and then at a newer one. Four of its findings were small and inside
code that already existed, so I fixed them:

| The review said | Now |
|---|---|
| A helper agent counted as a session of its own: `emil-ui-review` showed 30, the design says 23 | It counts with its parent. The program now says 23 |
| 178 of 522 logs were left out, those of agents started by a workflow, and the answer did not say so | Logs are read at any depth: 520 logs on my copy |
| `/usage`, `/compact` and `/context` were listed as skills | A typed name counts only if a skill has that name |
| `dev-servers` and `full-send` were one too high, because one session was continued from another and carries its lines along | A copied line is skipped. The program now says 17 and 2 |

Three differences remain:

- **Off is still a folder that moves.** The code that plans this is 46 lines (`core/plan`), plus one field in
  `facts`. The edit it uses, an exchange of two paths, stays in the design for `away`, so the settle function and its
  power-cut tests carry over as they are.
- **The size of what each agent loads is still worked out**, by adding up names and descriptions. The design reads it
  from the agent's own list.
- **Reading a skill as a file is not a use yet.** The heading of the `uses` answer says so.

## Measurements

**Input.** A copy of the real skill folders and of the real Claude Code logs. It holds 210 skill folders that an
agent reads directly, with 205 names, and 520 logs of 1.87 GB, all from the last 30 days. It holds 292 `SKILL.md`
files in all: 75 lie deeper inside another skill's folder and 7 in Codex's built-in `.system` folder, and neither
program lists those. The copy was made with `cp -c`, which shares the bytes with the original and keeps file times
and links. A hash over the name, size and time of every file was the same before and after the runs.

**Method.** Skill Studio is the published program, version 0.5.5, fetched with `npm pack` and never installed. It
ran only in its read-only mode for a given folder (`--fixture`), with a scrubbed environment, and inside the macOS
sandbox with the network blocked and the real home folder unreadable. The prototype ran inside the same sandbox. Each
command ran 10 times after one warm-up run, and the commands took turns. The load average was 3 to 4, from other
agents on the machine.

| Command | Middle run, ms | Slowest of 10, ms | CPU, ms | Peak memory, MiB |
|---|--:|--:|--:|--:|
| Skill Studio `scan` | 120.2 | 128.1 | 255.1 | 95.1 |
| Skill Studio `diagnose` | 122.3 | 127.6 | 254.1 | 95.2 |
| Skill Studio `conflicts` | 114.1 | 121.3 | 244.5 | 81.8 |
| Prototype, the text answer (1 KB) | 16.4 | 25.1 | 14.9 | 3.7 |
| Prototype, `--json` (302 KB) | 16.7 | 18.7 | 15.0 | 4.0 |
| Prototype, `hashes`: a look, and git's hash of all 210 folders | 41.7 | 46.0 | 143.4 | 28.0 |
| Nothing: `/usr/bin/true` in the same sandbox | 7.9 | 14.3 | 6.6 | 0.9 |
| Skill Studio `usage`, 343 logs, 1.57 GB | 1,104.4 | 1,186.3 | 1,108.2 | 287.4 |
| Prototype `uses`, 520 logs, 1.87 GB | 165.5 | 174.9 | 675.4 | 264.0 |

Turning a real skill off and on again, on the same copy, on a real disk with every flush: `set cua-driver off` moves
three paths in 47.2 ms (middle of 7 runs), and `undo` takes 33.9 ms. After 7 rounds, all 15,278 files and links were
as before in type, permission bits, size, time and link target.

Size on disk: Skill Studio's command-line program is 40,581,296 bytes. The prototype is 999,785 bytes.

**What makes the comparison unfair**

- Against Skill Studio: a scan there does more. It hashes every file, counts tokens, and reads lock files and plugin
  folders. The prototype reads none of those.
- Against Skill Studio: `--fixture` has no cache. In daily use its `usage` keeps one and reads only what changed, so
  1,104 ms is its first read, not its usual one.
- Against Skill Studio: its `usage` reads on one thread, the prototype on all cores. By CPU time the gap is 1.6
  times, by the clock 6.7 times.
- Against the prototype: it read more logs, 520 against 343, because it also reads the logs of workflow helpers.
- Against the prototype: Skill Studio was asked for counts only and printed about 1 KB. The prototype printed every
  row.
- For both: the files were already in memory. An earlier first read of 1.57 GB of logs by the prototype took 1.8 s.
  I did not time a first read by Skill Studio.

**Do the answers agree?**

- Names: the same 205.
- Folders: Skill Studio lists 390 copies, the prototype 210. Skill Studio counts the 180 folders behind the
  `~/.claude/skills` link twice. All 210 are in its list.
- Doubled names: Skill Studio reports one conflict, `frontend-design`. That is the prototype's one name with
  different content. Two more names, `ardia` and `cua-driver`, have two identical copies.
- Uses, by Skill Studio's own rule: an earlier build counted like Skill Studio, and all 205 counts were equal.
- Uses, by the design's rule: the final build differs from Skill Studio for 12 of 205 skills. Eleven are lower,
  because a helper agent is no longer a session of its own and a copied line is no longer counted. One is higher,
  `testing` with 29 against 28, from a log Skill Studio does not read. A second program, written in Python, gives the
  same number as the final build for all 36 skills that have a use. It reads the logs in its own way and finds a
  copied call by the call's id, not by the mark the program uses. The review names four of these numbers, and the
  program gives each: 29 for `testing`, 23 for `emil-ui-review`, and one less than before for `dev-servers` (17) and
  `full-send` (2).
- Not used: Skill Studio lists 133 skills, the prototype 147. The 14 extra are exactly the skills whose only use was
  being read as a file.
- Skill Studio also reports 12 issues that have no counterpart here: 6 notes about the format that are switched off,
  4 rows in a lock file without a folder, 1 linked folder, and 1 skill that differs from its install record. The
  prototype reads no lock files and reports only what stops an agent from loading a skill.
- Not compared by me: what each agent sees, row by row. The review compared the prototype's rules with the lists that
  Claude Code and Codex wrote down. All 91 skills the rules call offered were in those lists, and none of the 89
  others.

## How it was checked

| Check | Result |
|---|---|
| `blood check`, `blood build` | Clean. `blood lint` still has 13 findings, listed in the language log |
| `blood test`, also with the memory checker (`--asan`) | 3 of 3 |
| Power cut at every step of "turn off" | 22 steps, 720 checks, no bad state |
| Power cut at every step of "undo" | 16 steps, 528 checks, no bad state |
| Five breaks made on purpose in the write path | Four were caught by the tests. One was not, see finding 3 |
| `checks/flow.sh`: the real program in a throwaway home on a real disk | Passes. It fails on the builds from before the four fixes |
| Folder hash against `git add` and `git write-tree` | 210 of 210 real folders equal |
| Uses against a second program | 36 of 36 counts equal |

The three tests are one round trip in memory and the two power-cut tests. The power-cut tests do not ask the code
what it did. After each cut they run the clean-up, then look at the disk: the skill's folder and its link are both
where an agent reads them, or both put away, and no change is left open.

The flow check builds a small home folder, then runs: look, count uses, turn a skill off, undo, redo, undo. After
each undo it compares every path's type, permission bits, link target, size, time and content with the start.

## For the architecture thread

These are facts from building. None of them argues against a decision.

1. **"Each flip is one system call that swaps two paths" does not hold when one side is empty.** Then the program
   checks that the target is free and renames. Blood's file service has no rename that fails when the target exists.
   The design reaches this case twice: `away <path>`, and the first `agents/openai.yaml` for a skill. The ways out are
   to accept it, to make an empty placeholder and exchange with that, or to call the system below the file service,
   where the simulated disk cannot follow. The review files it under rare cases, and I agree. The sentence should say
   so.
2. **"After undo, every byte is back" is true. "Every time is back" is not.** Files keep their time and permission
   bits through a swap. A folder's own time changes when something moves out of it and back. With key edits, the
   skill's file will get a new time on `set` and another on `undo`. This matters only if an installer or an agent uses
   times to decide that something changed.
3. **The simulated disk does not see every missing flush.** I removed the flush of the two folders above a newly
   saved change. All tests still passed. So that flush rests on reading the code, as `blood-fit.md` already suspects.
   The other four breaks were caught: no "open" mark, no flush after a swap, the record not flushed, no clean-up.
4. **The cost of a change grows with the number of paths.** Each exchange flushes two folders. Three paths took
   47.2 ms in all, and the design measured 6.4 ms for one exchange. The budget of 150 ms is written for one skill.
   `set` on a source with 50 skills is about 100 key edits. By these numbers that is about 0.7 seconds. I did not
   measure it.
5. **Hashing every folder is cheap.** It adds 25 ms to a look, on all cores. So "a look does not hash files" is a
   choice. But a local hash has little to be compared with: dotagents' `agents.lock` stores a commit, not a folder
   hash, for 104 skills here, and `.skill-lock.json` has 6 rows. "Edited since install" needs the upstream folder.
6. **The record of old counts is needed as a record, not for speed.** Reading 1.87 GB from the start takes 166 ms
   when the files are in memory. All 520 logs here are younger than 30 days, so skipping by date saves nothing.
7. **The package file cannot hold the "may touch" column.** A package may not depend on one with more permissions,
   so `view` and `plan` list the file permission only because `facts` has it. The function signature is what is
   checked, as the design says.
8. **A plan without the disk works for key edits, and only partly for swaps.** The record of what a path held before
   is a hash for a folder. Facts hash only folders that share a name. So the prototype takes that record when the
   change is saved, not when it is planned. For key edits the old value is already in the facts.
9. **"Read as a file" needs a written rule before it is built.** Skill Studio's rule finds 14 skills on my copy whose
   only use was a file read. The review's own script finds 26 on the live home. That is two rules and two answers,
   which is how three tools once gave 24, 134 and 29 for one skill.

## Rare cases, left alone

Each of these is unlikely in a month of normal use, and none loses a skill, because nothing is deleted.

- A power cut during the clean-up after a power cut. It runs the same settle function, and was not tested by itself.
- The very first run creates the folders `~/.agents/skill-studio-blood/changes`. Those two new names are not
  flushed, only the change saved inside them.
- Another program creating a path in the instant between the check and the rename (finding 1).
- A file that cannot be read is left out of a folder's hash, so two copies could be called the same.
- A log that an agent shortens while it is mapped would end the program.

## Lines of code

| What | Lines |
|---|--:|
| The eight parts under `core/` | 1,097, of which 908 are code and the rest comments and blank lines |
| Their package files | 55 |
| Tests (`core/change/change_tests.blood`) | 112 |
| The flow check (`checks/flow.sh`) | 66 |
| Language probes under `explore/`, not part of the program | 493 of Blood, 64 in other languages |

The design's budget for the first version is 5,000 lines without tests.
