# Slide grammar

Every slide is one fragment:

```html
<section class="slide l-statement">
  ...
</section>
```

Stage: 1920×1080, padding 120px/150px from the look. Never position text outside the stage.
The look sets fonts, colours and sizes through these classes — do not restyle them inline except
layout tweaks (`style="max-width:1100px"`, `style="margin-top:60px"`, grid column counts via
`style="--cols:2"`). Colour variants: add `on-accent` (the whole slide in the accent colour) or
`on-ink` (a dark slide) to the section — at most one in four slides.

## Assertion–evidence

The headline is a **complete sentence that states the point** ("Teams that switched finished the
quarter three weeks early"), not a topic ("Results"). The body is the **evidence**: a number, a
chart, a diagram, a comparison, a quote, an example. Research (Alley, Penn State) shows audiences
understand and remember this structure significantly better than topic + bullets.
Title, section and closing slides are the exceptions.

## Layouts

| Class | Use | Inside |
|---|---|---|
| `l-title` | opening slide | `.kicker`, `.headline`, `.meta` (2–3 spans) |
| `l-statement` | one big claim, turning points | `.kicker`? `.headline` (optionally `.xl`), `.lede`? |
| `l-section` | chapter break | `.big-number` (01…), `.headline.md` |
| `l-split` | claim + evidence side by side | two children: a `.stack` (kicker, headline, lede) and the evidence |
| `l-number` | one number that proves the point | `.big-number` (+ `data-anim="count"`), a `.stack` with `.headline.md` + `.body` |
| `l-grid` | 2–4 parallel items | `.headline`, `.cards` (`style="--cols:3"`) of `.card` (`.num`, `h3`, `p`) |
| `l-quote` | a voice | `.quote`, `.attribution` |
| `l-chart` | data, process, comparison | `.kicker`, `.headline.md`, `.evidence` holding a `figure.viz` component, `.bars`, or a mockup |

Building blocks anywhere: `.kicker` (small label, can hold `<span class="num">02</span>`),
`.headline`, `.lede` (one supporting sentence), `.body`, `.caption`, `.accent` (accent-coloured
words — one phrase per slide), `.mark` (highlighter), `.rule`, `.list` (max 4 short items; never
the main layout of a speaker slide), `.row` / `.stack` (flex helpers), `.spacer`, `.chrome`
(footer line: deck title · slide number), `.deco` with `data-layer="bg"` for decorative shapes
or giant background numerals.

## Density

- `purpose: present` → speaker deck: big type, one idea, ≤ ~25 words of body, the speaker says
  the rest (put it in `--notes`).
- `purpose: read` → reading deck: self-contained slides, up to ~60 words, more cards/structure,
  never below the 24px minimum.

## Rhythm

Vary layouts; never the same layout three slides running. Put an `l-statement` or `on-accent`
slide at each turn of the story. End with a slide that tells the audience what to do or
remember — not "Thank you" / "Questions?" alone.

## Language

Write like a sharp native speaker of the deck's language. Hebrew: natural modern Hebrew, short
sentences, correct gershayim (ה-AI, ב-2027), no calques from English. English words and numbers
inside Hebrew are fine — the studio keeps their order right automatically.
