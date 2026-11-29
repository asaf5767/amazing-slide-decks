# Deck Studio — Plan 1 of 3: core loop (topic → 3 directions → live build → present)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A non-technical Hebrew user opens the studio, gives a topic or text, picks one of three real opening slides, watches the deck being built in the Build Theater, and presents it fullscreen from the browser.

**Architecture:** A copy of `claude-video-studio`'s infrastructure (loopback Python server, headless `claude -p` runner, job scoping, progress, i18n, setup skill) with the video modules removed. Decks are folders of HTML slide fragments on a fixed 1920×1080 stage, assembled into one self-contained HTML file. Claude (skill `build-deck`) writes slides and appends events to `events.jsonl`; the UI animates those events (Build Theater) and never invents progress.

**Tech Stack:** Python 3 standard library (+ fontTools for glyph checks), vanilla JS/CSS (no build step), GSAP 3.14.2, Playwright (Chromium) for rendering, `unittest` + `node --test`.

**Spec:** `docs/specs/2026-11-29-deck-studio-design.md`

**Follow-up plans (not in this plan):** Plan 2 — in-studio editor, review loop on slides, exports (single HTML, PDF, editable PPTX with RTL patch). Plan 3 — presenter view, brand card, learn-deck-style, look library to ~12, one-message install prompt, release + pilot.

## Global Constraints

- Hebrew UI by default with English toggle; decks support `lang` he/en and `dir` rtl/ltr.
- Fixed stage 1920×1080, uniform scale, letterbox; no responsive reflow of slide content.
- Licences: MIT / Apache-2.0 / OFL only; **no AGPL code or assets**. Record every borrowed file in `THIRD_PARTY_NOTICES.md`.
- Fonts bundled locally (no CDN at present time); any font used on Hebrew text must contain Hebrew glyphs (U+05D0–U+05EA).
- Banned on slides: fonts Inter, Roboto, Arial, system-ui stack; purple→blue gradients; emoji bullets; workflow text ("Option A", template/look names, file paths).
- One orchestrated entrance timeline per slide; honour `prefers-reduced-motion`.
- The UI never shows progress that no event caused (no timer-driven bars or percentages).
- Server stays loopback-only with the existing Host/Origin checks; headless runs stay scoped to the job folder (`jobscope`).
- Ask Assaf before creating a GitHub repo or pushing.

## Review Focus

1. Mixed bidi text (Hebrew headline containing English words, numbers, %, parentheses) must render in correct order in slides and in the theater cards. → test in Task 4.
2. Browser closed or page reloaded mid-build: theater must rebuild state from `events.jsonl` and continue. → test in Task 9.
3. Claude run fails or is stopped mid-build: theater shows an honest stopped state on the last real event, not endless ambient motion. → test in Task 9.
4. Very long pasted material (e.g. 30 pages): ingest must truncate/segment without freezing the UI; idea wall caps rendered cards. → tests in Task 2 and Task 9.
5. A look or Claude-chosen font lacking Hebrew glyphs: checks must flag it before the slide is shown as done. → test in Task 5.

---

### Task 1: Bootstrap the repo from the video studio

**Files:**
- Create: repo root copied from `asaf5767/claude-video-studio@main` keeping: `scripts/{jobscope,progress,setup,setup_messages,check_skills,register_version,export_release,check_release}.py`, `style-library/{serve,security,integrity,claude_runner,server_messages,library,start,i18n*}.py`, `style-library/dist/{i18n,assets/fonts,assets/brand}`, `.claude/skills/setup-studio/`, `docs/{RELEASE,HANDOFF}.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SECURITY.md`.
- Delete everything video-specific (transcribe, cut, captions, matte, looks/effects for video, faceless-reel, talking-head, learn-style, HyperFrames dependency) and the routes in `serve.py` that import them.
- Rename: `setup-studio` → `.claude/skills/setup-deck-studio/`; package name `deck-studio-ivrit`; UI title "הסטודיו למצגות".
- Test: existing kept tests under `style-library/test_*.py` that cover kept modules.

