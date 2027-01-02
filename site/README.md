# beta.useskillstudio.com

The page for the version for trying, until 0.6.0 takes the place of the current app on [useskillstudio.com](https://useskillstudio.com). Plain files in `beta/`, with nothing to build. Look at it with `python3 -m http.server --directory beta`.

- **Publish:** `npx wrangler@4 deploy` in this folder.
- **A new version for trying:** change `v0.6.0-rc.1`, and the size beside it, everywhere in `beta/index.html`, and publish after the release is out.
- **Look:** the layout, the headline and the falling skills are those of the current homepage. The red, the ragged stamps, the capitals and the dotted bars are after [blood-lang.org](https://blood-lang.org). A name struck out in red is a skill that is off and still in its place.
- **Numbers:** each was measured, and the text beside it says on what. The 6,509 stops and 464,495 checks are those of `checks/cuts.py` on the program of this version, in [plan.md](../docs/parity/plan.md). Memory is the middle of 11 runs of `list --json`, against `scan --json --limit 500` of 0.5.6, on the home of `window/checks/home.py`.
- **Not in search engines:** `beta/_headers` and the page say `noindex`.
- **From others:** [OpenMono](https://openmono.com) by Anomaly (`fonts/OFL.txt`) and [Planck.js](https://github.com/piqnt/planck.js) (`js/planck-LICENSE.txt`).
