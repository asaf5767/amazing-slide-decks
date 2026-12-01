"""Projects on disk and the single-file deck export.

data/<id>/
  files/<name>        the person's originals, untouched
  claude/             what the Claude author may read (a text extract and image copies) + its log
  project.json        materials as read, the authoring job, the storyboard, the approved deck

Writes are atomic and go through one lock, so the background Claude job and the person's edits
never interleave, and a failed step never leaves a half-written project.
"""
import base64
import json
import os
import re
import tempfile
import threading
import time
import uuid
from pathlib import Path

from slidestudio import author, claude_author, materials

ROOT = Path(__file__).parent
ID = re.compile(r'^[0-9a-f]{12}$')
MAX_FILES, MAX_TOTAL = 20, 60 * 1024 * 1024
MODES = ('quiet', 'stage')
AUTHORS = ('claude', 'rules')
EDITABLE = {'title': ('headline', 'sub', 'notes'), 'trend': ('headline', 'chartTitle', 'question', 'notes'),
            'evidence': ('headline', 'body', 'caveat', 'caption', 'notes', 'highlight'), 'list': ('headline', 'items', 'notes')}
LOCK = threading.RLock()  # ponytail: one lock for all projects; fine for one person's local studio
PROCS = {}


class ProjectError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def data_dir():
    return Path(os.environ.get('SLIDESTUDIO_DATA') or ROOT / 'data')


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.tmp-')
    with os.fdopen(fd, 'w', encoding='utf-8') as out:
        json.dump(data, out, ensure_ascii=False, indent=1)
    for attempt in range(6):  # Windows: a virus scanner or indexer may hold the file for a moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.05)


def folder(project_id):
    if not isinstance(project_id, str) or not ID.fullmatch(project_id):
        raise ProjectError('הפרויקט לא נמצא', 404)
    path = data_dir() / project_id
    if not (path / 'project.json').is_file():
        raise ProjectError('הפרויקט לא נמצא', 404)
    return path


def load(project_id):
    # Under the same lock as writes: on Windows a file cannot be read while it is being replaced.
    with LOCK:
        return json.loads((folder(project_id) / 'project.json').read_text(encoding='utf-8'))


def save(project):
    _write(folder(project['id']) / 'project.json', project)


def create(files, brief='', mode='stage', author_choice='rules'):
    """files: [(name, bytes)]. Reads every file, then drafts the storyboard (now, or in a Claude job)."""
    if not files:
        raise ProjectError('לא נבחרו קבצים')
    if len(files) > MAX_FILES:
        raise ProjectError(f'אפשר עד {MAX_FILES} קבצים')
    if sum(len(b) for _, b in files) > MAX_TOTAL:
        raise ProjectError('הקבצים יחד גדולים מ־60MB')
    project_id = uuid.uuid4().hex[:12]
    path = data_dir() / project_id
    (path / 'files').mkdir(parents=True)
    read, seen = [], set()
    for name, blob in files:
        item = materials.read(name, blob)
        stem, ext = os.path.splitext(item['file'])
        n = 2
        while item['file'] in seen:
            item['file'] = f'{stem}-{n}{ext}'
            n += 1
        seen.add(item['file'])
        (path / 'files' / item['file']).write_bytes(blob)
        read.append(item)
    project = {'id': project_id, 'created': time.time(), 'brief': (brief or '').strip()[:300],
               'mode': mode if mode in MODES else 'stage', 'materials': read, 'storyboard': None, 'error': None,
               'job': None, 'deck': None, 'previous': None}
    _write(path / 'project.json', project)
    return draft(project_id, author_choice if author_choice in AUTHORS else 'rules')


