# Motion

Motion is declarative; you never write JavaScript (it is stripped).

    data-anim="rise | fade | scale | wipe | draw | count | slide"
    data-delay="0.3"      seconds, optional (default: staggered 0.15 + 0.08 per element)
    data-duration="1"     seconds, optional (default 0.8)
    data-step="1"         revealed on the presenter's next click (1, 2, 3 …)

| anim | for |
|---|---|
| `rise` | headlines and key lines (the default entrance) |
| `fade` | supporting text, captions |
| `scale` | a single hero element, a big number's container |
| `wipe` | a highlight bar, a rule, a block of colour (direction follows reading direction) |
| `draw` | on an `<svg>`: draws its lines/paths (charts, arrows, diagrams) |
| `count` | on a `.big-number`: counts up to its value; `data-to="42" data-suffix="%" data-decimals="0"` |
| `slide` | an element arriving from the reading-start side |

Rules
- One orchestrated entrance per slide: headline first, evidence second, details last.
  At most 4 animated elements per slide.
- Use `data-step` to build an argument (reveal the second bar, then the third). Max 3 steps.
- Never animate body paragraphs line by line. Never animate the kicker separately from the headline.
- Statement slides: one `rise` on the headline, nothing else.
- The runtime honours reduced-motion and the static render; slides must look complete with no motion.
