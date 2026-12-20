"""Check deck.json against its materials, then build one self-contained deck.html.

    python build.py <deck.json> --materials <folder> [--out deck.html] [--strict]

What the build guarantees (see references/deck-format.md for the format):
- Chart and number values are read here from the spreadsheet/CSV a slide names; deck.json never types data.
- Each non-image source quote is looked up at its cited location.
- Any number on a slide that is not in its cited passages, and does not follow from its chart data
  (a difference, ratio or percent change), is reported.
- Images exist and highlight regions sit inside them.
- The output embeds the runtime, the font and the images: no network, no other files.
  Speaker notes are written next to it as <name>-notes.md.

Errors stop the build (exit 1). Warnings are printed; with --strict they fail it too.
"""
import argparse
import base64
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import images  # noqa: E402
import materials  # noqa: E402
from extract import read_folder  # noqa: E402

SKILL = HERE.parent
KINDS = ('title', 'statement', 'number', 'quote', 'photo', 'gallery', 'trend', 'bars', 'compare', 'evidence', 'timeline', 'steps', 'list')
THEMES = ('violet', 'ocean', 'ember', 'forest', 'mono')
MONTHS = {'ינואר', 'פברואר', 'מרץ', 'מרס', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר',
          'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december',
          'jan', 'feb', 'mar', 'apr', 'jun', 'jul', 'aug', 'sep', 'sept', 'oct', 'nov', 'dec'}
WORDS = {
    'he': {'pp': 'נקודות אחוז', 'pp_short': 'נקודות אחוז', 'units': 'יחידות', 'span': '{a} עד {b}', 'month': 'בחודש אחד', 'step': 'בצעד אחד', 'pts': 'נקודות',
           'question': 'מה השתנה ב{b}?'},
    'en': {'pp': 'percentage points', 'pp_short': 'points', 'units': 'units', 'span': '{a} to {b}', 'month': 'in one month', 'step': 'in one step', 'pts': 'points',
           'question': 'What changed in {b}?'},
}
# Rough one-line limits at the slide sizes; the render check is the real judge.
LONG = {'title': 48, 'statement': 90, 'trend': 40, 'bars': 40, 'compare': 40, 'list': 40, 'evidence': 40, 'number': 70,
        'photo': 70, 'gallery': 40, 'timeline': 40, 'steps': 40}


class Report:
    def __init__(self):
        self.errors, self.warnings, self.notes = [], [], []

    def error(self, where, text):
        self.errors.append(f'{where}: {text}')

    def warn(self, where, text):
        self.warnings.append(f'{where}: {text}')


def norm(text):
    return re.sub(r'[\W_־–—]+', '', unicodedata.normalize('NFKC', str(text)).lower())


def num(cell):
    text = str(cell).replace(',', '').strip()
    return float(text.rstrip('%')) if re.fullmatch(r'-?\d+(?:\.\d+)?%?', text) else None


def numbers(text):
    return [float(n.replace(',', '')) for n in re.findall(r'\d+(?:[.,]\d+)?', str(text))]


def corpus(m):
    if m['kind'] == 'text':
        return '\n'.join(m['lines'])
    if m['kind'] == 'table':
        return '\n'.join(' '.join(str(c) for c in row) for s in m['sheets'] for row in s['rows'])
    if m['kind'] == 'deck':
        return '\n'.join(t for s in m['slides'] for t in s['texts'])
    if m['kind'] == 'pdf':
        return '\n'.join(m['pages'])
    return ''


def quote_found(quote, m):
    """True when the quote is in the file. Spreadsheet quotes pass when each word and number is a cell value."""
    q = norm(quote)
    if len(q) >= 4 and q in norm(corpus(m)):
        return True
    if m['kind'] == 'table':
        cells = [str(c) for s in m['sheets'] for row in s['rows'] for c in row if str(c).strip()]
        known = {norm(c) for c in cells} | {norm(w) for c in cells for w in c.split()}
        values = {num(c) for c in cells} - {None}
        tokens = [t for t in re.split(r'[\s,;/|:]+', str(quote)) if norm(t)]
        return bool(tokens) and all(norm(t) in known or num(t) in values for t in tokens)
    return False


