# deck.json

```json
{
  "title": "Pulse: the first six months",
  "lang": "en",
  "mode": "stage",
  "theme": "ocean",
  "slides": [ { "kind": "…", "…": "…", "notes": "…", "sources": [ … ] } ]
}
```

- `lang`: `"he"` (right to left) or `"en"`. Layout, motion direction and labels follow it.
- `mode`: the look the deck opens in, `"stage"` (bold, animated, for a room) or `"quiet"` (light, calm). The presenter can switch while presenting.
- **Reduce motion** is on by default in both looks, regardless of the operating system setting. Press **M** (or use the Reduce motion button) to toggle it. Enabling motion replays the current click. Use `?motion=1` or `?motion=0` before `#stage` or `#quiet` to explicitly enable or disable motion at launch. Static embeds stay still.
- `theme`: the colour family, in both looks. Pick one that suits the subject and the person's brand:

| theme | feel | good for |
|---|---|---|
| `violet` (default) | deep violet, amber highlight | product and tech talks |
| `ocean` | navy, blue line, copper highlight | finance, operations, reviews |
| `ember` | warm brown-red, teal highlight | people, culture, customer stories |
| `forest` | deep green, gold highlight | growth, sustainability, health |
| `mono` | greys with one red highlight | serious, editorial, board rooms |

- Every slide has `notes` (what the presenter says, 2 to 3 sentences; written to `<name>-notes.md`) and `sources`.
- `logo` (optional): the person's logo file from the materials (PNG with transparency or SVG is best). It appears large on the title slide and small beside the slide number on every other slide. If it would disappear against the background (dark marks on dark Stage), it gets a white plate automatically; force this with `"logo": { "image": "logo.png", "plate": true }`, or turn it off with `"plate": false`.

## Pictures

The person's own pictures make a deck theirs. Every picture in the materials folder can be used: PNG, JPG, WebP, GIF (animated too), SVG, and iPhone HEIC photos (HEIC needs `pip install pillow-heif`; extract.py says so if it's missing).

When building, with Pillow installed (`pip install pillow`), the build:
- turns phone photos stored sideways upright (extract.py already reports their upright size);
- shrinks large photos to what a slide needs, so a deck of phone photos stays a few MB;
- converts HEIC to JPEG, which every browser can show;
- **removes location (GPS) and other hidden data** from photos, so the shared deck doesn't reveal where they were taken.

Without Pillow, pictures go in as they are, and the build warns about any photo that carries its location.

Where pictures go:

| The picture | Slide |
|---|---|
| one strong photo of people, a place or a product | **photo** (full bleed; a portrait photo takes the far half of the slide instead) |
| 2 to 4 photos that belong together | **gallery** |
| a screenshot that proves a point, with the part to notice | **evidence** (a tall phone screenshot gets a tall frame) |
| before and after | **compare** |
| the logo | deck `logo` |

## Sources

```json
"sources": [
  { "file": "notes.md", "where": "L9", "quote": "May: added a start screen for new users" },
  { "file": "adoption.xlsx", "where": "R2–R7, D", "quote": "January 18, June 43" },
  { "file": "start-screen-may.png", "where": "image", "quote": "Start here, three steps" }
]
```

- `file`: a path from materials.md (a bare file name works when it is unique).
- `where`: the locator from materials.md. Use `L9`, `L7–L9`, `R2, R7`, `R2–R7, D`, `Slide 3`, `Page 2` or `image`. A column suffix selects that column plus the row labels in A. For workbooks with multiple readable sheets, include `sheet` on the source. Quotes are checked only within the cited locations.
- `quote`: copied exactly. For spreadsheets, cell values separated by commas or spaces; they may come from rows that are not next to each other ("January 18, June 43"). For an image, what it shows in a few words (not checked).
- The footer of each slide lists its sources automatically.

## Data references

Chart, bar and number slides read their values from a table in the materials:

```json
"data": { "file": "adoption.xlsx", "sheet": "Usage", "label": "A", "value": "D", "unit": "%" }
```

- `label`, `value`: column letters (`"A"`) or exact header text. Row 1 is the header.
- `sheet`: optional; the first sheet by default.
- `unit`: optional. `"%"` is detected from the header or the cells.

## Slide kinds

Clicks are how many presses the slide takes; each one reveals the next part.