**Interfaces:**
- Produces: `serve.Handler`, `claude_runner.start(skill: str, folder: Path, lang: str) -> dict`, `claude_runner.status(job_id: str) -> dict`, `progress.STEPS` (dict), `jobscope.inside(path) -> Path`.

- [ ] **Step 1:** Copy kept files, remove the rest, fix imports in `serve.py` so it starts with only kept modules.
- [ ] **Step 2:** Run `python3 -m unittest discover -s style-library -p "test_*.py"` — Expected: all kept tests PASS (delete tests of removed modules, not of kept ones).
- [ ] **Step 3:** Run `python3 style-library/start.py --no-browser --port 8765` then `curl -s -H "Host: 127.0.0.1:8765" http://127.0.0.1:8765/projects.json` — Expected: HTTP 200, `[]`.
- [ ] **Step 4:** Add MIT notice lines for the copied base (Matt Paige, Assaf Akiva) to `THIRD_PARTY_NOTICES.md`; `package.json` deps: `gsap 3.14.2`, `playwright` (pinned).
- [ ] **Step 5:** `git init && git add -A && git commit -m "chore: bootstrap deck studio from video studio infrastructure"` (local only; no remote).

### Task 2: Deck project model

**Files:**
- Create: `style-library/deck.py`
- Test: `style-library/test_deck.py`

**Interfaces:**
- Produces:
  - `create(title: str, lang: str, material: str, choices: dict) -> str` (returns project id; writes `projects/<id>/deck.json`, `projects/<id>/material.md`)
  - `load(project_id: str) -> dict` — `{"id","title","lang","dir","look":None|str,"choices":{...},"slides":[{"id","file","headline","notes"}]}`
  - `add_slide(project_id: str, headline: str, html: str, notes: str = "") -> dict` (writes `slides/NN.html`, returns slide record)
  - `MAX_MATERIAL_CHARS = 60000`; choices keys: `audience`, `length` (int slides, 5–30), `purpose` ("present"|"read"), `tone`.

- [ ] **Step 1: Write failing tests**
```python
def test_create_hebrew_sets_rtl(self):
    pid = deck.create("מצגת", "he", "חומר", {"audience":"צוות","length":8,"purpose":"present","tone":"חם"})
    d = deck.load(pid); assert d["dir"] == "rtl" and d["slides"] == []
def test_material_truncated(self):
    pid = deck.create("x", "en", "a" * 100000, VALID); assert len(read(pid, "material.md")) <= deck.MAX_MATERIAL_CHARS
def test_rejects_bad_length(self):
    with self.assertRaises(deck.DeckError): deck.create("x","en","m",{**VALID,"length":99})
def test_add_slide_numbers_files(self):
    s = deck.add_slide(pid, "כותרת", "<section>…</section>"); assert s["file"] == "slides/01.html"
```
- [ ] **Step 2:** Run `python3 -m unittest style-library/test_deck.py` — Expected: FAIL (module missing).
- [ ] **Step 3:** Implement `deck.py` with atomic JSON writes (reuse the temp-file + `os.replace` pattern from `progress.py`) and `jobscope` path checks.
- [ ] **Step 4:** Run tests — Expected: PASS.
- [ ] **Step 5:** Commit `feat: deck project model`.

### Task 3: Events protocol

**Files:**
- Create: `style-library/events.py`, `scripts/event.py` (CLI for the skill)
- Test: `style-library/test_events.py`

**Interfaces:**
- Produces:
  - `append(project_dir: Path, type: str, **data) -> dict` (adds `seq` int and `t` ISO time; appends one JSON line to `events.jsonl`)
  - `read(project_dir: Path, after_seq: int = 0) -> list[dict]`
  - `SCHEMA = {"material":{"items"},"idea":{"text"},"outline":{"slides"},"directions":{"a","b","c"},"slide_started":{"i"},"slide_written":{"i","path"},"slide_checked":{"i","issues"},"slide_fixed":{"i"},"done":set(),"failed":{"reason"}}`
  - CLI: `python scripts/event.py <project_dir> <type> '<json>'`

