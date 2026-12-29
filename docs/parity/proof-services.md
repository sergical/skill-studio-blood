# Can Blood do the work behind the window, and can we ship it?

Yes to both. All nine jobs run in small Blood programs. A Blood window also went into a signed `.app` for Apple and Intel chips, and a Blood updater
replaced it with the real Skill Studio 0.5.6 from GitHub after checking both signatures. Nothing found here blocks the rewrite.

What is not proven: a real Intel Mac, a notarized build of ours, and a report accepted by the real Sentry. The last two need Sergiy's accounts.

Checked on 28 December 2026, Blood 0.0.26, macOS 27.2, Apple chip. The programs are in [explore/services](../../explore/services), a workspace of its own.
Run them with `. ../../env.sh`, then `blood build NAME -o out/NAME`. Last run: `blood check` ok, `blood lint` 0 findings, `blood test` 4 passed, 0 failed.

## The nine jobs

| Job | What ran | What I saw | Use for the rewrite |
|---|---|---|---|
| HTTPS JSON | [https](../../explore/services/https) | GitHub's answer read in 0.54 s with Blood's own HTTPS, 0.20 s with the Mac's `curl` | `/usr/bin/curl`, see below |
| MCP server | [mcpserver](../../explore/services/mcpserver) | `initialize`, `tools/list`, a tool call and a bad call all answered right; 584 KB | Blood's `mcp` package |
| Read SQLite | [sqlite](../../explore/services/sqlite) | 1,163 sessions read from the real 2.2 GB OpenCode file | The Mac's `sqlite3 -readonly`, as core does now |
| Watch folders | [watchdir](../../explore/services/watchdir) | New, changed and deleted files reported; idle for 5 s cost 0.00 s of processor time and 10.6 MB | Blood's `watch` package |
| Git | [gitrun](../../explore/services/gitrun) | Fetch, then changed files and the patch, also for a name with a space and a quote | The person's own `git` |
| Edit settings | [edits](../../explore/services/edits) | Only the wanted line changed in TOML, commented JSON and YAML | `toml` package; about 40 lines of our own for each of the others |
| Large logs | [jsonl](../../explore/services/jsonl) | 885 MB, 61,793 lines in 0.52 s with 11.1 MB of memory | As in the probe |
| Keychain | [keychain](../../explore/services/keychain) | Stored, read back, deleted; `security` confirms it is gone | A 60-line Objective-C file, as the Blood team does |
| Sentry | [sentry](../../explore/services/sentry) | One error and one count received whole by a stand-in on this Mac; any other address refused | A plain web request |

**HTTPS.** Blood's docs call its own TLS (the encryption under HTTPS) "early pre-alpha and unaudited". It speaks only TLS 1.3 and refused a server that has only 1.2.
The six services we call all answered it. I did not prove that it rejects a bad certificate: my test servers failed earlier, on the version.
`curl` has Apple's TLS, the Mac's certificates and proxies. Put it behind one small service, so that we can change over later in one place.

