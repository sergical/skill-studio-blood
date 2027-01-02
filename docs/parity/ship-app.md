# The Mac app: how people get it, and how it updates itself

Step 34. **34a, built:** the app, its lists and the Homebrew file, all in [ship](../../ship/README.md). **34b, built:** the part in the window that
updates, in [window/Sources/SkillStudio/Update](../../window/Sources/SkillStudio/Update). [update.py](../../checks/update.py) proves it with real presses.

**[Sparkle](https://sparkle-project.org) 2.11.2, the usual updater for Mac apps, updates the new app. The old app, 0.5.6, comes over through one last
Rust release, 0.5.7.** From 0.5.6 that is two clicks: one to 0.5.7, one to the new app.

## Files of a release, and who reads them

| File | Read by |
|---|---|
| `Skill-Studio.dmg`, one for both kinds of Mac, macOS 15 or later | People, Homebrew. Copies named `Skill-Studio-arm64.dmg` and `-intel.dmg` stay until the website and README link to the new name |
| `Skill-Studio.app.tar.gz`, the same app | Both updaters. It has two signatures, one in each list below |
| `appcast.xml`, signed | The new app |
| `latest-macos15.json` | 0.5.7 on macOS 15 or later |
| `latest.json`, **never changed after 0.5.7** | 0.5.6 and older, and so also Macs with macOS 13 and 14. It offers 0.5.7 and nothing later |

`ship/` also fills in the Homebrew file, `skill-studio.rb`. All lists are read from the newest release, so they change in the moment it is published.

[lists.py](../../ship/lists.py) makes the lists. Before it signs anything it stops at another bundle id, another Apple team, an app without
Apple's check, a version that is not above the last one, another Sparkle key than the last release had, or a `latest.json` that changed or offers
no good 0.5.7 for both chips; before it writes anything, at a key the apps do not know. Each key is there only in the step where its own tool signs, and our
program never runs in such a step. Right before GitHub and before npm, the release asks again whether something newer is public.

## How the app does it

- It looks at start, every four hours, and on "Check for Updates…". The window draws the line itself, below everything: "Skill Studio 0.6.1 is here",
  with **Update and Restart**. One click loads, checks, installs and restarts, and all else goes on until then. Only a pressed check tells of an error.
- **Sparkle's strict settings are on:** a list has to be signed and to name this app, the archive is checked before it is unpacked, and
  only an app can be installed, never an installer.
- **The app does not check the bundle id and Apple team itself, `ship/` does.** Sparkle does not look at them when its own signature is right. A check
  in the app would have to read a folder inside Sparkle, and when that changes, no app could be updated any more. Who has the
  Sparkle key has the signing secrets too, as both are in one place.
- Two settings that forbid a new Sparkle key for ever stay off: with them, a lost key would strand everybody.
- If a link in Homebrew's folder `Caskroom/skill-studio` leads to this app, whatever either is called, the line says `brew upgrade --cask skill-studio`, and has a button that copies it, but none to update.
- A build that `window/run.sh` makes has no list of versions, so it never looks.
- Sparkle sends the app's name and version, its own version and the Mac's language. Its report about the Mac stays off.

### What a press means, whatever Sparkle does

What the person wants is one value, `wish`: **nothing**, **look**, or **install** one version, by its version and build number. A press sets it. Its answer or
Cancel sets it back to nothing. Each call of Sparkle is answered from it at that moment. "This one" is the version that the running check found.

| Sparkle calls | nothing | look | install this one | install another one |
|---|---|---|---|---|
| The check begins, and can be ended | End it | Go on | Go on | Go on |
| Found | Show it, dismiss | Show it, dismiss. Answered | Install | Show it, say that it came in between, dismiss. Answered |
| Found, and its installer already waits for the app to quit | Show it, throw it away | The same. Answered | Install | The same as above, throw it away. Answered |
| Loading begins, and can be ended | End it | End it | Go on | End it |
| Loaded a part, or unpacks | Show nothing | Show nothing | Show it | Show nothing |
| Ready to install | Throw it away | Throw it away | Install | Throw it away |
| Over, with an answer: nothing newer, or trouble | Show nothing. If nothing is newer, an old offer goes | Show it. Answered | Show it. Answered | Show it. Answered |
| Over with trouble, after it had found this one | Show nothing | Look again | Show it. Answered | Check again |
| Over without a word: cancelled or dismissed | Nothing | Look again | Check again | Check again |

- **Cancel** ends the running part at once if Sparkle allows it. Until that check ends, its callbacks cannot install anything or answer a second press, even for the same build.
- The button belongs to the version and build on screen. If either changes during a press, the new offer needs a fresh click.
- An announcement with no download ends the check. Sparkle cannot install it.
- **A press begins when Sparkle is free.** Sparkle ignores a request, without a word, while a check runs and in the moment after it in which it sets its
  clock. So the app follows Sparkle's `sessionInProgress`, and starts then if the wish still stands. A check of the app's own that runs already may answer first.
- "Throw away" is Sparkle's `skip`, as a dismissed one would get in when the app quits. When ready, Sparkle offers it again later. In the third row, which
  takes a run that broke off, only a pressed check offers it again.

[UpdateTests.swift](../../window/Tests/SkillStudioTests/UpdateTests.swift) goes through this with a stand-in that calls in the order of Sparkle's source.

## What the last Rust release, 0.5.7, has to contain

1. Before each check it asks macOS for its version. **15 or later: read `latest-macos15.json`. Older, or no answer: read `latest.json`**, as now.
2. On macOS 13 and 14 Settings says: "This is the last version for this macOS. Newer ones need macOS 15."
3. **It takes only signatures that name their version** (`requireSignedVersion` in the updater's settings). The lists for it are not signed themselves,
   so without this one could offer an old archive as a new one. `ship/` signs with the version, as the releases up to now do.
4. Its release carries both lists, with the same content. Without the second one 0.5.7 shows an error until the new app is out.
5. **On macOS 13 and 14 it keeps connected agents working.** 0.5.6 wrote `npx -y skill-studio@latest mcp` into the agents' settings, and `latest`
   will need macOS 15. There 0.5.7 writes its own version in the place of `latest`, also in the connections that are there already.
6. **It turns parked skills on again, or asks, before parking goes.** The new app does not list them, so they would seem lost.
7. The same id, Apple team and signing key.
8. **Try it with a test address on macOS 15, and on 14 or 13, where it has to refuse the new app.** No old updater has been tried on such a Mac yet: step 34b
   had none, and 0.5.6 cannot refuse, as it does not look at the version of macOS.

I found no way without it that is as safe: 0.5.6 sends no macOS version, and its updater installed a test app that needs macOS 99, which then does not open.

## Order at the first release

1. Make the Sparkle key, store it as the secret `SPARKLE_PRIVATE_KEY`, and keep a copy elsewhere. Done on 1 January 2027, but for the copy outside this Mac.
2. `v0.6.0-rc.1` as a pre-release on GitHub alone, which nobody is offered: signed, checked by Apple, opened on both kinds of Mac. See
   [A version for trying](../../ship/README.md#a-version-for-trying).
3. Publish 0.5.7 and try it. Put its `latest.json` into `ship/`.
4. Merge step 38, `mcp`: when a person connects their agents, 0.5.6 writes `npx -y skill-studio@latest mcp` into the agents' settings, so
   the first release has to have that command.
5. `v0.6.0`.

## What can go wrong for a person

| What | What they see |
|---|---|
| No network, or GitHub is down | Nothing at start. After a press, why, with "Try Again" and "Open Download Page" |
| A newer version comes out between the offer and the press | That it came in between, and nothing was installed. The next press takes it |
| GitHub is slow | The window goes on as always. "Cancel" ends the looking or the loading |
| Changed archive or list, wrong key, older version | That it was not installed, and why, with the same two buttons. The old app goes on |
| The Mac is too old | Nothing. After a press: "Skill Studio 0.7.0 needs macOS N or later" |
| Opened inside the disk image, or where it was loaded | At start: "Skill Studio is not installed yet. Drag it into the folder Applications and open it from there" |
| No right to write to the folder of the app | The line says that macOS will ask for an administrator's password. That it then does, and what follows, is not tried: it needs a password |
| A change to a skill still runs | The window goes, the change ends, then the app opens again |
| Coming from 0.5.7 | The new window can open behind others |

**Files of 0.5.6.** The new app deletes and changes none of them: `~/.agents/skill-studio.json`, `~/.agents/skills-parked`, folders named
`.skill-studio-disabled`, `~/.skill-studio`, and `com.skillstudio.app` in `~/Library`. It takes over one choice, "no automatic updates". There is no autostart.

## What cannot be undone

- **The id** `com.skillstudio.app`, the Apple team, and the old signing key, which every `latest-macos15.json` needs.
- **The addresses** of the three lists, and the release 0.5.7 itself: `latest.json` points to its files.
- **The Sparkle key.** If it is lost, Sparkle takes a new one after 20 days, but only from a disk image signed by the same Apple team: [If a key is lost](../../ship/README.md#if-a-key-is-lost).
- **Version numbers only grow.** Sparkle takes `0.6.0-rc.1` and `0.6.0` for the same, so the app also gets a plain number: 5999.1, then 6000.

## Tried on 30 December 2026

With throwaway keys and a local address, on an Apple chip. The rows for Sparkle were first tried with small apps; all but the one about another team are
now tried with the real window by [update.py](../../checks/update.py), but for macOS 99, where the list alone refuses. Nothing was checked by Apple.

| Try | Result |
|---|---|
| Sparkle in `window/`, Swift 6.4.4, both chips | Builds in 34 s. 0.8 MB more to download, about 11 MB in all; 0.5.6 has 23. MIT license |
| Sparkle: good update | Installed and restarted, signature whole |
| Sparkle: changed archive, wrong key, changed list, older version, archive older than its list, needs macOS 99 | All refused, old app whole |
| Sparkle: another Apple team, another bundle id, with the right key | Installed. That is why `ship/` stops at them |
| 0.5.6's updater (`tauri-plugin-updater` 2.14.1) in a small app, with an archive of the new form | Installed and restarted, signature whole |
| The same: changed archive, wrong key, older version | Refused. An archive older than its list says was installed: its signature named no version. Now they do |
| The same, set as 0.5.7 has to be, with the app of `ship/build.sh` | Installed and restarted, the new window read its skills, behind the window in front. An older archive that its list called newer was refused |