### title (1 click)
```json
{ "kind": "title", "headline": "Pulse: the first six months", "sub": "Should we roll it out company-wide?" }
```
The talk's name and the question it answers. No agenda slides.

### statement (1 click)
```json
{ "kind": "statement", "headline": "The screen arrived the month usage jumped. That does not make it the cause.",
  "emphasis": "does not make it the cause", "sub": "The notes say it doubled usage. The data doesn't show that." }
```
One sentence fills the slide. Use it at turning points. `emphasis` must be an exact part of `headline`; it gets underlined. Up to three lines.

### number (1 click)
```json
{ "kind": "number", "data": { … }, "show": "change",
  "label": "more of the company is active than in January", "context": "From 18% in January to 43% in June." }
```
One huge figure that counts up. `show`: `last`, `first`, `max`, `min`, `change` (last − first, shown as +25 with "percentage points" for %), `ratio` (last ÷ first, shown as ×2.4), or a label from the data. `label` completes the figure into a sentence.

### trend (1–3 clicks)
```json
{ "kind": "trend", "headline": "Usage grew every month, most in May", "data": { … },
  "spotlight": ["April", "May"], "chartTitle": "Active employees, by month", "question": "What changed in May?" }
```
A line chart that draws itself with a live value at its tip. The next click shows the first-to-last change if nonzero. Even when the series returns to its starting value, `spotlight` gets its own click: everything else dims, the step between two **adjacent** labels lights up, and the `question` appears. 3 to 24 points. If an **evidence** slide comes right after, it opens out of the spotlight point: the deck's strongest moment, so save it for the step that matters.

### bars (1 click)
```json
{ "kind": "bars", "headline": "Finance and support still lag behind", "data": { … },
  "highlight": "Finance", "chartTitle": "Active employees in June, by team", "order": "desc" }
```
Ranked bars that grow and count. `highlight`: one label to color. `order`: `"desc"` (default) or `"data"`. Up to 10 bars.

### compare (2 clicks)
```json
{ "kind": "compare", "headline": "What a new user saw, before and after", "panels": [
  { "label": "April", "image": "home-april.png", "caption": "An empty home screen" },
  { "label": "May", "image": "start-screen-may.png", "caption": "Three steps, starting with a file",
    "focus": { "x": 0.24, "y": 0.31, "w": 0.71, "h": 0.11 } } ] }
```
Before and after, side by side. Click 1 shows the first; click 2 wipes in the second. Exactly two panels, each with an image.

### evidence (1 click)
```json
{ "kind": "evidence", "headline": "In May, new users got a start screen", "image": "start-screen-may.png",
  "focus": { "x": 0.24, "y": 0.31, "w": 0.71, "h": 0.11 }, "click": { "x": 0.89, "y": 0.36 },
  "body": "Instead of an empty home screen, a new user lands on three steps.",
  "caveat": "Usage jumped the same month. That is timing, not proof.", "caption": "The start screen, May release" }
```
A real screenshot or photo, with the story beside it. `focus` outlines the part that matters; `click` adds a cursor that glides to that spot, clicks, and fades out (so it shows in the motion, not in the final screenshot). Add `"spark": true` to show a small chart of the trend right before it (only after a trend with a spotlight); leave it off when the slide is already busy.

### photo (1 click)
```json
{ "kind": "photo", "headline": "In May, this became the first thing a new user sees",
  "sub": "A start screen with three steps, instead of an empty home screen.",
  "image": "start-screen-may.png", "focus": { "x": 310, "y": 251, "w": 910, "h": 92 } }
```
The picture fills the whole slide; the point is written over its darkened lower part. The camera pushes slowly toward `focus` (optional: the part of the picture to keep in frame). Best with a photo of people, a place or a product: the slide that makes a room feel something. Use an image at least 1600 px wide; the build warns when it will look soft. Keep the important part of the picture in the top half, where the text doesn't cover it. A **portrait** photo (taller than wide) is not cropped to a strip: it fills the far half of the slide and the words sit beside it.

### gallery (1 click)
```json
{ "kind": "gallery", "headline": "Two days in pictures", "images": [
  { "image": "IMG_0412.HEIC", "caption": "Morning kickoff" },
  { "image": "workshop.webp", "caption": "The workshop", "focus": { "x": 0.2, "y": 0.1, "w": 0.6, "h": 0.6 } },
  { "image": "demo.gif", "caption": "The demo" } ] }
```
2 to 4 pictures side by side, each rising in with a slow zoom. Pictures are cropped to fill equal frames; `focus` keeps a part of a picture in frame. Captions are optional and short.

