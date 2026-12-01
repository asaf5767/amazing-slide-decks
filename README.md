# Amazing Slide Decks

A local, Hebrew-first presentation studio for live talks. Give it a topic, notes, or images. Pick one of three opening slides made for that talk. The studio shows the actual build as it happens, then lets you edit the result and present it from the browser.

**Present in the browser for motion.** `F` toggles fullscreen, `Space` advances a build or slide, and `P` opens the presenter’s notes, timer, and next-slide preview. The assembled `projects/<id>/out/deck.html` also opens offline. PDF is for sharing; PowerPoint keeps text editable over a rendered background (not editable chart data or live animation).

## Run locally

From the repository folder, use Python 3.12, Node.js 20 or newer, and Chrome or Edge. Sign in to Claude Code before starting a new deck. The sample and smoke test do not call Claude.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci
python -m studio.start
```

**macOS (Terminal)**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
python -m studio.start
```

The studio opens a local browser tab. Leave the terminal running during the talk; use Ctrl+C to stop the server. On subsequent runs, activate the same environment and run `python -m studio.start`.

## Verify without generating a deck

With the environment active, `python scripts/smoke_deck.py` checks the bundled six-slide Hebrew example through assembly, slide checks, events, and the live presentation route. The [13-slide showcase](examples/showcase) contains the visual building blocks: charts, timelines, diagrams, and device mockups. Both use illustrative data, not research findings.

[Design](docs/specs/2026-11-29-deck-studio-design.md) · [Build plans](docs/superpowers/plans)
