"""Deck projects: projects/<id>/{deck.json, material.md, slides/NN.html}.

deck.json = {"id", "title", "lang", "dir", "look", "choices", "slides": [{"id", "file",
"headline", "notes"}], "created"}. Slides are HTML fragments (one <section class="slide">
each) authored on the fixed 1920x1080 stage; assemble.py joins them into one file."""
import json
import re
import time
import uuid

from studio import paths
from studio.atomic import atomic_write

MAX_MATERIAL_CHARS = 60000
LANGS = {'he': 'rtl', 'en': 'ltr'}
PURPOSES = ('present', 'read')
MIN_SLIDES, MAX_SLIDES = 5, 30
ID = re.compile(r'^[0-9a-f]{12}$')


class DeckError(Exception):
    def __init__(self, key, status=400):
        super().__init__(key)
        self.key, self.status = key, status


def folder(project_id):
    if not isinstance(project_id, str) or not ID.fullmatch(project_id):
        raise DeckError('deck.unknown', 404)
    path = paths.projects() / project_id
    if not (path / 'deck.json').is_file():
        raise DeckError('deck.unknown', 404)
    return path


def _write_json(path, data):
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))


def _check_choices(choices):
    if not isinstance(choices, dict):
        raise DeckError('deck.bad-choices')
    length = choices.get('length')
    if not isinstance(length, int) or isinstance(length, bool) or not MIN_SLIDES <= length <= MAX_SLIDES:
        raise DeckError('deck.bad-length')
    if choices.get('purpose') not in PURPOSES:
        raise DeckError('deck.bad-purpose')
    clean = {'length': length, 'purpose': choices['purpose']}
    for key in ('audience', 'tone'):
        value = choices.get(key, '')
        if not isinstance(value, str) or len(value) > 200:
            raise DeckError('deck.bad-choices')
        clean[key] = value.strip()
    return clean


def create(title, lang, material, choices):
    if lang not in LANGS:
        raise DeckError('deck.bad-language')
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise DeckError('deck.bad-title')
    if not isinstance(material, str) or not material.strip():
        raise DeckError('deck.no-material')
    clean = _check_choices(choices)
    project_id = uuid.uuid4().hex[:12]
    path = paths.projects() / project_id
    (path / 'slides').mkdir(parents=True)
    atomic_write(path / 'material.md', material.strip()[:MAX_MATERIAL_CHARS].encode('utf-8'))
    _write_json(path / 'deck.json', {'id': project_id, 'title': title.strip(), 'lang': lang, 'dir': LANGS[lang],
                                     'look': None, 'choices': clean, 'slides': [], 'created': time.time()})
    return project_id


def load(project_id):
    return json.loads((folder(project_id) / 'deck.json').read_text(encoding='utf-8'))


def save(data):
    _write_json(folder(data['id']) / 'deck.json', data)


def list_all():
    decks = []
    for item in sorted(paths.projects().iterdir()):
        if ID.fullmatch(item.name) and (item / 'deck.json').is_file():
            data = json.loads((item / 'deck.json').read_text(encoding='utf-8'))
            decks.append({'id': data['id'], 'title': data['title'], 'lang': data['lang'],
                          'slides': len(data['slides']), 'created': data.get('created', 0)})
    return sorted(decks, key=lambda d: -d['created'])


def add_slide(project_id, headline, html, notes=''):
    data = load(project_id)
    number = len(data['slides']) + 1
    record = {'id': uuid.uuid4().hex[:8], 'file': f'slides/{number:02d}.html', 'headline': headline, 'notes': notes}
    atomic_write(folder(project_id) / record['file'], html.encode('utf-8'))
    data['slides'].append(record)
    save(data)
    return record


def replace_slide(project_id, index, headline, html, notes=None):
    """index is 1-based, like the slide numbers the user sees."""
    data = load(project_id)
    if not isinstance(index, int) or not 1 <= index <= len(data['slides']):
        raise DeckError('deck.bad-slide')
    record = data['slides'][index - 1]
    atomic_write(folder(project_id) / record['file'], html.encode('utf-8'))
    record['headline'] = headline
    if notes is not None:
        record['notes'] = notes
    save(data)
    return record


def set_look(project_id, slug):
    data = load(project_id)
    data['look'] = slug
    save(data)


def set_notes(project_id, index, notes):
    data = load(project_id)
    if not isinstance(index, int) or not 1 <= index <= len(data['slides']) or not isinstance(notes, str) or len(notes) > 4000:
        raise DeckError('deck.bad-slide')
    data['slides'][index - 1]['notes'] = notes
    save(data)


def reorder(project_id, order):
    data = load(project_id)
    ids = [s['id'] for s in data['slides']]
    if not isinstance(order, list) or sorted(order) != sorted(ids) or len(set(order)) != len(ids):
        raise DeckError('deck.bad-order')
    by_id = {s['id']: s for s in data['slides']}
    data['slides'] = [by_id[i] for i in order]
    save(data)


def delete_slide(project_id, index):
    """Removes the slide from the deck (its file stays on disk). A deck keeps at least one slide."""
    data = load(project_id)
    if not isinstance(index, int) or not 1 <= index <= len(data['slides']) or len(data['slides']) <= 1:
        raise DeckError('deck.bad-slide')
    data['slides'].pop(index - 1)
    save(data)


def slide_html(project_id, index):
    data = load(project_id)
    if not isinstance(index, int) or not 1 <= index <= len(data['slides']):
        raise DeckError('deck.bad-slide')
    record = data['slides'][index - 1]
    return record, (folder(project_id) / record['file']).read_text(encoding='utf-8')
