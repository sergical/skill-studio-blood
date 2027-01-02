# Shipping the command and the Mac app

People get the command in three ways: `npx skill-studio`, `npm install -g skill-studio`, or a plain download. The Mac app is a disk
image, and has the same command inside. Everything runs on Apple and Intel Macs. **It needs macOS 15 or later.** An older Mac shows the
system's own message. How the app updates itself, and what each file of a release is for: [ship-app.md](../docs/parity/ship-app.md).

| File | What it does |
|---|---|
| [build.sh](build.sh) | Builds for both kinds of Mac, joins, signs, and packs everything into `out/ship`. Without an account it signs for tests only |
| [lists.py](lists.py) | Writes and signs the lists that tell people's apps of a new version, and fills in the file for Homebrew. Stops when the app is not one to offer. It has five parts, so that each key is there only while its own tool signs |
| [ask-apple.sh](ask-apple.sh) | Has Apple check a file, and waits for the answer |
| [skill-studio.rb](skill-studio.rb) | The file for Homebrew, without version and checksum. Not published: it needs a repo of its own, `homebrew-tap` |
| [signer](signer) | Names the tool that signs for the old app, with its checksums: the one that signed 0.5.6 |
| [tauri.pub](tauri.pub) | The public key that 0.5.6 trusts |
| [ed25519.swift](ed25519.swift) | Makes throwaway keys for tests, and checks signatures |
| [npm](npm) | The npm package `skill-studio`, without the program, which `build.sh` puts in |
| [release.yml](release.yml) | What a release does on GitHub. Not active |
| [checks/install.py](../checks/install.py) | Installs the command that `build.sh` made from a stand-in registry on this Mac. A release runs it on both kinds of Mac |
| [checks/update.py](../checks/update.py) | Updates that app from a server on this Mac, with real presses, and tries what it has to refuse. By hand: the terminal has to be allowed to use the accessibility interface |
| [checks/app.py](../checks/app.py) | Checks the app, its lists and the file for Homebrew, and tries what has to stop `lists.py`. A release runs it on both kinds of Mac, where it opens the app too |

`ship/build.sh`, then `checks/install.py`, `checks/app.py` and `checks/update.py`, need no account and take about three minutes.

The version is `VERSION` in [app.blood](../core/app/app.blood) and nowhere else. A release stops if the tag names another one.

## Choices

- **One npm package that holds the program itself.** `bin` names the signed file. There is no JavaScript that starts it, so nothing
  adds time, stands between the program and a signal, or can be missing. The download is 7.7 MB for both kinds of Mac together.
- **It works with other package managers too.** On 29 December 2026 npm 11, pnpm 12, Yarn 1 and 4 and Bun 1.5 all ran it, with the
  signature whole. pnpm takes a new version only when it is a day old, unless told otherwise.
- **The two old packages, `@skill-studio/cli-darwin-arm64` and `-x64`, stay on npm at 0.5.6**, for those who have that version. An
  update removes them from a person's Mac.
- **The archives that were checked are the ones published.** Nothing is packed again after the check.
- **`latest.json` is never written again.** Each release carries the file of the last Rust release on. It stops if the file differs from
  the one in this folder, does not offer 0.5.7 or a later 0.5 for both chips, or names a file that is gone or wrongly signed. The old
  app looks for it in the newest release.
- **The disk image has two more names**, `Skill-Studio-arm64.dmg` and `Skill-Studio-intel.dmg`, as long as the website and the old
  app's README link to them.

## When a release fails halfway

Re-run only the job that failed. Once the release is public, running all jobs again stops at once, because it would replace files
people already have. An older release cannot be resumed once a newer one is public: right before GitHub and before npm, it asks what is
public, and stops.

## If a key is lost

**Keep a copy of both keys, and of the password of the old one, outside this Mac and outside GitHub.** GitHub never shows a secret
again. This is the way without a copy. Nothing here does it by itself, and it has not been tried.

**The key of Sparkle** (`SPARKLE_PRIVATE_KEY`). Sparkle then takes an update that Apple's signature vouches for:

