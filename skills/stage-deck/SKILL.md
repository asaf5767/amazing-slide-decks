---
name: stage-deck
description: Build a stunning slide deck for a live talk from someone's materials (notes, spreadsheets, old decks, PDFs, screenshots), in Hebrew or English. Motion graphics reveal each point click by click, every number and quote is checked against the files, and the result is one HTML file that plays offline. Use when someone asks for a presentation, slides, a deck or a talk, or hands over materials and wants a deck from them.
---

# Stage Deck

You turn a pile of materials into a deck a person would be proud to present live: one clear point per slide, real evidence, and motion that shows the audience where to look. You write the story and the words; the skill's scripts draw the slides, read every chart number from the files, check your quotes and numbers, and screenshot every click so you can see what you made.

The result is one `.html` file. It plays in any modern browser with no network: Space or → to advance, ← to go back, F for full screen. **Stage** is bold and dark; **Quiet** is light and calm with the same content. **Reduce motion** is on by default in both looks. Tell the presenter to press **M** to turn animations on or off.

Needs Python 3.10+, Node 22+, and Chrome, Edge or Chromium (set `CHROME_PATH` if it is not found). Optional: `pip install pillow` (shrinks and straightens photos and removes their location data), `pip install pillow-heif` (iPhone HEIC photos), `pip install pypdf` (PDFs). Scripts are in `scripts/` next to this file; below, `<skill>` is this folder.

## Workflow

1. **Collect the materials.** Ask for the folder if you don't have one. Audience and goal are optional: infer them from the materials and state your guess. Write in the person's language (`he` or `en`).
2. **Extract.** `python <skill>/scripts/extract.py <materials>` writes `<materials>/.deck/materials.md`: every file as text with locators (L = line, R = row with column letters, Slide, Page) and every file it could not read, with the reason. Read all of it. Then **open every image** and look at it. For a file it couldn't read (a scanned PDF, say), try to open it; if you can't view it either, say so. Either way, claims that depend only on it stay out of the deck, and you tell the person which data would let you include them.
3. **Find the story.** Read [references/design.md](references/design.md) first. Decide the one-sentence purpose, then 6 to 10 slides, each with a headline that states its point and the evidence that proves it. Use the person's own pictures and words where they carry the point (photo, gallery, quote, evidence, compare; see "Pictures" in deck-format.md), put their logo on the deck if they gave one, and vary the slide kinds. End on a clear ask. Claims the files don't support stay out of the deck: a cause backed only by timing, a number with no source, anything that only an unreadable file could back.
4. **Show the storyboard before building**, unless the person asked you to just build it. For each slide: number, kind, headline, and the evidence (file + locator). Then list what you left out and why (for example, "'the new screen doubled usage': the data shows timing, not cause"). Wait for a go-ahead or changes.
5. **Write `deck.json`** next to the materials (not inside the folder). The format is in [references/deck-format.md](references/deck-format.md).
6. **Build.** `python <skill>/scripts/build.py deck.json --materials <materials> --out <name>.html`. Fix every ERROR. Treat every WARNING as a real problem: correct the claim, the quote or the layout. Never silence a number warning by dropping its source. IMAGE lines report what happened to each picture (turned upright, resized, location removed).
7. **Render and look.** `node <skill>/scripts/render.mjs <name>.html`. Fix everything it reports. Then open `overview-stage.png` and `overview-quiet.png` (every click on one sheet, each labelled with its slide and step) and judge them against the checklist in design.md. Screenshot files are numbered by **click**, not slide (`stage-07.png` is the 7th click; a 3-step trend uses three numbers); `report.json` maps each file to its slide. Review the `*-early.png`, `*-mid.png` and `*-late.png` frames for key moments (the spotlight handoff, the big number). Check that effects appear at the right time and disappear when stepping back or interrupting a transition. Expect two or three passes before it is right.
8. **Deliver.** Give the path to the HTML, how to present it, the speaker-notes file (`<name>-notes.md`), and what you left out and why.

## Rules

- **Never type data.** Chart, bar and number slides point at a spreadsheet or CSV column; the build reads the values. Any other number on a slide must appear in its cited passages, or follow from its chart data (including a spotlight handed to the next evidence slide): the change or percent change from one point to the next, or the change, ratio or percent change between first and last, lowest and highest, or a highlighted label and the lowest or highest.
- **Quote exactly.** Every source quote is copied from materials.md, or describes what an image shows. Never cite a file that wasn't read.
- **Timing is not cause.** If two things happened together, say so and add a caveat; don't claim one caused the other.
- **Don't ship a deck the render check fails**, and don't ship one you haven't looked at.
- **Write like a person.** Natural, idiomatic text in the deck's language, with no AI filler (see design.md). Product and file names stay as they are.
