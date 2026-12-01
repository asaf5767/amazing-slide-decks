"""The Claude author: Claude Code, run headless, writes the storyboard.

What Claude sees: a job folder holding only `materials.md` (the studio's text extract of every
file, with line/row/slide/page locators) and copies of the images. It can Read inside that
folder and nothing else: --tools Read, Read(./**) in dontAsk mode, no MCP servers, no hooks,
no web, no session saved. Sign-in comes from the person's own Claude Code setup: the process
environment plus the `env` block of their user settings, exactly as their `claude` command
would use; no other user settings (hooks, plugins, permissions) are loaded.

What comes back is checked before the person sees it: cited files must exist, quotes must be
found in those files, chart numbers are read by the studio (never typed by Claude), numbers in
slide text must appear in the files or follow from the chart data, and image regions must sit
inside the image. Anything that fails is dropped or marked for the person to look at.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from pathlib import Path

from slidestudio import author

TIMEOUT_S = 15 * 60
KINDS = ('title', 'trend', 'evidence', 'list')
_STR = {'type': 'string'}
_EVIDENCE = {'type': 'object', 'additionalProperties': False, 'required': ['file', 'where', 'quote'],
             'properties': {'file': _STR, 'where': _STR, 'quote': _STR}}
_BOX = {'type': 'object', 'additionalProperties': False, 'required': ['x', 'y', 'w', 'h'],
        'properties': {k: {'type': 'number'} for k in 'xywh'}}
SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['title', 'purpose', 'beats', 'flags'],
    'properties': {
        'title': _STR, 'purpose': _STR,
        'beats': {'type': 'array', 'minItems': 2, 'maxItems': 10, 'items': {
            'type': 'object', 'additionalProperties': False, 'required': ['kind', 'headline', 'visual', 'evidence', 'notes'],
            'properties': {
                'kind': {'enum': list(KINDS)}, 'headline': _STR, 'visual': _STR, 'notes': _STR,
                'evidence': {'type': 'array', 'items': _EVIDENCE},
                'series': {'type': 'object', 'additionalProperties': False, 'required': ['file', 'labelColumn', 'valueColumn'],
                           'properties': {'file': _STR, 'sheet': _STR, 'labelColumn': _STR, 'valueColumn': _STR, 'unit': _STR}},
                'spotlight': {'type': 'object', 'additionalProperties': False, 'required': ['from', 'to'],
                              'properties': {'from': _STR, 'to': _STR}},
                'chartTitle': _STR, 'question': _STR, 'body': _STR, 'caveat': _STR, 'caption': _STR, 'image': _STR,
                'focus': _BOX,
                'click': {'type': 'object', 'additionalProperties': False, 'required': ['x', 'y'],
                          'properties': {'x': {'type': 'number'}, 'y': {'type': 'number'}}},
                'items': {'type': 'array', 'items': _STR},
            }}},
        'flags': {'type': 'array', 'items': {
            'type': 'object', 'additionalProperties': False, 'required': ['kind', 'claim', 'file', 'where', 'why'],
            'properties': {'kind': {'enum': ['unsupported', 'gap']}, 'claim': _STR, 'file': _STR, 'where': _STR, 'why': _STR}}},
    },
}

TASK = """You are the author for Slide Studio. Turn a person's materials into a storyboard for a live talk, in Hebrew.

Read materials.md in this folder. It is the studio's text extract of every file the person dropped, with locators: L = line, R = spreadsheet row (columns by letter), Slide, Page. Then open every image it lists with Read and look at it.

The person's own words about the talk: {brief}

