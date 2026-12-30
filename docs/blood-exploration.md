# Blood, tried by hand

What I ran with Blood 0.0.22 on this Mac (Apple silicon) on 25 December 2026, and what came out. Everything here
was run, not read. For a judgment of the language, with the mistakes it compiles without a warning, see `blood-fit.md`
by the architecture thread. This page is the log behind my part of it.

## The answer

**Blood could do every part of this job that I tried.** It walks folders, reads YAML headers, hashes a folder the way
git does, searches 1.9 GB of logs on all cores, and builds a 1 MB program that starts in 4 ms. Its simulated disk let
me show that a change survives a power cut at each step, which is the one thing here that Rust would not give for free.

**What it could not do, or made slow, is short:** no WebAssembly build on this Mac, no "rename only if nothing is
there" in its file service, tests that use files cannot run in its interpreter, and a list of small language rules
that each cost one failed build. The list is under [What did not work](#what-did-not-work).

## Setup

- Free disk before the install: 19 GB. The official installer was run with `--root <project>/.toolchain/blood
  --version 0.0.22`, so nothing was written to the home folder. Today `.toolchain` is 235 MB, with the compiler, the
  standard library and two fetched packages, and the project's build store `.blood` is 124 MB. Both are git-ignored.
- `. ./env.sh` puts that toolchain on the path for one shell.
- The toolchain ships its own manual (`blood guide <topic>`, 15 topics) and a skill file for agents
  (`.toolchain/blood/toolchains/v0.0.22/share/skill/SKILL.md`). Those two were enough to write everything here.
- On the machine: Apple clang 21, Node 26, Bun and Deno. No `wasm-ld`.

How long the tools take, on this project:

| Step | Time |
|---|---|
| `blood new hello` | 0.06 s |
| `blood check` of one file | 0.4 to 1.7 s |
| `blood build` of the prototype, optimized | 2.1 s (10 s of CPU on all cores) |
| `blood test` of the prototype's three tests, two of them power-cut sweeps | 2.6 s. With the memory checker (`--asan`): 4.8 s |
| First run of a new test file | 15 s, because it builds what the tests depend on |
| Start of a built program | 3 to 4 ms |

## What I ran

Each probe is one small file under `explore/`. Build one with `blood build <namespace>.main -o out/<name>`, for
example `blood build explore.scan.main -o out/scan`.

| Probe | What it tries | Result |
|---|---|---|
| `explore/walk.blood` | List a folder tree and find every `SKILL.md` | Passed the checker on the first try. 201,841-byte program. Found 255 files under `~/.claude/skills` in 0.105 s |
| `explore/reject/ownership.blood` | Eight programs that are unsafe on purpose | All eight refused, see below |
| `explore/frontmatter.blood` | Read the YAML header of every skill with the `yaml` package, print JSON | 255 real files to 145,806 bytes of JSON in 0.136 s. 433,784-byte program |
| `explore/scan.blood` | Map each session log into memory, search the bytes, on all cores | 496 logs, 1.75 GB: 71 to 77 ms on 12 cores, 230 to 250 ms on one. `ripgrep` on the same files: 75 to 88 ms. Node 26 on one thread: 755 to 806 ms |
| `explore/ffi/` | A library that C, Bun, Deno and Rust can call | Works from all three, see below |
| `explore/traps.blood` | What a failed run-time check looks like | A message with file and line, then exit code 101 |
| `explore/treehash.blood` | One BLAKE3 hash per skill folder | 182 folders, 7,529 files, 170 MB: 0.34 s warm, 1.16 s cold, one thread |
| `explore/moves.blood` | Put a folder away and back with one rename, tested on the simulated disk | The first version lost data in the test. The fixed one passed |

`blood check` over the whole workspace prints "8 definition(s) refused". That is the second probe doing its job. To
check the real code, name the files.

## What Blood could do

**Refuse unsafe code.** The eight programs: use a value after it was moved; change a value through a read-only
borrow; return a view that outlives its owner; push to a list while a view of one element is alive; change a list
while looping over it; pass one value to a call both to read and to change; slice a list after its owner was replaced;
keep a view into a map across an insert. Each message names both places in the code and suggests a fix. The
architecture thread found other patterns that are accepted and give wrong results. None of mine was.

**Say in a signature what a function may touch.** `fn off(f: facts.Facts, home: str, name: str) -> Planned` has no
`needs` row, so the compiler will not let it reach a file. `needs { disk.Read }` lets a function look and not write.
The prototype's service for writing has two operations, `swap` and `keep`, and nothing that deletes.

**Simulate a disk that loses power.** `std.sim.sim_fs_cut_sweep()` runs an operation, cuts the power before and
after every step that changes the disk, and for each cut tries several ways the unsaved data can come out. A test
supplies three functions: set up, run, and check afterwards. The check may itself write, so it can run the clean-up
a real program would run after a crash.

- My first put-away code wrote its record without flushing. The sweep failed it at once: 6 steps, 208 checks, and even
  a finished run could lose the record.
- With the record flushed before the rename: 10 steps, 336 checks, all good.
- The prototype's `apply`: 22 steps, 720 checks. Its `undo`: 16 steps, 528 checks. No bad state.

**Read and search fast.** The scan probe is as fast as `ripgrep` on the same files. Memory-mapped files, a byte
search, and `std.tasks.par_map` over a thread pool were each one line.

**Do the job's small needs from the standard library.** JSON in and out, SHA-1 (so a folder's hash is the one git
gives it; 210 of 210 real folders matched `git write-tree`), BLAKE3, hex, time in RFC 3339, file locks, symlinks
read without following, an atomic exchange of two paths, and a flush of a file or a folder to the disk. One outside
package was needed, `yaml`. `blood pkg add yaml` pins it by commit and hash in `package.lock`.