1. Make a new key, as in "Before the first release", and put it into `ship/sparkle.pub` and the secret.
2. In `lists.py`, set `FOR_SPARKLE` to `"Skill-Studio.dmg"`. Without its old key, Sparkle takes only a file that carries the signature of
   the same Apple team itself. The disk image does, the archive cannot.
3. For that one release take out the stop "The key in the app is not the one that signed the last appcast.xml" in `look`, by hand.
4. Publish. Each Mac waits 20 days, counted from the first time it finds the list signed with the new key, and offers the update after
   that. Until then a pressed check says that the list is not rightly signed. Who does not want to wait takes the disk image from the
   website.
5. Leave `FOR_SPARKLE` at the disk image: some people update months later. Publish newer versions as usual, the 20 days go on.

If the Apple team changes at the same time, no app can update itself any more: everybody needs the disk image from the website.

**The old key** (`TAURI_SIGNING_PRIVATE_KEY`). Only 0.5.6 and 0.5.7 need it, and they know no other.

- Before the first release of the new app: Macs that still have the old app need the disk image from the website.
- After it: the last `latest-macos15.json` has to be carried on unchanged. Macs with 0.5.7 then go to the version in it, and from there on
  with Sparkle. Nothing does that yet, and it is untried. In `lists.py`, `finish` has to copy that list and no longer ask for a signature
  of `sign-old`, and `last_version` has to read the newest version from `appcast.xml`. In `checks/app.py`, `look` must no longer hold that
  list against the new version and archive. `release.yml` leaves the step for `sign-old` out.

## Before the first release

1. **Version 0.6.0** in `VERSION`. It must be above 0.5.6, which is on npm now: npm does not make a lower one the newest.
2. **Put this code in [sergical/skill-studio](https://github.com/sergical/skill-studio)**, which is public, with `release.yml` in the
   place of `.github/workflows/release.yml`. The name must stay: npm trusts that file name.
3. **Eight secrets there.** Today's release has seven under the same names: `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD`,
   `APPLE_ID`, `APPLE_APP_SPECIFIC_PASSWORD`, `APPLE_TEAM_ID`, `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`.
   The new one is `SPARKLE_PRIVATE_KEY`, there since 1 January 2027, with a copy in the keychain of the owner's Mac as "Skill Studio Sparkle key". Sparkle's own tool makes that key and keeps it in the keychain. After `ship/build.sh` it is
   there: `cd window/.build/artifacts/sparkle/Sparkle/bin`, then `./generate_keys` prints the public key, which goes into
   `ship/sparkle.pub`, and `./generate_keys -x FILE` writes the private one, which goes into the secret. Delete that file, and keep a
   copy of the key outside this Mac: see "If a key is lost".
4. **The last Rust release, 0.5.7**, as [ship-app.md](../docs/parity/ship-app.md) describes it. Its `latest.json` goes into this folder.
5. **Step 38, `skill-studio mcp`.** Agents that were connected in the old app start it from npm.
6. **The machine**: `release.yml` still names Xcode 26.3, with which the window was never built. [Package](../.github/workflows/package.yml)
   builds it with 27.3 on `xcode-27`. Take that one.
7. **On npmjs.com, `skill-studio`** must name that repo and `release.yml` as trusted publisher. Today's release needs the same.

## A version for trying

`v0.6.0-rc.1` and the like need none of the steps above but 3, and the secret `SENTRY_AUTH_TOKEN`, there since November 2026, with which the names for crash reports go to Sentry: they are a pre-release on GitHub alone, not on npm, and no app and no
link offers them. They have no lists for the updaters. In sergical/skill-studio,
[release-trial.yml](https://github.com/sergical/skill-studio/blob/main/.github/workflows/release-trial.yml) builds one from a commit of this repo:

1. Put `0.6.0-rc.N` in `VERSION`, and merge to `beta`. [Package](../.github/workflows/package.yml) has to pass.
2. Put the commit into `BLOOD_COMMIT` in that workflow, and merge.
3. Push the tag `v0.6.0-rc.N` from its `main`. Only an admin of that repo can. It is out about 12 minutes later.
4. Say in the notes of the release that parked skills have to be unparked in the earlier app first. The workflow does not write that yet.