**SQLite.** Blood's `bsqlite` package is not read-only in the strict sense: it writes a reader mark into the `-shm` file, a helper index beside the database.
With writing forbidden it stops with `Busy`. The Mac's `sqlite3 -readonly` changed nothing and worked with writing forbidden. `bsqlite` also adds 4 MB to the program.
Related open Blood issues: [database behind a link cannot be opened](https://github.com/anomalyco/blood/issues/6573),
[Blood's other SQLite library, `sql.sqlite`, always changes the file's journal mode](https://github.com/anomalyco/blood/issues/4261).

**My mistake.** I ran `bsqlite` on the real `~/.local/share/opencode/opencode.db` before I knew this. It changed the mark in `opencode.db-shm`.
The database and its log kept their times, OpenCode was not running, and all 1,163 sessions still read. It should have been a copy.

**Commented JSON.** Blood reads strict JSON only. The probe blanks out comments with spaces of the same length, so positions stay true, then edits the original text.

**Sentry.** We lose what the Rust kit gives for free: stack traces and crash reports. A failed check ends a Blood program at once and cannot be caught,
so a crash can be reported only by a parent process or at the next start. Blood does write `.dSYM` files, which turn addresses into names, so that upload can stay.

## Packaging

[package-mac.sh](../../explore/services/package-mac.sh) does all of it in 21 s with Blood and Apple's tools.

1. **Bundle.** Build, make the icon, write `Info.plist`, sign helpers first and the bundle last. The app opened from it and used 90 MB and no processor time at rest.
   The download is 3.4 MB for both chips together. Today's is 23 to 24 MB for each chip. The probe is one small window, so the real app will be bigger.
2. **Signing.** Done without an account ("ad hoc") and with Apple's hardened runtime. `codesign --verify` passes. Gatekeeper, the check on downloaded apps, rejects it, as expected.
   A release changes the lines marked `RELEASE`: Developer ID, `notarytool`, `stapler`. The secrets already in the
   [release workflow](https://github.com/sergical/skill-studio/blob/main/.github/workflows/release.yml) are the ones these need.
3. **One build or two.** One for both chips works: build twice, join with `lipo`. Pick this: one download, one cask line.
   The Intel half ran under Rosetta, Apple's Intel emulator. Blood does not test Intel Macs itself and by default needs a chip with AVX2 (about 2013 on).
   Keep the smoke test on an Intel runner that the workflow has today.
4. **Oldest macOS.** Blood's default is 15.0 and it can go down to 14.4. Skill Studio 0.5.6 supports 13.0, so people on 13.0 to 14.3 stay on the old app.
5. **Homebrew.** I found no cask today. [skill-studio.rb](../../explore/services/skill-studio.rb) is a draft, with the real addresses and hashes of 0.5.6.
   Ruby accepts its syntax and both downloads exist; I did not install from it. It needs a public repo named `homebrew-tap`.
   Its `binary` line puts the `skill-studio` command on the path, so the command must be inside the new app.

### Updates

**Today** ([skill_update.rs](https://github.com/sergical/skill-studio/blob/main/apps/desktop/src-tauri/src/skills/skill_update.rs) and
[tauri.conf.json](https://github.com/sergical/skill-studio/blob/main/apps/desktop/src-tauri/tauri.conf.json)): the app reads `latest.json` from the newest GitHub release
at start, every four hours and on a button. It downloads in the background, checks the maker's signature and installs when the person agrees to restart.

**Replacement**: [update/main.blood](../../explore/services/update/main.blood), 92 lines. It reads the same list, checks the same signature with the same public key,
checks Apple's signature, then swaps the two app folders in one step.

| Try, on a temporary copy | Result |
|---|---|
| The real 0.5.6 from GitHub | App replaced in 1.0 s; Gatekeeper: "accepted, Notarized Developer ID" |
| Same archive with one bit changed | Refused, old app untouched |
| The real archive, while asking for an app with another id | Refused by `codesign`, old app untouched |
| A list over plain `http` from outside | Refused |

So the old app can bring people to the new one. Keep four things: the id `com.skillstudio.app`, the same Developer ID, the same signing key, and the same `latest.json` and `.app.tar.gz` shape.
I did not run that first step, the Rust app installing a Blood app. Still to write: refuse an older version, name our Apple team in the check, restart, and leave the job to Homebrew when it installed the app.

### How the Blood team ships its own

- Blood Terminal: [package-mac.sh](https://github.com/anomalyco/blood/blob/v0.0.26/apps/bterm/scripts/package-mac.sh), a shell script around Apple's tools. Ours follows it.
- [Crypt](https://github.com/anomalyco/crypt), a mail app: Developer ID, notarized app, zip and disk image, a separate build for each chip, and its own update list signed with Ed25519.
  In the code I read, its updater finds a new version and gives the address; I found no code that installs it.
- [Its Homebrew tap](https://github.com/anomalyco/homebrew-tap): one cask for each app, with `auto_updates true` and the command linked from inside the app. Our draft follows it.

## Good practice, and where core breaks it

From the guides in `.toolchain/blood/default/share/guide` (file named in brackets) and Blood's own repo. Line numbers are at commit `9be0e0f`. I changed nothing in core.

**Fix first**

- **A read error is not "nothing there"** (effects). Core turns every read error, also "permission denied", into "missing", "empty" or 0. A folder we may not read then looks like one without skills.
  [disk.blood](../../core/disk/disk.blood) 76, 123, 141, 154; [facts.blood](../../core/facts/facts.blood) 153, 502, 552, 603;
  [change.blood](../../core/change/change.blood) 93, 140, 598, 686, 705; [uses.blood](../../core/uses/uses.blood) 95, 99, 124, 142.
  Line 76 matters most: the answer decides whether a rename goes ahead. Handle "not found" by name and pass on the rest. Text that is not valid UTF-8 becomes "" at facts.blood 160 and 271.
- **Name what each package may do** (packages). [keys/package.blood](../../core/keys/package.blood) 1-4 has no `caps` line, so it may do anything.
  [view](../../core/view/package.blood) 3 and [plan](../../core/plan/package.blood) 3 ask for files and processes but only compute. Cause: `facts` holds both the plain types and the disk reading (facts.blood 664). Split it.
- **Fix the compiler version** (upgrading). [workspace.blood](../../workspace.blood) 1 has no `toolchain: "0.0.26"`. Before version 1.0 Blood promises no compatibility.

**Fix while moving code over**

- **Do not own what a package does.** [keys.blood](../../core/keys/keys.blood) has its own TOML reader and editor, about 1,000 lines with the rest. The `toml` package made the same edit and kept the comments.
  Keep only the check that nothing else changed. The JSON reader at 412 refuses comments, and [agents.blood](../../core/agents/agents.blood) 83 knows `opencode.json` but not `opencode.jsonc`.
- **Hide what is internal** (style: `pub` for exports, `priv` for the rest). Core has 250 top-level items with neither word and no `priv`. app 64, keys 62, change 56, facts 30, uses 24, view 7, disk 6, agents 1.
- **No bare true/false that picks a mode** (style). change.blood 218 and 368 are flagged by lint. Also change.blood 97, 113, 151, 206, 335, 365, 510, 597; keys.blood 49, 174, 268, 384, 421, 829, 843, 868;
  [plan.blood](../../core/plan/plan.blood) 6, 29, 93; [view.blood](../../core/view/view.blood) 158; facts.blood 651.
- **Name the parts of a result** (style). [app.blood](../../core/app/app.blood) 740 returns `(u8, str)`; keys.blood 829 returns three unnamed numbers.
- **One idea in one file** (style). There is no line limit, but app.blood (1,012 lines), keys.blood (1,000), facts.blood (738), uses.blood (715) and change.blood (711) each mix several. Lines run up to 426 characters.

**Small**

- **Copies where a view is enough** (perf). app.blood 108, 968; keys.blood 288, 358, 526, 624, 861, 941; change.blood 276 (copies the list again for each item); view.blood 258; facts.blood 282.
- **Files opened as a memory map** (perf: only for "files nobody else writes"). Agents write to the logs mapped at uses.blood 461 and facts.blood 520, 590, 608.
  I expected a crash when a log is cut short. It did not happen: a 4 MB and a 200 MB file emptied during the read were still read to the end. Blood's source does not promise this, so read in pieces as the log probe does.
- **No speed tests** (perf). No `bench_` function and no `@budget` in core. Add one for the activity scan.
- **Lint has 7 findings.** Besides the two above: shadowed name at facts.blood 242, unmarked copies at keys.blood 776 and view.blood 30, true/false arguments at change_tests.blood 132 and 140.

**Good already**: disk access goes through services, so tests run in memory; there are power-cut tests and tests with random seeds. Worth adding: `verify.property` for "set, then undo, gives the same bytes".

**Upgrade order** (upgrading): clean git tree, change the version, read `UPGRADE.md`, `blood pkg update`, `blood rewrite --to NEW --from OLD --apply`, `blood lint --fix`, then test, check and build.

`blood check` over the whole beta folder reports 8 refusals. All are in `explore/reject`, which holds programs meant to be refused. None comes from `explore/services`.

## Needed from you and why

Nothing now. Before the first release, two things need your accounts:

1. **A tag that runs the release workflow**, so our build is signed and notarized with the secrets already there. Gatekeeper will not open the app without it.
2. **A Sentry project address (DSN) for testing**, so one real report shows that Sentry accepts ours. A separate test project is best: it keeps test errors out of the real one.
