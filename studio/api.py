"""JSON API and file routes for the studio UI (registered on import by serve.make_server)."""
import json
import mimetypes
from pathlib import Path

from studio import assemble, deck, events, export, looks, media, runner
from studio.atomic import atomic_write
from studio.serve import ApiError, get, post

SERVED = {'.html': 'text/html; charset=utf-8', '.png': 'image/png', '.json': 'application/json; charset=utf-8'}


def _guard(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except deck.DeckError as error:
        raise ApiError(error.status, error.key) from None
    except runner.RunnerError as error:
        raise ApiError(error.status, error.key, error.details) from None
    except looks.LookError as error:
        raise ApiError(404, str(error)) from None


def _job(project_id):
    return _guard(runner.latest, project_id)


@post('/api/new-deck')
def new_deck(query, body):
    uploads = body.get('media') or []
    if not isinstance(uploads, list) or len(uploads) > media.MAX_FILES:
        raise ApiError(400, 'media.too-many')
    try:  # refuse the whole request before anything is created
        for item in uploads:
            media.validate(item.get('name'), item.get('data'))
    except (media.MediaError, AttributeError) as error:
        raise ApiError(getattr(error, 'status', 400), getattr(error, 'key', 'media.bad-data')) from None
    project_id = _guard(deck.create, body.get('title'), body.get('lang'), body.get('material'), body.get('choices'))
    for item in uploads:
        media.save(project_id, item['name'], item['data'], item.get('role'))
    job = _guard(runner.start, project_id, 'plan')
    return {'id': project_id, 'job': job['job']}


@get('/api/deck')
def get_deck(query):
    project_id = query.get('id')
    data = _guard(deck.load, project_id)
    return {'deck': data, 'job': _job(project_id)}


@get('/api/events')
def get_events(query):
    project_id = query.get('project')
    folder = _guard(deck.folder, project_id)
    try:
        after = int(query.get('after', 0))
    except ValueError:
        raise ApiError(400, 'bad-after') from None
    return {'events': events.read(folder, after), 'job': _job(project_id)}


@post('/api/direction')
def pick_direction(query, body):
    project_id, pick, note = body.get('project'), body.get('pick'), body.get('note', '')
    if pick not in ('a', 'b', 'c') or not isinstance(note, str) or len(note) > 500:
        raise ApiError(400, 'direction.bad-pick')
    folder = _guard(deck.folder, project_id)
    offered = [e for e in events.read(folder) if e['type'] == 'directions']
    if not offered:
        raise ApiError(409, 'direction.not-ready')
    job = _job(project_id)
    if job and job['state'] == 'running':
        raise ApiError(409, 'busy', {'job': job['job']})
    look = (offered[-1].get(pick) or {}).get('look')
    _guard(looks.card, look)
    atomic_write(folder / 'choice.json', json.dumps({'pick': pick, 'note': note.strip()}, ensure_ascii=False).encode('utf-8'))
    _guard(deck.set_look, project_id, look)
    return {'job': _guard(runner.start, project_id, 'build')['job']}


@post('/api/cancel')
def cancel(query, body):
    return _guard(runner.cancel, body.get('job')) or {}


@get('/api/looks')
def list_looks(query):
    return looks.list_looks()


@get('/deck-files/')
def deck_file(query, path):
    parts = path.split('/', 3)  # '', 'deck-files', id, rest
    if len(parts) != 4:
        raise ApiError(404, 'not-found')
    folder = _guard(deck.folder, parts[2]).resolve()
    target = (folder / parts[3]).resolve()
    out = folder / 'out'
    if not target.is_relative_to(out.resolve()) or target == out.resolve():
        raise ApiError(404, 'not-found')
    if target.suffix not in SERVED or not target.is_file():
        raise ApiError(404, 'not-found')
    return target.read_bytes(), SERVED[target.suffix]


@get('/present/')
def present(query, path):
    project_id = path.split('/')[2] if path.count('/') >= 2 else ''
    target = _guard(assemble.assemble, project_id)
    return target.read_bytes(), 'text/html; charset=utf-8'


ASSET_TYPES = {'.woff': 'font/woff', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.png': 'image/png'}


@get('/assets/')
def asset(query, path):
    from studio.paths import ROOT
    base = (ROOT / 'assets').resolve()
    target = (ROOT / path.lstrip('/')).resolve()
    if not target.is_relative_to(base) or target == base or target.suffix not in ASSET_TYPES or not target.is_file():
        raise ApiError(404, 'not-found')
    return target.read_bytes(), ASSET_TYPES[target.suffix]


@get('/vendor/gsap.min.js')
def gsap_js(query):
    return assemble.GSAP.read_bytes(), 'application/javascript; charset=utf-8'


EXPORT_TYPES = {'pdf': 'application/pdf',
                'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation'}


@get('/api/export')
def export_deck(query):
    from urllib.parse import quote
    fmt = query.get('format')
    if fmt not in EXPORT_TYPES:
        raise ApiError(400, 'export.bad-format')
    project_id = query.get('id')
    _guard(deck.folder, project_id)
    try:
        if fmt == 'pdf':
            target = export.export_pdf(project_id)
        else:
            from studio import pptx_export
            target = pptx_export.export_pptx(project_id)
    except Exception as error:  # noqa: BLE001 - reported to the UI as one key
        raise ApiError(500, 'export.failed', {'detail': str(error)[:200]}) from None
    disposition = f"attachment; filename=\"deck.{fmt}\"; filename*=UTF-8''{quote(target.name)}"
    return target.read_bytes(), EXPORT_TYPES[fmt], {'Content-Disposition': disposition}
