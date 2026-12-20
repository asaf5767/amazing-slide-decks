# Decks people remember, from a folder of files

> **Claude Code, or any coding agent:** if someone sent you here to install this skill, follow the section "If you are a coding agent" at the end of this file.

**A Claude Code skill that turns your files into a live slide deck for a talk.**
Give it a folder of notes, spreadsheets, an old deck, PDFs and photos. It finds the story, shows you a plan to approve, and builds a deck where every click reveals the next point in motion: a chart that draws itself, a number that counts up, a screenshot that opens out of the chart.
Every number and quote is checked against your files. You get one file that plays in the browser, with no internet needed.

[עברית](README.md)

![Every click of the sample deck](skills/stage-deck/examples/overview-stage.png)

A second sample, in Hebrew: [using AI at work, for non-technical people](skills/stage-deck/examples/ai-at-work.html) (open the file in a browser; the data in it is made up). Its materials are in `skills/stage-deck/examples/ai-at-work`.

## Install with one message

Open the Claude desktop app, go to the Code tab, paste this message and send it:

```text
Install the stage-deck skill from https://github.com/asaf5767/amazing-slide-decks — check what my computer is missing, ask me before each install, and explain in plain English what you're doing. When it's ready, build the sample deck and open it in my browser.
```

From there Claude leads: it downloads the skill, checks what your computer is missing and asks before each install. At the end the sample deck opens in your browser.
- Claude Code asks for your OK before each thing it does on your computer. That is normal: read its explanation and approve.
- On Windows a window may pop up: "Do you want to allow this app to make changes?". Click "Yes".
- On a Mac you may be asked for your computer's password. It does not show as you type, and that is normal.

## Your first deck

1. **Put everything in one folder:** notes, an Excel or CSV file with the numbers, an old deck, PDFs, screenshots, phone photos and your logo.
2. **Tell Claude:** "Build me a deck from the files in this folder, for a 10-minute talk to leadership."
3. **Approve the plan.** Claude lists the slides, each with its headline and the evidence from your files. It also says what it left out and why, such as a claim your data doesn't support. Correct it in plain words.
4. **Claude builds and checks.** It screenshots every click, fixes what's off, and gives you one `.html` file and speaker notes.
5. **Present.** Open the file in a browser: Space or → for the next click, ← to go back, F for full screen. Switch between dark Stage and light Quiet at any time. **Reduce motion** is on by default. Press **M** to turn animations on or off.

## What's in a deck

- **13 slide kinds:** title, statement, big number, quote, full-bleed photo, gallery, timeline, steps, trend chart, bars, before and after, annotated screenshot, and list.
- **Data is never typed.** Charts and numbers are read from spreadsheet columns. The build warns about any number that isn't in your files, and Claude fixes it before the deck goes out. A quote that isn't word for word in your files stops the build.
- **Your own pictures,** iPhone HEIC included. Sideways photos are turned upright, big ones are shrunk, and their location data is removed.
- **Hebrew and English,** right to left done properly, and 5 colour themes.
- **One file,** no internet, no account.

## What you need

- The Claude desktop app (Windows or Mac) and a paid plan that includes Claude Code.
- Claude installs the rest after you approve: Python and Node.js. You also need Chrome or Edge, which most computers already have.

## Updating

Tell Claude: "Update the stage-deck skill from https://github.com/asaf5767/amazing-slide-decks".

## Licence

Open source under the [MIT licence](LICENSE): use it, change it and share it, at work too. The Heebo font embedded in every deck is under the SIL Open Font License.

## With another coding agent

The skill is instructions and scripts in `skills/stage-deck`, so any coding agent that reads skills can use it. I tested it with Claude Code. Details for developers: [skills/stage-deck/README.md](skills/stage-deck/README.md).

Earlier prototypes (a studio app, a UI and a PPTX exporter) are kept on the `archive/studio-prototypes` branch. They are not maintained.

---

## If you are a coding agent

The person who sent you here wants the **stage-deck** skill installed so you can build slide decks from their files. Assume they are not technical.

1. **Where the skill goes.** Claude Code: `~/.claude/skills/stage-deck` (Windows: `%USERPROFILE%\.claude\skills\stage-deck`). GitHub Copilot: `~/.copilot/skills/stage-deck`. Another agent: its own skills folder, or any folder if it has none (then read the skill's `SKILL.md` by path whenever you build a deck).
2. **Get the files.** `git clone --depth 1 https://github.com/asaf5767/amazing-slide-decks "<temp folder>"`, then copy `<temp folder>/skills/stage-deck` to the skills folder, replacing an older copy if there is one (the skill folder holds no user files), and delete the temp folder. If `git` is missing, don't install it for this: download https://github.com/asaf5767/amazing-slide-decks/archive/refs/heads/main.zip, unpack it, and copy `amazing-slide-decks-main/skills/stage-deck` the same way.
3. **Check what is missing,** then ask about each missing piece separately: say what it is in the same sentence, why the skill needs it, and the size.
   - **Python 3.10 or newer** (runs the build). Check `python --version`; on Windows also `py -3 --version`; on a Mac `python3 --version`. Install: Windows `winget install --id Python.Python.3.13 -e --scope user --source winget --accept-source-agreements --accept-package-agreements` (say that installing accepts its free licence terms); Mac `brew install python@3.13`.
   - **Node.js 22 or newer** (screenshots every click to check the layout). Check `node --version`. Install: Windows `winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-source-agreements --accept-package-agreements`; Mac `brew install node`.
   - **Chrome or Edge** (the render check drives it in the background). Windows almost always has Edge. If neither is found, ask them to install Chrome from https://www.google.com/chrome/.
   - On a Mac without Homebrew, the person installs it themselves from https://brew.sh. Tell them it asks for the computer's password, which does not show while typing.
   - **Optional, one question:** `python -m pip install --user pillow pillow-heif pypdf`, so phone photos are turned upright, shrunk and stripped of their location, iPhone HEIC photos work, and PDFs can be read (about 30 MB).
4. **Prove it works.** Build the sample deck into a folder they choose (suggest `decks/sample` in their home folder):
   `python <skill>/scripts/build.py <skill>/examples/pulse.deck.json --materials <skill>/examples/pulse --out <folder>/pulse.html`, then `node <skill>/scripts/render.mjs <folder>/pulse.html`, then open `pulse.html` in their browser.
5. **Tell them how to use it,** in two or three short lines: Space or → for the next click, F for full screen, the Stage and Quiet buttons for the two looks. To make their own deck, they put their files in one folder and write: "Build me a deck from the files in this folder" (or the same in Hebrew). In this session, read `<skill>/SKILL.md` and follow it when they ask; new Claude Code sessions load the skill by themselves.
6. **Throughout:** talk in their language (English if they wrote in English), plain words, one short step at a time. Ask before every install or download and wait for a yes; a "no" is fine, say what won't work without it. Never paste error output or tracebacks: say in one sentence what failed and offer to copy the details. Never publish, push or upload their files.

To **update**, repeat steps 2 and 3.