class Materials:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.items = read_folder(self.folder)
        self.by_path = {m['file']: m for m in self.items}

    def find(self, name):
        """By relative path, or by file name when it is unique."""
        if name in self.by_path:
            return self.by_path[name]
        hits = [m for m in self.items if Path(m['file']).name == name]
        return hits[0] if len(hits) == 1 else None


def cited_part(m, src):
    """Restrict a material to the locators emitted by extract.py. Never fall back to the whole file."""
    kind = m['kind']
    loc = str(src.get('where') or '').strip()
    if kind == 'image':
        return m if loc.lower() == 'image' else None
    fields = {'text': ('L', 'lines'), 'deck': ('Slide', 'slides'), 'pdf': ('Page', 'pages'), 'table': ('R', 'rows')}
    prefix, key = fields[kind]
    parts = [part.strip() for part in loc.split(',')]
    col = None
    if kind == 'table':
        sheets = [s for s in m['sheets'] if 'sheet' not in src or s['name'] == src['sheet']]
        if len(sheets) != 1:
            return None
        entries = sheets[0]['rows']
        if re.fullmatch(r'[a-zA-Z]{1,2}', parts[-1]):
            col = column(parts.pop(), entries[0])
    else:
        entries = m[key]
    selected = []
    for part in parts:
        match = re.fullmatch(rf'{prefix}\s*(\d{{1,9}})(?:\s*[-–—]\s*(?:{prefix}\s*)?(\d{{1,9}}))?', part, re.I)
        if not match:
            return None
        first, last = int(match[1]), int(match[2] or match[1])
        if not 1 <= first <= last <= len(entries):
            return None
        selected.extend(entries[first - 1:last])
    if not selected:
        return None
    if kind == 'table':
        if col is not None:
            if any(col >= len(row) for row in selected):
                return None
            # Column A carries the row labels in citations such as "April 28, May 38".
            selected = [[row[0], row[col]] if col else [row[0]] for row in selected]
        return {**m, 'sheets': [{**sheets[0], 'rows': selected}]}
    return {**m, key: selected}


def column(spec, header):
    spec = str(spec or '').strip()
    if re.fullmatch(r'[A-Za-z]{1,2}', spec):
        n = 0
        for ch in spec.upper():
            n = n * 26 + ord(ch) - 64
        return n - 1
    return next((i for i, h in enumerate(header) if spec and norm(spec) == norm(h)), None)


def resolve_data(ref, mats, where, rep):
    """{file, sheet?, label, value, unit?} -> labels and values read from the file."""
    if not isinstance(ref, dict) or not ref.get('file') or not ref.get('label') or not ref.get('value'):
        rep.error(where, '"data" needs file, label (column) and value (column)')
        return None
    m = mats.find(ref['file'])
    if not m or m['status'] != 'read' or m.get('kind') != 'table':
        rep.error(where, f'"data.file" {ref["file"]!r} is not a readable spreadsheet or CSV in the materials')
        return None
    sheets = m['sheets']
    sheet = next((s for s in sheets if s['name'] == ref.get('sheet')), None) if ref.get('sheet') else sheets[0]
    if not sheet:
        rep.error(where, f'sheet {ref.get("sheet")!r} not found in {m["file"]} (sheets: {", ".join(str(s["name"]) for s in sheets)})')
        return None
    header, body = sheet['rows'][0], sheet['rows'][1:]
    li, vi = column(ref['label'], header), column(ref['value'], header)
    if li is None or vi is None:
        rep.error(where, f'columns {ref["label"]!r}/{ref["value"]!r} not found in {m["file"]} (header: {" | ".join(map(str, header))})')
        return None
    rows = [(str(r[li]).strip() if li < len(r) else '', num(r[vi]) if vi < len(r) else None) for r in body]
    skipped = [n + 2 for n, (l, v) in enumerate(rows) if not l or v is None]
    rows = [(l, v) for l, v in rows if l and v is not None]
    if skipped:
        rep.warn(where, f'skipped rows without a label or number in {m["file"]}: {", ".join(map(str, skipped[:8]))}')
    name = str(header[vi]) if vi < len(header) else ''
    unit = ref.get('unit')
    if unit is None:
        unit = '%' if '%' in name or any('%' in str(r[vi]) for r in body if vi < len(r)) else ''
    return {'file': m['file'], 'header': re.sub(r'\s*\(%\)\s*', ' ', name).strip(), 'labels': [l for l, _ in rows],
            'values': [v for _, v in rows], 'unit': unit}


