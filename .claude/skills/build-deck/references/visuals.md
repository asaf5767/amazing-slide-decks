# Visuals — every content slide shows something

A slide that is only text is a document, not a presentation. Every content slide carries a
visual: a component below, a mockup, the person's own image, an icon set or a big number. Only
title, statement, quote and section slides may be pure type — and they get motion instead.

## Components — `<figure class="viz" data-viz="…" data-data='{…}'></figure>`

Write the data as JSON inside **single quotes**; never use an apostrophe in the text (write ׳ for
Hebrew geresh, ’ for English). The studio turns it into a designed SVG/HTML visual in the deck's
look, with motion built in. Invalid data shows as an error and the checker reports `viz_error`.
Put a component in `.evidence` (l-chart), as the second child of `l-split`, or give it a height:
`style="height:620px"`.

| kind | use it for | data |
|---|---|---|
| line | change over time, 1–3 series | `labels` (2–12), `series: [{name, values}]`, `unit`? |
| donut | parts of a whole, 2–6 parts | `items: [{label, value ≥ 0}]` |
| ring | one percentage | `value` 0–100, `label` |
| timeline | sequence of dated events, 2–6 | `items: [{when, what}]` |
| flow | steps of a process, 2–5 (last step is highlighted) | `steps: [...]` |
| cycle | a loop that repeats, 3–6 | `steps: [...]` |
| funnel | narrowing stages, 2–5, values never grow | `items: [{label, value}]` |
| matrix | 2×2 positioning, up to 8 items | `x: [low, high]`, `y: [low, high]`, `items: [{label, x 0–1, y 0–1, accent?}]` |
| compare | before/after, us/them | `left/right: {title, points (1–5), accent?}` |
| pictogram | "3 out of 10" | `icon`, `total` 2–40, `filled`, `label` |

Examples:

<figure class="viz" data-viz="line" data-data='{"labels":["2024","2025","2026"],"series":[{"name":"כתיבת קוד","values":[46,35,23]},{"name":"בדיקה","values":[22,30,41]}],"unit":"%"}'></figure>

<figure class="viz" data-viz="donut" data-data='{"items":[{"label":"בדיקה","value":54},{"label":"קוד","value":31},{"label":"ישיבות","value":15}]}'></figure>

<figure class="viz" data-viz="ring" data-data='{"value":72,"label":"מהצוותים כבר עובדים עם סוכן"}'></figure>

<figure class="viz" data-viz="timeline" data-data='{"items":[{"when":"2023","what":"השלמה אוטומטית"},{"when":"2025","what":"סוכנים שמריצים קוד"}]}'></figure>

<figure class="viz" data-viz="flow" data-data='{"steps":["מגדירים","הסוכן מפרק","בודקים","מאשרים"]}'></figure>

<figure class="viz" data-viz="cycle" data-data='{"steps":["מגדירים","מריצים","בודקים","משפרים"]}'></figure>

<figure class="viz" data-viz="funnel" data-data='{"items":[{"label":"רעיונות","value":1000},{"label":"פיילוט","value":40},{"label":"ייצור","value":12}]}'></figure>

<figure class="viz" data-viz="matrix" data-data='{"x":["מאמץ נמוך","מאמץ גבוה"],"y":["ערך נמוך","ערך גבוה"],"items":[{"label":"בדיקות","x":0.25,"y":0.85,"accent":true},{"label":"מיגרציה","x":0.8,"y":0.7}]}'></figure>

<figure class="viz" data-viz="compare" data-data='{"left":{"title":"לבד","points":["שלושה ימים","בדיקות בסוף"]},"right":{"title":"עם סוכן","points":["חצי יום","בדיקות קודם"],"accent":true}}'></figure>

<figure class="viz" data-viz="pictogram" data-data='{"icon":"user-round","total":10,"filled":3,"label":"3 מתוך 10"}'></figure>

Simple bar charts: `<div class="bars">` of `<div class="bar" style="height:62%"><span>62%</span><em>2025</em></div>`
(mark the bar that matters `class="bar accent"`, add `data-step` to reveal bars one click at a time).

## Mockups — show the real thing

| class | inside |
|---|---|
| `mock-chat` | `<div class="msg user"><span class="who">אתם</span>…</div>`, `<div class="msg ai"><span class="who">Claude</span>…</div>` |
| `mock-code` | code with token spans `.k` keyword, `.s` string, `.f` function, `.n` number, `.c` comment (keeps its whitespace) |
| `mock-terminal` | lines; prompt in `<span class="p">$</span>` |
| `mock-browser` | `<div class="chrome-bar"><span class="url">…</span></div><div class="screen">…</div>` |
| `mock-window` | same as browser without url |
| `mock-phone` | `<div class="screen">…</div>` (set `style="width:360px"`) |
| `mock-laptop` | `<div class="lid"><div class="screen">…</div></div><div class="base"></div>` |

Mockup screens are light UI in every look. Put the person's screenshot inside a screen:
`<img class="img-cover" src="media/screen.png" alt="">`. For AI topics a chat or code mockup is
the most convincing evidence there is.

## The person's images — `media/`

Everything they uploaded is in the deck folder's `media/` (the logo is `media/logo.*`). **Read
every image before planning** — you can see them. Use them; never invent images you do not have.
- `<img class="img-cover" src="media/x.jpg" alt="">` fills its box (put it in a sized container).
- `<div class="img-bleed"><img class="img-cover" src="media/x.jpg" alt="" data-anim="kenburns"></div>` — a full-height photo on the reading-end side of the slide.
- `img-frame` (a tilted print), `img-circle` (people), `<div class="duotone-wrap"><img class="img-cover img-duotone" …></div>` (photo tinted in the accent).
- The logo goes on the title slide and the last slide, small, in `.chrome` or `.meta` (`style="height:56px"`).

## Icons — `<i data-icon="name"></i>`

262 line icons (list: `icons.md`). Sizes: inline in text (1em), `class="icon-lg"` (72px, accent, above
a card title), `class="icon-xl"` (160px). Use icons to label parallel items (cards, flow steps),
never as decoration on every slide and never as emoji stand-ins. Unknown names fail the check.

## Big numbers, comparisons, quotes

- `l-number`: `.big-number` with `data-anim="count" data-to="41" data-suffix="%"`.
- Decorative giant numerals or shapes: `class="deco" data-layer="bg"` + `data-anim="float"`.

Numbers and labels come from the material. Never fake data to fill a chart; pick a different visual.
