# Deck Studio — Plan 3 of 4: present, edit, export

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** On stage: a presenter view (current + next slide, notes, timer) synced with the audience window. After the build: edit in the studio (text in place, notes, order, look, "ask Claude" per slide) and export to PDF and to an editable PowerPoint with correct Hebrew.

**Spec:** §10 editor, §11 present mode, §12 exports.

## Global Constraints
- Plan 1/2 constraints hold. PPTX: every Hebrew paragraph `rtl="1"`, runs `lang="he-IL"` with the Hebrew font as `a:cs` (spec §12). No network at export time.
- Editing never breaks the declarative source: components (`figure[data-viz]`), icons and motion attributes survive text edits.

## Review Focus
1. Editing a headline that contains an `.accent` span or a `<bdi>` run keeps the span and drops only studio-added `<bdi>` tags. → Task 3 test.
2. Text inside visual components is not offered for in-place editing (it is data, edited via "ask Claude"). → Task 3 test.
3. Reordering with a stale or partial id list is refused, never drops slides. → Task 3 test.
4. PPTX export of a slide with mixed Hebrew/English/number runs keeps run order and RTL paragraphs. → Task 4 test.
5. Presenter window opened before the audience window, or reloaded mid-talk, resyncs to the current slide. → Task 1 test.

### Task 1: Presenter view
`deck-runtime/runtime.js`: `?presenter=1` renders the presenter UI (current slide, next slide, notes, elapsed timer, slide n/N, prev/next buttons) instead of the deck; audience and presenter sync through `BroadcastChannel('deck-<id>')` both ways; presenter asks for state on load (`{hello:1}` → audience replies). Key `p` in the audience opens the presenter window. Assembler embeds notes as `<script type="application/json" id="deck-notes">[...]</script>` (the one script it adds itself). Core: `formatElapsed(ms) -> "mm:ss"`.
Tests: node core test for formatElapsed; assembler test for notes JSON; browser test: presenter "next" moves the audience; presenter opened late shows the audience's current slide.

### Task 2: PDF export
`scripts/export_pdf.mjs`, `studio/export.py: export_pdf(project_id) -> Path` (out/<safe title>.pdf, 1920×1080 pages, static render), route `GET /api/export?id=&format=pdf` (download).
Tests: page count == slide count; route returns application/pdf.

### Task 3: Editor
Routes: `GET /api/slides?id=` (source fragments + notes), `POST /api/slide-text {project, i, edits:[{n, html}]}`, `POST /api/notes {project, i, notes}`, `POST /api/reorder {project, order:[slide ids]}`, `POST /api/delete-slide {project, i}`, `POST /api/look {project, look}`, `POST /api/ask {project, notes:[{i, note}]}` → runner mode `notes`.
`studio/editing.py`: `EDITABLE` selector list (`.kicker, .headline, .lede, .body, .caption, .meta span, .card h3, .card p, .list li, .quote, .attribution, .msg`) excluding anything inside `figure`; `apply_text_edits(fragment, edits) -> fragment` (nth editable element ← html with studio `<bdi>` removed and only inline tags b/i/em/strong/span.accent/span.mark/br kept).
UI: editor view (slide rail with drag reorder, live slide with contenteditable text via runtime `?edit=1`, notes box, look switcher, "ask Claude" note per slide).
Skill: `notes` mode in SKILL.md.
Tests: editing.py unit tests (Review Focus 1–2), API tests (Review Focus 3), runner accepts mode `notes`.

### Task 4: Editable PowerPoint
`scripts/measure_pptx.mjs` (per slide: background PNG with HTML text hidden; text blocks with rect, runs {text, color, weight, italic, size, family}, align, dir), `studio/pptx_export.py: export_pptx(project_id) -> Path` (python-pptx; 13.333×7.5in; px→EMU; size pt = px × 0.5; RTL/lang/cs per Global Constraints; speaker notes into notes pages), route `GET /api/export?format=pptx`.
Tests: slide count; Hebrew paragraph has rtl=1 and runs lang he-IL with a:cs; mixed-run order preserved; notes present; background picture on each slide.

### Task 5: UI for export + presenter
Theater "done" bar: Present ▶, Presenter view, Edit, Download PDF, Download PowerPoint.
