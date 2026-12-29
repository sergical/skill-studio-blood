# Installing the command

People get the command in three ways: `npx skill-studio`, `npm install -g skill-studio`, or a plain download. All three hold the
same file, which runs on Apple and Intel Macs. **It needs macOS 15 or later.** An older Mac shows the system's own message.

| File | What it does |
|---|---|
| [build.sh](build.sh) | Builds for both kinds of Mac, joins, signs, and packs everything into `out/ship`. Without an account it signs for tests only |
| [npm](npm) | The npm package `skill-studio`, without the program, which `build.sh` puts in |
| [release.yml](release.yml) | What a release does on GitHub. Not active |
| [checks/install.py](../checks/install.py) | Installs what `build.sh` made from a stand-in registry on this Mac. A release runs it on both kinds of Mac |

The version is `VERSION` in [app.blood](../core/app/app.blood) and nowhere else. A release stops if the tag names another one.

## Choices

- **One npm package that holds the program itself.** `bin` names the signed file. There is no JavaScript that starts it, so nothing
  adds time, stands between the program and a signal, or can be missing. The download is 2.5 MB for both kinds of Mac together.
- **It works with other package managers too.** On 29 December 2026 npm 11, pnpm 12, Yarn 1 and 4 and Bun 1.5 all ran it, with the
  signature whole. pnpm takes a new version only when it is a day old, unless told otherwise.
- **The two old packages, `@skill-studio/cli-darwin-arm64` and `-x64`, stay on npm at 0.5.6**, for those who have that version. An
  update removes them from a person's Mac.
- **The archives that were checked are the ones published.** Nothing is packed again after the check.
- **Each release carries the old app's files on** (`latest.json` and two disk images), until step 34 makes a new app. The old app
  and the website look for them in the newest release.

## When a release fails halfway

Re-run only the job that failed. Once the release is public, running all jobs again stops at once, because it would replace files
people already have. Do not resume an older release after a newer one: it would become the newest again.

## Before the first release

1. **Version 0.6.0** in `VERSION`. It must be above 0.5.6, which is on npm now: npm does not make a lower one the newest.
2. **Put this code in [sergical/skill-studio](https://github.com/sergical/skill-studio)**, which is public, with `release.yml` in the
   place of `.github/workflows/release.yml`. The name must stay: npm trusts that file name.
3. **Five secrets there**: `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD`, `APPLE_ID`, `APPLE_APP_SPECIFIC_PASSWORD` and
   `APPLE_TEAM_ID`. Today's release uses the same names.
4. **On npmjs.com, `skill-studio`** must name that repo and `release.yml` as trusted publisher. Today's release needs the same.
5. **A first tag for trying**, `v0.6.0-rc.1`, with `0.6.0-rc.1` in `VERSION`. It becomes a pre-release on GitHub and `next` on npm, so
   nobody gets it by accident.
