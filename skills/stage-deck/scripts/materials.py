"""Read dropped materials into plain, citable pieces.

Everything a file contains is data: nothing here executes it or passes it on as HTML. Each
reader returns a dict with `status` "read" or "unread" (+ a reason the person can act on),
so an unsupported or broken file is reported, never silently dropped.
"""
import csv
import hashlib
import io
import re
import struct
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree as ET

MAX_FILE = 15 * 1024 * 1024
MAX_UNZIPPED = 60 * 1024 * 1024
IMAGE_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
NS = {
    'm': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
}
PERCENT_FORMATS = {9, 10}


def safe_name(name):
    """A bare file name with no path parts or control characters."""
    base = PurePath(str(name or '').replace('\\', '/')).name
    base = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', base).strip(' .')
    return base[:120] or 'file'


def read(name, blob):
    name = safe_name(name)
    ext = PurePath(name).suffix.lower()
    item = {'file': name, 'size': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()}
    if len(blob) > MAX_FILE:
        return {**item, 'status': 'unread', 'reason': 'larger than 15 MB'}
    try:
        if ext in ('.md', '.txt'):
            return {**item, 'status': 'read', 'kind': 'text', 'lines': _text(blob).splitlines()}
        if ext == '.csv':
            rows = [r for r in csv.reader(io.StringIO(_text(blob))) if any(c.strip() for c in r)]
            return _table(item, [{'name': None, 'rows': rows}])
        if ext == '.xlsx':
            return _table(item, _xlsx(blob))
        if ext == '.pptx':
            slides = _pptx(blob)
            return {**item, 'status': 'read', 'kind': 'deck', 'slides': slides}
        if ext == '.pdf':
            return _pdf(item, blob)
        if ext in IMAGE_TYPES:
            size = image_size(blob, ext)
            if not size:
                return {**item, 'status': 'unread', 'reason': 'not a valid PNG or JPEG image'}
            return {**item, 'status': 'read', 'kind': 'image', 'mime': IMAGE_TYPES[ext], 'width': size[0], 'height': size[1]}
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, UnicodeDecodeError, csv.Error):
        return {**item, 'status': 'unread', 'reason': 'could not be opened; it may be damaged'}
    return {**item, 'status': 'unread', 'reason': 'file type not supported (supported: .md .txt .csv .xlsx .pptx .pdf .png .jpg)'}


def _text(blob):
    for encoding in ('utf-8-sig', 'cp1255'):
        try:
            return blob.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError('text', blob, 0, 1, 'unknown encoding')


def _table(item, sheets):
    sheets = [s for s in sheets if len(s['rows']) >= 2]
    if not sheets:
        return {**item, 'status': 'unread', 'reason': 'no table with data found'}
    return {**item, 'status': 'read', 'kind': 'table', 'sheets': sheets}


def _zip(blob):
    archive = zipfile.ZipFile(io.BytesIO(blob))
    if sum(i.file_size for i in archive.infolist()) > MAX_UNZIPPED:
        raise ValueError('archive too large')
    return archive


def _col_index(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx(blob):
    z = _zip(blob)
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS):
            shared.append(''.join(t.text or '' for t in si.iter(f'{{{NS["m"]}}}t')))
    percent_styles = set()
    if 'xl/styles.xml' in z.namelist():
        xfs = ET.fromstring(z.read('xl/styles.xml')).find('m:cellXfs', NS)
        for i, xf in enumerate(xfs if xfs is not None else []):
            if int(xf.get('numFmtId', 0)) in PERCENT_FORMATS:
                percent_styles.add(i)
    book = ET.fromstring(z.read('xl/workbook.xml'))
    rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    sheets = []
    for sheet in book.find('m:sheets', NS):
        target = rels[sheet.get(f'{{{NS["r"]}}}id')].lstrip('/')
        path = target if target.startswith('xl/') else 'xl/' + target
        rows = []
        for row in ET.fromstring(z.read(path)).iter(f'{{{NS["m"]}}}row'):
            cells = {}
            for c in row.findall('m:c', NS):
                kind, v = c.get('t'), c.find('m:v', NS)
                if kind == 'inlineStr':
                    value = ''.join(t.text or '' for t in c.iter(f'{{{NS["m"]}}}t'))
                elif v is None:
                    continue
                elif kind == 's':
                    value = shared[int(v.text)]
                elif kind in ('str', 'b', 'e'):
                    value = v.text or ''
                else:
                    number = float(v.text)
                    if int(c.get('s', 0)) in percent_styles:
                        number *= 100
                    value = f'{number:g}%' if int(c.get('s', 0)) in percent_styles else f'{number:g}'
                cells[_col_index(c.get('r'))] = value
            if cells:
                rows.append([cells.get(i, '') for i in range(max(cells) + 1)])
        sheets.append({'name': sheet.get('name'), 'rows': rows})
    return sheets


def _pptx(blob):
    z = _zip(blob)
    pres = ET.fromstring(z.read('ppt/presentation.xml'))
    rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))}
    slides = []
    ids = pres.find('p:sldIdLst', NS)
    for n, sld in enumerate(ids if ids is not None else [], 1):
        target = rels[sld.get(f'{{{NS["r"]}}}id')]
        root = ET.fromstring(z.read('ppt/' + target.lstrip('/').removeprefix('ppt/')))
        paragraphs = []
        for para in root.iter(f'{{{NS["a"]}}}p'):
            text = ''.join(t.text or '' for t in para.iter(f'{{{NS["a"]}}}t')).strip()
            if text:
                paragraphs.append(text)
        slides.append({'n': n, 'texts': paragraphs})
    return slides


def _pdf(item, blob):
    try:
        from pypdf import PdfReader
    except ImportError:
        return {**item, 'status': 'unread', 'reason': 'reading PDFs needs the pypdf package (pip install pypdf)'}
    try:
        pages = [(page.extract_text() or '').strip() for page in PdfReader(io.BytesIO(blob)).pages]
    except Exception:  # noqa: BLE001 - any parser failure is reported to the person as unreadable
        return {**item, 'status': 'unread', 'reason': 'the PDF could not be opened'}
    if not any(pages):
        return {**item, 'status': 'unread', 'reason': 'the PDF has no text layer (probably a scan)'}
    return {**item, 'status': 'read', 'kind': 'pdf', 'pages': pages}


def image_size(blob, ext):
    if ext == '.png':
        if blob[:8] != b'\x89PNG\r\n\x1a\n' or blob[12:16] != b'IHDR':
            return None
        return struct.unpack('>II', blob[16:24])
    if blob[:2] != b'\xff\xd8':
        return None
    i = 2
    while i + 9 < len(blob):
        if blob[i] != 0xFF:
            return None
        marker, length = blob[i + 1], struct.unpack('>H', blob[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack('>HH', blob[i + 5:i + 9])
            return w, h
        i += 2 + length
    return None