- [ ] **Step 1: Write failing tests**
```python
def test_seq_increments(self):
    events.append(d, "material", items=3); events.append(d, "idea", text="א")
    assert [e["seq"] for e in events.read(d)] == [1, 2]
def test_unknown_type_rejected(self):
    with self.assertRaises(events.EventError): events.append(d, "progress", pct=50)
def test_missing_field_rejected(self):
    with self.assertRaises(events.EventError): events.append(d, "slide_written", i=1)
def test_read_after(self): assert [e["type"] for e in events.read(d, after_seq=1)] == ["idea"]
def test_outside_job_dir_refused(self): ...  # path outside STUDIO_JOB_DIR -> EventError
```
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Implement; append with an exclusive lock/retry like `progress.py` (Windows file-in-use retries).
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: build events protocol`.

### Task 4: Stage runtime and assembler

**Files:**
- Create: `deck-runtime/stage.css` (port of frontend-slides `viewport-base.css`, MIT — keep notice), `deck-runtime/runtime.js` (navigation: ←/→, PageUp/PageDown, space, touch; `data-step` per-click builds; one GSAP entrance timeline per slide from `data-enter`; reduced motion), `style-library/assemble.py`
- Test: `style-library/test_assemble.py`, `style-library/test_runtime.js`

**Interfaces:**
- Consumes: `deck.load`.
- Produces: `assemble(project_id: str) -> Path` → `projects/<id>/out/deck.html`, self-contained (CSS, JS, GSAP, look CSS, fonts as base64 `@font-face`).

- [ ] **Step 1: Write failing tests**
```python
def test_no_external_urls(self): html = build(); assert not re.search(r'(src|href)=["\']https?://', html) and "url(http" not in html
def test_rtl_root(self): assert '<html lang="he" dir="rtl">' in build(lang="he")
def test_slide_count(self): assert build_with(3).count('class="slide') == 3
def test_bidi_isolation(self):  # Review Focus 1
    html = build(headline="שיפור של 32% ב-Q3 (לפי Penn State)")
    assert 'unicode-bidi: isolate' in html or '<bdi>' in html
```
```js
test('reduced motion skips timelines', ...)  // runtime.enter(slide) resolves immediately when matchMedia reduce
test('next() reveals data-step before advancing slide', ...)
```
- [ ] **Step 2:** Run both suites — Expected: FAIL.
- [ ] **Step 3:** Implement. Assembler wraps Latin/number runs inside Hebrew text nodes with `<bdi>` only when a headline mixes scripts.
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: fixed stage runtime and single-file assembler`.

### Task 5: Render and deterministic checks

**Files:**
- Create: `scripts/render_slides.mjs` (Playwright Chromium, 1920×1080, one PNG per slide + `checks.json`), `style-library/checks.py` (Python wrapper + glyph check with fontTools)
- Test: `style-library/test_checks.py` with fixtures `style-library/fixtures/slides/{ok,overflow,inter,latin_font_on_hebrew}.html`

**Interfaces:**
- Consumes: `assemble`.
- Produces: `check(project_id: str, slide_index: int | None = None) -> list[dict]` — issue dicts `{"slide": int, "kind": "overflow"|"collision"|"min_font"|"contrast"|"banned_font"|"banned_text"|"missing_glyphs", "detail": str}`; PNGs at `projects/<id>/out/png/NN.png`.
- Thresholds: min font 24px at stage size; contrast ≥ 4.5:1 body, 3:1 ≥ 48px; overflow = any element box outside the stage or its scroll size > client size.