def derived(series):
    """Numbers a talk states about its own charts: each value and the count; the change and percent
    change from each point to the next; and every change, ratio and percent change between first and
    last, lowest and highest, and a highlighted label and the lowest or highest. Not every pair: that
    let about half of all whole numbers pass as 'from the data'."""
    out = set()

    def add(a, b, both):
        d = b - a
        out.update({round(d, 1), round(abs(d), 1), round(abs(d))})
        for x, y in ((a, b), (b, a)) if both else ((a, b),):
            if x:
                for r in ((y - x) / x * 100,) + ((y / x,) if both else ()):
                    out.update({round(r, 1), round(r), round(abs(r), 1), round(abs(r))})

    for s in series:
        v, n = s['values'], len(s['values'])
        if not v:
            continue
        out.update(v)
        out.add(float(n))
        for i in range(n - 1):
            add(v[i], v[i + 1], False)
        lo, hi = v.index(min(v)), v.index(max(v))
        for i, j in {(0, n - 1), (lo, hi)} | {(f, k) for f in s.get('focus', ()) for k in (lo, hi) if f != k}:
            add(v[i], v[j], True)
    return out


def box(frac, size, keys, where, rep):
    """A region as pixels of the image, or as fractions (0..1) of it -> pixels; None (with a
    warning) when it is outside the image."""
    try:
        vals = {k: float(frac[k]) for k in keys}
    except (TypeError, KeyError, ValueError):
        rep.warn(where, f'needs {", ".join(keys)} (pixels of the image, or fractions 0 to 1); ignored')
        return None
    w, h = size
    if any(v > 1 for v in vals.values()):  # pixels
        vals = {k: v / (w if k in 'xw' else h) for k, v in vals.items()}
    if not all(0 <= v <= 1 for v in vals.values()) or ('w' in vals and (vals['x'] + vals['w'] > 1.001 or vals['y'] + vals['h'] > 1.001 or vals['w'] < .01 or vals['h'] < .01)):
        rep.warn(where, 'region is outside the image; ignored')
        return None
    return {k: round(v * (w if k in 'xw' else h)) for k, v in vals.items()}


def image(name, mats, where, rep):
    m = mats.find(name) if name else None
    if not m or m.get('kind') != 'image' or m['status'] != 'read':
        why = f' ({m["reason"]})' if m and m['status'] != 'read' else ''
        rep.error(where, f'image {name!r} is not a readable image in the materials{why}')
        return None
    return m


def text(slide, key, where, rep, required=True, limit=600):
    value = slide.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            rep.error(where, f'"{key}" is required')
        return ''
    if not isinstance(value, str):
        rep.error(where, f'"{key}" must be text')
        return ''
    value = re.sub(r'\s+', ' ', value).strip()
    if len(value) > limit:
        rep.warn(where, f'"{key}" is {len(value)} characters; it will be cut to {limit}')
    return value[:limit]


