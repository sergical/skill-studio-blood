# Installing the command

People get the command in three ways: `npx skill-studio`, `npm install -g skill-studio`, or a plain download. All three hold the
same file, which runs on Apple and Intel Macs with macOS 15 or later.

| File | What it does |
|---|---|
| [build.sh](build.sh) | Builds for both kinds of Mac, joins, signs, and packs everything into `out/ship`. Without an account it signs for tests only |
| [npm/skill-studio](npm/skill-studio) | The package people name. Holds only a [starter](npm/skill-studio/bin/skill-studio.js) |
| [npm/cli-darwin-arm64](npm/cli-darwin-arm64) | The package with the program |
| [publish-npm.sh](publish-npm.sh) | Publishes the program, waits until npm serves it, then publishes the starter |
| [release.yml](release.yml) | What a release does on GitHub. Not active |
| [checks/install.py](../checks/install.py) | Installs what `build.sh` made from a stand-in registry on this Mac. A release runs it on both kinds of Mac |

The version is `VERSION` in [app.blood](../core/app/app.blood) and nowhere else. A release stops if the tag names another one.

## Choices

- **One package for the program, not one for each chip.** npm lets a package name several chips, and both halves together are
  2.5 MB to download.
- **It keeps the name `@skill-studio/cli-darwin-arm64`**, although it runs on Intel too. npm trusts our release only for
  packages that exist and that Sergiy has set up by hand, and this one exists. People never type the name.
  `@skill-studio/cli-darwin-x64` stays on npm at 0.5.6, for those who have that version.
- **The starter repairs every kind of install the same way**: it installs the missing package inside its own folder. The old one
  did it only for `npx`.
- **The archives that were checked are the ones published.** Nothing is packed again after the check.
- **Each release carries the old app's files on** (`latest.json` and two disk images), until step 34 makes a new app. The old app
  and the website look for them in the newest release.

## Before the first release

1. **A version above 0.5.6**, which is on npm now. npm does not make a lower one the newest. Pick: `0.6.0`.
2. **Put this code in [sergical/skill-studio](https://github.com/sergical/skill-studio)**, which is public, with `release.yml` in the
   place of `.github/workflows/release.yml`. The name must stay: npm trusts that file name.
3. **Five secrets there**: `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD`, `APPLE_ID`, `APPLE_APP_SPECIFIC_PASSWORD` and
   `APPLE_TEAM_ID`. Today's release uses the same names.
4. **On npmjs.com, both packages** must name that repo and `release.yml` as trusted publisher. Today's release needs the same.
5. **A first tag for trying**, such as `v0.6.0-rc.1`, with the same text in `VERSION`. It becomes a pre-release on GitHub and
   `next` on npm, so nobody gets it by accident.
