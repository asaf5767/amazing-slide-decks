# Motion graphics

Motion is what makes the deck feel alive on stage. It is declarative; you never write JavaScript
(it is stripped). Every look also sets its own slide transition (fade, zoom or push).

    data-anim="<name>"   data-delay="0.3" (s, optional)   data-duration="1" (s, optional)
    data-step="1"        revealed on the presenter's next click (1, 2, 3 …)
    data-key="<id>"      magic move: same key on two consecutive slides = the element glides between them

| anim | what it does | use on |
|---|---|---|
| `words` | the headline rises word by word from a mask | headlines of statement, title and key slides |
| `rise` | slides up and fades in | headlines, cards, key lines (the default) |
| `fade` | fades in | captions, supporting text |
| `scale` | grows in from 92% | one hero element, a mockup |
| `slide` | arrives from the reading-start side | list items, side panels |
| `wipe` | reveals along the reading direction | a bar, a block of colour, a rule |
| `draw` | draws the strokes of an `<svg>` | hand-made SVG diagrams, arrows (components already have it) |
| `count` | counts up to the number | `.big-number` (`data-to`, `data-suffix`, `data-prefix`, `data-decimals`) |
| `mark` | the highlighter sweeps across | a `.mark` phrase inside a headline |
| `path` | travels along an SVG path (`data-path="#id"`) | a dot or icon following a line or arrow |
| `float` | slow endless drift | decorative background shapes (`data-layer="bg"`) |
| `pulse` | slow endless breathing | one element that must draw the eye |
| `kenburns` | slow zoom on a photo | `img-cover` photos |

Magic move (the "wow" between slides): give an element the same `data-key` on two consecutive
slides — e.g. a small number in the corner of slide 4 and the giant `.big-number` on slide 5, or a
logo that grows from the title slide into a header. It glides and resizes on its own. Use it 1–3
times in a deck, at the moments that matter.

Rules
- One orchestrated entrance per slide: headline first, evidence second, details last. At most 4
  animated elements per slide (a component counts as one).
- Builds with `data-step` for arguments that unfold (max 3 steps). Never animate body paragraphs
  line by line; never give the kicker its own animation.
- Statement slides: `words` on the headline and nothing else.
- Ambient loops (`float`, `pulse`) only on one decorative element per slide.
- Slides must look complete with no motion (reduced motion, PDF, static render).