def build(deck, mats, rep):
    lang = deck.get('lang') or 'he'
    if lang not in WORDS:
        rep.error('deck', '"lang" must be "he" or "en"')
        lang = 'he'
    w = WORDS[lang]
    title = text(deck, 'title', 'deck', rep, limit=120)
    if deck.get('mode', 'stage') not in ('stage', 'quiet'):
        rep.error('deck', '"mode" must be "stage" or "quiet"')
    if deck.get('theme', 'violet') not in THEMES:
        rep.error('deck', f'"theme" must be one of: {", ".join(THEMES)}')
    logo = None
    if deck.get('logo'):
        spec = deck['logo'] if isinstance(deck['logo'], dict) else {'image': deck['logo']}
        m = image(spec.get('image'), mats, 'deck logo', rep)
        if m:
            plate = spec.get('plate')
            if plate not in (None, True, False):
                rep.warn('deck logo', '"plate" must be true or false; deciding automatically')
                plate = None
            logo = {'image': m['file'], 'imageSize': [m['width'], m['height']], 'plate': plate}
    raw = deck.get('slides')
    if not isinstance(raw, list) or not raw:
        rep.error('deck', '"slides" must be a non-empty list')
        return None
    slides, last_trend, trend_numbers = [], None, set()
    for n, s in enumerate(raw, 1):
        where = f'slide {n}'
        if not isinstance(s, dict) or s.get('kind') not in KINDS:
            rep.error(where, f'"kind" must be one of: {", ".join(KINDS)}')
            continue
        kind = s['kind']
        where = f'slide {n} ({kind})'
        out = {'kind': kind, 'notes': text(s, 'notes', where, rep, required=False, limit=1500)}
        files = []
        allowed = set()
        # Sources: every claim names where it came from.
        for src in s.get('sources') or []:
            if not isinstance(src, dict) or not src.get('file'):
                rep.warn(where, 'each source needs "file" (and "where", "quote")')
                continue
            m = mats.find(src['file'])
            if not m:
                rep.warn(where, f'source {src["file"]!r} is not in the materials')
                continue
            files.append(m['file'])
            if m['status'] != 'read':
                rep.warn(where, f'source {m["file"]} could not be read ({m["reason"]}), so it cannot back a claim')
                continue
            part = cited_part(m, src)
            if part is None:
                rep.warn(where, f'invalid locator {src.get("where")!r} in {m["file"]}; check the range and sheet')
            elif m['kind'] != 'image':
                if src.get('quote') and not quote_found(src['quote'], part):
                    rep.warn(where, f'quote not found in {m["file"]} at {src["where"]}: "{str(src["quote"])[:80]}"')
                allowed.update(numbers(corpus(part)))
        if not s.get('sources') and kind not in ('title',):
            rep.warn(where, 'no "sources": say which file backs this slide')

        if kind not in ('number', 'quote'):
            out['headline'] = text(s, 'headline', where, rep, limit=160)
            if len(out['headline']) > LONG[kind]:
                rep.warn(where, f'headline is {len(out["headline"])} characters; it may not fit (check the render)')
        if kind == 'title':
            out['sub'] = text(s, 'sub', where, rep, required=False, limit=200)
        elif kind == 'statement':
            out['sub'] = text(s, 'sub', where, rep, required=False, limit=200)
            emphasis = s.get('emphasis')
            if emphasis and emphasis not in out['headline']:
                rep.warn(where, '"emphasis" must be an exact part of the headline; ignored')
                emphasis = None
            out['emphasis'] = emphasis or None
        elif kind in ('number', 'trend', 'bars'):
            data = resolve_data(s.get('data'), mats, where, rep)
            if not data:
                continue
            files.append(data['file'])
            picked = [s.get('highlight'), s.get('show'), *(s.get('spotlight') or [])]
            chart_numbers = derived([{**data, 'focus': {data['labels'].index(p) for p in picked if p in data['labels']}}])
            allowed.update(chart_numbers)
            labels, values, unit = data['labels'], data['values'], data['unit']
            if kind == 'number':
                show = s.get('show', 'last')
                points = 'pp' if unit == '%' else None
                picks = {'last': values[-1], 'first': values[0], 'max': max(values), 'min': min(values),
                         'change': values[-1] - values[0], 'ratio': values[-1] / values[0] if values[0] else None}
                value = picks.get(show) if show in picks else (values[labels.index(show)] if show in labels else None)
                if value is None:
                    rep.error(where, f'"show" must be last, first, max, min, change, ratio or a label from the data; got {show!r}')
                    continue
                display = {'from': 0, 'to': abs(value) if show == 'change' else value, 'prefix': '', 'suffix': '', 'unit': '',
                           'decimals': 0 if float(value).is_integer() else 1}
                if show == 'change':
                    display['prefix'] = '+' if value > 0 else ('−' if value < 0 else '')
                    display['unit'] = w['pp'] if points else ''
                elif show == 'ratio':
                    display.update(prefix='×', decimals=1)
                else:
                    display['suffix'] = unit
                out.update(display=display, label=text(s, 'label', where, rep, limit=160), context=text(s, 'context', where, rep, required=False, limit=240))
                if len(out['label']) > LONG['number']:
                    rep.warn(where, f'label is {len(out["label"])} characters; it may not fit')
            elif kind == 'trend':
                if not 3 <= len(values) <= 24:
                    rep.error(where, f'a trend needs 3 to 24 points; the data has {len(values)}')
                    continue
                jump = None
                spot = s.get('spotlight')
                if spot:
                    if not (isinstance(spot, list) and len(spot) == 2 and all(x in labels for x in spot)):
                        rep.error(where, f'"spotlight" must be two labels from the data, e.g. ["{labels[-2]}", "{labels[-1]}"]')
                        continue
                    a, b = labels.index(spot[0]), labels.index(spot[1])
                    if b != a + 1:
                        rep.error(where, '"spotlight" labels must be next to each other in the data')
                        continue
                    jump = [a, b]
                months = all(l.lower() in MONTHS for l in labels)
                out.update(series=[{'label': l, 'value': v} for l, v in zip(labels, values)], unit=unit, jump=jump,
                           chartTitle=text(s, 'chartTitle', where, rep, required=False, limit=80) or data['header'],
                           question=(text(s, 'question', where, rep, required=False, limit=60) or w['question'].format(b=labels[jump[1]])) if jump else '',
                           gainUnit=w['pp_short'] if unit == '%' else (unit or w['units']), gainSpan=w['span'].format(a=labels[0], b=labels[-1]),
                           jumpUnit=f'{w["pts"]} {w["month"] if months else w["step"]}')
                last_trend = out if jump else None
                trend_numbers = chart_numbers
            else:
                items = [{'label': l, 'value': v} for l, v in zip(labels, values)]
                if s.get('order', 'desc') == 'desc':
                    items.sort(key=lambda x: -x['value'])
                if len(items) > 10:
                    rep.warn(where, f'{len(items)} bars is too many to read; showing the first 10')
                    items = items[:10]
                hi = s.get('highlight')
                if hi and hi not in [x['label'] for x in items]:
                    rep.warn(where, f'"highlight" {hi!r} is not a label in the data; ignored')
                    hi = None
                out.update(items=items, unit=unit, highlight=hi, chartTitle=text(s, 'chartTitle', where, rep, required=False, limit=80) or data['header'])
        elif kind == 'compare':
            panels = s.get('panels')
            if not isinstance(panels, list) or len(panels) != 2:
                rep.error(where, '"panels" must be exactly two: before and after')
                continue
            out['panels'] = []
            for k, p in enumerate(panels):
                pw = f'{where} panel {k + 1}'
                m = image(p.get('image'), mats, pw, rep) if isinstance(p, dict) else None
                if not m:
                    continue
                files.append(m['file'])
                size = [m['width'], m['height']]
                out['panels'].append({'label': text(p, 'label', pw, rep, limit=60), 'caption': text(p, 'caption', pw, rep, required=False, limit=160),
                                      'image': m['file'], 'imageSize': size,
                                      'focus': box(p['focus'], size, 'xywh', f'{pw} focus', rep) if p.get('focus') else None})
            if len(out['panels']) != 2:
                continue
        elif kind == 'evidence':
            m = image(s.get('image'), mats, where, rep)
            if not m:
                continue
            files.append(m['file'])
            size = [m['width'], m['height']]
            focus = box(s['focus'], size, 'xywh', f'{where} focus', rep) if s.get('focus') else None
            click = box(s['click'], size, 'xy', f'{where} click', rep) if s.get('click') and focus else None
            out.update(image=m['file'], imageSize=size, focus=focus, click=click, highlight=True,
                       body=text(s, 'body', where, rep, limit=300), caveat=text(s, 'caveat', where, rep, required=False, limit=200),
                       caption=text(s, 'caption', where, rep, required=False, limit=100))
            prev = slides[-1] if slides else None
            if s.get('spark') and not (prev and prev is last_trend):
                rep.warn(where, '"spark" needs a trend slide with a spotlight right before it; ignored')
            if prev and prev is last_trend:
                # A spotlight hands its data to the immediately following evidence slide.
                allowed.update(trend_numbers)
                if s.get('spark'):
                    out['spark'] = {'series': prev['series'], 'jump': prev['jump'], 'unit': prev['unit']}
                    out['sparkTitle'] = prev['chartTitle']
        elif kind == 'photo':
            m = image(s.get('image'), mats, where, rep)
            if not m:
                continue
            files.append(m['file'])
            size = [m['width'], m['height']]
            out.update(image=m['file'], imageSize=size, sub=text(s, 'sub', where, rep, required=False, limit=200),
                       focus=box(s['focus'], size, 'xywh', f'{where} focus', rep) if s.get('focus') else None)
            if max(size) < 1200:
                rep.warn(where, f'{m["file"]} is only {size[0]}x{size[1]} px; it will look soft full screen (1600 px wide or more is best)')
        elif kind == 'gallery':
            pics = s.get('images') if isinstance(s.get('images'), list) else []
            if not 2 <= len(pics) <= 4:
                rep.error(where, '"images" needs 2 to 4 pictures')
                continue
            out['images'] = []
            for k, pic in enumerate(pics):
                pw = f'{where} image {k + 1}'
                pic = pic if isinstance(pic, dict) else {'image': pic}
                m = image(pic.get('image'), mats, pw, rep)
                if not m:
                    continue
                files.append(m['file'])
                size = [m['width'], m['height']]
                out['images'].append({'image': m['file'], 'imageSize': size, 'caption': text(pic, 'caption', pw, rep, required=False, limit=80),
                                      'focus': box(pic['focus'], size, 'xywh', f'{pw} focus', rep) if pic.get('focus') else None})
                if max(size) < 700:
                    rep.warn(pw, f'{m["file"]} is only {size[0]}x{size[1]} px; it may look soft')
            if len(out['images']) != len(pics):
                continue
        elif kind == 'quote':
            out['quote'] = text(s, 'quote', where, rep, limit=260)
            out['by'] = text(s, 'by', where, rep, limit=100)
            src = s.get('source') if isinstance(s.get('source'), dict) else {}
            m = mats.find(src.get('file', ''))
            if not m or m['status'] != 'read' or m['kind'] in ('image', 'table'):
                rep.error(where, '"source" must name the readable text file the words come from: {"file": "...", "where": "L12"}')
                continue
            part = cited_part(m, src)
            if not part or not quote_found(out['quote'], part):
                rep.error(where, f"quote not found in {m['file']} at {src.get('where')!r}; check the words and locator")
                continue
            allowed.update(numbers(corpus(part)))
            files.append(m['file'])
            if len(out['quote']) > 200:
                rep.warn(where, f'the quote is {len(out["quote"])} characters; the strongest quotes are one or two sentences')
        elif kind in ('timeline', 'steps'):
            raw_items = s.get('items') if isinstance(s.get('items'), list) else []
            low, high, keys = (3, 6, ('date', 'title')) if kind == 'timeline' else (2, 4, ('title',))
            if not low <= len(raw_items) <= high:
                rep.error(where, f'"items" needs {low} to {high} entries')
                continue
            items = []
            for k, it in enumerate(raw_items):
                if not isinstance(it, dict):
                    rep.error(f'{where} item {k + 1}', 'each item is an object')
                    continue
                entry = {key: text(it, key, f'{where} item {k + 1}', rep, limit=24 if key == 'date' else 70) for key in keys}
                entry['detail'] = text(it, 'detail', f'{where} item {k + 1}', rep, required=False, limit=110)
                items.append(entry)
            hi = s.get('highlight')
            label = 'date' if kind == 'timeline' else 'title'
            if isinstance(hi, str):
                hi = next((k for k, it in enumerate(items) if it[label] == hi), 'missing')
            if hi is not None and not (isinstance(hi, int) and 0 <= hi < len(items)):
                rep.warn(where, f"\"highlight\" must be an item number (from 0) or an item's {label}; ignored")
                hi = None
            out.update(items=items, highlight=hi)
            if kind == 'steps':
                if s.get('reveal', 'all') not in ('all', 'each'):
                    rep.warn(where, '"reveal" must be "all" or "each"; using "all"')
                out['reveal'] = 'each' if s.get('reveal') == 'each' else 'all'
        elif kind == 'list':
            items = [re.sub(r'\s+', ' ', str(i)).strip() for i in (s.get('items') or []) if str(i).strip()]
            if not 2 <= len(items) <= 6:
                rep.error(where, '"items" needs 2 to 6 entries')
                continue
            out['items'] = [i[:160] for i in items]
        out['sources'] = sorted(set(files))
        slides.append(out)
        shown = [out.get(k, '') for k in ('headline', 'sub', 'label', 'context', 'body', 'caveat', 'caption', 'question', 'chartTitle', 'quote', 'by')]
        shown += out.get('items', []) if kind == 'list' else []
        shown += [it.get(k) or '' for it in out.get('items', []) if kind in ('timeline', 'steps') for k in ('date', 'title', 'detail')]
        shown += [x for p in out.get('panels', []) for x in (p['label'], p['caption'])]
        shown += [p['caption'] for p in out.get('images', []) if kind == 'gallery']
        if out.get('display'):
            allowed.add(round(out['display']['to'], 1))
        odd = sorted({x for t in shown for x in numbers(t) if x not in allowed})
        if odd:
            rep.warn(where, 'numbers not found in the cited passages or slide data: ' + ', '.join(f'{x:g}' for x in odd))
    kinds = [s['kind'] for s in slides]
    for i in range(len(kinds) - 2):
        if kinds[i] == kinds[i + 1] == kinds[i + 2] and kinds[i] not in ('statement',):
            rep.warn(f'slides {i + 1}-{i + 3}', f'three "{kinds[i]}" slides in a row; vary the rhythm')
    return {'title': title, 'lang': lang, 'dir': 'rtl' if lang == 'he' else 'ltr', 'mode': deck.get('mode', 'stage'),
            'theme': deck.get('theme', 'violet'), 'logo': logo, 'slides': slides}


