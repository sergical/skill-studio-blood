# Getting and updating skills: what to keep

> The column "Blood today" says how it was on 28 December 2026, before most of it was built. What is still missing now
> is in [the plan](plan.md#what-is-still-missing).

What a person can do today in the Rust Skill Studio to get, update, keep and remove skills, and what the Blood version should do about each. Read from the Rust code at `parity-ref` on 28 December 2026.

**In one line:** Blood adds, updates and removes skills, also those that `npx skills` or dotagents installed. 48 abilities become about a dozen commands and 3 screens (Browse, Add, Sources). One new part does most of the work: `fetch`, which reads a git repo with the Mac's own `git`.

Words used here:

- **Source**: the git repo a skill came from. The Rust app calls a source with its installed skills a "pack".
- **Installer**: another program that fetched a skill and keeps a record of it. There are two: `npx skills` (from skills.sh) and `npx @sentry/dotagents`.
- **Shared folder**: `~/.agents/skills`, or `.agents/skills` in a repo. Most agents read it. Claude Code needs a link.
- **Pin**: the exact commit, branch or tag a source is held at. **Size**: S is under 200 lines of Blood, M is 200 to 600, L is more.

## What this Mac shows
Counted on 28 December, only read: dotagents installed 104 skills from 12 sources, `npx skills` has 6, Claude Code has 17 plugins. There are no copies made by Skill Studio, no own versions, nothing parked. All 12 sources are pinned to one commit, and 4 of them take every skill of their repo. `agents.toml`, the list of sources, comes from the owner's dotfiles through chezmoi, a program that writes files again from a source folder. Two things follow:

1. The Rust update check compares such a "take everything" source with its own pin, so it always says "current" (`core/skill_update_check.rs:733`). That is 96 of the 104 skills. The useful answer here is "this source has a newer commit than your pin", and Rust does not give it.
2. An update that writes `~/.agents/agents.toml` is lost at the next `chezmoi apply`. Blood must print the line and the source file it belongs in, as its design already says for other generated files.

## What a person can do

"Blood today" is `done`, `partly` or `missing`. Every ability is for the terminal, for agents and later for the app.

### Get a skill

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| Add from git: `owner/repo`, a folder in it, a GitHub or skills.sh address, any git address, with a pin | keep | done | L | `add SOURCE NAME`, one at a time. Accept the same forms, also a copied browser address with `?` or `#` at its end (`packages/lib/src/skill-source-parse.ts:55`). With no name: list what the repo has, change nothing |
| See and pick the skills of a repo first | keep | done | S | Falls out of `fetch`. Rust asks GitHub's API and says so when GitHub cut the list short. `git` has no such limit |
| Choose the method: dotagents, skills.sh or copy | ask | missing | M | See question 1. One way to add is enough for a person |
| Choose agents, and a link or a copy for each | merge | partly | S | Into `add` and `set`. `add` puts one folder in the shared folder and links it for installed agents that do not read there. `set NAME off --agent X` does the rest. Copies per agent are dropped, as decided |
| Add to one repo | keep | done | S | `--here`, as for `set` |
| Add from a folder on this Mac | keep | done | S | The same command with a path. It has nothing to update from, unless the folder is itself in git |
| Write or paste a new skill | keep | done | S | `new NAME` reads the text from standard input. Rust has it only in the app. Check the header before saving |
| Trust question for a repo not used before | keep | done | S | Once per source, for every method. The answer names the repo; `--trust` agrees. Without it nothing is written |
| Warning about a script that hides the code it runs | keep | done | S | Look before the skill is put in place, not only after. Say that no warning does not mean safe |
| Progress, stop, try again | keep | partly | S | Stop between skills, never inside one. Rust's stored operation states go: one process, one answer |
| Search and popular skills from skills.sh | keep | partly | M | `find WORDS`, and `find` for the most installed ones, are done. The Browse screen is step 31. No agent or person used it in the logs we have |
| Read a skill before adding it | keep | partly | S | Part of Browse. For a git source, `add SOURCE NAME --preview` shows the text, and `find` names that command. A skill that skills.sh has from a web site cannot be read or added |
| Install counts from skills.sh | merge | done | S | `find` shows the number. Drop it on installed skills: 1,190 lines of Rust for one number |
| The web server that holds the skills.sh key (`apps/server`) | keep | done | S | Leave it as it is, in TypeScript on Cloudflare: 661 lines, tested, live. Blood's WebAssembly has no network of its own there, so a rewrite would still be TypeScript around it. Only the caller is new: `core/store` |

### Keep skills up to date

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| See which skills have a newer version | keep | done | M | `outdated`. Blood can already work out the hash git gives a folder (`hashes`). Compare folders with `git`, not with GitHub's API: it uses the login that installed the skill, needs no `gh`, and works on any host. In Rust, one source that refused `gh` put an error in 51 of 53 logged checks |
| See that a pinned source has moved on | keep | done | S | New, see above. One line per source, not one per skill |
| Check on a timer, show a count | keep | missing | S | The app runs `outdated --json` every 6 hours and saves the answer with its time. The terminal says how old it is |
| Update one skill, a source, or all | keep | done | L | `update NAME...`, `update SOURCE`, `update --all`, whoever installed the skill, see [below](#what-update-does). One command is one undo |
| See the plan first | keep | done | S | `--preview` exists for every change. Rust needs a simulated disk for it. Blood prints the edits |
| Warning before an update replaces your edits | keep | done | M | Skip an edited skill and say why. The key that `set ask` writes inside the skill must not count as an edit |
| Update without losing the choice | keep | done | S | `update` does in the same change what `apply` would do after it |
| Update copies that were split per agent | drop | missing | S | There are no split copies any more |
| Keep your own version of a skill (fork) | keep | done | M | `own NAME`: the installer's record lets go of the skill, and Skill Studio's own names it with the version it started from. No installer writes over your edits then, see [below](#what-own-does) |
| Take the newest changes into your own version | merge | done | M | `update` merges them into a skill that is yours, see [below](#how-update-merges). Where both changed the same lines nothing is written, and the answer shows them. There is no draft anywhere |
| Go back to the original (un-fork) | keep | done | S | `update NAME --original` brings the source's version in the place of your edits. `undo` of `own` gives the skill back to its installer |
| See that the repo you forked is behind its original | merge | missing | S | A note in `show SOURCE`, when the repo's own record names an original |

### Remove

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| Remove a skill or a whole source, with undo | keep | done | M | `remove NAME`, `remove PATH` or `remove SOURCE`: see "What `remove` does" below. What an installer wrote down of the skill goes with it, without running the installer: see "The records of the two installers" |
| Limit on what is kept for undo | keep | done | S | As in Rust, the newest 20 changes that keep a whole folder keep it. The folder of an older one goes to the Mac's Trash in a parcel with the skill's name, and `history`, `show` and `undo ID` say when, and how to have the skill again. Settings changes keep everything. How: "More rules" in [architecture.md](../architecture.md#one-function-to-settle-them) |

### Sources (packs), sharing, repos

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| List sources with their skills, agents and state; the library table | merge | missing | M | Group the first look by source, and `show SOURCE`. Needs Blood to read the installers' records. That comes first: `outdated`, `update` and `remove` all need it |
| See skills an installer's record names but that are not on disk | merge | missing | S | One line under "needs you" |
| Add, update or remove a source as a whole | merge | missing | S | The same commands take a source |
| Note about helper agents a source ships that are not installed | merge | missing | S | One line in `show SOURCE` |
| Copy a line that lets a teammate install the same thing | keep | done | S | [`show SOURCE`](#sharing-skills) prints it without a login or a local path |
| Make a new pack folder from installed skills | keep | done | S | [`export FOLDER NAME...`](#sharing-skills), only into a new or empty folder |
| Move skills to another repo, such as your fork | merge | done | S | `update NAME --from SOURCE`, one skill at a time, whoever installed it. Undo brings the old source back |
| Bring back the skills a repo's lock file names | merge | done for Git | M | [`apply --here`](#restoring-a-repos-skills) checks existing copies and restores missing ones in one change |
| Skills that come inside npm packages | merge | done | S | [`apply --here`](#restoring-a-repos-skills) uses the installed `skills sync` to find them |

### Sharing skills

Run `skill-studio show owner/repo` and send **only the install line** to a teammate.
The rest of the answer describes your Mac. The line uses each skill's header name, even if an installer
gave its folder a different name. Each skill is pinned to its recorded commit.
It names no branch, folder inside the repo or login. The teammate needs their own access to the repo.

Each `add` checks the Git folder hash against your copy, shows script warnings and asks the teammate to type
`yes` in the terminal. To read one skill first, take its command alone and append `--preview`.
If a command stops, earlier installs stay and each has its own Undo. A reported source gets no line.

`show` works offline. It withholds the line when records are unreadable, copies disagree or the files
differ from a saved Git tree, an installer’s file hash or the original install in history. An update
records the Git tree before merging your changes, so a local edit still needs a pack after an update.
Some installers record only the commit, and old changes can be gone from history. The recipient always
checks the files against that commit. To share edits or a copy the recipient cannot reproduce, make a pack instead.

```sh
skill-studio export ./pack notes pdf --preview
skill-studio export ./pack notes pdf
```

Choose a new or empty folder under an existing parent, outside installed skills and the folders agents
read for skills. A linked group of skills is off limits even by its real path. Export checks the
headers as `add` does. A parent skill already includes its nested skills, so leave their names out.
Fix any unreadable record that could name the skill first, even when another installer also lists it.

Export takes the home copies, preferring the shared folder. Use `--here` for this repo's own copies.
Each goes in `skills/NAME`. Internal links become copies
of their targets. Links outside the skill, broken links and loops stop the export. Git metadata and Finder's
`.DS_Store` stay out. Check the other files for private information before sharing. The pack includes a README
with the install line to run from inside the folder. Export publishes nothing and changes no installation
or history. Remove the exported files to take it back.

[The sharing check](../../checks/share.py) runs both lines in disposable homes, including a Git install
after the branch moved, and compares the installed trees with the originals.

### Accepted for now

What `sources` leaves as it is, because it is rare:

- Bundles from `npx skills sync` and `well-known` collections, skills that a website serves, are treated like any other source. What it says of their address or of what came with a skill may be incomplete.
- A plugin whose folder in a marketplace on this Mac is itself a link: an agent's link to a skill in it stands under the plugin and is also called made by hand.
- A wildcard in `agents.toml` whose skills are all excluded: the source is shown with the pin of the skills that are there, not with the wildcard's own.
- A backslash in a `path` of `agents.toml`: dotagents takes it for a slash, `takes` shows it as it is written.
- `known_marketplaces.json` of Claude Code that is closed while its other records are open: an agent's link to a skill in a marketplace on this Mac is called made by hand. The file is named.
- An entry of a marketplace's top folder that names several folders with skills in them: `takes` shows the first one.
- Two repos on one server that differ only in the user of the ssh address: they are one source.

What `update` leaves as it is, because it is rare:

- A repo's skill on `ask` without `--here` whose author first writes the same setting and later drops it: it is automatic again, since that choice stands only in its files. The answer and the preview say so.
- `update --from` with two copies by `npx skills`, of which one has the files of the new source and the other the old ones: both stay, as with one edited copy.
- `metadata.json` that a person copied into a skill of `npx skills` themselves: `update --from` leaves it out, as that installer does. The new source has it.
- `--pin` that changes no file asks neither for `--trust` nor for an unedited folder, since nothing on the disk is written over.
- A skill whose folder is a link: it is left alone and named, since what is behind it is not the installer's.
- A file that the person set to mode 600 comes back as 644: git keeps only the bit that lets a file run.
- A file that a person deleted, of those that an installer put for a link of the source, comes back with the new version. Any other deleted file counts as an edit, and in a skill that is the person's own by our record each one does.
- A link of the source that leads to another link: what it leads to counts as not known, so the skill stays unless Skill Studio installed it.
- A skill of `npx skills` whose copies that agents here load were all deleted by hand, while one for an agent this program does not know is still there: `update` says that its folder is gone, and has `npx skills`' own command.
- A copy that `npx skills` put into a folder `skills` at the top of a repo, for OpenClaw: `update` leaves it as it is, since authors keep the skills they write there.
- `install` of dotagents copies each skill anew every time, and so takes out what `set` wrote into its files: a skill on `ask` is automatic again. Seen with 3.5.0 after `set` alone, after `update` and after `update --from`, so it does not come from an update. The choice stays in the choices file: `apply` writes it again. `undo` of an earlier update refuses while the folder is another one than it put there. When the person moves that folder away, as the answer says, `undo` brings back the old version with the choice in it.
- A link in a skill that dotagents installed comes back as the source has it, and dotagents' next install puts its own one to the same file in its place.
- `outdated` offers `update` also for a skill whose row in `agents.toml` names another source than `agents.lock`. `update` then says why it stays.
- `updatedAt` in the record of `npx skills` for the Mac keeps the day of its own last update. Nothing reads it but its list.
- A repo's record of `npx skills` before 1.13, which has no commit: whether the person edited the skill cannot be known, so the skill is left alone, and the answer has `npx skills`' own command. It writes the record anew, and from then on `update` works.
- A version that stands in the `source` of a row in `agents.toml`, as in `owner/repo@v1`: dotagents never writes one there. The skill is left alone and named.
- `minimum_release_age` in `agents.toml`: while the newest commit is younger, the skill stays, and an older one that dotagents would take meanwhile is not looked for.
- Plugins in `agents.toml`, `[[plugins]]`: they are not in `sources` either.
- A row `*` for another source, written since, that also has the skill: `undo` of an `update` does not see it.
- A skill on `ask` for every agent whose author wrote the same for Codex and later drops it, updated while Codex is hidden: Codex has it automatic when it is shown again. `agents show codex` offers `apply`, which sets it to `ask`.
- An empty folder in a skill: git keeps none, so it is gone after an update.
- `redo` of an update does not ask again whether a choice for one repo holds, or one of an agent that was hidden when the update was made. `list` and `show` say how it stands then, and `undo` takes it back.
- `--from` a source that is not on GitHub and has two skills of that name: SOURCE cannot name a folder there, so the skill cannot be moved to either. `remove` and `add` with the folder do it.
- `show SOURCE` says where a skill came from before only for one that Skill Studio added: the records of the two installers have no place for it. How many commits lie between the two is not said, since the record has one commit and `show` asks no source. It has the command that compares them instead.
- `redo` gives a script back its executable bit when a person changed only that bit after `undo`. Another `undo` recovers it.
- Very rare: a person puts a file with the same text in the place of a link of the source. `update` makes it a link again. `npx skills` puts such a file for each link, `own` leaves it, and no record says which of the two made it.
- Rare: a person deletes `metadata.json` from a skill. The next update brings it back. `npx skills` never copies that file, so it is missing in each skill that `own` took over from there, and our record does not say which those are.

What `own` leaves as it is:

- To give a skill back to its installer there is `undo`, or `remove` and then the installer's own command.
- `own` takes one skill or several, and no whole source.
- A skill of a plugin, of an npm package or from a website stays with what brought it.
- `update --from` still refuses a skill that the person edited. `update NAME` first and `--from` once the edits are in the other source is the way.
- A file that is saved through a link into dotagents' own copy in the very moment that `own` runs: the skill may keep the text from before it.
- A row `*` for another source that a person writes into `agents.toml` after `own`: when that source has a skill of the same name, the next install writes over the person's. `look`, `show` and `outdated` do not warn of such a row, since it would be a guess. `own NAME` again puts the name into its `exclude`. [dotagents#248](https://github.com/getsentry/dotagents/pull/248), open on 30 December, would have dotagents itself leave such a skill alone.
- Two sources whose skills differ only in capitals, `CSV` and `csv`, on a disk that takes both for one folder: each install of either writes over the other's already, and `own csv` stops only the one of that name.
- An edit made through a link into dotagents' own copy: `outdated` says that the skill was not edited, and the next install of dotagents deletes the edit. `own` before that keeps it. To compare the text behind the link would call a skill edited where only dotagents' copy moved on.
- Another program that brings back the old `agents.toml`, with an `install` before anyone looks, writes over the edit. So does `skills add` of the same skill by hand.
- A source with links that lead out of the skill, which `update` refuses: `own` works, and `--original` does not.

What `remove` leaves as it is, because it is rare:

- An empty skills folder stays when the last skill in it goes.
- A skill that another program writes into the home folder, such as chezmoi: `remove` takes it, and that program may write it again.
- Another skill that has a link into the removed one: the link leads to nothing until `undo`. `remove` names that skill.
- Bits or empty folders that someone changed by hand in the saved copy, or in the skill between `undo` and `redo`: they are not noticed, and stay as they are.
- A SKILL.md that is reached over two relative links: the preview says `Done`, and the real `remove` is rolled back. The files stay as they were.
- A link in another repo to a skill of the home folder: neither `remove` nor a `redo` from elsewhere looks for it, only for those in the repo it runs in.
- Two copies that differ only in whether a folder inside may be written: they count as the same. `undo` brings both back as they were.
- `remove .` from inside the skill: it is refused, and the folder it names is not a clear one.
- A comment between the first and the last line of a row in `agents.toml` goes with the row, and `undo` brings it back. A comment above the row stays.
- Two sources in `agents.toml` that both take every skill, and that both have one of the same name: only the one the skill came from lets go of it, since what the other one has is not known without asking it.
- Plugins and subagents of a source in `agents.toml` stay when the source goes.
- The lines of `.agents/.gitignore`: when that file changed since, `undo` puts the skill's line at its end. The order of rules that contradict each other can then be another one than before.
- A `.agents/.gitignore` that cannot be read: it is left as it is, and so may go on hiding a later skill of that name from git.
- A record that a newer version of its installer wrote anew between `remove` and `undo`: `undo` puts the entry back the way it was written before.
- A link that `npx skills` made for an agent we do not know, in a folder that a link leads to, such as a `~/.config` kept elsewhere: it stays, and leads to nothing.
- A whole source that was removed, and one of its skills then installed from another source: `undo` brings the row for every skill back beside the new one. `agents.toml` shows both.
- A record that is a link to a file nobody may read: `remove` goes on without it, and an install may bring the skill back.
- A record that somebody changes in the second in which `remove` writes: what it says since is not asked again.
- `npx skills update --discover` offers every skill of a source that is not installed, so also one that was removed. It does so after its own `remove` too.
- A plugin that its marketplace withdrew: `update` asks the marketplace, Claude Code then refuses, and the answer says that nothing was changed, though what the marketplace says of other plugins may be newer now. Its `data` is null, so a reader asks again.

What the limit on kept folders leaves as it is:

- "Put Back" in the Trash returns the parcel to the change's folder, and not the skill to its place. `undo ID` then does that.
- A command that is killed while macOS moves its parcel to the Trash, and an `undo` of that same removal in the same moment: one copy may stay and another be in the Trash. Both are whole.
- A clock that was set back: what was removed before may count as the newest, and what came after goes first, but never the change just made.
- A kept folder that someone moved out of the change's folder by hand counts among the 20, until its turn to go.
- A change that the Trash did not take is not sent again, so its folder stays for good.
- `undo` without an ID stops at a choice for a skill whose folder is gone, and says why. The changes before it can be taken back by their IDs.
- An empty folder `skill-studio-trash` stays in the change's folder.
- An `add` that `redo` had to copy anew, since the folder above it was made again meanwhile, keeps the first copy in the change's folder. It is not counted.

What `redo` leaves as it is:

- `redo --preview` run in a repo with a folder that cannot be read is refused, though `redo` would find that everything is made again already.

What `outdated` leaves as it is:

- A repo's `skills-lock.json` written by `npx skills` before it kept the commit (1.13 does): a skill whose files are the newest ones is `same`, any other is not known.
- A skill served by a website (`well-known`) and one from an npm package: not known, since git cannot ask for them.
- A source pinned to a commit of a side branch: it "moved on" when the default branch stands elsewhere, whichever of the two is newer.
- A `file:` address in a record with a password in it: shown as it stands, since such an address has none.
- Text in quotes that starts with a digit, such as `"2FA"`, and that the older Skill Studio wrote without them: called an edit, which loses nothing.
- An installer's skill folder that is only different in which files may run, or behind a link the source has: no edit.
- A login that opens a window of its own, such as a key that waits for a touch: git waits for it until its time is over.
- A plugin whose marketplace names a commit: compared with the marketplace's list on this Mac. When that is the installed commit, it says that the list may be old, and `update` asks for it again.
- A saved login that a server rejects: git forgets it, as with any git command of the person's own.
- A file that the source's git attributes give Windows line ends when it is checked out: it counts as edited.
- Files that are those of the newest version while the source has lost the installed one: they count as not edited, since an update would lose nothing.
- A run that is interrupted: its temporary folder is left for the system to delete.
- `newer` counts skills, not their copies.
- An ssh address whose user name is itself a token: the name is shown, as any user name of ssh is. One with a `%` in it is dropped, since a password may stand behind it.

What `add` and `new` leave as it is, because it is rare:

- Two skills whose headers have one name, one of them in `.agents/skills` where Claude Code does not look: `show` offers `add` for that one. `add` refuses and says why.
- A folder closed to its owner's writes is open to them in the copy. Every other bit of a file or a folder stays, also others' right to write, whatever this Mac takes from new folders.
- The person deletes the added skill and puts an own copy there with the same files and bits: `undo` takes that one. It goes into the change's folder and is not lost.
- A disk without a move that refuses a taken place, such as a USB stick's: a file that comes to a new link's place in the last moment before the move is written over. The home folder's own disk has that move.
- A run is killed after it made the first shared folder, and another skill is put into that folder before the next command: the change stays open, and `undo ID` takes back the one skill.
- `redo` after the person moved the added folder away is refused.
- A run of `new` that is killed leaves its folder in the place for temporary files, which the system empties.
- The person gives the added skill's folder itself, not a file in it, other permissions: `undo` takes it all the same. It goes into the change's folder and is not lost.
- An agent's settings file appears in the last moment, while `add` or `undo` runs: it is kept, and the command says `Partial` although all of its own was taken back.
- The added skill holds another one of its own name, or two of one name: it is put in place, and an agent that looks that deep lists both.

What `add` for a git repo leaves as it is:

- The branch may move between `--preview` and `add`: `--trust` is about the source and not about one reading of it, the scripts are looked at again, and the answer names the commit.
- `--pin refs/heads/main` is not known: the short name, `main`, is. A whole hash in capital letters is refused too.
- `http://` on `[::1]` is refused. On `127.0.0.1` and `localhost` it is not.
- A web server on this Mac, asked with `http://`, may send git on to another one with http: the person runs it.
- On a server of one's own, `me@host:tools` in the home folder of an account and `ssh://me@host/tools` at the top of the disk count as one source: whoever writes to one of the two is let in by that account.
- A person's own `insteadOf` that leads an address with https to one with http: refused, since git has one list for that and for where a server sends it.
- A repo that was renamed on its server: git follows it, and it goes by the name the person typed.
- A refused command may make our own lock file and close our own history folder to others, as every command that writes does.
- Two runs of one person at once may each ask, or not ask, by what was there when they began.
- A person deletes the added folder and puts one of their own there by hand, without `add` or `new`: it counts as the one from the repo while its line is there.
- A repo that the person has in two places: the line in the wants file is for the folder where `add --here` ran, and `sources` knows the skill only there.
- A person writes a line with `from` by hand: it counts as one of `add` when the folder is there, since the file is the person's own.
- What a source sends within the 30 seconds of a request is not limited, as with `git clone`: git tells the size of a file only once it has it. It lies in the folder for temporary files and is deleted at the end. What is shown of it is limited to 2,000 files and 50 MB.
- A program that keeps git's logins may write its own file again after a login worked, such as git's `store` does. That is git's, as with any `git fetch`.
- A SKILL.md that is a link, or that is written `skill.md`: not listed.
- A repo inside the repo (a submodule) is not looked in, and a skill with one in its folder is shown without it.
- An address of a folder on GitLab or another server, copied from the browser: refused by that server. Give the repo's address and the folder's path as NAME.
- `owner/repo@pdf`, which `npx skills` takes for a skill called `pdf`: what stands behind the `@` is a pin here, as it is for dotagents.
- A skill that says `internal: true` under `metadata`, which `npx skills` hides: listed.
- A `%20` in a copied address is not read as a space.

What the commands for plugins leave as they are:

- A plugin that a settings file turns on and that no session here has loaded yet: Claude Code has no record of it, so it is not in the answer.
- A person's choice for a plugin is not in the wants file: after a plugin is removed and installed again it is on, as `claude plugin install` has it.
- `managed-settings.d` and settings that a company's server gives Claude Code: not read. `set` then writes a key that does not decide.
- Settings of Codex for the whole Mac, `/etc/codex`: not read. Codex's documentation has them, and they were not tried.
- A plugin with a command and a skill of one name: both are named.
- Codex keeping two versions of one plugin: it is left out, since the files do not say which one it loads.
- A plugin installed both for the person and for a project, whose key in the person's settings was missing when `set` wrote it: once `remove` took the person's install away, `redo` still writes that key, since it asks only whether the
  plugin is installed at all. Claude Code then installs it for the person again. After a `set` that found the key there, `redo` is refused, because the key it changed is gone.
- `undo` of a plugin's switch puts the old line back in the settings also when the plugin was removed since, and Claude Code may then load it again: undo restores what was there.
- While `update` of a plugin runs, which may take minutes, every other command that writes ends as `Busy`.

### What `add` and `new` do

`add PATH` puts a copy of a skill's folder at `~/.agents/skills/NAME`, or with `--here` at `.agents/skills/NAME` of the repo. `new NAME` does the same with a text from standard input. An agent on this Mac that does
not look there, which is Claude Code, gets a link in its own skills folder, a relative one inside the home folder or the repo. One command is one change. Decided on 29 December. What is rare is under "Accepted for now" above:

| When | Then | Why |
|---|---|---|
| The folder has another name than the header | It is put in place under the header's name | OpenCode needs the two to be the same, and a download is often called `pdf-main` |
| The header is missing, not valid YAML, or without a name or description, or the name is not one by agentskills.io | Refused, with the lines to write | Most agents skip such a skill, each for its own reason |
| Another skill has the name, or something else is at the place of the folder or of the link | Refused, and named. `redo` too | Nothing of the person's is written over, and most agents take only one of two skills with one name |
| That other skill is in a folder that pi's settings name | The same | pi reads such a folder before the shared one, so it would never load the new skill |
| A skill lies inside the added one, such as an example, and another skill has its name | Refused, also as a preview and by `redo`, and both are named. With a name nobody else has, or where no agent on this Mac looks that deep, it is fine | Codex and Grok Build look at every depth and would list both |
| A plugin's skill has the name | It does not stand in the way | It is called `plugin:skill`, and a session of Claude Code lists both |
| A variable such as `CLAUDE_CONFIG_DIR` moved Claude Code's folder | The link goes where it looks in this run. `redo` is refused, and not offered, in a run where it would not find the link | A link in the usual folder would do nothing |
| The same files are there already | `Done`, and no change. A link that is missing is made | `add` twice is no mistake |
| A dead link stands where Claude Code's link goes, and says the same | It is replaced, and `undo` brings it back | It is what a skill leaves that was deleted by hand |
| The path is a link to a folder | The folder it leads to is copied | That is what the person means |
| A link in the folder leads out of it, or is a whole path | Refused, and each such link is named | A copy would lack the file, or go on using the one in the old place |
| A link in the folder stays inside | Copied as a link | |
| `.git`, `.DS_Store` | Left out at any depth. The answer says so for `.git` at the top | They are no part of the skill, and `.git` may hold a login |
| A socket or a device is in the folder | Refused | It cannot be copied |
| The folder holds the place it would be copied to | Refused | Otherwise the whole home folder gets copied |
| Claude Code's folder, or its skills folder, is a link to elsewhere | The others get the skill. The answer names Claude Code and the link to make, with both paths, and is `Partial`. So are the preview and `redo` | Such a folder is often a checkout of settings |
| Claude Code's skills folder is a link to `~/.agents/skills`, which is not there yet | It needs no link of its own: the folder's link comes to life. `undo` leaves that link dead, as it was | That is how a person shares one folder |
| `redo`, and an agent came since that needs a link this change does not have | The skill is there again. The answer names the agent and the link to make, and is `Partial`. `add` again makes the link | `redo` makes what the change made, no more |
| `--here`, and the top of the repo is the home folder | Refused, also as a preview | The skill would be there for every folder. Some people keep their home folder in git |
| `--here`, and the repo's `.agents/skills` leads out of the repo | Refused, also as a preview, with where it leads | The skill would be there for more than this repo |
| `--here` in a folder below the repo's top | The skill goes to the top, and the answer, that of `redo` too, names that folder | An agent may see something else from below |
| `~/.agents/wants.toml` has a choice for the name | The skill is put in place as it is, and `apply` is offered, each time it is found or put there | As after any install |
| The skill was edited after `add`, or only which of its files may run | `undo` is refused. Once the person has moved the folder away, `undo` takes back the rest | The edit stays where it is |
| A choice was made for the skill after `add` | `undo` takes back the choice first. `undo ID` of the `add` is refused until then, and names that choice | The rule every change goes by: a later one about the same skill stands in the way |
| Finder left a `.DS_Store` in it | `undo` works | That is no edit |
| `new` without a text | Refused, with a line that shows how | It does not wait for a person to type a whole file |

### Sources reported for malware

Before asking Git, Skill Studio checks both the source in the record and the address to fetch.
It compares whole GitHub repositories and whole hosts elsewhere, ignoring case.
`add` (including listing and preview), a named `update` and `update --from` stop if they would
contact a listed source. Switching checks the old source too, since Git compares the installed files.
`update --all` skips those skills and continues with the rest. Blood fetches each Git source
itself, so a clean neighbour can still update even when both came from dotagents.

For Claude Code plugins, the warning covers both the marketplace and the plugin's own source.
`update` checks both before refreshing the marketplace and reads the refreshed entry again
before asking Claude Code to update the plugin.

Only use `--allow-reported-source` if you are sure. It applies to the current request, including
all selected skills with `--all`. A new source or a script may still require `--trust`.
`outdated` leaves the version unknown and explains why. `look`, `list --problems` and
`show NAME` warn about installed copies. An unlisted source has no guarantee of safety.

The check works offline. The [catalog list](https://github.com/sergical/skill-studio/blob/main/apps/server/src/blocked-sources.json)
ships with each build. To refresh it from a local Rust checkout, run the following from this repo
and commit the [generated list](../../core/sources/reports.blood) with the change.

```sh
git -C ../skill-studio show origin/main:apps/server/src/blocked-sources.json | python3 checks/sync_reported.py
```

The [sync script](../../checks/sync_reported.py) also includes the reserved host
`reported-source.example`. After building, run `python3 checks/add_git.py out/skill-studio --reported`
to exercise the rule with Git on loopback and a temporary home.

### What `add` does with a git repo

`add SOURCE` lists the skills of a repo, and `add SOURCE NAME --preview` shows one whole. Both write nothing. `add SOURCE NAME` puts one on this Mac as `add PATH` does, and a line in the wants file says from where. Decided on 30 December:

| When | Then | Why |
|---|---|---|
| The word starts with `/`, `~` or `.`, has no `/` and no `:`, or something is there | It is a path, as before. So `add tools/pdf` takes the folder `tools/pdf` when there is one here, and else asks GitHub for the repo `tools/pdf` | A path can be typed with Tab. When there is no such repo either, the answer says both |
| `owner/repo`, `owner/repo/folder`, a page of a repo, folder or SKILL.md on GitHub, a skill's page on skills.sh, any https or ssh address | It is a source. What stands behind `?` or `#` of a web address is dropped | These are what a person can copy |
| A pin: `--pin v1.2`, `owner/repo@v1.2`, or in `/tree/v1.2/` | That branch, tag or commit is read, and no newer one | `outdated` and the records say `pin` too |
| The pin is a branch and a tag | The tag is taken, and the answer says so | `git fetch` and `git rev-parse` do the same, and so does `outdated` |
| The pin is `pull/5/head`, or anything else that is no branch, no tag and no whole commit | "no commit, branch or tag" | GitHub keeps the pull requests of strangers under the owner's name |
| An address with `git://`, or with `http://` unless it is this Mac itself | Refused. An `http://` page of GitHub or skills.sh is read with https | Nobody checks who answers it. For the same reason a server with https cannot send git on to one with http |
| `/tree/fix/it/skills/pdf` | `fix` is tried first. When there is no such pin, the repo is asked for its branches and tags, and the one that fits is taken | git never has a branch `fix` beside one called `fix/it` |
| NAME has a `/` | It is a folder, counted from the top of the repo, also when the address names one | The list names each skill so |
| A skill has more than 2,000 files or 50 MB | It is not shown, and the answer says the limit | Of 590 skills in nine public repos the largest had 312 files, and the heaviest 5.6 MB |
| A file is kept in Git LFS | The skill cannot be added, and `why` names the file | git starts no program of the person's for a file here, so there is only the note of where the file is |
| A login in the address | Refused, without repeating it | git has saved logins of its own |
| A folder with a SKILL.md | Listed, unless it lies inside another skill, or, above any folder called `skills`, in a hidden folder or one for tests, examples or builds. When the repo has no other skills, those of the last two kinds are listed too | `skills/.curated/pdf` is meant for others, `.claude/skills/release` mostly for those who work on the repo. What is not listed is named, and can be read by its folder |
| ... beside `npx skills` 1.13 and dotagents 3.5 | In six of nine public repos all three list the same. Of `microsoft/skills`, which keeps 208 in `.github`, `npx skills` lists 13 and dotagents none | The two look in fixed folders, and also list `.claude/skills` beside `skills/` |
| Two skills with one name | Both are listed with their folders, and the folder can be given as NAME | The two tools silently take the first |
| `agents/*.md` | Named in one line as not installed | They are helper agents, not skills |
| No skill of the source is on this Mac | Refused, with the command to read it and the one with `--trust` | A skill tells an agent what to do. A source is known by a skill that is here and that Skill Studio, dotagents or `npx skills` wrote down for the home folder, or Skill Studio for a repo. Its address counts, not its name: `team/tools` may be on GitHub and on GitLab, and `alice@host:tools` and `bob@host:tools` are two repos |
| ... and a repo's own `agents.lock` or `skills-lock.json` names the source, or a plugin came from it | It is not known by that | Whoever made the repo wrote that file, so a cloned repo could vouch for its friends. A marketplace holds plugins of many people |
| The pin is a commit by its hash | It takes `--trust`, also from a known source, and also when a branch has the hash for a name | GitHub gives a commit of anybody's copy of `owner/repo` under the name `owner/repo` |
| A script may hide the code it runs, or was not looked at, such as one over 16 MB | It takes `--trust`, whoever it is from, and the answer shows the lines | The look is the one of `show` |
| The hash that git gives the folder here is not the one it has in the repo | It cannot be added | Two names that differ only in capital letters are one file here, and a repo inside the skill is not fetched |
| A link leads out of the skill, also by way of another link in it | It cannot be added | What is behind it would not come along, or would be a file of this Mac |
| The same skill is here from the same source and commit, or with the same files | `Done`, nothing to change, also after `set` wrote into its header | Asked twice is no fault. A copy made by hand or by an installer stays that one's: no line is written |
| Another commit of it is here | Refused, with both commits and the `update` command for it | Changing the version is the job of `update` |
| `remove NAME`, `remove SOURCE` | The line that says where it is from goes in the same change. A choice on it stays | Else `sources` would name a skill that is gone |
| The folder was deleted by hand | `sources` says that it is in no folder, and `remove SOURCE` takes out the line | The file is the person's own, so nothing else touches it |
| ... and then `add PATH` or `new` puts a skill of that name there | The line goes in the same change, and `undo` brings it back | `remove SOURCE` must never take the person's own folder |

### What `update` does

`update NAME...`, `update SOURCE` and `update --all` exchange the folder of each skill that came from git for the one in the newest commit of what it follows, all in one change with one `undo`. Who installed it makes no difference: the same change writes the new version into the record of Skill Studio, `npx skills` or dotagents, and neither tool runs. `--here` is for a repo's own skills.
After the [reported source check](#sources-reported-for-malware), eligible sources are fetched and judged before anything is written, so Ctrl-C until then changes nothing. Whether a skill may be updated is worked out in one place, `may` in `core/app/update.blood`, for the command, its preview and what `outdated` offers. Decided on 30 December:

| When | Then | Why |
|---|---|---|
| The pin is a branch, or there is none | The newest commit of that branch, or of the default one | A branch moves, and that is what the person follows |
| The pin is a tag or a commit | The skill stays, and the answer has the commands to move it. Asked for by name that is a failure, and with `--all` or by its source a remark | A pin is a wish. `v1` too: only `outdated` says that there is a `v1.3` |
| The `ref` in `agents.toml` is a commit | It is no pin. The skill goes to the newest commit, which takes the place of the old one there. `--newest` takes the `ref` out | dotagents writes a commit for nearly every source, so it says what is installed and not what the person wants |
| Skills that one row `*` with a `ref` brings, or gets one by `--pin` | They come together, and the preview and the answer say so first. One that was edited, or cannot hold a choice, stays with its files and its entry in the lock, and the answer says that dotagents' next install writes over it, or deletes it when the source has it no more. An edited one is named so also when the source has nothing new for it, and the row moves all the same | The row has one version for all of them |
| Such a source has skills that are not here | The new folders are named, without a command of dotagents, and not added | Only a person asks for a new skill |
| Two records name one folder, or the skill has several copies | All or none: every record and every copy gets the new version. The copies are those that `remove` takes away, also of agents that Skill Studio does not know. With one of them edited none moves, and the answer names them | `npx skills check` looks at the record alone and would call an old copy up to date |
| `agents.toml` asks for the skill from another source than `agents.lock` says, or no longer | It stays, with the reason | The `ref` is that of the other source |
| A record has a version that Skill Studio does not know | Neither `update` nor `remove` writes it, and the answer has the installer's own command | |
| A source that only a repo's own record names | It takes `--trust` | Anybody may have written that record, see `add` |
| `update NAME --pin NEW` | The pin and the files change together. A commit takes `--trust`, as with `add` | |
| `update NAME --newest` | The pin goes, and the skill follows the default branch again | A flag cannot be the name of a branch |
| `update NAME --from SOURCE` | The skill comes from that source from now on: its folder there takes the place of the one here, and the record names the new source, commit and pin. It is found by its name, or by the folder in SOURCE. None or several there is refused as by `add`, with the commands to choose | It is `update` in all else: choices, `--preview`, `--pin`, one `undo` |
| `--from`, and no skill here is from that source yet | It takes `--trust`, also when no file changes | The same rule as `add`. From then on the source counts as known |
| `--from`, and the person edited the skill | It stays, unless the files here are those of the new source, byte for byte or with only what the person chose written into them: then it goes, and only the record changes. A setting that the new source's author added is no such thing, and comes | A person who pushed the edit to their fork loses nothing |
| `--from`, and the old source does not answer any more | The new one is asked for the installed commit, which a fork has. Without it the skill stays, unless its files are the same there: then nothing of the old source is needed | Else nobody can tell whether it was edited |
| `--from` with several names, `--all` or a source | Refused | Each skill has a place of its own in the new source |
| `--from`, and one row `*` of `agents.toml` brings the skill | Refused, with `remove` and `add` as the way: `remove` puts it into the `exclude` of that row | A row has one source for all its skills |
| `update NAME --original` | The skill comes as the source has it, at its newest version or at the tag or commit it is pinned to, and what the person edited is given up. Choices stay. The preview and the answer name each file that they edited, added or deleted, or say that this is not known. One `undo` brings the edits back | A person who tried something wants a way back. It also mends a skill of which nobody can tell whether it was edited |
| `--original` with `--all`, a source or `--from` | Refused | It gives up what a person wrote, so they name each skill |
| The person edited a skill of their own, one that `add` or `own` wrote down with its commit | What is new is merged with their edits, see [How `update` merges](#how-update-merges) | No installer writes over it |
| `--from SOURCE@PIN` or `--pin` with `--newest` | Refused before anything is asked | One names a pin, the other asks for none |
| `--from`, and `[trust]` in `agents.toml` does not allow the new source, as an empty one allows none | Refused, with the reason | dotagents' next `install` would fail |
| The source moved on, and the skill's own folder is the same | "The newest already", and nothing is written. Of a pinned one that was asked for by name it also names the pin and the way out | A repo moves for other reasons |
| The person edited a skill of an installer or one whose record has no commit, or whether they edited it is not known | It is left alone and named, with `update NAME --original`. For a skill of `npx skills` or dotagents `own NAME` stands before that, with the reason: the installer's next run writes over the edit. `outdated` offers `own` too | See below, and [What `own` does](#what-own-does) |
| The new version cannot hold what the person chose, such as `ask` for Claude Code beside `user-invocable: false` | Left alone and named, with the skill, the agent, the repo if it is for one, and the reason | See below |
| An agent would stand to the skill otherwise after the update | The answer and the preview have a line for it, such as "Claude Code: only when asked before, automatic now" | It must never be silent |
| A script that is new or another one may hide the code it runs | That skill waits for `--trust`, and the others go on. `--preview` shows the lines | The same rule as `add`. A script that is byte for byte the one here was agreed to before |
| The source cannot be reached, or has no such skill any more; the folder here is gone; a record is not as its installer writes it | Named, with the command that helps: the skill's new folder, the `add` that brings it back, the installer's own | |
| The new version has another name in its header than the one here, or cannot be added | Left alone and named | Choices go by the name |
| Choices: ask, off, for one agent, for one repo | They hold, also where the new version's author says something else. `set`'s own keys are written into the new files before they are put in place | |
| A skill inside the skill came or went | Named, with the skills here that still need one that went | |
| Something wrote into the folder, or changed where the skill is from or its pin, between the look and the change | Nothing at all is changed | Both are held against what was judged |
| `--here`, and the repo's skills folder leads out of the repo | Refused | As with `add` |
| `undo`, and the person moved the new folder away | The old version goes back to its place. `redo` then refuses, since the new version is not kept here | `undo` tells them to move an edited folder away |

A saved choice that holds before an update holds after it, or that skill is not updated. This goes for every choice in the choices file, for every folder or for one repo, about a skill that is or lies in a folder that is exchanged. What it needs is written into the new version, or into the repo's own settings as part of the same change, and then the answer and the preview name that file and its line. This is asked of the agents that count; a hidden agent's choice holds where it stands in the skill's own files.
A skill is unedited only when what is on the disk is the installed version by path, kind, link, the bit that lets a file run, and every byte, once what `set` writes is evened out on both sides. That goes for a skill inside it too. A `.git` in the folder is an edit.
A line about the person starting the skill, `user-invocable`, is `set`'s only under its mark. `outdated` says "edited" by the same function. For `npx skills` and dotagents a link in the source is held against what it leads to there, a file or a folder, since the first puts a copy of that there and the second a link to it in its own cache. Where that is not known and something is there, it is not known whether the person edited the skill. Left out are the quotes and lines that the Skill Studio before this one wrote.
What comes by itself is no edit: `.DS_Store` and `__pycache__`.

The command ends as `Done` when all that was asked for by name is done or is the newest already, as `Partial` when only some is, and as `Failed` when none is.

### How `update` merges

`update` takes a skill that the person edited and that no installer writes over, and puts what is new in the source together with their edits. Three versions are held against each other: the commit in our record, from which both began, what is on the disk, and the newest commit, or the one that `--pin` names. It begins with a copy of the new version and brings each edit into it, in `merged` in `core/app/merge.blood`. All of it is one change: `undo` brings back every byte, and the record has the new commit. What the person edited is what `outdated` calls edited, by the same function.
What `set` wrote into the skill's own files is no edit. It is written into the old and the new version first, so all three have it, and it cannot overlap.

In a text the lines are held against each other with Blood's package `diff`. What only one side changed is taken, and what both changed alike is taken once. Changes of both sides with no unchanged line between them are one place, as for git. When they are not the same there, that is an overlap.

| In the person's skill | In the new version | Then |
|---|---|---|
| Changed, added, deleted, or made to run | As it was | The person's |
| As it was | Changed, added, deleted, or made to run | The new version's |
| The same as in the new version | | That, once |
| The text changed | The text changed | Line by line |
| The text changed | Another bit for running, or the other way round | Both |
| Added | Added too, with another text | An overlap, with all of both, also when one is empty. No version came before both, so none is made up |
| Added | Added too, with the same text, and only one of the two may run | The person's bit |
| Added under a name such as `note` | Added as `Note`, or with the other Unicode form of `é` | The same as with one name, since this Mac takes both for one file. Another text is an overlap, and the answer has the other name |
| Changed, and it is not text or longer than 2 MB | Changed too | An overlap |
| Deleted | Changed | An overlap |
| Changed | Deleted | An overlap |
| Renamed | As it was | Renamed: the old name is deleted, and the new one added |
| Renamed | Changed | An overlap at the old name. The new one has the person's text |
| A link, a file or a folder in the place of something else | As it was | The person's |
| The same | Changed | An overlap |
| A file with an edit, where the source has a link that is as it was | | The person's file |

With an overlap anywhere in a skill nothing of that skill is written, so agents go on loading what they loaded. The answer names each file, its lines on both sides with the first five of each, and three ways on:

- `update NAME --mine` keeps the person's in those places alone and takes all the rest. The answer names what of the new version is left out. The record has the new commit, so the same overlap does not come again.
- `update NAME --original` gives up what they edited.
- They edit the skill until both say the same there, and ask again.

| When | Then | Why |
|---|---|---|
| `update` of several, of a source, or `--all` | Each is merged by itself. Those with an overlap are named and stay, and the others go | |
| `--mine` with `--all`, a source, `--from` or `--original` | Refused | It leaves out what an author changed, so the person names each skill |
| An agent that loads the skill could not load the merged one, as when both sides added the same key to the header | Left alone, with the agent and what it says, also with `--mine` | Two good headers can make a bad one |
| Both sides added the same key to `agents/openai.yaml`, in two places | Left alone, with the name of the file | Codex takes no key twice |
| Two skills of one source, of which one lies in the other | Each gets its own copy of the old and the new version. What the person edited or chose in one is never in the other | |
| The record has `tree` or nothing, and no commit | Left alone, with `--original` | Only a commit says from what both began |
| The skill's folder has a `.git` in it | Left alone: the person merges with git | The folder is exchanged as a whole, and `.git` is never copied |
| The person's edits are all in the new version | Only the record changes | |

### What `own` does

An installer writes over what a person edited in a skill it put here: the next `update` of `npx skills`, the next `install` of dotagents, and a teammate's too. `own NAME...` makes such skills the person's. In one change, with one `undo`, the installer's record lets go of each skill, as `remove` would have it, and the choices file names the source, the folder there and the commit it came from. The files stay, and so do the choices. It asks no network and runs no installer. Whether an installer may write over a skill is worked out in one place, `holders` in `core/app/own.blood`, for the command and for what `look`, `show` and `outdated` say. Decided on 30 December:

| When | Then | Why |
|---|---|---|
| `outdated` or `update` finds an edit in a skill of an installer | `own NAME` is offered, with the reason: that installer's next run writes over it | The way from an edit to safety is one command |
| The skill was not edited | The same | A person may want it before the first edit |
| `agents.toml` has rows `*`, for all skills of a source | The name goes into the `exclude` of every one, whatever its source, and out of the lock | dotagents would bring it again, and nobody knows without asking whether another source has one of that name. Not where dotagents would bring none: a row for the name itself counts before `*`, and a name such as `_private` is none that it takes. dotagents 3.5.0 takes an `exclude` of a name that the source does not have, in `install`, `sync` and `add` |
| The skill has links into dotagents' own copy of the source | Each becomes a link to the same file in the skill, or that file itself. The answer names them | dotagents writes that copy anew, and the skill with it |
| The record has the hash of the skill's folder and no commit | The hash is kept as `tree`. It tells what was edited, and the next update puts a commit in its place | No commit is guessed |
| The record has neither, or two records name different versions | The skill is the person's, and the answer says that what they edited cannot be told from the source's text: `update NAME --original` works, and an update that keeps edits does not, as for one with `tree` alone | The same |
| The skill was copied from a folder on this Mac | No source is written down, as for one made by hand | There is nothing to ask for a newer version |
| `npx skills` has several copies of it that hold the same | One stays, and the others become links to it | An edit in one would not be in the next |
| Those copies differ, or another folder has a skill of that name with other files | Refused, with a `remove PATH` for each | Only a person knows which one is right |
| Several folders have a skill of that name | Each one that an installer put there is taken over, with a line of its own in our record, and the answer names each folder. A folder that no installer put there stays as it is | A row of `agents.toml` may give a skill another name, and a backup is no installer's copy |
| `--here`, and a link in the repo leads a copy or a record out of it | Refused, and nothing is written there | That place is not the repo's |
| `--here`: the skill is the repo's | The records in the repo let go of it, and the line in `.agents/.gitignore` goes too. The answer says that the others get it as a skill made by hand once its folder is committed, and that no installer brings it to them before that | The choices file is one person's alone, and a repo has no record of ours |
| `agents.toml` is a link, or chezmoi has a file for it | The answer names the other file, which has to say the same. chezmoi's is found by its name, and chezmoi is not run. Without either, a sentence says that a program which writes `agents.toml` needs it too | Else that program brings the old list back |
| An installer's list asks for a skill of the person's all the same | `look`, `show` and `outdated` say so, with `own NAME`, which mends it. `remove` takes the skill out of that list too | Else the next install writes over it, or brings it back |
| A record would still ask for the skill after the change | Refused, with the record. `own` reads the records as they would be, by the same `holders`, before it writes | It must not promise what does not hold |
| `redo` | It works out `own` as things are now, and goes on only when that is what was done then. Else nothing changes, and it offers `own NAME` | An edit made since, or a new row in `agents.toml`, was not known then |
| `own` twice, or of a skill made by hand or got by `add` | `Done`, one sentence, and nothing is written | It is so already |
| A plugin's skill, Claude Code's own, a skill inside another one, a whole source | Refused, with the reason | A plugin comes whole |
| `undo`, and the skill was edited since `own` | The records are as before, byte for byte, and the edit stays. The answer says that the installer writes over it again | `own` changes no folder as a whole |

### What `remove` does

`remove NAME` takes a skill away for every agent: its folder, a second copy that holds the same, and every link to them. `remove PATH` takes one copy, one link or a dead link. `remove SOURCE` is for all that came from one source. What goes
is moved into the change's own folder, links first, so `undo` brings back every byte, permission and link, and `redo` takes it again. With `--preview` nothing is moved and the words are the same.
What goes is worked out in one place, `removal` in `core/app/remove.blood`, for the command, its preview, `redo` and the history alike. Decided on 29 December:

| When | Then | Why |
|---|---|---|
| The word starts with `/`, `~` or `.`, or has a `/` and something is there | It is a path. Else a plugin, then a skill, then a source | A path can be typed with Tab, and a skill is asked for far more often than a source |
| Several skills have the name, and they do not hold the same | Refused. Each is named with the command that takes it by its path. Bits, those of the folder itself too, and empty folders count, and so does a link that leads to another version | Only the person knows which one is meant. The last one goes by the name |
| ... and one of them cannot be read | The same, and that one is named | Nobody can say that it holds the same |
| Several copies hold the same | All go, with every link | They are one skill for the person |
| The command runs in a repo that has a skill of that name too | The home folder's goes. The answer says which agents still have the repo's, and offers `remove NAME --here` | Without `--here` every command is about the home folder. What a repo holds is shared with others |
| Only the other of the two has it: a skill, a source or a plugin, or a path outside the repo with `--here` | Refused, with the command for that one | A person who says "for everywhere" may not mean this repo, and `--here` never reaches outside it |
| `--here` in a folder below the repo's top | It is about what agents find in the repo from there: that folder's own skills and those above it, up to the top | An agent that runs there sees the same |
| `--here`, and a link outside the repo leads to the repo's folder | Refused, and that link is named | It would be dead, and `--here` takes nothing outside the repo |
| `--here`, and a link in the repo leads to a folder outside it, where the skill is | Refused, and what lies outside is named | The same |
| `--here`, and the top of the repo is the home folder | Refused | As with `add` |
| The skill lies in a repo's own `skills/` folder | It stays, by its name and with `--here`. A link that led to it goes, and the answer says where the original is | That is where a repo writes it. No agent looks there by itself |
| The skill lies in a folder that pi's settings name, in a repo or not | The same, also by its path. pi still has it, so the answer is `Partial`, or refused when no link is there to take | A person names such a folder because the originals are in it |
| A link in an agent's folder leads into a checkout, such as one of settings | The link goes, the checkout stays and is named | The checkout is what other computers get |
| The agent's whole skills folder is a link to a checkout | The skill in it stays, the answer names it, and is `Partial` when an agent still has the skill from there. When nothing else is left to take, it is refused | The same |
| `npx skills` or dotagents put the skill there | It goes, with its links, and in the same change what their records say of it, also when both name it, or one of them and Skill Studio. The answer names each file. For a source, all its skills, its rows and its entries go. No installer runs, so no Node and no network are needed | The record would bring the skill back at the next `install`. `undo` brings all of it back as it was |
| ... in a repo | The answer says that `agents.toml` or `skills-lock.json` is usually shared through git, so that others lose the skill too once this is committed | The file belongs to everyone who works there |
| ... and `npx skills` linked it for an agent we do not know | That link goes too, when it leads to the skill's own folder and no folder on the way to it is a link. What is no link, such as a repo's own `data/skills/NAME`, stays and is named | The link would be dead, and the folder may be the original |
| ... and only a link or one of several copies goes | The record stays, and the answer says that the installer may put it back | The skill is still installed |
| ... and dotagents only wrote down where it lay (`path:skills/NAME`), as its `sync` does with every skill made by hand | It goes like any skill made by hand, with its row and its entry. The answer says that this is the only copy, and that `undo` brings it back | Nothing is deleted: the folder is kept as after any removal. dotagents' own `remove` deletes it for good |
| ... and dotagents copied it from another folder on this Mac (`path:own/NAME`) | The copy goes. The folder it was copied from is not touched | That one is the person's |
| ... and the record is of a newer version, or written in another form than the installer's own, such as rows in braces | Refused before anything moves, with the file and the installer's own command | Nobody else's file is changed on a guess |
| ... and the path is a link the person made to a skill of dotagents | The link goes | dotagents has no record of it |
| ... and with `--here` a record in the repo is a link to a file outside it | Refused, and where it leads is named | `--here` never writes outside the repo |
| ... and `undo` comes when `agents.toml` has a row for that skill from another source | Refused, and that row is named | With two rows for one skill dotagents installs both, and the old one can win |
| ... and `redo` comes when the lists changed, so that `remove` would now write something else in them | Refused, and `remove` is offered | A new row for all skills of the source would bring the skill back |
| An installer's record cannot be read, for the Mac or, with `--here`, in the repo | No skill is removed there, also when another record names it. The file is named, with that installer's own command. A dead link still goes by its path | That record may name the skill too, and its installer would bring it back |
| Claude Code brings the skill itself | Refused, and `set NAME off` is offered | It would put it back |
| A skill of a plugin, by its name or its ID | Refused, with `remove tools@shop`, or for Codex with its own command | Claude Code would load it again |
| ... and the path or the name is that of a link the person made to it | The link goes, and the answer says that the plugin still has the skill | The link is the person's, the folder is the plugin's |
| An ID | As its path. For a folder that agents have by links alone, those links go | |
| Any other path that leads to a skill, such as a person's own link | Refused, and the skill's folder is named | What is behind it was not said |
| A name nobody has | Refused, and the closest name is told | It is most often a slip |
| A path, and it is the only one of that name | Refused. `remove NAME` is offered | By a path a person takes one of several, and seldom means the whole skill |
| A path to a folder that links lead to | The links go with it | They would be dead |
| After a path went, an agent has no skill of that name any more, or takes another copy | The answer says which agent, and where the other copy is | It is what a person wants to know before the choice between two copies |
| A link that this does not take leads to the skill, by one step or several: in the repo, in a checkout, or one of the person's own on the way | Refused before anything moves, and named, with the command that takes the link where there is one | It would be dead afterwards, and `undo` could not put back what led over it |
| A path leads out of the repo by a link | Refused, with where it leads | It is not the repo's to take |
| Another skill lies inside the folder | It goes too, and is named | It is part of the folder |
| Another skill, or an agent's settings, read a file in the folder through a link | Refused, and that file is named | Another skill would change |
| There is a choice for the skill in `wants.toml` or in an agent's settings | It stays, and the answer says in which file | The choice holds again when the skill comes back, by `undo` or by `add` |
| The skill was edited | It goes. No record knows of an edit yet for a skill that no installer put there | `undo` brings the edited one back |
| Something is in the place since, or the kept folder was changed | `undo` is refused, and names it | Nothing of the person's is written over |
| `redo` | It asks all of this again, and gives the same answer. When it would now take something else than it did, it is refused, with the command for what is there now | An installer may have the skill in its record since, or the other copy may be gone |

Whether another skill names this one in its text is for step 11, where that is read.

### Plugins and served skills

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| See the skills plugins bring, by plugin | keep | done | S | `sources` and `show tools@shop`: version, scope, on or off and by which file, skills and commands |
| Turn a plugin on or off | keep | done | S | `set tools@shop off`. It is one key, `enabledPlugins`, in Claude Code's settings, so Blood's normal edit and undo fit. Rust runs `claude plugin` and has no undo |
| Update a plugin | keep | done | M | `update tools@shop` runs `claude plugin marketplace update`, then `claude plugin update --json`. No undo: say so |
| Remove a plugin | keep | done | S | `remove tools@shop` runs `claude plugin uninstall --keep-data`. No undo: say so. For Codex, name the command to use inside Codex |
| List the skills one local MCP server offers | ask | missing | S | See question 2 |

### Repair and recovery

| Ability | Decision | Blood today | Size | Why, and the shape in Blood |
|---|---|---|---|---|
| Repair a broken header | keep | done | M | `fix NAME` changes only the lines at fault. A name unlike the folder's is not repaired, since every agent takes it, and of two equal keys the person picks one |
| Repair a dead link | merge | done | S | `remove PATH`, or `add` again |
| Turn a linked folder into links per skill; copy instead of link; keep live or parked; restore a moved folder | drop | missing | S | All exist only because folders were moved |
| Finish or give up a change that stopped halfway | merge | done | S | Every writing command settles it first, and one that cannot be settled blocks only its own paths. So `recovery list` and `recovery drop` go |
| A save an editor made into a file that was moved aside | merge | partly | S | The old file stays in the change's folder. Say so when its time is newer than the change |
| Is `git`, Node or `claude` there? | keep | missing | S | Ask only for what the command needs, and give the one line that fixes it. `gh` is no longer needed |

## How to build it

1. **Read the installers' records** into `facts`: `.skill-lock.json`, `skills-lock.json`, `agents.toml` with `agents.lock`, `installed_plugins.json`. Reading only.
2. **`fetch`**: one package that starts `git` and gives a commit and its skill folders. Tried on 0.0.26: a timeout also ends the program's children, but what it had printed is lost. `Command` has no way to set a variable, so start git through `/usr/bin/env GIT_TERMINAL_PROMPT=0`. Then `outdated` and `show SOURCE`.
3. **An edit that puts a whole folder in place.** `change` can move a folder aside today. Its exchange already works both ways, so this is a new kind of edit, not a new engine. Then `add`, `update` and `remove` for Skill Studio's own skills.
4. **Write into an installer's record what it would write itself**, in the same change as the folder, and never run it. `remove` and `update` do this: see "The records of the two installers".
5. Own versions, plugins, then Browse. For skills.sh use the Mac's `curl`: Blood's own encryption is not audited.

### Restoring a repo's skills

Run `apply --here --preview` from the repo or a folder below it. This shows the missing skills, sources, links and warnings. Use `apply --here` to restore them. The same trust checks as for `add` apply. A repo's records cannot grant trust. A reported source needs separate permission even to preview. Plain `apply` still follows the choices file.

Have the owning command on PATH outside the repo. Skill Studio runs `skills install --frozen-lockfile --agent universal` for Git entries with whole-folder hashes in version 2 of `skills-lock.json`. An agent copy counts as installed even without a shared copy. Restore checks Eve’s `agent/skills` and AstrBot’s `data/skills` too, leaving the repo’s own `skills` folder alone. Skill Studio checks every copy against the lock and restores a missing skill to the shared folder, with the same links to installed agents as `add --here`. Local paths, website indexes and direct downloads are listed as skipped. Only Git rows reach that installer’s temporary project. The installer needs an existing copy to verify the old version 1 hash during migration. It cannot do that for a missing skill.

The lock does not say which agents the original install was for. If no agent loads a skill that is already in the shared folder, restore reports that and offers the same `add --here` command as `show` when it can safely make the missing links. Undo of that command leaves the skill in place.

For `agents.toml`, Skill Studio runs `dotagents --project install` with the skill declarations and their source restrictions, even if the repo shares no `agents.lock`. This follows the declared refs. It compares an existing skill with its recorded revision when the source has moved. A wildcard can bring new skills. Local `path:` entries stay local, including wildcards. Explicit local names still override Git wildcards. A named skill can have a different name in its header. Preview shows both, and either can conflict with another skill.

When the repo has both `package.json` and `node_modules`, Skill Studio asks the installed `skills` CLI (tested with 1.13) to find bundled skills. It runs `skills sync --no-frozen-lockfile --no-remote --copy --agent universal -y` on a copy of the manifest, without the repo's lock. The macOS sandbox blocks network access and writes outside the temporary project and home. The dependency directory is available read-only. Skill Studio never installs dependencies or follows remote declarations in the manifest.

An existing entry in `skills-lock.json` takes precedence over a newly discovered package skill of the same name. A missing `node_modules` skill must match the recorded package, path, folder hash and version when given. When its package is not installed, cannot be read or differs from the record, that skill is skipped with the reason and the others are restored. So is one from a package of an npm workspace, which lies outside `node_modules` where the sandbox cannot read it. A link into `node_modules` stays as it is, also when its package changed or is gone. A skill that no record names gives way to one of the same name that is in the repo or in `agents.toml`. A newly discovered skill gets a copy, agent links and its own lock row in the same change. Existing copies and unrelated rows stay as they are.

Only restored skills get lock entries and ignore lines. For the configured agents Skill Studio knows, restore keeps the directory links dotagents expects on its next install. A directory link can also serve a skill from `skills-lock.json` when that agent would get the skill anyway. Restore refuses to replace an existing directory or to share unrelated skills.

Each installer gets its own temporary home and project. Neither sees the person's agent settings or Git login environment. Only installed tools run. Skill Studio does not download an installer. It prefers an installed Node executable on PATH over a version manager link that might download Node into each temporary home. A failed install, an edited copy or a change to the skills or records during the fetch stops the restore. One Undo takes the whole change back. When the restore created a lock and another installer changed it since, Undo refuses to remove it.

[The restore check](../../checks/restore.py) runs both real tools against disposable Git repos. dotagents 3.5.0 can rewrite Claude hooks, MCP settings and lock entries for skills already present. The check compares the project before and after, including those files.

### The records of the two installers

Read from the source of `npx skills` 1.13.1 and 1.6.0 and of dotagents 3.5.0 and 2.2.0, and tried with all four in temporary homes on 30 December 2026: a home and a repo each.

| | `npx skills` | dotagents |
|---|---|---|
| For the Mac | `~/.agents/.skill-lock.json`, or `$XDG_STATE_HOME/skills/.skill-lock.json`: version 3 | `~/.agents/agents.toml` and `agents.lock`: version 1 |
| In a repo | `skills-lock.json` at the top, shared through git: version 1 or 2 | The same two at the top. The list is shared, the lock is normally not. Also `.agents/.gitignore`, with a line `/skills/NAME` for each skill |
| Of one skill | One entry under `skills` | A row `[[skills]]` with its name, or one with the name `*` for all of a source, and a table `[skills.NAME]` in the lock |
| Other state | None. A file `<record>.lock` is there only while it runs | None. The copy of the source in `~/.local/dotagents` is only a cache |

**`remove` without the installer: yes, for both.** One home had the installer's own `remove`, a second one the same skills taken out by hand:

- `npx skills` 1.13.1: 0 files differ. `list`, `check`, `update` and in a repo `install` answer the same in both, and nothing comes back. 1.6.0 lays out its record otherwise, and answers the same.
- dotagents, both versions: only blanks in `agents.toml` differ. `list`, `doctor`, `sync` and `install` end with 0, and nothing comes back.
- Its own `remove` has a fault that this does not: where a skill has a row of its own and a `*` row takes it too, it takes out the first alone, and the next `install` brings the skill back. So the name goes into `exclude` of every `*` row of the source as well.
- The line in `.agents/.gitignore` must go: it would hide a later skill of that name from git.

**`update` without the installer (step 22b): yes, for both.** The new folder was put in place by hand, from a plain `git clone`, and the record written by hand:

- **`npx skills`, for the Mac: yes.** `skillFolderHash` is what `git rev-parse COMMIT:FOLDER` says, the same for 2 of 2 skills of a real repo on GitHub. For a skill at the top of its repo it is the commit. 1.13 also keeps `commit`, 1.6 does not. After that `check` and `update` say "All global skills are up to date" and write 0 files, with both versions.
- **`npx skills`, in a repo: yes.** `computedHash` is a SHA-256 over all files in the order of their paths: path, a zero byte, the length, a zero byte, the content, with Windows line ends as plain ones and without `metadata.json`, `.git`, `__pycache__` and `__pypackages__`. 1.13 also keeps `commit`. The result was the same, byte for byte, as its own `update` made, and `check`, `update`, `install` and `list` wrote 0 files. In a record of version 1 the hash is another one and there is no commit, so `update` leaves that to 1.13, which writes such a record anew as version 2.
- **dotagents: yes.** It keeps no hash: `resolved_commit` in the lock is all there is, and it reads it nowhere. It has no "up to date" either: `install` fetches and copies every skill each time. After ours it copied the very same bytes: 0 files differ, in a home and in a repo, and also from what its own `install` makes of the same start.
- **With a `ref` in the row, the row must move too.** With only the folder and the lock written, the next `install` put the old version back, in 3 of 3 skills. With `ref` in `agents.toml` and `resolved_ref` in the lock moved as well, 0 files differ. A `*` row has one `ref` for all its skills, so they go together: `update` of one of them has to say so and take all. `update` takes all.
- Without a `ref`, one skill can go alone. The next `install` then brings the others to the newest too, as it always does.
- `minimum_release_age` in `agents.toml` makes `install` take the newest commit that is old enough. `update` leaves the skill alone until the newest commit is that old, or `install` would take the skill back a step.
- What dotagents copies is the whole folder without `.git`. `npx skills` leaves out `metadata.json` too.
- **Tried with `update` itself**, on three skills of `vercel-labs/agent-skills`, for `npx skills` also of `anthropics/skills`, one of them edited. After it `npx skills` 1.13.1 and 1.6.0 said "up to date" for the two and wrote 0 files, for the Mac and with 1.13.1 in a repo. `install` of dotagents 3.5.0 and 2.2.0 then changed one file, the edited one, as it does without us, and 0 files after a row `*` for nine skills. `undo` left 0 files that differ from before.

**Another source for one skill (step 21b): yes, for both.** Tried with `npx skills` 1.13.1 and dotagents 3.5.0, which installed two skills from one repo, by `owner/repo` and by an https address elsewhere, for the Mac and in a repo. `update NAME --from` moved one of them to a fork that has it in another folder, while the old repo got a newer version of it. Then `check` and `update` of `npx skills` said "up to date" and wrote 0 files, and `install`, `list` and `doctor` of dotagents left the skill and its entries byte for byte as they were:

- `npx skills` needs `source`, `sourceType`, `sourceUrl` and `skillPath` beside the commit and the hash. A repo's record has no `sourceUrl` for GitHub. The record for the Mac has git's hash of the folder for GitHub, and its own hash for any other server.
- dotagents needs `source` and `path` in the row and `source`, `resolved_url` and `resolved_path` in the lock. An address outside GitHub needs `git:` before it, or dotagents takes it for a website.

## Behaviour worth keeping

Short paths, also above: `core/` is `crates/skill-studio-core/src/`, `host/` is `crates/skill-studio-host/src/`, `app/` is `apps/desktop/src-tauri/src/skills/`.

**Installers do more than they say**

- `npx skills remove NAME` deletes that name in the skill folders of every agent it knows, installed or not (`core/skills_cli_agents.rs:1`), and in a repo also `skills/`, `agent/skills/` and `data/skills/`. A repo that writes skills keeps its originals in `skills/`. Rust refuses the removal then (`core/ops_remove.rs:105`, `:187`). Version 1.13, tried on 29 December, leaves `skills/NAME`. It deletes `data/skills/NAME` when that holds the same files as the skill it installed, and else keeps it and says so. Up to 1.6 it deletes it always.
- It finds those folders through variables such as `CODEX_HOME` and `XDG_CONFIG_HOME`. Set them yourself, or it deletes in a folder you did not save (`core/skills_cli_agents.rs:162`). It also cleans up the name first (`core/ops_remove.rs:112`).
- `npx skills update` links the skill into every agent it knows. Take out links that were not there before, also after a failed run (`core/ops_update.rs:516`, `:801`). Without `--global` or `--project` it updates both (`core/ops_update.rs:81`).
- `npx skills` has no option for the folder, so a repo install must run inside the repo. Afterwards check where the skill landed, because exit code 0 has meant "in the home folder" (`core/ops_install_cli.rs:205`). Check that the repo folder exists before making anything (`:95`). A global run starts in the home folder (`core/ops_remove.rs:66`).
- `dotagents add` fails on some repos and ignores the path. So an update edits `ref` in `agents.toml` and runs `install` (`core/ops_update.rs:39`). That `install` rewrites **every** skill it lists, and brings back ones that were deliberately removed (`core/ops_update.rs:51`, `:323`). So one skill's update can lose edits in another (`core/pack_action.rs:608`).
- In a repo, dotagents keeps its files in the repo's top folder, not in `.agents` (`core/dotagents_ledger.rs:329`).
- A dotagents source that starts with `path:` can be the only copy of the skill. It is no update source, and removing it as a "pack" once deleted the files (`core/dotagents_ledger.rs:262`, `core/pack.rs:849`).
- Rust pins the version of `npx skills` it runs, and has a test that asks the real one (`core/skills_cli_agents.rs:11`).

**Is there a newer version?**

- Compare the skill's folder, not the repo's newest commit: a repo moves for other reasons. dotagents records the repo's newest commit, which can already hold the skill's last change (`core/skill_update_check.rs:618`).
- Compare a "take everything" source at its own pin (`core/skill_update_check.rs:733`), and say separately that it moved on.
- "Not known" is never "current". A record that cannot be read, a login that fails or a cut-off answer gives "not known" with the reason (`core/skill_update_check.rs:44`, `host/gh_currency.rs:298`).
- An answer counts only for the revision installed now (`host/saved_update_check.rs:1`). A slow check must not bring back a badge that an update has cleared since (`app/skill_update_check.rs:198`).
- The same source is spelled many ways: `owner/repo`, https, ssh, with `.git`. Letter case counts except on GitHub (`core/pack.rs:664`).

**Edits by hand**

- The hash in `.skill-lock.json` is GitHub's, and covers files the installer never copies, such as `metadata.json`. So a different hash alone is no edit. Also ask whether a file **or folder** is newer than the install (`core/lock_file.rs:426`, `:464`).
- The installer's own hash skips `.git`, `__pycache__` and `metadata.json` and reads Windows line ends as plain ones (`core/pack.rs:1520`).
- `agents.lock` has no hash of the files. Only the source at the installed commit can tell (`core/pack_action.rs:703`).
- Between the question and the answer a person can save again. Take the hashes that were shown, compare them again right before the write, and stop on any difference (`core/ops_update.rs:985`, `:749`; `core/pack_action.rs:345`).

**Adding**

- A folder that is already there may come from another source. "Already installed" needs the same source and the same files (`core/ops_install.rs:1064`).
- Never write through an agent folder that is itself a link to somewhere else, such as a dotfiles checkout (`core/install_targets.rs:18`). A link to the shared folder needs nothing (`:14`).
- Refuse a source folder that holds the target. Otherwise the whole home folder gets copied (`app/skill_install.rs:141`).
- Work out the trust question from the source itself, so that no caller can skip it. Spell it one way (`core/ops_install.rs:19`, `:120`).
- Refuse a source or pin that starts with `-`: git would take it for an option (`host/pack_remote.rs:93`).
- A hidden-code warning needs unpacking and running **close together**: large honest scripts do both far apart (`core/hidden_code.rs:46`).

**Running git and other programs**

- Clone without files, then ask for the skill folders in one request; one per file is slow (`host/pack_remote.rs:102`, `:121`). Fetch a source once for all its skills (`core/ops_install.rs:280`). Eight sources at once: SSH servers refuse more than ten (`core/pack.rs:519`). `clone --branch` takes no commit, so fetch a pin by its commit (`host/fork_remote.rs:84`).
- Turn off git's password question and set a timeout (`host/pack_remote.rs:17`, `:40`). Tell "no access" from "no git" by git's own text, and name the source (`core/pack.rs:372`).
- On a Mac without Apple's tools, `/usr/bin/git` opens an install window. Ask `xcode-select -p` first (`core/requirements.rs:206`).
- A program started from Finder does not see `npx` or `claude`. The app must pass on the login shell's `PATH` (`app/skill_process.rs:18`).
- Show the last lines of an error without npm's notices (`core/ops_update.rs:399`). `npx skills` prints "no access" codes on standard output, not on the error stream (`core/ops_install_cli.rs:234`). Give a child no input, or it can wait forever (`app/skill_process.rs:3`).

**Own versions**

- Save the starting version before the installer lets go of the skill. The installer can delete the folder and then fail, so always put the files back (`core/ops_fork.rs:475`, `:479`).
- With a "take everything" source, check afterwards that no other line of `agents.toml` still picks the skill (`core/dotagents_ledger.rs:239`, `:378`).
- Never put conflict marks into the live skill, because agents load it. Merge in a draft, and use it only when no mark is left and the header still reads (`core/ops_fork.rs:1156`, `:1223`). Marks must be longer than any `=====` in the text (`:1138`). Making the draft again must not lose a late edit in it (`core/ops_fork.rs:1540`).

**Undo and plugins**

- Put back only the record's own row, and keep fields you do not know (`core/lock_file.rs:47`, `:122`). A whole old file would lose what others wrote since. Undo of `add` must drop the row too. Refuse when the row changed since (`core/ops_install.rs:1677`).
- `agents.toml` may be a link into a dotfiles repo. Write the real file and keep the link (`core/ops_update.rs:123`).
- A plugin's version is in its own `plugin.json`, else in the marketplace's entry, else its commit (`app/skill_plugin_update.rs:3`). Refresh the marketplace first; if that fails, "up to date" is not known (`app/skill_plugin_lifecycle.rs:229`).
- Always name the plugin's scope and run in its repo, or the wrong copy is updated (`app/skill_plugin_lifecycle.rs:130`). Never agree for the person to a command that a marketplace wants to run (`:41`).

**Sharing and Browse**

- A copied install line must not hold logins, signed addresses or paths on this Mac (`core/pack.rs:285`).
- Never send the name of a private repo or its skills to skills.sh. Ask GitHub without a login first (`app/skill_install_counts.rs:86`).
- The key for skills.sh stays on the server. Its cache comes before its limit, and odd addresses are refused before both (`apps/server/src/skills-proxy-app.ts:505`, `:551`).

## Two questions for Sergiy

1. **Who installs a new skill?** Either Skill Studio does it itself with `git` and writes `from` and `at` into your one small file, or it runs `npx skills` or dotagents. Pick: itself. Undo is exact, Node is not needed, and your choice and its source sit in one file. Skills that dotagents or `npx skills` installed stay with them until you move them.
2. **May "list the skills one local MCP server offers" go?** Pick: yes. It only reads an address you type in, nothing can be installed from it, and it does not say what your agents see.
