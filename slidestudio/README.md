# Slide Studio (v1 loop)

Drop materials, review a storyboard that cites its sources, approve, edit one slide, then present from a single offline HTML file.

```powershell
python -m slidestudio
```

Needs Python 3.12 and a Chromium-based browser. Reading PDFs and old decks uses `pypdf`; the sample generator also uses `openpyxl`, `python-pptx` and Pillow. Projects are saved in `slidestudio/data/` (git-ignored).

**Try it:** click **נסו עם חומרים לדוגמה**. The synthetic Pulse sample has notes, a spreadsheet, an old deck, two screenshots and an unreadable scan.

## What works in this version

- **Materials:** Markdown/text notes, CSV, Excel, PowerPoint text, text PDFs, PNG/JPG. Anything it can't read is listed with the reason.
- **Who writes the story:** **Claude** (default when Claude Code is installed) or **בלי AI** (fixed rules). Claude works in the background; the board shows each step it really takes (reading the materials, looking at each image). If it fails, the board says why and offers to retry or continue without AI.
- **Storyboard:** the purpose (inferred or yours), each slide's point, what it will show, and the file/line/rows behind it. Claims the files don't support are kept out and explained. Anything the studio could not verify is marked. The chart preview is the real slide with your numbers, in Quiet or Stage.
- **Deck:** approve to build. Edit any one slide; the others don't change. **הצגה** opens it, **הורדת המצגת** saves one HTML file that plays without the studio or a network connection.

## How Claude is run, and what is checked

The studio starts `claude -p` in a folder that holds only a text extract of your files (with line, row, slide and page locators) and copies of your images. Claude can read that folder and nothing else: only the Read tool, limited to that folder, no MCP servers, no hooks, no web, no saved session. Sign-in is your own Claude Code setup: the studio passes your environment and the `env` block of `~/.claude/settings.json`, as your `claude` command would, and loads no other user settings. **Your materials go to the model provider your Claude Code uses.**

Before you see the storyboard, the studio checks it against your files:

- Chart numbers are read by the studio from the spreadsheet column Claude names; Claude never types data.
- Every quote is looked up in the file it cites; quotes it can't find are marked "לא נמצא בקובץ".
- Any number on a slide must appear in your files or follow from the chart data (a difference or ratio); others are listed for you to check.
- A highlight on a screenshot must sit inside the image, or it is dropped. You can turn it off per slide.
- Citations of files that weren't read (or don't exist) are removed.

The run log is kept in `data/<project>/claude/claude.log`.

## Not in this version

- **A live Claude authoring run hasn't been verified yet.** It's tested with a stand-in (`tests/fake_claude.py`) and the real CLI was confirmed to start with these flags, but on the build machine Claude Code couldn't reach its configured endpoint.
- The rules author handles one time series, its largest change, the note that explains it, a matching screenshot, and a next-steps list. Its screenshot highlight exists only for the sample image (`fixtures/pulse/recorded-vision.json`).
- No web research, presenter window, PDF export or PowerPoint export yet.

## Tests

```powershell
python -m unittest discover -s slidestudio/tests -t .
```

```powershell
node slidestudio/tests/e2e.mjs
```

The end-to-end test uploads the sample through the real file picker, watches the (stand-in) Claude job's progress, checks the storyboard's warnings, edits a beat, approves, edits one slide, downloads the deck, stops the studio, and plays every step offline in Stage, Quiet and reduced motion. It fails on any overlapping or off-slide text.