def embed_images(resolved, mats, rep=None):
    """Every picture the deck shows, prepared for its largest use, as data URIs."""
    roles = {}
    def want(name, role):  # an image used twice is prepared for its larger use
        if name and (name not in roles or images.LIMITS[role] > images.LIMITS[roles[name]]):
            roles[name] = role
    for s in resolved['slides']:
        if s.get('image'):
            want(s['image'], 'photo' if s['kind'] == 'photo' else 'shot')
        for p in s.get('panels', []):
            want(p['image'], 'shot')
        for p in s.get('images', []) if s['kind'] == 'gallery' else []:
            want(p['image'], 'gallery')
    if resolved.get('logo'):
        want(resolved['logo']['image'], 'logo')
    uris, total = {}, 0
    for name, role in roles.items():
        m = mats.by_path[name]
        mime, data, notes, tone = images.prepare((mats.folder / name).read_bytes(), m, role)
        uris[name] = f'data:{mime};base64,{base64.b64encode(data).decode("ascii")}'
        total += len(data)
        if resolved.get('logo') and resolved['logo']['image'] == name:
            resolved['logo']['tone'] = tone
        if rep is not None:
            if notes:
                rep.notes.append(f'{name}: {", ".join(notes)}')
            if m.get('gps') and 'removed its location data' not in notes:
                rep.warn(name, 'this photo contains its location (GPS). Install Pillow (pip install pillow) so the build removes it, '
                               'or remove it before sharing the deck')
            if m.get('animated') and len(data) > 6_000_000:
                rep.warn(name, f'an animated image of {len(data) // 2**20} MB makes the deck heavy; a shorter or smaller one is better')
    if rep is not None and total > 30_000_000:
        rep.warn('deck', f'the images add {total // 2**20} MB; install Pillow (pip install pillow) so the build can shrink them')
    return uris


