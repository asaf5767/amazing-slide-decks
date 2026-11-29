"""The user's own images (photos, logo, screenshots): projects/<id>/media/<name>.

Uploaded as base64 inside JSON (local server only). Limits: 8 MB per file, 16 files per deck,
png/jpg/webp/gif/svg whose bytes really are that format. Slides reference them as
src="media/<name>"; the assembler inlines them so the exported deck stays one file."""
import base64
import binascii
import re

from studio import deck
from studio.atomic import atomic_write

MAX_BYTES = 8 * 1024 * 1024
MAX_FILES = 16
TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
         '.gif': 'image/gif', '.svg': 'image/svg+xml'}


class MediaError(Exception):
    def __init__(self, key, status=400):
        super().__init__(key)
        self.key, self.status = key, status


def _sniff(ext, data):
    if ext == '.png':
        return data.startswith(b'\x89PNG\r\n\x1a\n')
    if ext in ('.jpg', '.jpeg'):
        return data.startswith(b'\xff\xd8\xff')
    if ext == '.webp':
        return data[:4] == b'RIFF' and data[8:12] == b'WEBP'
    if ext == '.gif':
        return data[:6] in (b'GIF87a', b'GIF89a')
    if ext == '.svg':
        head = data[:2048].decode('utf-8', 'ignore').lower()
        return '<svg' in head
    return False


def safe_name(name):
    if not isinstance(name, str):
        raise MediaError('media.bad-name')
    base = re.split(r'[\\/]', name)[-1].strip().lower()
    stem, dot, ext = base.rpartition('.')
    if not dot or f'.{ext}' not in TYPES:
        raise MediaError('media.bad-type')
    stem = re.sub(r'[^a-z0-9֐-׿]+', '-', stem).strip('-')[:60] or 'image'
    return f'{stem}.{ext}'


def validate(name, data_b64):
    """(safe name, bytes) or MediaError. Size is checked before decoding."""
    clean = safe_name(name)
    if not isinstance(data_b64, str):
        raise MediaError('media.bad-data')
    if ',' in data_b64[:100] and data_b64.startswith('data:'):
        data_b64 = data_b64.split(',', 1)[1]
    if len(data_b64) * 3 // 4 > MAX_BYTES + 3:
        raise MediaError('media.too-big', 413)
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except (binascii.Error, ValueError):
        raise MediaError('media.bad-data') from None
    if len(raw) > MAX_BYTES:
        raise MediaError('media.too-big', 413)
    if not _sniff('.' + clean.rsplit('.', 1)[1], raw):
        raise MediaError('media.not-an-image')
    return clean, raw


def save(project_id, name, data_b64, role=None):
    folder = deck.folder(project_id) / 'media'
    folder.mkdir(exist_ok=True)
    clean, raw = validate(name, data_b64)
    if role == 'logo':
        clean = 'logo.' + clean.rsplit('.', 1)[1]
    existing = [p for p in folder.iterdir() if p.is_file()]
    if len(existing) >= MAX_FILES and not (folder / clean).exists():
        raise MediaError('media.too-many')
    atomic_write(folder / clean, raw)
    return {'name': clean, 'bytes': len(raw)}


def list_media(project_id):
    folder = deck.folder(project_id) / 'media'
    if not folder.is_dir():
        return []
    return [{'name': p.name, 'bytes': p.stat().st_size} for p in sorted(folder.iterdir())
            if p.is_file() and p.suffix.lower() in TYPES]
