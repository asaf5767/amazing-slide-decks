# Banned — the fingerprints of AI slides

The checker flags some of these automatically; you catch the rest by looking at the PNG.

Type and colour
- Fonts: Inter, Roboto, Arial, Helvetica, system UI fonts. Use only the look's fonts (no inline `font-family`).
- Purple-to-blue gradients, rainbow gradients, neon glow on text.
- Evenly distributed palettes: the look has one accent — use it for one phrase or element per slide.
- Low contrast "aesthetic" grey text below 4.5:1.

Layout
- Everything centred. Body text centred. Cards inside cards.
- Rows of identical icon + title + sentence cards as the default layout.
- Bullet lists as the main content of a speaker slide; more than 4 bullets anywhere.
- Emoji as bullets or icons. Stock "illustration" clichés (light bulbs, rockets, handshakes, gears).
- Glassmorphism, drop shadows on everything, rounded-corner everything.
- Topic headlines ("Overview", "Agenda", "Results", "Conclusion") on content slides.
- Slides that are only a title and "Thank you" / "Questions?".
- Content slides with no visual: two text-only content slides in a row.
- Hand-drawn SVG charts when a component exists (use `data-viz`; it is designed, animated and checked).

Text
- Workflow text on slides: "Option A", style or template names, file names, notes to yourself,
  the audience or tone you were given ("for managers", "inspiring").
- Filler: "In today's fast-paced world", "Let's dive in", "game-changer", "unlock", "leverage",
  and their Hebrew equivalents ("בעולם המשתנה של היום", "בואו נצלול", "משנה את כללי המשחק").
- Made-up statistics. Use numbers from the material; if you estimate, say so in the notes, not on the slide.

Hebrew
- No letter-spacing on Hebrew, no fake italics on Hebrew, no Latin-only fonts on Hebrew text.
- No English-style capitalisation tricks; no ALL CAPS for English words inside Hebrew headlines.

Motion
- More than one entrance per element, bouncing/elastic easing, spinning, things flying in from
  every side, animating every bullet separately.