def html(resolved, mats, mode=None, rep=None):
    images = embed_images(resolved, mats, rep)
    font = base64.b64encode((SKILL / 'assets' / 'heebo.woff').read_bytes()).decode('ascii')
    css = ('@font-face{font-family:Heebo;src:url(data:font/woff;base64,' + font + ') format("woff");font-weight:100 900;font-display:block}'
           + (SKILL / 'runtime' / 'deck.css').read_text(encoding='utf-8'))
    payload = json.dumps({'deck': resolved, 'images': images, 'options': {'mode': mode or resolved['mode']}}, ensure_ascii=False).replace('</', '<\\/')
    js = (SKILL / 'runtime' / 'deck.js').read_text(encoding='utf-8').replace('</', '<\\/')
    title = re.sub(r'[<>&"]', '', resolved['title'] or 'Deck')
    return (f'<!doctype html>\n<html lang="{resolved["lang"]}" dir="{resolved["dir"]}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; '
            'style-src \'unsafe-inline\'; img-src data:; font-src data:">'
            f'<title>{title}</title><style>{css}</style></head><body>'
            f'<script id="deck-data" type="application/json">{payload}</script><script>{js}</script></body></html>')


def notes_md(resolved):
    out = [f'# {resolved["title"]}', '']
    for n, s in enumerate(resolved['slides'], 1):
        out += [f'## {n}. {s.get("headline") or s.get("label") or s.get("quote") or s["kind"]}', '', s.get('notes') or '(no notes)', '']
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('deck')
    ap.add_argument('--materials', required=True)
    ap.add_argument('--out')
    ap.add_argument('--strict', action='store_true', help='fail on warnings too')
    args = ap.parse_args()
    deck_path = Path(args.deck)
    try:
        deck = json.loads(deck_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        sys.exit(f'Cannot read {deck_path}: {error}')
    mats = Materials(args.materials)
    rep = Report()
    resolved = build(deck, mats, rep)
    for line in rep.errors:
        print(f'ERROR   {line}')
    for line in rep.warnings:
        print(f'WARNING {line}')
    if rep.errors or not resolved or not resolved['slides']:
        print(f'Not built: {len(rep.errors)} error(s).')
        sys.exit(1)
    warned = list(rep.warnings)
    out = Path(args.out) if args.out else deck_path.with_suffix('.html')
    out.write_text(html(resolved, mats, rep=rep), encoding='utf-8')
    notes = out.with_name(out.stem + '-notes.md')
    notes.write_text(notes_md(resolved), encoding='utf-8')
    def clicks(s):
        if s['kind'] == 'trend':
            return 1 + (s['series'][0]['value'] != s['series'][-1]['value']) + bool(s.get('jump'))
        if s['kind'] == 'steps' and s.get('reveal') == 'each':
            return len(s['items'])
        return 2 if s['kind'] == 'compare' else 1
    steps = sum(clicks(s) for s in resolved['slides'])
    for line in rep.notes:
        print(f'IMAGE   {line}')
    for line in rep.warnings[len(warned):]:
        print(f'WARNING {line}')
    print(f'Built {out} ({out.stat().st_size // 1024} KB): {len(resolved["slides"])} slides, {steps} clicks. Notes: {notes.name}')
    if rep.warnings:
        print(f'{len(rep.warnings)} warning(s) to fix or justify.')
        if args.strict:
            sys.exit(1)


if __name__ == '__main__':
    main()
