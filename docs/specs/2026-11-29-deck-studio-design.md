# Deck Studio — design

Status: approved in conversation (Assaf, 2026-11-29). He will not read this doc; it is the builder's reference. Calls marked **[builder call]** were made by Claude, not by Assaf.

## 1. Intent and why

A local, Hebrew-first presentation studio that runs on the user's computer through Claude Code — the sibling of `asaf5767/claude-video-studio` ("הסטודיו לעריכת וידאו"). Same audience: Assaf's Instagram followers, non-technical, Hebrew-speaking, who install it from a one-message prompt and a comment-word CTA. The video studio's reel ("כתבו סטודיו") pulled 80 comments; Assaf wants to repeat that with presentations because "everyone wants to make presentations today".

What makes it special (Assaf's words, paraphrased):
- Decks must look **"מטורפות", on another level, not AI slop.** The wow moment is **presenting in front of an audience.**
- The **creation process itself is visual**: people like to see the AI actually do the work (reference: Eden Bibas' saved-posts reel — hundreds of thumbnails, a live counter, items flying into colour-coded rows). Assaf accepts that this can be "for show", but we make it driven by real events (§7).
- The user can **edit at the end**, either in the studio's own editor or in PowerPoint (.pptx).

Origin material: a Hebrew reel with 4 tips — start from a template not from scratch; give Claude a brand folder (logo, colours, examples of past work) so design *and* wording match; use skills for consistency and for original images; deliver as PowerPoint so you can edit it yourself. Canva was explicitly dropped by Assaf.

## 2. Goals, non-goals, anti-goals

Goals
- One-message install (like the video studio), Hebrew UI with English toggle, RTL decks as first-class; English decks also work.
- Clicks, not prompts: choices are buttons/cards.
- Every deck starts from **three real opening-slide directions** the user points at.
- Live presenting from the browser: fullscreen, clicker/keyboard, per-click builds, presenter view (notes, next slide, timer).
- Editable output: in-studio editor + export to **editable PPTX** (native text boxes, correct Hebrew), **PDF**, and a **single offline HTML** file.
- The "Build Theater" (§7).

Non-goals
- Canva, Google Slides, Gamma or any cloud design service.
- Hosting/sharing links (maybe later; frontend-slides has a Vercel deploy step we could port).
- Pixel-perfect animation parity inside PowerPoint. PPTX gets simple native transitions at most.
- Video export of decks (the video studio exists).

Anti-goals (would be failure even if it works)
- Looks like generic AI output (Inter, purple gradients, card grids, emoji bullets, centred-everything, uniform spacing).
- Over-animated slides — motion soup is its own AI tell.
- Broken Hebrew in PPTX (reversed text, wrong punctuation side, `lang=en-US`, fonts without Hebrew glyphs) — Gamma's known failure; getting this right is our edge.
- A progress display that lies (fake percentages, canned animations pretending to be work).
- Install pain for a non-technical user.

## 3. Constraints

- Runs in Claude Code on the user's machine (Windows + macOS). Paid Claude plan required (state it, as the video studio does).
- Users are not technical and are not watching the terminal: follow the video studio's `docs/skills/headless.md` conventions (plain Hebrew, ask before installs, progress written to the studio).
- Licences: only MIT / Apache-2.0 / OFL sources. **No AGPL** (excludes guizang-ppt-skill, dashi-ppt-skill, banana-slides). GSAP is under its own no-charge Standard License — already used by the video studio. Keep a THIRD_PARTY_NOTICES.md like the video studio's.
- Fonts must carry Hebrew glyphs for any Hebrew deck; bundle OFL fonts locally (no runtime CDN dependency for presenting offline).
- Assaf reviews before anything is pushed; ask before creating repos or connecting services.

## 4. Approaches considered

1. **HTML-first, inside the existing video studio** — one install, shared UI; PPTX via HTML→native converter. Rejected by Assaf in favour of a separate product.
2. **PPTX-native (PPT Master engine) inside the studio** — truest PowerPoint editability, but low design ceiling for "מטורף" and LibreOffice previews mis-render Hebrew PPTX. Rejected.
3. **Separate Deck Studio, HTML-first** — own repo, own install prompt and comment word; reuses the video studio's infrastructure by copying it. **Chosen by Assaf.** Trade-off accepted: duplicated infrastructure and a second install for existing users.

## 5. What gets reused / borrowed (all MIT unless noted)

| Source | What we take |
|---|---|
| `asaf5767/claude-video-studio` (MIT, base by Matt Paige) | setup skill + one-message install, local Python HTTP service, projects/library registry, progress reporting, "שליחה לקלוד" handoff, review loop (keep/change/remove + notes), learn-style from a reference, Hebrew UI, fonts, release tooling |
| `zarazhangrui/frontend-slides` | fixed 1920×1080 stage + `viewport-base.css`, 3-preview style discovery rules, preview-authenticity rules, density modes, style presets + bold template pack (selection index + preview cards), PDF export via Playwright |
| `lewislulu/html-ppt-skill` | presenter mode (notes, next-slide preview, timer, sync), layout catalogue, CSS animation set, canvas FX (use sparingly) |
| `zarazhangrui/beautiful-html-templates` | template library with `index.json` metadata |
| `Hasasasa/html-to-editable-pptx` | HTML → editable PPTX converter (native text boxes, shapes; raster fallback for effects) — **must be patched for RTL** |
| `hugohe3/ppt-master` | reference for RTL OOXML handling (`rtl="1"`, `he-IL`), native transitions; not the engine |
| `anthropics/skills` pptx | QA discipline: render → images → inspect; `thumbnail.py` idea |
| `greensock/gsap-skills` | correct GSAP timelines, performance, reduced-motion |
| `pbakaus/impeccable` (Apache-2.0), `Leonxlnx/taste-skill` | anti-slop banned list + deterministic detection rules; variance/motion/density dials |
| `alchaincyf/huashu-design` | "real assets where it matters" (brand-asset protocol), 5-dimension self-critique idea |
| Assertion–evidence research (Alley, Penn State) | default slide grammar: sentence headline stating the point + visual evidence |

Each borrowed file keeps its notice. Port, don't vendor whole repos.

## 6. User flow

1. **חומרים (material).** One of: a topic sentence; pasted text / a document; an old deck (.pptx/.pdf). Optional **brand folder**: logo, colours, 1–5 examples of past work. Brand folder → a saved *brand card* reused across decks (§8).
2. **בחירות (choices, clicks).** Audience, length (slides or minutes), purpose (present live / send to read → density mode), language (he/en), tone.
3. **סיפור (story).** Claude proposes the narrative + slide-by-slide outline (assertion headline per slide + planned evidence). User approves/edits in the studio. Topic-only input: Claude researches and writes content; flag facts it could not verify.
4. **שלושה כיוונים.** Three real opening slides of *this* deck (1 safe preset, ≥1 bold template, 1 wildcard; brand card honoured if present). User points; "mix" allowed with a note.
5. **בנייה.** Full deck built slide by slide, each rendered and self-checked (§9). Shown live in the Build Theater (§7).
6. **עריכה.** In-studio editor (§10) + per-slide notes back to Claude (review loop).
7. **הצגה / ייצוא.** Present mode (§11) or export HTML / PDF / PPTX.

## 7. Build Theater (the visual creation process)

Principle: **real events, theatrical rendering.** Claude writes events; the studio animates them. No fake percentages, ever.

Event stream (JSON lines in the project's progress file, extending the video studio's progress helper):
- `material {items: n, kinds}` → source shatters into a wall of idea cards; live counter ticks up as Claude extracts points (`idea {text, weight}` events).
- `outline {slides:[{id, headline}]}` → cards fly (FLIP/GSAP) into slide columns; unused ideas fade to a "parked" tray. Counter: "47 רעיונות → 12 שקפים".
- `directions {a,b,c}` → three opening slides "print" side by side (real iframes).
- `slide_started {i}` → grey wireframe blocks in slot i. `slide_written {i, path}` → the real slide fades in over the wireframe (scaled iframe of the actual HTML).
- `slide_checked {i, issues:[...]}` → a scan line passes; issue boxes outlined red. `slide_fixed {i}` → outlines turn green.
- `done` → the grid zooms into slide 1 in present mode.
- Gaps between events: honest ambient motion on the active slot ("Claude עובד על שקף 5") — breathing outline, cursor shimmer; never a progress bar that advances on a timer.
- **Replay**: after the build, "▶ הילוך חוזר" replays the stored event log at 5–10× for screen recording (content for reels — Assaf's and users').

## 8. Design engine — how "not slop" is enforced

- **Fixed stage**: 1920×1080 authored, uniform scale, letterbox; no responsive reflow. Single self-contained HTML per deck (inline CSS/JS, fonts bundled).
- **Style library** of curated looks, each with: a card (mood, tone, best_for, avoid_for, formality, density, palette, Hebrew fonts), a sample slide, and a sample image. Every look is **Hebrew-validated** (glyph coverage, RTL layout, punctuation). Seed from frontend-slides presets/bold pack, html-ppt themes, beautiful-html-templates — re-typeset for Hebrew. [builder call: start with ~12 looks, quality over count]
- **Banned list** (deterministic checks where possible): Inter/Roboto/Arial/system fonts; purple-to-blue gradients; glassmorphism by default; card-in-card; emoji as bullets; uniform spacing; centred body text; more than ~6 lines of body text on a speaker deck; slide-number-only chrome with no design intent; workflow metadata on slides ("Option A", template names). Hebrew-specific: no letter-spacing on Hebrew, no synthetic italic for Hebrew, no Latin-only display fonts on Hebrew text, numbers/English runs inside Hebrew must keep correct bidi order.
- **Slide grammar**: assertion headline (a sentence with the point) + visual evidence (diagram, chart, image, big number, comparison). Density modes from frontend-slides (speaker-led vs reading-first).
- **Brand card**: logo (real file, never redrawn), colours, fonts if supplied, tone-of-voice notes extracted from the examples (wording, not just colours). Applied to all three directions; one direction may deliberately stretch it.
- **Images**: user's own images; code-built graphics (SVG diagrams, charts, illustrations made in code); optional AI images through the add-on with the user's own key (port `addons_image.py`). No scraped stock, no photos of real people, no fake logos.

## 9. Quality loop (per slide and per deck)

1. Render each slide to PNG (headless browser at 1920×1080).
2. Deterministic checks: DOM overflow/clipping, element collisions, minimum font size, contrast, banned-list detector, Hebrew glyph coverage of the fonts actually used.
3. Claude looks at the PNG and critiques (hierarchy, evidence matches headline, slop tells); fixes; re-renders. Emits `slide_checked` / `slide_fixed`.
4. Deck pass: contact sheet of all slides → consistency (rhythm, repetition of layouts, palette discipline) before `done`.

## 10. In-studio editor

- Click any text to edit in place (RTL caret correct); formatting limited to the look's tokens (keeps consistency).
- Reorder / duplicate / delete slides; swap or crop an image; change the deck's look or accent colour (token swap).
- Speaker notes per slide.
- "בקשו מ-Claude": note on a slide → goes through the review loop (keep/change/remove), like the video studio's storyboard.
- Every edit autosaves; versions kept like the video studio.

## 11. Present mode (the wow moment)

- Fullscreen; keyboard, clicker (PageUp/PageDown), touch.
- One orchestrated entrance per slide (GSAP timeline) + optional per-click builds; `prefers-reduced-motion` respected; canvas FX only where the look calls for it.
- Presenter view in a second window: current + next slide, notes, timer; synced (BroadcastChannel). Port from html-ppt-skill.
- Works offline from the exported single HTML file.

## 12. Exports

- **HTML**: one self-contained file (present anywhere offline).
- **PDF**: Playwright/Chromium print at 1920×1080, one slide per page.
- **PPTX (editable)**: forked html-to-editable-pptx + RTL patch:
  - paragraph `a:pPr rtl="1"` + `algn="r"` (or as designed) for Hebrew paragraphs; mixed runs keep bidi order;
  - runs `lang="he-IL"` and complex-script font (`a:cs`) set to the Hebrew font, plus `a:latin` for Latin runs;
  - fonts embedded or mapped to a Hebrew-capable fallback that exists on Windows/Mac PowerPoint;
  - effects PowerPoint can't express → local raster snapshot behind native text (converter's existing fallback);
  - animations → at most native slide transitions; note in UI that live animations stay in HTML/present mode.
  - QA: structural checks on the OOXML (rtl/lang/fonts present on every Hebrew run) + side-by-side audit image. Do **not** trust LibreOffice renders for Hebrew PPTX (known RTL bugs); if PowerPoint is available on the user's Windows machine, optional real render.

## 13. Skills inside the repo (mirrors the video studio)

- `setup-deck-studio` — install/repair/open; asks before each install; plain Hebrew.
- `build-deck` — headless worker triggered by "שליחה לקלוד": outline → 3 directions → build with QA → events.
- `apply-deck-notes` — review-loop round on notes from the editor.
- `learn-deck-style` — study a deck/link/screenshot the user loves → a new look card.
- `export-deck` — HTML/PDF/PPTX with checks.
Shared references (progressive disclosure: SKILL.md is a table of contents): looks index, banned list, slide grammar, motion rules, RTL/PPTX rules, events protocol.

## 14. Left to the builder

Code layout, exact look list, which html-ppt layouts/animations to port, converter patch details, test fixtures, UI component details. Product name and comment word are Assaf's (default working name: "הסטודיו למצגות" / repo `claude-deck-studio`) — needed before publishing, not before building.

## 15. Validation

- Synthetic smoke deck (Hebrew + English, mixed bidi, numbers, a chart) through the full pipeline in CI.
- PPTX RTL fixture checks (OOXML assertions) + one manual open in PowerPoint Windows and Mac before release.
- Visual regression on look samples.
- Fresh-user pilot like the video studio's `docs/PILOT.md`: one non-technical person installs from the one-message prompt and builds a deck.
