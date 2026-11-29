# Evidence and visuals

You have no stock photos and no image generator here. Evidence is built in code, which is
exactly what makes it look designed rather than generic.

- **Big number** (`l-number`): the one figure that proves the headline, with its unit. Use
  `data-anim="count"`.
- **Bars** (`l-chart`): `<div class="bars">` of `<div class="bar" style="height:62%"><span>62%</span><em>2025</em></div>`;
  mark the bar that matters with `class="bar accent"`. Heights are percentages of the evidence area.
- **SVG charts and diagrams**: inline `<svg viewBox="0 0 1600 600">` with `stroke="currentColor"` or
  `var(--accent)` via `style="stroke:var(--accent)"`; lines 4–8px; labels as `<text>` at ≥ 28px
  using `font-family="inherit"`. Add `data-anim="draw"` to the `<svg>`.
- **Comparison**: `l-split` with two `.stack`s, or a two-column `l-grid`; put the winner in `.accent`.
- **Process / flow**: numbered `.card`s, or an SVG with circles and arrows drawn left-to-right in
  LTR decks and right-to-left in RTL decks.
- **Quote**: `l-quote` with a real attribution from the material.
- **Decoration**: giant outlined numerals, hairlines, blocks of accent colour — mark them
  `class="deco" data-layer="bg"` so they never compete with the text.

Numbers and labels must come from the material. Never fake data to fill a chart; choose a
different kind of evidence instead.