- [ ] **Step 1: Write failing tests** — one per fixture: `ok` → `[]`; `overflow` → kind `overflow`; `inter` → kind `banned_font`; `latin_font_on_hebrew` → kind `missing_glyphs` (Review Focus 5).
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Implement; the JS collects computed styles/boxes, Python resolves the actual font files used and checks Hebrew coverage.
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: slide rendering and deterministic quality checks`.

### Task 6: Looks v0 (three Hebrew-validated looks)

**Files:**
- Create: `looks/<slug>/{card.json, look.css, sample.html}` for three looks: one restrained (safe), two bold — seeded from frontend-slides presets / bold-template-pack and html-ppt themes (MIT; notices), re-typeset with bundled Hebrew OFL fonts (e.g. Heebo, Secular One, Suez One, Frank Ruhl Libre). `style-library/looks.py`.
- Test: `style-library/test_looks.py`

**Interfaces:**
- Produces: `list_looks() -> list[dict]` (card fields: `slug, name_he, name_en, mood, tone, best_for, avoid_for, formality, density, fonts:{display,body}, palette:{bg,ink,accent}`); `look_css(slug) -> str`.

- [ ] **Step 1: Write failing tests** — every card has all fields; every `sample.html` passes `checks.check` with `[]`; every font in `fonts` covers U+05D0–U+05EA.
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Author the three looks.
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: three Hebrew-validated looks`.

### Task 7: `build-deck` skill + runner wiring

**Files:**
- Create: `.claude/skills/build-deck/SKILL.md` (table of contents only), `.claude/skills/build-deck/references/{slide-grammar.md, banned.md, motion.md, events.md, directions.md}`
- Modify: `scripts/progress.py` STEPS add `'build-deck': ['material','story','directions','build','check']`; `claude_runner.py` allowed helper scripts for `build-deck`: `scripts/event.py`, `scripts/progress.py`, `scripts/render_slides.mjs` via `checks.py`, `style-library/assemble.py`.
- Test: `scripts/check_skills.py` (existing) + `style-library/test_claude_runner.py` new cases.