def draft(project_id, choice):
    """Draft the storyboard with the rules author now, or start a Claude job and return at once."""
    if choice not in AUTHORS:
        raise ProjectError('כותב לא מוכר')
    with LOCK:
        project = load(project_id)
        if project.get('job') and project['job']['state'] == 'running':
            raise ProjectError('Claude עדיין עובד על הלוח', 409)
        if project['deck']:
            raise ProjectError('המצגת כבר נבנתה מהלוח הזה', 409)
        if choice == 'rules':
            project['error'] = None
            try:
                project['storyboard'] = author.draft_storyboard(project['materials'], project['brief'])
            except author.AuthorError as error:
                project['error'] = str(error)
            if project.get('job') and project['job']['state'] != 'running':
                project['job'] = None
            save(project)
            return project
        if not claude_author.claude_command():
            raise ProjectError(claude_author.available()['reason'], 409)
        project['job'] = {'state': 'running', 'events': [], 'error': None, 'started': time.time()}
        project['error'] = None
        save(project)
    threading.Thread(target=_claude_job, args=(project_id,), daemon=True).start()
    return project


def _claude_job(project_id):
    def note(message):
        with LOCK:
            project = load(project_id)
            project['job']['events'].append({'t': round(time.time() - project['job']['started'], 1), 'text': message})
            save(project)
    try:
        with LOCK:
            project = load(project_id)
            job_dir = folder(project_id) / 'claude'
            claude_author.prepare(job_dir, project['materials'], folder(project_id) / 'files')
        raw = claude_author.run(job_dir, project['brief'], note, PROCS, project_id)
        board = claude_author.to_storyboard(raw, project['materials'], project['brief'])
        with LOCK:
            project = load(project_id)
            project['storyboard'] = board
            project['job'].update(state='done', finished=time.time())
            project['job']['events'].append({'t': round(time.time() - project['job']['started'], 1), 'text': 'הלוח מוכן ונבדק מול הקבצים'})
            save(project)
    except Exception as error:  # noqa: BLE001 - every failure ends the job with a message, never a stuck spinner
        message = str(error) if isinstance(error, claude_author.ClaudeError) else f'משהו השתבש: {type(error).__name__}'
        with LOCK:
            project = load(project_id)
            project['job'].update(state='failed', error=message, finished=time.time())
            save(project)


def cancel(project_id):
    with LOCK:
        project = load(project_id)
        proc = PROCS.get(project_id)
        if not project.get('job') or project['job']['state'] != 'running':
            raise ProjectError('אין עבודה פעילה', 409)
    if proc:
        proc.cancelled = True
        proc.kill()
    return load(project_id)


def edit_storyboard(project_id, beat_id=None, headline=None, purpose=None):
    with LOCK:
        return _edit_storyboard(project_id, beat_id, headline, purpose)


def _edit_storyboard(project_id, beat_id, headline, purpose):
    project = load(project_id)
    board = project['storyboard']
    if not board:
        raise ProjectError('אין לוח לעריכה', 409)
    if purpose is not None:
        if not isinstance(purpose, str) or not purpose.strip() or len(purpose) > 300:
            raise ProjectError('המטרה צריכה להיות משפט קצר')
        board['purpose'], board['purposeSource'] = purpose.strip(), 'person'
    if beat_id is not None:
        beat = next((b for b in board['beats'] if b['id'] == beat_id), None)
        if not beat or not isinstance(headline, str) or not headline.strip() or len(headline) > 140:
            raise ProjectError('כותרת לא תקינה')
        beat['headline'] = headline.strip()
    save(project)
    return project


def approve(project_id):
    with LOCK:
        project = load(project_id)
        if not project['storyboard']:
            raise ProjectError('אין לוח לאישור', 409)
        deck = author.build_deck(project['storyboard'], project['materials'])
        project['previous'], project['deck'] = project['deck'], deck
        save(project)
        return project


def edit_slide(project_id, slide_id, fields):
    with LOCK:
        return _edit_slide(project_id, slide_id, fields)


