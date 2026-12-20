# stage-deck

A skill that lets any coding agent turn a folder of materials into a stunning slide deck for a live talk: one point per slide, motion graphics that reveal each point click by click, every number and quote checked against the files, and one HTML file that plays offline.

![Every click of the sample deck](examples/overview-stage.png)

## Install

The easy way: paste the one-message install from the [repository README](../../README.en.md#install-with-one-message) into Claude Code (or any coding agent), and it installs the skill and what it needs, asking before each install.

By hand, copy this folder to where your agent looks for skills:

| Agent | Folder |
|---|---|
| Claude Code | `~/.claude/skills/stage-deck` (all projects) or `<project>/.claude/skills/stage-deck` |
| GitHub Copilot | `~/.copilot/skills/stage-deck` or `<project>/.github/skills/stage-deck` |
| Any other agent | anywhere; tell it: "Follow `<path>/stage-deck/SKILL.md`" |

Needs Python 3.10+, Node 22+, and Chrome, Edge or Chromium. Optional: `pip install pillow pillow-heif pypdf` to shrink, straighten and strip location data from photos, to read iPhone HEIC photos, and to read PDFs.

## Use

> Make a deck for my talk from the files in `C:\talks\pulse`.

The agent extracts the materials, proposes a storyboard (with what it left out and why), builds the deck, screenshots every click, fixes what's off, and hands you `<name>.html` and speaker notes.

Presenting: Space or → for the next click, ← to go back, F for full screen. Switch between **Stage** (dark) and **Quiet** (light) at any time. **Reduce motion** is on by default. Press **M** to turn animations on or off.

## What's inside

| | |
|---|---|
| `SKILL.md` | The workflow and rules the agent follows |
| `references/deck-format.md` | `deck.json`: the slide kinds and their fields |
| `references/design.md` | How to find the story, pick slides, write, and review |
| `scripts/extract.py` | Materials → text with locators (notes, CSV, Excel, PowerPoint, PDF, pictures) |
| `scripts/images.py` | Picture formats, upright size, location data; prepares each picture for the deck |
| `scripts/build.py` | Checks `deck.json` against the files, builds the single-file deck |
| `scripts/render.mjs` | Plays every click offline in Chrome; screenshots and a layout check |
| `runtime/` | The deck player (HTML/CSS/JS, no dependencies) |
| `assets/` | Heebo (Hebrew + Latin, SIL Open Font License) |
| `examples/` | Sample materials and the deck built from them |

Slide kinds: title, statement, number, photo, gallery, quote, timeline, steps, trend, bars, compare, evidence, list. Themes: violet, ocean, ember, forest, mono (each with a dark Stage and a light Quiet look). Your own pictures (PNG, JPG, WebP, GIF, SVG, HEIC) and logo. Hebrew and English, with right-to-left layout handled throughout.

## Tests

```powershell
python -m unittest discover -s tests
```

Builds both sample decks (Hebrew and English), checks that invented numbers, wrong quotes and bad references are caught, checks the picture handling (phone rotation, location removal, shrinking, WebP/GIF/SVG/HEIC, logo and gallery), and renders every click with the layout check (skipped without Node 22 and a Chromium browser; HEIC tests need `pillow-heif`).

## Licence

MIT ([LICENSE](LICENSE)). Heebo in `assets/` is under the SIL Open Font License ([heebo-OFL.txt](assets/heebo-OFL.txt)).