**Interfaces:**
- Consumes: Tasks 2–6.
- Skill contract (two runs):
  - Run A `/build-deck projects/<id>`: read `material.md` + `deck.json` → emit `material`, `idea`×N (cap 80), `outline` (assertion headline per slide) → write three opening slides to `directions/{a,b,c}.html` (1 safe look, ≥1 bold look, 1 wildcard; authenticity rules from frontend-slides) → emit `directions` → stop.
  - Run B `/build-deck projects/<id> continue` (after the user's pick in `choice.json`): per slide emit `slide_started` → `deck.add_slide` → `slide_written` → `checks.check` → `slide_checked` → fix → `slide_fixed`; then deck contact-sheet pass; `done`. Any unrecoverable error → `failed`.

- [ ] **Step 1: Write failing runner tests** — `allowed_rules("build-deck", folder)` contains exactly the helpers above; denies writes outside folder.
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Write the skill + references (copy authenticity rules and density modes from frontend-slides with notice; banned list from spec §8; assertion–evidence grammar).
- [ ] **Step 4:** Run runner tests + `python3 scripts/check_skills.py` — Expected: PASS.
- [ ] **Step 5:** Manual: on a machine with Claude Code, create a deck "למה כדאי ללמוד לבשל" and run A then B; Expected: `events.jsonl` ends with `done`, `checks` returns `[]` for every slide.
- [ ] **Step 6:** Commit `feat: build-deck skill`.

### Task 8: Studio UI — new deck, direction pick, present

**Files:**
- Create: `style-library/dist/new-deck-ui.js`, `directions-ui.js`, `present.html`; i18n strings he/en.
- Modify: `serve.py` routes: `POST /new-deck` → `deck.create` + `claude_runner.start("build-deck", …)`; `GET /events?project=<id>&after=<seq>` → `events.read`; `POST /direction` `{project, pick:"a"|"b"|"c", note?}` → writes `choice.json`, starts run B; `GET /present/<id>` → assembled `deck.html`.
- Test: `style-library/test_serve_deck.py`, `style-library/test_directions_ui.js`

**Interfaces:**
- Consumes: `deck.create`, `events.read`, `assemble.assemble`, `claude_runner.start`.
- Produces: HTTP routes above (JSON bodies; writes require same-origin as existing routes).

- [ ] **Step 1: Write failing tests** — `/events` returns only `seq > after`; `/direction` rejects pick `"d"` with 400; `/direction` before a `directions` event → 409; cross-origin POST → 403.
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Implement routes and UI (choices as cards/buttons, not free text, except the material box).
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: new-deck, direction pick and present routes`.

### Task 9: Build Theater v1

**Files:**
- Create: `style-library/dist/theater/state.js` (pure reducer), `theater.js` (rendering + GSAP), `theater.css`
- Test: `style-library/test_theater_state.js`

**Interfaces:**
- Consumes: `GET /events`, job status from `claude_runner.status`.
- Produces: `reduce(state, event) -> state` and `fromEvents(events: Event[], job: {state:"running"|"done"|"failed"|"stopped"}) -> TheaterState` where `TheaterState = {phase:"ideas"|"outline"|"directions"|"build"|"done"|"stopped", ideaCount, ideas: Idea[] (max 80 rendered), slides:[{i, headline, status:"waiting"|"writing"|"written"|"checking"|"issues"|"fixed"}], activeSlide|null}`; `replay(events, speed: number)` schedules the same reducer at `speed`× using event `t` gaps (clamped 50 ms–1.5 s).

- [ ] **Step 1: Write failing tests**
```js
test('rebuild after reload', () => { const s = fromEvents(LOG_UNTIL_SLIDE_3, RUNNING); assert.equal(s.phase,'build'); assert.equal(s.activeSlide,3) })   // Review Focus 2
test('failed run stops ambience', () => { assert.equal(fromEvents(LOG_PARTIAL,{state:'failed'}).phase,'stopped') })   // Review Focus 3
test('idea wall capped', () => { assert.equal(fromEvents(ideas(500),RUNNING).ideas.length, 80); assert.equal(fromEvents(ideas(500),RUNNING).ideaCount, 500) })   // Review Focus 4
test('issues then fixed', () => { /* slide_checked with issues → 'issues'; slide_fixed → 'fixed' */ })
test('no event, no progress', () => { assert.deepEqual(fromEvents([],RUNNING).slides, []) })
```
- [ ] **Step 2:** Run `node --test style-library/test_theater_state.js` — Expected: FAIL.
- [ ] **Step 3:** Implement reducer, then the view: idea wall with live counter; FLIP of idea cards into outline columns; three direction iframes "printing"; slide grid of scaled live iframes over grey wireframes; scan line on `checking`; red outlines on issues → green on fixed; `done` zooms grid into `/present/<id>`; ambient breathing only while `job.state == "running"`; "▶ הילוך חוזר" button calls `replay(events, 8)`.
- [ ] **Step 4:** Run — Expected: PASS.
- [ ] **Step 5:** Commit `feat: build theater v1`.

### Task 10: End-to-end smoke without Claude

**Files:**
- Create: `scripts/smoke_deck.py`, fixture `examples/smoke-deck/{events.jsonl, slides/*.html, deck.json}` (Hebrew + English mixed headlines, a number, a chart drawn in SVG)
- Modify: `package.json` script `"smoke": "python3 scripts/smoke_deck.py"`

- [ ] **Step 1:** Write `smoke_deck.py`: copy fixture into a temp project → `assemble` → `checks.check` must be `[]` → start server → GET `/events?project=…&after=0` returns all events → GET `/present/<id>` 200 and contains `dir="rtl"`.
- [ ] **Step 2:** Run `npm run smoke` — Expected: `SMOKE OK`.
- [ ] **Step 3:** Commit `test: end-to-end deck smoke`.

---

## Self-review notes

- Spec coverage for Plan 1: §6 steps 1–5 and 7 (present only), §7 theater, §8 looks/banned/grammar (v0), §9 quality loop, §11 present (basic, no presenter view), §13 `build-deck` + setup. Deferred by design to Plan 2: §10 editor, §12 exports. To Plan 3: brand card (§8), presenter view (§11), `learn-deck-style`, look library growth, install prompt, release/pilot (§15).
- Names checked across tasks: `deck.create/load/add_slide`, `events.append/read`, `assemble`, `checks.check`, `fromEvents/reduce/replay`.