**Build small programs.** 0.2 MB for the walker, 1.0 MB for the whole prototype.

**Stop on a bad index or an overflow.** `blood trap: bounds_check in explore:explore.traps.pick at
explore/traps.blood:4: index 7 out of bounds for len 3`, a backtrace of addresses, exit code 101. A failure nobody
caught gives exit code 1.

### Calling Blood from other languages

A package with `ffi: Ffi { symbols: ["probe_*"] }` builds into a library with a C header written for it.

```sh
blood build ffiprobe --emit cdylib --emit-header out/ffiprobe.h -o out/libffiprobe.dylib     # 184,862 bytes, 2.8 s
bun explore/ffi/hosts/bun.mjs ~/.claude/skills                                               # 255 skills in 19 ms
deno run --allow-ffi --allow-read explore/ffi/hosts/deno.ts ~/.claude/skills                 # the same, 17 ms
blood build ffiprobe --emit staticlib --emit-header out/ffiprobe_static.h -o out/libffiprobe.a   # 641,128 bytes
mkdir -p out/static && mv out/libffiprobe.a out/static/
rustc -O explore/ffi/hosts/host.rs -L out/static -l static=ffiprobe -o out/rust-host         # 690,696 bytes, works
```

Keep the two libraries in different folders. With both in one, `rustc` picked the dynamic one and the program did
not start. The exported function must provide its own file service inside (`provide { std.sys.SystemFs }`). Node 26
has `node:ffi` behind a flag. I did not try it.

## What did not work

**In the standard library**

- The file service has an atomic exchange of two paths and a plain rename. It has no rename that fails when the
  target exists. So "swap with nothing" is a check and then a rename, and another program could create the target in
  between. The lower level has the call (`std.sys.FsSys.renamex_np`), but then the simulated disk cannot stand in.
- `std.sys.Fs.resolve` succeeds for a path that does not exist. I had to ask for the file's type as well.
- The simulated disk did not notice when I removed the flush of the folders above a newly saved record. It treats a
  new folder as saved at once. That flush has to be checked by reading the code.

**In the tools**

- No WebAssembly build here: it needs `wasm-ld`, which is not installed. Not tried further.
- `blood test --engine vm` refuses tests that use the in-memory file system ("host effects require native
  execution"). So the interpreter's ability to shrink a failing case is not available for file tests.
- `blood test` runs everything again each time, also when nothing changed: 2.6 to 4.7 s.
- `blood lint` still has 13 findings on the prototype: 11 places that catch a failure and go on without saying so,
  one empty catch, and one hint about two text parameters in a row. I fixed the two that hid something from the user
  and left the rest.

**In the language.** Each of these cost one failed build. The compiler's message was enough each time.

- A failure is not a value. `match f() { ... }` on a call that can fail is refused. Write `f() ?? fallback`,
  `f() catch { _ => ... }`, or `try { f()? } catch { ... }`.
- `for` binds one name. There is no `for i, e in list`.
- A call that ends in a closure (`list.any { x => ... }`) cannot stand bare in an `if` condition. Write `if list.any({ x => ... }) {`.
- The guard of a `match` arm may call nothing that has an effect, such as reading the disk.
- A text block (`"""`) needs a line break right after it opens.
- `Map.get` fails when the key is missing. `lookup_str` gives an `Option`.
- A list has `find_index`, `append_cloned`, `append_move`, `retain` and `sort_by`. It has no `position` and no `extend`.
- `errdefer` that moves a file handle, followed by a normal close that moves it too, is a double move. `defer
  close_quiet(move fd)` is right, and the handle stays usable until the scope ends.
- `from { ... }` belongs on the service's operation, not on the layer that implements it.
- A package may not depend on a package that has more capabilities than itself. A capability is a permission in the
  package file, such as `.Fs` for files. So `view` and `plan` must list `.Fs` only because they depend on `facts`,
  which reads files. The package file cannot say "this package touches files only through `disk`". The function
  signature can, and does.

## Not tried

- The patterns that Blood accepts and gets wrong. The architecture thread ran eight of them. I searched the
  prototype for their shapes, found one statement that both changed and read the same value, and split it. The
  answer on the real library was the same before and after, byte for byte.
- Blood's model checker (`pkg/verify`). It is fetched as a test dependency of `explore`, and nothing uses it yet.
- Windows, Linux and Intel Macs.
