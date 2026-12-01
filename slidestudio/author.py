"""Turn read materials into a storyboard, and an approved storyboard into a deck.

`draft_storyboard` is the rules author: no AI. It finds a monthly series, the overall change and
the largest single step, links the note that explains that step, and flags claims the files do
not support. The Claude author (claude_author.py) produces the same storyboard shape, so
`build_deck` serves both: every slide's words come from its storyboard step.
"""
import json
import re
from collections import Counter
from pathlib import Path

RECORDED_VISION = Path(__file__).parent / 'fixtures' / 'pulse' / 'recorded-vision.json'
NUMBER = re.compile(r'^-?\d+(?:\.\d+)?%?$')
CAUSAL = re.compile(r'הכפיל|גרם|בזכות|הוביל ל|caused|because of|thanks to|doubled', re.I)
FILE_REF = re.compile(r'\(?[\w.\-]+\.(?:png|jpe?g|pdf|xlsx|csv|pptx|md|txt)\)?', re.I)
COUNT = {2: 'שני', 3: 'שלושה', 4: 'ארבעה', 5: 'חמישה'}
MONTHS = {'ינואר', 'פברואר', 'מרץ', 'מרס', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר',
          'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December',
          'Jan', 'Feb', 'Mar', 'Apr', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'}


class AuthorError(Exception):
    """The materials do not give the sample author enough to build a story."""


def _num(cell):
    text = str(cell).replace(',', '').strip()
    return float(text.rstrip('%')) if NUMBER.match(text) else None


def _fmt(v):
    return f'{v:g}'


def find_series(materials):
    """The first labelled numeric column in any table, preferring a rate or percentage."""
    for m in materials:
        if m.get('kind') != 'table':
            continue
        for sheet in m['sheets']:
            header, body = sheet['rows'][0], sheet['rows'][1:]
            if len(body) < 3:
                continue
            width = max(len(r) for r in body)
            cols = [[(r[i] if i < len(r) else '') for r in body] for i in range(width)]
            numeric = [i for i, col in enumerate(cols) if all(_num(c) is not None for c in col)]
            labels = [i for i, col in enumerate(cols) if i not in numeric and all(str(c).strip() for c in col)]
            if not numeric or not labels:
                continue
            name = lambda i: str(header[i]) if i < len(header) else ''  # noqa: E731
            pick = next((i for i in numeric if '%' in name(i) or 'שיעור' in name(i) or 'rate' in name(i).lower()), numeric[-1])
            unit = '%' if '%' in name(pick) or any('%' in str(c) for c in cols[pick]) else ''
            return {
                'file': m['file'], 'sheet': sheet['name'], 'header': name(pick).replace('(%)', '').strip(),
                'labels': [str(c).strip() for c in cols[labels[0]]], 'values': [_num(c) for c in cols[pick]],
                'unit': unit, 'rows': (2, len(body) + 1),
            }
    return None


def _lines(materials):
    """(file, line number, section heading, text) for every non-empty note line."""
    out = []
    for m in materials:
        if m.get('kind') != 'text':
            continue
        section = ''
        for n, raw in enumerate(m['lines'], 1):
            text = raw.strip()
            if text.startswith('#'):
                section = text.lstrip('#').strip()
            if text:
                out.append({'file': m['file'], 'n': n, 'section': section, 'text': text})
    return out


def _product(materials, lines):
    words = Counter()
    texts = [l['text'] for l in lines] + [t for m in materials if m.get('kind') == 'deck' for s in m['slides'] for t in s['texts']]
    for text in texts:
        words.update(w for w in re.findall(r'\b[A-Z][a-z]{2,}\b', FILE_REF.sub('', text)))
    common = words.most_common(1)
    return common[0][0] if common and common[0][1] >= 2 else ''


def _field(lines, *keys):
    for l in lines:
        for key in keys:
            if l['text'].startswith(key):
                return l, l['text'][len(key):].strip(' :')
    return None, ''


def _clean(text):
    text = re.sub(r'\s+', ' ', FILE_REF.sub('', text.lstrip('-*• ')))
    return re.sub(r'\s+([.,:;])', r'\1', text).strip(' .')


def recorded_vision(sha256):
    try:
        return json.loads(RECORDED_VISION.read_text(encoding='utf-8')).get(sha256)
    except (OSError, ValueError):
        return None


def draft_storyboard(materials, brief=''):
    lines = _lines(materials)
    series = find_series(materials)
    if not series:
        raise AuthorError('לא מצאתי טבלה עם נתונים לאורך זמן. הגרסה הזאת צריכה גיליון כזה כדי לבנות סיפור.')
    product = _product(materials, lines)
    labels, values, unit = series['labels'], series['values'], series['unit']
    first, last = values[0], values[-1]
    steps = [values[i + 1] - values[i] for i in range(len(values) - 1)]
    j = max(range(len(steps)), key=lambda i: steps[i])
    jump_label = labels[j + 1]
    used = set()
    point_word = 'נקודות אחוז' if unit == '%' else 'יחידות'

    # Purpose: the person's own brief wins; otherwise infer it from the notes and say so.
    aud_line, audience = _field(lines, 'קהל', 'Audience')
    goal_line, goal = _field(lines, 'מטרה', 'Goal')
    if brief.strip():
        purpose, purpose_source = brief.strip(), 'brief'
    elif goal and audience:
        who = audience.split(',')[0].strip()
        purpose = f'לעזור ל{who} {goal}' if goal.startswith('ל') else f'{goal}, עבור {who}'
        purpose_source = 'inferred'
    else:
        purpose, purpose_source = f'עדכון על {series["header"] or "הנתונים"}', 'inferred'

    title_line = next((l for l in lines if l['text'].startswith('# ')), None)
    deck_file = next((m for m in materials if m.get('kind') == 'deck' and m['slides']), None)
    title = title_line['text'][2:].strip() if title_line else (deck_file['slides'][0]['texts'][0] if deck_file else product)
    beats = []

    title_evidence = []
    if title_line:
        title_evidence.append({'file': title_line['file'], 'where': f'שורה {title_line["n"]}', 'quote': title_line['text'][2:]})
    for line in (aud_line, goal_line):
        if line:
            title_evidence.append({'file': line['file'], 'where': f'שורה {line["n"]}', 'quote': line['text']})
    if deck_file:
        title_evidence.append({'file': deck_file['file'], 'where': 'שקף 1', 'quote': ' / '.join(deck_file['slides'][0]['texts'][:2])})
    beats.append({'id': 'b1', 'kind': 'title', 'headline': title, 'visual': 'שקף פתיחה: הכותרת ומטרת ההרצאה.', 'evidence': title_evidence,
                  'notes': f'פתיחה. המטרה היום: {purpose}.'})

    subject = f'השימוש ב־{product}' if product else series['header']
    if first > 0 and last >= 2 * first:
        trend_head = f'{subject} יותר מהוכפל'
    else:
        trend_head = f'{subject} {"עלה" if last >= first else "ירד"} מ־{_fmt(first)}{unit} ל־{_fmt(last)}{unit}'
    where = f'גיליון {series["sheet"]}, ' if series['sheet'] else ''
    beats.append({
        'id': 'b2', 'kind': 'trend', 'headline': trend_head,
        'visual': (f'גרף קו מ{labels[0]} עד {labels[-1]}. לחיצה מראה את השינוי מ־{_fmt(first)}{unit} ל־{_fmt(last)}{unit}, '
                   f'ולחיצה נוספת את הקפיצה הגדולה ב{jump_label}.'),
        'evidence': [{'file': series['file'], 'where': f'{where}עמודה "{series["header"]}", שורות {series["rows"][0]}–{series["rows"][1]}',
                      'quote': ', '.join(f'{l} {_fmt(v)}{unit}' for l, v in zip(labels, values))}],
        'series': series, 'spotlight': [j, j + 1], 'chartTitle': f'{series["header"]} לפי חודש', 'question': f'מה השתנה ב{jump_label}?',
        'notes': (f'מ{labels[0]} עד {labels[-1]} השיעור עלה מ־{_fmt(first)}{unit} ל־{_fmt(last)}{unit}, '
                  f'כלומר {_fmt(last - first)} {point_word}. הקפיצה הגדולה הייתה ב{jump_label}.'),
    })
    used.add(series['file'])

    # The note that explains the largest step, and an image it points to.
    change = next((l for l in lines if l['text'].lstrip('-*• ').startswith(jump_label) and not CAUSAL.search(l['text'])), None)
    images = {m['file']: m for m in materials if m.get('kind') == 'image'}
    if change:
        named = [f for f in re.findall(r'[\w.\-]+\.(?:png|jpe?g)', change['text'], re.I) if f in images]
        sentence = _clean(FILE_REF.sub('', change['text']).split('.')[0])
        happened = sentence[len(jump_label):].strip(' :')
        image = images.get(named[0]) if named else None
        vision = recorded_vision(image['sha256']) if image else None
        evidence = [{'file': change['file'], 'where': f'שורה {change["n"]}', 'quote': _clean(change['text'])}]
        if image:
            evidence.append({'file': image['file'], 'where': 'צילום מסך', 'quote': f'{image["width"]}×{image["height"]}'})
            used.add(image['file'])
        evidence.append({'file': series['file'], 'where': f'שורות {j + 2}–{j + 3}',
                         'quote': f'{labels[j]} {_fmt(values[j])}{unit}, {jump_label} {_fmt(values[j + 1])}{unit}'})
        headline = f'ב{jump_label} {happened}'
        beats.append({
            'id': 'b3', 'kind': 'evidence', 'headline': headline,
            'visual': (f'הנקודה של {jump_label} נפתחת לצילום המסך {image["file"]}, עם הדגשה של מה שהשתנה.' if image
                       else f'השינוי של {jump_label}, ליד הקפיצה בגרף.'),
            'evidence': evidence, 'image': image['file'] if image else None,
            'focus': vision['focus'] if vision else None, 'click': vision['click'] if vision else None,
            'body': f'באותו חודש השימוש קפץ ב־{_fmt(values[j + 1] - values[j])} {point_word}, הקפיצה הגדולה בתקופה.',
            'caveat': 'התזמון תואם, אבל הנתונים לא מראים שהשינוי גרם לקפיצה.',
            'caption': f'צילום מסך מתוך החומרים, {jump_label}',
            'notes': f'{headline}. זה קרה באותו חודש של הקפיצה, אבל אין לנו הוכחה שזה מה שגרם לה.',
        })
        used.add(change['file'])

    # Next steps: the bullets under a "next steps" heading.
    items = [l for l in lines if re.search(r'הצעדים הבאים|next', l['section'], re.I) and l['text'].startswith(('-', '*', '•'))]
    if items:
        count = COUNT.get(len(items))
        head = f'{count} דברים לבדוק לפני ההחלטה' if count and 'להחליט' in goal else items[0]['section']
        beats.append({'id': 'b4', 'kind': 'list', 'headline': head, 'visual': 'רשימה קצרה, פריט אחרי פריט.',
                      'items': [_clean(l['text']) for l in items], 'notes': 'הדברים שנבדוק לפני שנחליט.',
                      'evidence': [{'file': items[0]['file'], 'where': f'שורות {items[0]["n"]}–{items[-1]["n"]}',
                                    'quote': ' / '.join(_clean(l['text']) for l in items)}]})

    # Claims the files do not support are left out of the deck, and the person is told why.
    flags = []
    table_numbers = {_num(c) for m in materials if m.get('kind') == 'table' for s in m['sheets'] for r in s['rows'] for c in r} - {None}
    unread = [m for m in materials if m['status'] == 'unread']
    skip = {id(x) for x in (aud_line, goal_line, title_line, change) if x}
    for l in lines:
        if id(l) in skip or l['text'].startswith('#') or (items and l in items):
            continue
        claim = _clean(l['text'])
        if CAUSAL.search(l['text']):
            flags.append({'kind': 'unsupported', 'claim': claim, 'file': l['file'], 'where': f'שורה {l["n"]}',
                          'why': 'הנתונים מראים שהשימוש עלה באותו זמן, לא שהשינוי גרם לזה. השארתי את זה מחוץ למצגת, והוספתי הסתייגות.'})
            continue
        numbers = [_num(n) for n in re.findall(r'\d+(?:\.\d+)?%?', FILE_REF.sub('', l['text']))]
        missing = [n for n in numbers if n is not None and n not in table_numbers]
        if missing:
            hint = next((m['file'] for m in unread if any(w.lower() in m['file'].lower() for w in re.findall(r'[A-Za-z]{3,}', claim))), None)
            why = 'לא מצאתי נתון שתומך בזה בקבצים שקראתי.'
            if hint:
                why += f' ייתכן שהוא ב־{hint}, שלא הצלחתי לקרוא.'
            flags.append({'kind': 'gap', 'claim': claim, 'file': l['file'], 'where': f'שורה {l["n"]}', 'why': why})

    return {
        'title': title, 'purpose': purpose, 'purposeSource': purpose_source, 'author': 'rules',
        'beats': beats, 'flags': flags, 'files': file_summaries(materials, beats),
    }


def file_summaries(materials, beats):
    cited = {e['file'] for b in beats for e in b['evidence']} | {b.get('image') for b in beats}
    files = []
    for m in materials:
        if m['status'] == 'read':
            summary = {'text': lambda: f'{len(m["lines"])} שורות', 'table': lambda: f'טבלה, {sum(len(s["rows"]) - 1 for s in m["sheets"])} שורות נתונים',
                       'deck': lambda: f'{len(m["slides"])} שקפים', 'image': lambda: f'תמונה {m["width"]}×{m["height"]}',
                       'pdf': lambda: f'{len(m["pages"])} עמודים'}[m['kind']]()
            files.append({'file': m['file'], 'status': 'read', 'summary': summary, 'used': m['file'] in cited})
        else:
            files.append({'file': m['file'], 'status': 'unread', 'summary': m['reason'], 'used': False})
    return files


def point_word(unit):
    return 'נקודות אחוז' if unit == '%' else 'יחידות'


def largest_step(values):
    steps = [values[i + 1] - values[i] for i in range(len(values) - 1)]
    j = max(range(len(steps)), key=lambda i: steps[i])
    return [j, j + 1]


def build_deck(storyboard, materials):
    """An approved storyboard becomes slides. Every slide's words come from its storyboard step,
    so the person's edits and the author's copy are kept exactly as written."""
    by_file = {m['file']: m for m in materials}
    slides, trend = [], None
    for n, beat in enumerate(storyboard['beats'], 1):
        base = {'id': f's{n}', 'kind': beat['kind'], 'headline': beat['headline'].strip(), 'notes': beat.get('notes') or '',
                'sources': sorted({e['file'] for e in beat['evidence']} | ({beat['image']} if beat.get('image') else set()))}
        if beat['kind'] == 'title':
            slides.append({**base, 'sub': storyboard['purpose']})
        elif beat['kind'] == 'trend':
            s = beat['series']
            labels, values, unit = s['labels'], s['values'], s['unit']
            j, k = beat.get('spotlight') or largest_step(values)
            series = [{'label': l, 'value': v} for l, v in zip(labels, values)]
            word = point_word(unit)
            trend = {'series': series, 'jump': [j, k], 'unit': unit, 'title': beat.get('chartTitle') or s['header']}
            slides.append({**base, 'chartTitle': trend['title'], 'unit': unit, 'series': series, 'jump': [j, k],
                           'gainUnit': word, 'gainSpan': f'{labels[0]} עד {labels[-1]}',
                           'jumpUnit': f'{word.split()[0]} {"בחודש אחד" if all(l in MONTHS for l in labels) else "בצעד אחד"}',
                           'question': beat.get('question') or f'מה השתנה ב{labels[k]}?'})
        elif beat['kind'] == 'evidence':
            image = by_file.get(beat.get('image') or '')
            image = image if image and image.get('kind') == 'image' else None
            slides.append({**base, 'body': beat.get('body') or '', 'caveat': beat.get('caveat') or '',
                           'image': image['file'] if image else None,
                           'imageSize': [image['width'], image['height']] if image else None,
                           'focus': beat.get('focus') if image else None, 'click': beat.get('click') if image else None,
                           'highlight': True, 'caption': beat.get('caption') or '',
                           'spark': {'series': trend['series'], 'jump': trend['jump'], 'unit': trend['unit']} if trend else None,
                           'sparkTitle': trend['title'] if trend else ''})
        elif beat['kind'] == 'list':
            slides.append({**base, 'items': list(beat.get('items') or [])})
    return {'title': storyboard['title'], 'lang': 'he', 'slides': slides}
