# Blood fit

What Blood can and cannot do for [this design](architecture.md), on 25 December 2026. Checked with version 0.0.22 on
an Apple silicon Mac.

## The answer

**Blood fits the shape of this program. It is not ready to be trusted with other people's files.**

- Use it now for the parts that only read: what each agent sees, and counting uses. A mistake there costs one wrong
  answer.
- For the parts that write, use it on the owner's own Mac, where every change keeps what it replaced.
- If strangers had to rely on it next month, I would write the same design in Rust. The design does not depend on the
  language, and speed is not a reason to choose: see [Is it faster?](#is-it-faster).

## How finished it is

- The source has been public since 22 December. Four releases came in the first 33 hours. Version 0.0.21 removed about
  30 public functions and changed about 130. Its own list says 679 and 513, but most of those only got a longer name.
- There are about 1,600 open issues. 14 have the highest priority, 13 are labelled as wrong code from the compiler and
  7 as data loss. Nearly all were filed in three days, so this also shows how many people are trying it.
- The project promises no compatibility before version 1.0 and takes no pull requests from outside.
- Its own security policy says the ownership checker "still accepts some unsafe programs".
- Its automatic checks test the libraries on Linux only. So I ran four of those test suites on this Mac. Files: 93 of 94
  pass. Simulated disk: 71 of 71. TOML: 79 of 79. YAML: 25 of 25. The one failure is known: two kinds of lock on one
  file get in each other's way on a Mac ([#179](https://github.com/anomalyco/blood/issues/179)). This design uses one kind.

## What fits well

- **A signature says what a function may touch.** `needs { Read }` in a signature is checked by the compiler. That is
  the "may touch" column in the design.
- **A simulated disk that loses power.** One call, `std.sim.sim_fs_cut_sweep`, runs an operation, cuts the power before
  and after each write, and tries 16 outcomes for each cut. My sketch of `settle` passed 2,272 such checks, and the
  same test caught a bug I planted. This is the best reason to use Blood here.
- **The file calls the design needs are in the standard library**: swapping two paths in one step, a real flush to the
  disk, locks, and looking at a link without following it.
- **Flat tables that point by index** are how the language wants data to be kept, and that is how the design keeps it.
- **Small and quick.** The prototype is one file of 1 MB. Checking a small package takes 0.3 seconds, and building and
  testing it 0.9.

## Mistakes it does not catch

I ran five patterns that open issues describe. **All five compile without a warning, and all five give a wrong
result**:

| Code | What happened | Issue |
|---|---|---|
| `length(v, add(mut v))` | The first argument saw the change made by the second: 1, not 0 | [#917](https://github.com/anomalyco/blood/issues/917) |
| `at += read(mut at)` | What `read` wrote to `at` was lost: 10, not 11 | [#1215](https://github.com/anomalyco/blood/issues/1215) |
| `let p = ps[0]` then `p.hp = 2` | It changed a copy. The list still held 1 | [#649](https://github.com/anomalyco/blood/issues/649) |
| `call({ => total(v) }, wipe(mut v))`, where `call` is marked `@inline` | The closure saw the later change: 300001, not 6001 | [#1765](https://github.com/anomalyco/blood/issues/1765) |
| `v[i] + f()?`, with `i` out of range | When `f` failed, the wrong index went unnoticed | [#3996](https://github.com/anomalyco/blood/issues/3996) |

Three more are fixed in the source but not in 0.0.22, the newest version. I ran those too, and all three still go wrong:

- A block in braces right after `if x is .A { }` is skipped without a word ([#4410](https://github.com/anomalyco/blood/issues/4410)).
- `f(mut if c { a } else { b })` changes a copy ([#1982](https://github.com/anomalyco/blood/issues/1982)).
- So does `let c = if x { a } else { b }`, followed by a change to `c` ([#2791](https://github.com/anomalyco/blood/issues/2791)).

So these are the rules for our code:

1. One change per statement. Never read a value and change it in the same expression.
2. Change an element in place, as in `ps[0].hp = 2`, never through a `let`. Never choose with an `if` what to change.
3. Tables own their text and point by index. Nothing stores a borrowed view.
4. On data from outside, use the forms that can fail (`get`, `checked_add`), not `v[i]` and `+`.
5. `blood check` is not enough, because it skips a part of the ownership rules
   ([#2614](https://github.com/anomalyco/blood/issues/2614)). The gate is `blood test` and `blood build`. Tests also run
   with the memory checker (`--asan`).

## Limits, and what the design does about them

| Limit | What we do |
|---|---|
| A failed run-time check ends the process, skips clean-up and cannot be caught | One short process per question. A change is saved before it starts, and the next run cleans up |
| Encryption for the network is unaudited and speaks only TLS 1.3 | No network at all. If fetching comes later, the system's `git` does it |
| Reading a database that another program has open can lose a row that program saved ([#4048](https://github.com/anomalyco/blood/issues/4048), fixed after 0.0.22). A second package changes the mode of a database it opens ([#4261](https://github.com/anomalyco/blood/issues/4261)) | The system's `sqlite3` reads OpenCode's history, read-only |
| A JSON file cannot be edited in place. The YAML package only reads, or rewrites the whole text without its comments | Our own "set one key" edit works on byte positions, parses the result again, and refuses what it cannot do safely. The TOML package does this well |
| Three calls replace a file. `write` flushes and keeps the permission bits, `write_atomic` does not flush, `write_durable` loses the bits. None keeps what it replaced | Our own `keep` and `swap`, so the old file is still there. Permission bits are tested on a real disk |
| `rename` replaces what is at the target, and no call refuses to | `swap` looks first and renames only onto an empty path. If another program puts a file there in the same instant, that file is lost. This is rare and left alone |
| Listing a folder leaves out names that are not valid text | List with the raw names, and show such a name as something that could not be read |
| Mapping a file into memory ends the process if another program shortens that file. Reading big files whole keeps their memory ([#3338](https://github.com/anomalyco/blood/issues/3338), fixed after 0.0.22) | Session logs are read in pieces |
| The simulated disk knows nothing of permission bits or of other programs that write at the same time, and it counts a new folder as saved at once | One test per command on a real disk. `swap` looks at what came out. `keep` also flushes the folder above, which has to be checked by reading the code |
| In a window you cannot type into a text of several lines ([#2249](https://github.com/anomalyco/blood/issues/2249)) or add your own menus ([#4132](https://github.com/anomalyco/blood/issues/4132)). Nothing builds a signed app | A window comes later, in Swift. It starts this program and shows its JSON |
| Builds for Intel Macs fail ([#179](https://github.com/anomalyco/blood/issues/179)). A program needs macOS 15 unless it is built with another setting | Apple silicon only |
| No formatter. Some pairs of `blood` commands in one checkout cancel each other, such as two builds ([#3159](https://github.com/anomalyco/blood/issues/3159)). A link inside a package stops every command ([#4052](https://github.com/anomalyco/blood/issues/4052)) | One command at a time. Tests make their links in a temporary folder |
| Each release may break the code | Pin the compiler with `toolchain:` in `workspace.blood`. One outside package, TOML |

## Is it faster?

**Not in a way that matters here. The redesign is what makes it fast.**

- The one careful outside test let AI models rewrite a Rust library in Blood, and then moved the two best designs back
  to Rust. One gave 1.3 times the speed in Blood and 1.4 in Rust, the other 2.2 and 2.7. The author's conclusion is
  that most of the gain came from the redesign ([Sulat, 23 December](https://news.sulat.com/2026/12/23/blood-compiler/)).
- The thread [Xbox lab: 3D game collection with Blender and Three.js](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:launch:6e13d7b49568e6298c21c70153a102b44f81e8206e55dab1f64b2fa8ebd49ee0)
  ran one loop 2.2 to 2.5 times faster in Blood than in JavaScript, with the same results. That compares with
  JavaScript, not with Rust.
- In this program most of the time goes to the disk. A plain C program needs 49 to 93 ms to read 432 skills in 2,006
  folders on this Mac, so no language would take much less.

## When to look again

Trust Blood with other people's files when three things are true: the patterns above are refused or give the
right answer, the security policy drops its warning, and one month passes in which an upgrade does not break this
program.

## What was run, and what was only read

- **Run by me on this Mac, with 0.0.22:** the eight patterns, the types in the design, my sketch of `settle` on the
  simulated disk, and Blood's own tests for files, the simulated disk, TOML and YAML.
- **Run by the thread
  [skill-studio-blood: Fable prototype of the redesigned core](t3-thread://v2/49e92579-f3e4-4d4f-867f-1b7ca5120326/mcp:launch:9007bc6066837eb2767790cd2c7827f6a21fca61a4f9db974dc6a77a8adf7ae1):**
  walking folders, reading headers, hashing, reading logs, and settling a change through power cuts.
- **Only read,** by five agents (Fable) in the source, the documents and the issue tracker: everything else on this
  page. They read newer source than the release. So a sixth agent (Opus) compared all 135 of their claims with the
  source and with 0.0.22: 104 hold, and 31 needed a correction. This page has the corrections that concern it. I looked
  up again the issues linked here.
