# Deck Studio — Plan 2 of 4: Visuals & Motion

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Every slide can carry real visuals (icons, charts, diagrams, device mockups, the user's images) and real motion graphics (kinetic headlines, magic move between slides, drawn diagrams, look-specific transitions, ambient loops) — all declarative, so Claude composes them without writing JavaScript.

**Why (Assaf, 2026-11-29):** "it's not just about text but all kinds of visuals that fit a deck… motion graphics are a must."

**Architecture:** Slides stay HTML fragments. New declarative vocabulary is expanded at assemble time (icons, `figure[data-viz]` → SVG) or at run time by `deck-runtime/runtime.js` (motion). GSAP 3.14.2 plugins (Flip, SplitText, DrawSVG, MotionPath — free since 3.13) are inlined into every exported deck.

**Spec:** `docs/specs/2026-11-29-deck-studio-design.md` (§8 images and evidence, §11 present mode) + Assaf's request above.

## Global Constraints
- Same as Plan 1 (licences MIT/Apache/ISC/OFL; no external URLs in decks; no `<script>` in slides; one orchestrated entrance per slide; reduced motion respected).
- Every visual must pass `checks.check` (min font 24px, contrast, overflow) in all three looks.
- RTL: flows, timelines, arrows and "slide" motion follow reading direction.

## Review Focus
1. Hebrew text split into words for kinetic headlines must keep word order and `<bdi>` runs intact. → Task 1 test.
2. Magic move between slides where a keyed element exists only on one side must not throw or leave ghosts. → Task 1 test.
3. A chart with values that don't sum / negative / missing labels must refuse (render nothing + a check issue), never draw nonsense. → Task 3 tests.
4. Unknown icon name → visible check issue, not a silent hole. → Task 2 test.
5. Huge uploaded image (e.g. 20 MB) → refused with a clear error; deck file stays light. → Task 5 test.

### Task 1: Motion runtime v2
Files: `deck-runtime/runtime.js`, `studio/assemble.py` (inline Flip, SplitText, DrawSVG, MotionPath), tests `tests/js/runtime.test.js`, `tests/test_assemble.py`.
Interfaces — produces in `core`: `transition(name, forward, dir) -> {out:{...}, in:{...}}` for `fade|push|zoom|wipe|none`; `sharedKeys(prevKeys: string[], nextKeys: string[]) -> string[]`; `splitWords(text) -> string[]` (keeps punctuation with its word).
New `data-anim`: `words` (headline word-by-word masked rise), `lines`, `mark` (highlighter sweeps), `float` (slow ambient loop), `pulse`, `kenburns` (images), `path` (element travels along `data-path` SVG path id). Magic move: elements with the same `data-key` on consecutive slides glide/morph via Flip. Look transition from CSS var `--deck-transition`.
- [ ] Failing tests for transition(), sharedKeys(), splitWords() (incl. Hebrew + bdi), assembler inlines Flip/SplitText.
- [ ] Implement; tests green; commit.

### Task 2: Icon library
Files: `assets/icons/*.svg` (Lucide subset, ISC — notice), `assets/icons/index.json`, `studio/assemble.py` (`<i data-icon="name"></i>` → inline SVG), `scripts/render_slides.mjs`/`studio/checks.py` (`unknown_icon` issue), tests.
- [ ] Failing tests: known icon inlined as `<svg class="icon"`; unknown → `unknown_icon` issue.
- [ ] Copy curated ~160 icons from `lucide-static`; implement; green; commit.

### Task 3: Visual components (`figure[data-viz]`)
Files: `studio/visuals.py`, called by `assemble.clean_slide`; tests `tests/test_visuals.py`.
Interface: `expand(html, rtl) -> html`; components read `data-viz` + JSON in `data-data`:
`line` {labels, series:[{name, values}]}, `donut` {items:[{label, value}]}, `ring` {value 0–100, label}, `timeline` {items:[{when, what}]}, `flow` {steps:[...]}, `cycle` {steps:[...]}, `funnel` {items:[{label, value}]}, `matrix` {x:[lo,hi], y:[lo,hi], items:[{label, x 0–1, y 0–1, accent?}]}, `compare` {left:{title, points}, right:{title, points}}, `pictogram` {icon, total, filled, label}.
Output: inline SVG/HTML using look tokens (`var(--accent)`, `var(--ink)`, display font), with motion hooks (`data-anim="draw"` on strokes, `count` on numbers, staggered `rise` on items). Invalid data → `<figure class="viz-error" data-error="...">` and a `viz_error` check issue.
- [ ] Failing tests per component (shape of output, RTL order reversed for flow/timeline, invalid data refused).
- [ ] Implement; render a showcase in all three looks, look at the PNGs, fix; commit.

### Task 4: Mockups
Files: `deck-runtime/layout.css` (`.mock-browser`, `.mock-phone`, `.mock-laptop`, `.mock-chat` with `.msg.user/.msg.ai`, `.mock-code` with `.k/.s/.c/.f` token spans, `.mock-terminal`, `.mock-window`), fixture `tests/fixtures/slides/mockups.html`.
- [ ] Failing test: mockup fixture passes checks in all looks.
- [ ] Implement; look at PNGs; commit.

### Task 5: The user's images
Files: `studio/media.py` (save base64 upload ≤ 8 MB, png/jpg/webp/svg, into `projects/<id>/media/`), route `POST /api/media`, new-deck form drop zone (logo + images), `assemble` inlines `src="media/..."` as data URIs, image treatments in layout.css (`.img-cover`, `.img-duotone`, `.img-frame`, `.img-circle`), `kenburns` motion.
- [ ] Failing tests: upload ok; > 8 MB refused; wrong type refused; assembled deck has data URI and no `media/` path left.
- [ ] Implement; commit.

### Task 6: Skill update + showcase
Files: `.claude/skills/build-deck/references/{visuals.md, motion.md, icons.md}`, `SKILL.md` (visual-first rule: every content slide carries a visual), `examples/showcase/` (a 10-slide deck using every component, all three looks), test_skill additions (every `data-viz` and `data-anim` named in references exists in code).
- [ ] Failing skill tests; write references; build showcase; check + look; commit.
