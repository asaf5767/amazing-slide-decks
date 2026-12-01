# Three directions

Show, don't ask: people cannot describe the look they want, but they recognise it. Build three
**real opening slides of this deck** — the person points at one.

Choosing looks (read every `<studio>/looks/*/card.json`; never read look files you won't use):
- **a — safe**: the best-matching calm look (formality high or medium) for the audience and tone.
- **b — bold**: a dramatically different look (other scheme or much stronger type).
- **c — wildcard**: the third look, pushed further for this deck — you may override the look's
  tokens on the section (`style="--accent:#…; --slide-bg:#…"`) or use `on-accent` / `on-ink`,
  but keep the look's fonts. It must be clearly different from a and b.

Each `directions/<k>.html` is one `<section class="slide l-title">` (or another layout if the
deck's opening is better as a statement) with the deck's real title, a real kicker and real
meta (date, presenter, occasion if known). Then `directions.json`:

    {"a": {"look": "ink-paper", "file": "directions/a.html"}, "b": {...}, "c": {...}}

Authenticity rules (adapted from frontend-slides, MIT):
- It must look like the real first slide, not a style-picker card.
- Never put on the slide: "option", "style", "direction", "preview", look names, file names,
  or the requirements you were given (audience, tone, "bold option").
- Use only real deck content for kickers and meta.
- Each preview passes `directions.py` with no issues, and you have looked at all three PNGs.
