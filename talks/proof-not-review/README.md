# Proof, not review — 45-minute talk

For devs (C#) and data scientists (Python). Slides in English, talk in Hebrew.

- `proof-not-review.html`: the deck. Open in a browser: Space/→ next, ← back, F full screen. Stage is the default; Quiet is the light look.
- `proof-not-review-notes.md`: speaker notes, one block per slide.
- `materials/`: every fact with its source (`sources.md`), the talk's story (`story.md`), and the real demo files:
  - `PipelineRetry.tla`: the TLA+ model. Run: `java -cp tla2tools.jar tlc2.TLC -deadlock -config <cfg> PipelineRetry.tla`
  - `PipelineRetry-typo.tla`: the same model with a one-word typo that makes every check pass.
  - `loader.py`, `test_loader.py`: the Hypothesis example (`pip install hypothesis pytest`, then `pytest`).
- Rebuild: `python skills/stage-deck/scripts/build.py talks/proof-not-review/proof-not-review.deck.json --materials talks/proof-not-review/materials --out talks/proof-not-review/proof-not-review.html`

## Timing (40 talk + 5 Q&A)
Hook 1–4 · Tree of paths 5–11 · The check 12–17 · History 18–21 · Tool tour 22–25 · Is it enough? 26–30 · Ask 31.
The recorded demo plays after slide 16.

## Left out, and why
- Lauren Tan's "11,000 PRs at xAI": couldn't verify. She is at Cursor, not xAI.
- Matt Pocock "proofs are essential", the Crash Lens case, the pstack issue with the typo: no primary source found. The typo idea is shown with our own model instead.
- Boris Cherny's "I don't know either language well, but Claude is excellent at both": only seen second hand; said in the notes as a paraphrase, not as a quote.
- Riemann hypothesis in Lean (Nov 2026): real, but not peer reviewed and disputed. Only in the notes, not on a slide.
- The Anthropic "239 entry points, 123 libraries" numbers come from coverage of the 22 Oct 2026 post; open the post itself before the talk.