Write a storyboard of 3 to 8 slides using these slide kinds:
- title: the opening. headline = the talk's title.
- trend: a line chart of one series from a spreadsheet. Give `series` (file, sheet, labelColumn and valueColumn as column letters, unit "%" or ""). The studio reads the numbers itself, so never type data values. Give `spotlight` {{from, to}}: two adjacent labels for the one step the talk zooms into (usually the largest, or the one the notes explain), and a `question` the presenter asks about it. Each click: the line draws, then the first-to-last change, then the spotlight step.
- evidence: one screenshot or photo from the materials that explains something. Give `image` (its file name), `body` (one or two sentences), `caveat` (say plainly when timing is not proof of cause), `caption`. If the image shows the exact thing to look at, give `focus` {{x, y, w, h}} around it and `click` {{x, y}} on it, as fractions of the image width and height from its top-left corner (0 to 1). Leave both out if you are not sure. An evidence slide right after a trend slide opens out of the spotlight point.
- list: 2 to 5 short items (next steps, decisions).

Rules:
- Every headline is a full sentence that states the point, not a topic. Natural, idiomatic Hebrew, short enough to read from the back of a room (about 45 characters at most).
- Everything on a slide comes from the materials. Each slide lists `evidence`: the file, where (with the locators, e.g. "L9", "R2–R7, D", "Slide 1"), and a quote copied exactly from materials.md. For spreadsheet evidence quote cell values, e.g. "ינואר 18, יוני 43". For an image, describe what it shows in a few words.
- Put no number on a slide that is not in the materials or computed directly from the chart series (a difference or a ratio). A difference between two percentages is in "נקודות אחוז".
- Claims in the materials that the files do not support go in `flags`, never on a slide: "unsupported" when the files contradict it or show only timing, "gap" when nothing supports it (say if an unreadable file might hold it). `why` explains in one sentence.
- `purpose`: one sentence on who the talk is for and what it should achieve (from their words above, or from the materials).
- `visual`: one sentence on what the audience sees and what each click reveals.
- `notes`: two or three sentences the presenter says.
- Write everything in Hebrew; keep product names and file names as they are.
- Do not ask questions. Return only the structured result."""


class ClaudeError(Exception):
    """Something the person can act on, in their language."""


# ---- finding and starting Claude Code -------------------------------------------------

def claude_command():
    """The `claude` executable as an argv prefix, or None. SLIDESTUDIO_CLAUDE points tests at a stand-in."""
    override = os.environ.get('SLIDESTUDIO_CLAUDE')
    if override:
        return [sys.executable, override] if override.endswith('.py') else [override]
    found = shutil.which('claude')
    return [found] if found else None


def available():
    return {'available': bool(claude_command()),
            'reason': None if claude_command() else 'Claude Code לא מותקן במחשב הזה, או שהפקודה claude לא נמצאת.'}


def child_env():
    env = {k: v for k, v in os.environ.items()
           if not (k.upper().startswith('CLAUDE_CODE_') and not k.upper().startswith('CLAUDE_CODE_USE_')) and k.upper() != 'CLAUDECODE'}
    try:
        settings = json.loads((Path.home() / '.claude' / 'settings.json').read_text(encoding='utf-8'))
        env.update({str(k): str(v) for k, v in (settings.get('env') or {}).items()})
    except (OSError, ValueError, AttributeError):
        pass
    env.update({'CLAUDE_CODE_DISABLE_AUTO_MEMORY': '1', 'PYTHONIOENCODING': 'utf-8'})
    return env


def command(prefix, brief):
    prompt = TASK.format(brief=brief.strip() or 'none given')
    return [*prefix, '-p', prompt, '--output-format', 'stream-json', '--verbose',
            '--permission-mode', 'dontAsk', '--tools', 'Read', '--allowedTools', 'Read(./**)',
            '--strict-mcp-config', '--setting-sources', 'project',
            '--settings', json.dumps({'disableAllHooks': True, 'autoMemoryEnabled': False}),
            '--no-session-persistence', '--json-schema', json.dumps(SCHEMA, ensure_ascii=False)]


# ---- what Claude reads ------------------------------------------------------------------

def _col(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def extract(materials):
    """materials.md: every readable file as text with locators; unreadable files with the reason."""
    out = ['# Materials', '']
    for m in materials:
        out.append(f'## {m["file"]}')
        if m['status'] != 'read':
            out += [f'Not readable: {m["reason"]}', '']
            continue
        kind = m['kind']
        if kind == 'text':
            out += [f'L{n}: {line}' for n, line in enumerate(m['lines'], 1) if line.strip()]
        elif kind == 'table':
            for sheet in m['sheets']:
                out.append(f'Sheet: {sheet["name"] or "(csv)"}')
                for r, row in enumerate(sheet['rows'], 1):
                    out.append(f'R{r}: ' + ' | '.join(f'{_col(c)}={v}' for c, v in enumerate(row) if str(v).strip()))
        elif kind == 'deck':
            out += [f'Slide {s["n"]}: ' + ' / '.join(s['texts']) for s in m['slides']]
        elif kind == 'pdf':
            out += [f'Page {n}: {text}' for n, text in enumerate(m['pages'], 1) if text]
        elif kind == 'image':
            out.append(f'Image: images/{m["file"]} ({m["width"]}x{m["height"]} px). Open it with Read.')
        out.append('')
    return '\n'.join(out)


def prepare(job_dir, materials, files_dir):
    if job_dir.exists():
        shutil.rmtree(job_dir)
    (job_dir / 'images').mkdir(parents=True)
    (job_dir / 'materials.md').write_text(extract(materials), encoding='utf-8')
    for m in materials:
        if m.get('kind') == 'image':
            shutil.copyfile(files_dir / m['file'], job_dir / 'images' / m['file'])


# ---- running it -------------------------------------------------------------------------

def _progress(event, seen):
    """A short Hebrew line for things that really happened, or None."""
    kind = event.get('type')
    if kind == 'system' and event.get('subtype') == 'init':
        return 'Claude התחיל לעבוד'
    if kind == 'system' and event.get('subtype') == 'api_retry' and 'retry' not in seen:
        seen.add('retry')
        return 'החיבור ל־Claude נכשל, מנסה שוב'
    if kind == 'assistant':
        for block in event.get('message', {}).get('content', []):
            if block.get('type') == 'tool_use' and block.get('name') == 'Read':
                name = Path(str(block.get('input', {}).get('file_path', ''))).name
                if name and name not in seen:
                    seen.add(name)
                    return 'קורא את החומרים' if name == 'materials.md' else f'מסתכל על {name}'
            if block.get('type') in ('text', 'thinking') and 'writing' not in seen and len(seen) > 1:
                seen.add('writing')
                return 'כותב את לוח הסיפור'
    return None


def run(job_dir, brief, on_event, procs, key):
    """Runs Claude in job_dir; returns its structured storyboard. Raises ClaudeError."""
    prefix = claude_command()
    if not prefix:
        raise ClaudeError(available()['reason'])
    log = open(job_dir / 'claude.log', 'w', encoding='utf-8')
    errors = open(job_dir / 'claude.err', 'w', encoding='utf-8')  # a file, so a chatty stderr can never block the run
    try:
        proc = subprocess.Popen(command(prefix, brief), cwd=job_dir, env=child_env(), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=errors, text=True, encoding='utf-8', errors='replace')
    except OSError as error:
        log.close()
        errors.close()
        raise ClaudeError(f'לא הצלחתי להפעיל את Claude Code: {error.strerror or error}') from None
    procs[key] = proc
    watchdog = threading.Timer(TIMEOUT_S, proc.kill)
    watchdog.start()
    result, failure, seen = None, None, set()
    try:
        for line in proc.stdout:
            log.write(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get('type') == 'system' and event.get('subtype') == 'api_retry':
                status = event.get('error_status')
                if status in (401, 403):
                    failure = 'login'
                elif status is None and int(event.get('attempt') or 0) >= 4:
                    failure = 'connection'
                if failure:
                    proc.kill()
                    break
            message = _progress(event, seen)
            if message:
                on_event(message)
            if event.get('type') == 'result':
                result = event
        proc.wait()
    finally:
        watchdog.cancel()
        if proc.poll() is None:  # an error while reading must not leave Claude running
            proc.kill()
            proc.wait()
        procs.pop(key, None)
        proc.stdout.close()
        log.close()
        errors.close()
    if getattr(proc, 'cancelled', False):
        raise ClaudeError('העבודה בוטלה.')
    if failure == 'login' or (result and result.get('is_error') and re.search(r'not logged in|/login', str(result.get('result', '')), re.I)):
        raise ClaudeError('Claude Code לא מחובר. פתחו טרמינל, הריצו claude והתחברו, ואז נסו שוב.')
    if failure == 'connection':
        raise ClaudeError('Claude Code לא מצליח להתחבר לשירות. בדקו שהפקודה claude עובדת אצלכם בטרמינל, ונסו שוב.')
    if not result:
        raise ClaudeError('Claude הפסיק לפני שסיים. אפשר לנסות שוב, או להמשיך בלי AI.')
    if result.get('is_error'):
        raise ClaudeError(f'Claude עצר: {str(result.get("result") or result.get("subtype"))[:200]}')
    data = result.get('structured_output')
    if data is None:
        try:
            data = json.loads(result.get('result') or '')
        except ValueError:
            raise ClaudeError('Claude החזיר תשובה שלא הצלחתי לקרוא. אפשר לנסות שוב.') from None
    return data


# ---- checking what came back ------------------------------------------------------------

def _norm(text):
    text = unicodedata.normalize('NFKC', str(text)).lower()
    return re.sub(r'[\W_־–—]+', '', text)


def _corpus(m):
    if m['kind'] == 'text':
        return '\n'.join(m['lines'])
    if m['kind'] == 'table':
        return '\n'.join(' '.join(str(c) for c in row) for s in m['sheets'] for row in s['rows'])
    if m['kind'] == 'deck':
        return '\n'.join(t for s in m['slides'] for t in s['texts'])
    if m['kind'] == 'pdf':
        return '\n'.join(m['pages'])
    return ''


def _numbers(text):
    return [float(n.replace(',', '')) for n in re.findall(r'\d+(?:[.,]\d+)?', str(text))]


def _verify(quote, m):
    """True when the quote is in the file. Spreadsheet quotes pass when every word and number is in the table."""
    if m['kind'] == 'image':
        return None
    q, corpus = _norm(quote), _corpus(m)
    if len(q) >= 4 and q in _norm(corpus):
        return True
    if m['kind'] == 'table':
        cells = [str(c) for s in m['sheets'] for row in s['rows'] for c in row if str(c).strip()]
        known = {_norm(c) for c in cells} | {_norm(w) for c in cells for w in c.split()}
        nums = {author._num(c) for c in cells} - {None}
        tokens = [t for t in re.split(r'[\s,;/|:]+', str(quote)) if _norm(t)]
        return bool(tokens) and all(_norm(t) in known or author._num(t) in nums for t in tokens)
    return False


def _column(spec, header):
    spec = str(spec or '').strip()
    if re.fullmatch(r'[A-Za-z]{1,2}', spec):
        n = 0
        for ch in spec.upper():
            n = n * 26 + ord(ch) - 64
        return n - 1
    for i, h in enumerate(header):
        if spec and _norm(spec) == _norm(h):
            return i
    return None


def _series(spec, materials):
    """The chart data, read by the studio from the cited spreadsheet column."""
    if not isinstance(spec, dict):
        return None
    m = next((x for x in materials if x['file'] == spec.get('file') and x.get('kind') == 'table'), None)
    if not m:
        return None
    sheet = next((s for s in m['sheets'] if not spec.get('sheet') or s['name'] == spec.get('sheet')), m['sheets'][0])
    header, body = sheet['rows'][0], sheet['rows'][1:]
    li, vi = _column(spec.get('labelColumn'), header), _column(spec.get('valueColumn'), header)
    if li is None or vi is None:
        return None
    labels = [str(r[li]).strip() if li < len(r) else '' for r in body]
    values = [author._num(r[vi]) if vi < len(r) else None for r in body]
    rows = [(l, v) for l, v in zip(labels, values) if l and v is not None]
    if len(rows) < 3:
        return None
    name = str(header[vi]) if vi < len(header) else ''
    unit = '%' if spec.get('unit') == '%' or '%' in name or any('%' in str(r[vi]) for r in body if vi < len(r)) else ''
    return {'file': m['file'], 'sheet': sheet['name'], 'header': name.replace('(%)', '').strip(),
            'labels': [l for l, _ in rows], 'values': [v for _, v in rows], 'unit': unit, 'rows': (2, len(body) + 1)}


def _derived(series_list):
    """Numbers a slide may state without quoting them: the series values and what follows from them."""
    out = set()
    for s in series_list:
        v = s['values']
        out.update(v)
        out.add(len(v))
        for i in range(len(v)):
            for j in range(i + 1, len(v)):
                d = v[j] - v[i]
                out.update({round(d, 1), round(abs(d), 1)})
                if v[i]:
                    out.update({round(v[j] / v[i], 1), round(v[j] / v[i]), round(d / v[i] * 100), round(d / v[i] * 100, 1)})
    return out


def _clip(text, n):
    text = re.sub(r'\s+', ' ', str(text or '')).strip()
    return text[:n]


def _fraction_box(box, w, h, keys):
    try:
        vals = [float(box[k]) for k in keys]
    except (TypeError, KeyError, ValueError):
        return None
    if not all(0 <= x <= 1 for x in vals):
        return None
    return {k: round(x * (w if k in 'xw' else h)) for k, x in zip(keys, vals)}


def to_storyboard(raw, materials, brief=''):
    """Check Claude's storyboard against the files and return the studio's storyboard."""
    files = {m['file']: m for m in materials}
    read = {f: m for f, m in files.items() if m['status'] == 'read'}
    file_numbers = {n for m in read.values() for n in _numbers(_corpus(m))}
    beats, trends = [], []
    for raw_beat in (raw.get('beats') or [])[:10]:
        kind = raw_beat.get('kind')
        if kind not in KINDS:
            continue
        warnings, evidence = [], []
        for e in (raw_beat.get('evidence') or [])[:8]:
            f = e.get('file')
            if f not in read:
                warnings.append(f'Claude הפנה לקובץ שלא נקרא: {_clip(f, 80)}. הוסר.')
                continue
            ok = _verify(e.get('quote', ''), read[f])
            evidence.append({'file': f, 'where': _clip(e.get('where'), 120), 'quote': _clip(e.get('quote'), 300), 'verified': ok})
            if ok is False:
                warnings.append(f'לא מצאתי את הציטוט ב־{f}. כדאי לבדוק.')
        beat = {'kind': kind, 'headline': _clip(raw_beat.get('headline'), 140), 'visual': _clip(raw_beat.get('visual'), 300),
                'notes': _clip(raw_beat.get('notes'), 600), 'evidence': evidence}
        if not beat['headline']:
            continue
        if kind == 'trend':
            series = _series(raw_beat.get('series'), materials)
            if not series:
                series = author.find_series(materials)
                if not series:
                    continue
                warnings.append('לא הצלחתי לקרוא את העמודה ש־Claude בחר. הגרף משתמש בטבלה הראשונה שמצאתי.')
            spot = raw_beat.get('spotlight') or {}
            labels = series['labels']
            a = labels.index(spot.get('from')) if spot.get('from') in labels else None
            b = labels.index(spot.get('to')) if spot.get('to') in labels else None
            if a is None or b is None or b != a + 1:
                a, b = author.largest_step(series['values'])
                if spot:
                    warnings.append(f'הקפיצה שנבחרה לא תאמה לנתונים. מוצגת הקפיצה הגדולה: {labels[a]} עד {labels[b]}.')
            if not any(e['file'] == series['file'] for e in evidence):
                evidence.append({'file': series['file'], 'where': f'עמודה "{series["header"]}"',
                                 'quote': ', '.join(f'{l} {author._fmt(v)}{series["unit"]}' for l, v in zip(labels, series['values'])),
                                 'verified': True})
            beat.update(series=series, spotlight=[a, b], chartTitle=_clip(raw_beat.get('chartTitle') or series['header'], 80),
                        question=_clip(raw_beat.get('question') or f'מה השתנה ב{labels[b]}?', 80))
            trends.append(series)
        elif kind == 'evidence':
            image = read.get(raw_beat.get('image'))
            image = image if image and image.get('kind') == 'image' else None
            if raw_beat.get('image') and not image:
                warnings.append(f'התמונה {_clip(raw_beat.get("image"), 80)} לא נמצאה בחומרים.')
            focus = click = None
            if image:
                focus = _fraction_box(raw_beat.get('focus'), image['width'], image['height'], 'xywh') if raw_beat.get('focus') else None
                click = _fraction_box(raw_beat.get('click'), image['width'], image['height'], 'xy') if raw_beat.get('click') else None
                if focus and (focus['w'] < 8 or focus['h'] < 8 or focus['x'] + focus['w'] > image['width'] or focus['y'] + focus['h'] > image['height']):
                    focus = None
                if raw_beat.get('focus') and not focus:
                    warnings.append('ההדגשה על התמונה לא הייתה בתוך גבולות התמונה, אז הסרתי אותה.')
                if not focus:
                    click = None
            beat.update(image=image['file'] if image else None, focus=focus, click=click,
                        body=_clip(raw_beat.get('body'), 300), caveat=_clip(raw_beat.get('caveat'), 200), caption=_clip(raw_beat.get('caption'), 100))
        elif kind == 'list':
            items = [_clip(i, 160) for i in (raw_beat.get('items') or []) if _clip(i, 160)][:6]
            if not items:
                continue
            beat['items'] = items
        visible = [beat['headline'], beat.get('body', ''), beat.get('caveat', ''), beat.get('question', ''), *beat.get('items', [])]
        allowed = file_numbers | _derived(trends) | {float(len(beat.get('items', [])))}
        odd = sorted({n for t in visible for n in _numbers(t) if n not in allowed and round(n, 1) not in allowed})
        if odd:
            warnings.append('מספרים שלא מצאתי בחומרים: ' + ', '.join(author._fmt(n) for n in odd) + '.')
        beat['warnings'] = warnings
        beats.append(beat)
    if not any(b['kind'] == 'trend' for b in beats) and not any(b['kind'] in ('evidence', 'list') for b in beats):
        raise ClaudeError('Claude לא החזיר סיפור שאפשר לבנות ממנו מצגת. אפשר לנסות שוב, או להמשיך בלי AI.')
    for n, beat in enumerate(beats, 1):
        beat['id'] = f'b{n}'
    flags = []
    for f in (raw.get('flags') or [])[:12]:
        if f.get('kind') in ('unsupported', 'gap') and _clip(f.get('claim'), 200):
            flags.append({'kind': f['kind'], 'claim': _clip(f['claim'], 200), 'file': _clip(f.get('file'), 120),
                          'where': _clip(f.get('where'), 80), 'why': _clip(f.get('why'), 300)})
    purpose = brief.strip()[:300] if brief.strip() else _clip(raw.get('purpose'), 300)
    return {'title': _clip(raw.get('title'), 120) or (beats[0]['headline'] if beats else 'מצגת'),
            'purpose': purpose or 'מטרת ההרצאה', 'purposeSource': 'brief' if brief.strip() else 'inferred',
            'author': 'claude', 'beats': beats, 'flags': flags, 'files': author.file_summaries(materials, beats)}