### quote (1 click)
```json
{ "kind": "quote", "quote": "I don't know where to start, so I just don't log in.",
  "by": "Support team lead, June interview", "source": { "file": "interviews.md", "where": "L4" } }
```
Someone's exact words, big, with who said them. `source` is required, and the build **stops** if the words are not in that file: never paraphrase in a quote. One or two sentences.

### timeline (1 click)
```json
{ "kind": "timeline", "headline": "Three changes in six months", "highlight": "May",
  "items": [ { "date": "January", "title": "Opened to everyone with access" },
             { "date": "March", "title": "Sign-in with the company account" },
             { "date": "May", "title": "A start screen for new users", "detail": "Instead of the empty home screen" } ] }
```
3 to 6 dated events on a line that draws in reading order; each lands as the line reaches it. `highlight`: the item that matters (its `date`, or its position from 0). Keep `date` short (a month, a year, "Q2"); `title` up to about 35 characters; `detail` optional.

### steps (1 click, or one per step)
```json
{ "kind": "steps", "headline": "How a new user starts now", "reveal": "each", "highlight": 0,
  "items": [ { "title": "Import a file", "detail": "The first step, with its own button" },
             { "title": "Name the project" }, { "title": "Invite a teammate" } ] }
```
A process of 2 to 4 steps, box by box with arrows between. `reveal`: `"all"` (default, one click) or `"each"` (one click per step, for walking the room through it). `highlight`: the step that matters (its `title`, or its position from 0).

### list (1 click)
```json
{ "kind": "list", "headline": "Three checks before we decide", "items": ["…", "…", "…"] }
```
2 to 6 short items, revealed in turn. Best as the last slide: decisions, next steps, the ask.

## Image regions

`focus` (`x`, `y`, `w`, `h`) and `click` (`x`, `y`) mark a spot on the image from its top-left corner, either **in pixels of the original image** (materials.md lists each image's size) or as **fractions** of its width and height (all values 0 to 1). Look at the image, find the element's box, and write it down. After rendering, check that the outline sits exactly on the element and adjust.

## Length limits

Headlines above charts, bars, comparisons, timelines, steps and lists must fit on **one line**: about 40 characters, in Hebrew or English. The runtime shrinks text that is a little too long, and the render check reports what still doesn't fit. Title and photo headlines get up to 2 lines, statements 3, quotes 4, and evidence headlines 3 in a narrow column.

## What the build checks, and what it can't

- **Checked:** every `data` reference (file, sheet, columns, spotlight labels), every image and region, every quote slide's words, and every `sources` quote against its file. Every number in slide text (headlines, subs, labels, context, body, caveat, captions, questions, chart titles, list items, quotes, timeline and step text, panel text) must appear in that slide’s cited passages or follow from its own data (also available to the evidence slide immediately after a spotlight): a value, the count, the change or percent change from one point to the next, or the change, ratio or percent change between first and last, lowest and highest, or a `highlight`/`spotlight` label and the lowest or highest. Comparing two other points ("March to June doubled") warns: cite a number from the materials instead, or compare first and last.
- **Not checked:** whether a sentence without numbers is true, and numbers written as words ("three", "שתי"). That is your job: each claim should come from the materials you cite.
- **Words the skill adds:** charts and numbers get unit labels from the deck's language: for a percentage, "+25" with "percentage points" / "נקודות אחוז"; the spotlight step's "points in one month" / "נקודות בחודש אחד"; the change's span "January to June" / "ינואר עד יוני". You don't write these; check that they read well in the render.
- **Labels must match the cell text exactly** (spotlight, highlight, `show`), e.g. `"מאי"`, not `"May"`, when the sheet says מאי.
- **Unreadable files** (a scanned PDF, a damaged file) can't back a claim; the build warns if you cite one. Leave out claims that depend on them, and tell the person what data would let you include them.
- **Locators:** `L12` for a text line, `R2–R7, D` for rows and a column, `Slide 3` for an old deck, `Page 2` for a PDF, `image` for a picture.
- In Hebrew, `show: "change"` on a percentage renders as "+25" followed by "נקודות אחוז".
