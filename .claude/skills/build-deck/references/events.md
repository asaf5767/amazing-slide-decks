# Build events

The Build Theater animates `events.jsonl`. Append with:

    python "<studio>/scripts/event.py" "<studio>/projects/<id>" <type> '<json>'

| type | fields | when |
|---|---|---|
| `material` | `items` (int) | after reading the material |
| `idea` | `text` — or pass a JSON list of strings for several | as you extract ideas |
| `outline` | `slides`: `[{"i", "headline"}]` | once the story is fixed |
| `directions` | `a`, `b`, `c`: `{"look", "preview"}` | after the three previews pass checks |
| `slide_started` | `i` | before writing slide i |
| `slide_written` | `i`, `path` | right after `slide.py add` |
| `slide_checked` | `i`, `issues` (list of short strings) | after checking and looking at the PNG |
| `slide_fixed` | `i` | after the fixes pass |
| `done` | — | the deck is finished |
| `failed` | `reason` | you cannot continue |

Honesty rules: send an event only for work you have just done. Never send events in advance,
never pad ideas to look busy, never mark a slide fixed that you did not re-check. Text fields
are shown to the person: short, plain, in the deck's language, no file names or code.
Quote the JSON with single quotes; inside it use double quotes. Do not put `$` or backticks in
any command.