def _edit_slide(project_id, slide_id, fields):
    """Change only the named slide; every other slide stays byte-for-byte the same."""
    project = load(project_id)
    if not project['deck']:
        raise ProjectError('המצגת עוד לא נבנתה', 409)
    slide = next((s for s in project['deck']['slides'] if s['id'] == slide_id), None)
    if not slide or not isinstance(fields, dict):
        raise ProjectError('השקף לא נמצא', 404)
    allowed = EDITABLE.get(slide['kind'], ())
    for key, value in fields.items():
        if key not in allowed:
            raise ProjectError(f'אי אפשר לערוך את השדה {key}')
        if key == 'highlight':
            if not isinstance(value, bool):
                raise ProjectError('ערך לא תקין')
        elif key == 'items':
            if not isinstance(value, list) or not 1 <= len(value) <= 6 or not all(isinstance(v, str) and v.strip() and len(v) <= 160 for v in value):
                raise ProjectError('צריך בין פריט אחד לשישה, כל אחד עד 160 תווים')
            value = [v.strip() for v in value]
        elif not isinstance(value, str) or len(value) > 600 or (key == 'headline' and not value.strip()):
            raise ProjectError('הטקסט ארוך מדי או ריק')
        else:
            value = value.strip()
        slide[key] = value
    project['previous'] = None
    save(project)
    return project


def set_mode(project_id, mode):
    if mode not in MODES:
        raise ProjectError('מצב לא מוכר')
    with LOCK:
        project = load(project_id)
        project['mode'] = mode
        save(project)
        return project


def public(project):
    """What the studio UI needs; never the raw file contents."""
    job = project.get('job')
    return {k: project[k] for k in ('id', 'brief', 'mode', 'storyboard', 'error', 'deck')} | {
        'job': job and {'state': job['state'], 'events': job['events'][-20:], 'error': job['error']},
        'files': [{'file': m['file'], 'status': m['status'], 'kind': m.get('kind'),
                   'reason': m.get('reason')} for m in project['materials']]}


# ---- export -----------------------------------------------------------------------------

def _image_uris(project, deck):
    uris = {}
    for slide in deck['slides']:
        name = slide.get('image')
        item = next((m for m in project['materials'] if m['file'] == name and m.get('kind') == 'image'), None)
        if item:
            blob = (folder(project['id']) / 'files' / item['file']).read_bytes()
            uris[name] = f'data:{item["mime"]};base64,{base64.b64encode(blob).decode("ascii")}'
    return uris


def export_html(project, only=None, embed=False, static=False, slide=None, mode=None):
    deck = project['deck'] or {}
    if only is not None:
        chosen = [dict(s, number=n) for n, s in enumerate(deck['slides'], 1) if s['id'] in only]
        deck = dict(deck, slides=chosen, total=len(project['deck']['slides']))
    payload = {'deck': deck, 'images': _image_uris(project, deck),
               'options': {'mode': mode or project['mode'], 'embed': embed, 'static': static, 'slide': slide}}
    data = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    css = (ROOT / 'runtime' / 'deck.css').read_text(encoding='utf-8')
    js = (ROOT / 'runtime' / 'deck.js').read_text(encoding='utf-8').replace('</', '<\\/')
    title = re.sub(r'[<>&]', '', deck.get('title', 'מצגת'))
    return ('<!doctype html>\n<html lang="he" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; '
            'style-src \'unsafe-inline\'; img-src data:">'
            f'<title>{title}</title><style>{css}</style></head><body>'
            f'<script id="deck-data" type="application/json">{data}</script><script>{js}</script></body></html>')


def storyboard_preview(project, mode=None):
    """The trend slide as it will play in the deck, built from the real data before approval."""
    board = project['storyboard']
    temp = {**project, 'deck': author.build_deck(board, project['materials'])}
    trend = next((s for s in temp['deck']['slides'] if s['kind'] == 'trend'), None)
    first = trend or temp['deck']['slides'][0]
    return export_html(temp, only=[first['id']], embed=True, mode=mode)
