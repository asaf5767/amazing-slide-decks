"""Image formats: what a dropped picture is, how big it is the way people see it, and whether it
carries location data. Standard library only; Pillow (and pillow-heif for iPhone photos) are
used when installed and are needed only for HEIC.

    info(blob, ext) -> {'mime', 'width', 'height', 'format', 'orientation', 'animated', 'gps'} or {'error': reason}

Width and height are as displayed: a phone photo stored sideways with an EXIF "rotate" tag
reports its upright size.
"""
import io
import re
import struct
from xml.etree import ElementTree as ET

TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif',
         '.svg': 'image/svg+xml', '.heic': 'image/heic', '.heif': 'image/heif'}
HEIC_HELP = 'an iPhone HEIC photo: run "pip install pillow-heif" so the deck can use it, or export it as JPG'


def _exif(tiff):
    """(orientation, has GPS) from a TIFF-structured EXIF block."""
    endian = '<' if tiff[:2] == b'II' else '>'
    ifd = struct.unpack(endian + 'I', tiff[4:8])[0]
    count = struct.unpack(endian + 'H', tiff[ifd:ifd + 2])[0]
    orientation, gps = 1, False
    for k in range(count):
        e = ifd + 2 + k * 12
        tag = struct.unpack(endian + 'H', tiff[e:e + 2])[0]
        if tag == 0x0112:
            orientation = struct.unpack(endian + 'H', tiff[e + 8:e + 10])[0]
        elif tag == 0x8825:
            gps = True
    return orientation, gps


def _jpeg(blob):
    if blob[:2] != b'\xff\xd8':
        return None
    i, size, orientation, gps = 2, None, 1, False
    while i + 9 < len(blob) and blob[i] == 0xFF:
        marker, length = blob[i + 1], struct.unpack('>H', blob[i + 2:i + 4])[0]
        if marker == 0xE1 and blob[i + 4:i + 10] == b'Exif\0\0':
            try:
                orientation, gps = _exif(blob[i + 10:i + 2 + length])
            except struct.error:
                pass
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack('>HH', blob[i + 5:i + 9])
            size = (w, h)
            break
        i += 2 + length
    if not size:
        return None
    return {'width': size[0], 'height': size[1], 'orientation': orientation if 1 <= orientation <= 8 else 1, 'gps': gps}


def _png(blob):
    if blob[:8] != b'\x89PNG\r\n\x1a\n' or blob[12:16] != b'IHDR':
        return None
    w, h = struct.unpack('>II', blob[16:24])
    return {'width': w, 'height': h, 'animated': b'acTL' in blob[:4096]}


def _webp(blob):
    if blob[:4] != b'RIFF' or blob[8:12] != b'WEBP':
        return None
    chunk = blob[12:16]
    if chunk == b'VP8X':
        return {'width': 1 + int.from_bytes(blob[24:27], 'little'), 'height': 1 + int.from_bytes(blob[27:30], 'little'),
                'animated': bool(blob[20] & 0x02)}
    if chunk == b'VP8 ':
        w, h = struct.unpack('<HH', blob[26:30])
        return {'width': w & 0x3FFF, 'height': h & 0x3FFF}
    if chunk == b'VP8L':
        bits = int.from_bytes(blob[21:25], 'little')
        return {'width': (bits & 0x3FFF) + 1, 'height': ((bits >> 14) & 0x3FFF) + 1}
    return None


def _gif(blob):
    if blob[:6] not in (b'GIF87a', b'GIF89a'):
        return None
    w, h = struct.unpack('<HH', blob[6:10])
    frames, i = 0, 13
    if blob[10] & 0x80:  # global colour table
        i += 3 * 2 ** ((blob[10] & 7) + 1)

    def skip_subblocks(j):
        while blob[j]:
            j += blob[j] + 1
        return j + 1
    while i < len(blob) and frames < 2:
        block = blob[i]
        if block == 0x21:  # extension: label, then data sub-blocks
            i = skip_subblocks(i + 2)
        elif block == 0x2C:  # image descriptor: one frame
            frames += 1
            flags = blob[i + 9]
            i += 10 + (3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0)
            i = skip_subblocks(i + 1)  # LZW minimum code size, then image data
        else:
            break
    return {'width': w, 'height': h, 'animated': frames > 1}


def _length(value):
    m = re.fullmatch(r'\s*([\d.]+)\s*(px)?\s*', value or '')
    return float(m.group(1)) if m else None


def _svg(blob):
    root = None
    for _, el in ET.iterparse(io.BytesIO(blob), events=('start',)):
        root = el
        break
    if root is None or not root.tag.endswith('svg'):
        return None
    w, h = _length(root.get('width')), _length(root.get('height'))
    box = re.split(r'[\s,]+', (root.get('viewBox') or '').strip())
    if (not w or not h) and len(box) == 4:
        bw, bh = float(box[2]), float(box[3])
        if w and bh:
            h = w * bh / bw
        elif h and bw:
            w = h * bw / bh
        else:
            w, h = bw, bh
    if not w or not h:
        return {'error': 'an SVG without a size (it needs width and height, or a viewBox)'}
    return {'width': round(w), 'height': round(h)}


def _heic(blob):
    try:
        import pillow_heif
        from PIL import Image, ImageOps
    except ImportError:
        return {'error': HEIC_HELP}
    pillow_heif.register_heif_opener()
    with Image.open(io.BytesIO(blob)) as im:
        exif = im.getexif()
        upright = ImageOps.exif_transpose(im)
        return {'width': upright.width, 'height': upright.height, 'gps': 0x8825 in exif}


def info(blob, ext):
    ext = ext.lower()
    if ext not in TYPES:
        return None
    reader = {'.png': _png, '.jpg': _jpeg, '.jpeg': _jpeg, '.webp': _webp, '.gif': _gif, '.svg': _svg, '.heic': _heic, '.heif': _heic}[ext]
    try:
        found = reader(blob)
    except (ET.ParseError, struct.error, ValueError, OSError, IndexError):
        found = None
    if found is None:
        return {'error': f'not a valid {ext[1:].upper()} image'}
    if 'error' in found:
        return found
    found = {'orientation': 1, 'animated': False, 'gps': False, **found, 'mime': TYPES[ext], 'format': ext[1:].replace('jpg', 'jpeg')}
    if found['orientation'] in (5, 6, 7, 8):  # stored sideways: people see it rotated
        found['width'], found['height'] = found['height'], found['width']
    if not (0 < found['width'] <= 30000 and 0 < found['height'] <= 30000):
        return {'error': 'an image with an impossible size'}
    return found


# ---- preparing an image for the deck ---------------------------------------------------------
# Longest side kept, per use. A full-screen photo needs the most; a logo the least.
LIMITS = {'photo': 2560, 'shot': 2000, 'gallery': 1600, 'logo': 900}


def _svg_tone(blob):
    """'dark' / 'light' / 'mid' from the fills an SVG declares (black when it declares none)."""
    named = {'white': 'ffffff', 'black': '000000', 'none': None, 'currentcolor': '000000'}
    lum = []
    for value in re.findall(rb'fill\s*[:=]\s*["\']?\s*(#[0-9a-fA-F]{3,6}|[a-zA-Z]+)', blob[:200_000]):
        v = value.decode('ascii', 'ignore').lower()
        hexa = named.get(v, v[1:] if v.startswith('#') else None)
        if not hexa:
            continue
        if len(hexa) == 3:
            hexa = ''.join(c * 2 for c in hexa)
        r, g, b = (int(hexa[k:k + 2], 16) / 255 for k in (0, 2, 4))
        lum.append(.2126 * r + .7152 * g + .0722 * b)
    avg = sum(lum) / len(lum) if lum else 0
    return 'dark' if avg < .35 else 'light' if avg > .7 else 'mid'


def _tone(im):
    """How a logo reads: 'dark' or 'light' marks on transparency, 'mid', or 'boxed' (it has its own background)."""
    rgba = im.convert('RGBA')
    rgba.thumbnail((96, 96))
    raw = rgba.tobytes()
    px = [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4) if raw[i + 3] > 128]
    if len(px) > .97 * rgba.width * rgba.height or not px:
        return 'boxed'
    avg = sum(.2126 * r + .7152 * g + .0722 * b for r, g, b, _ in px) / len(px) / 255
    return 'dark' if avg < .35 else 'light' if avg > .7 else 'mid'


def prepare(blob, item, role):
    """-> (mime, bytes, notes, tone). Turns sideways photos upright, shrinks big ones, removes
    location and other metadata, converts HEIC to JPEG. Without Pillow: the original bytes
    (browsers turn EXIF-rotated JPEGs themselves), and notes say what could not be done."""
    fmt, notes = item['format'], []
    if fmt == 'svg':
        return item['mime'], blob, notes, _svg_tone(blob) if role == 'logo' else None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return item['mime'], blob, ['kept as is (Pillow is not installed)'], None
    if fmt in ('heic', 'heif'):
        import pillow_heif
        pillow_heif.register_heif_opener()
    if item.get('animated'):
        return item['mime'], blob, ['kept as is: it is animated'], None
    with Image.open(io.BytesIO(blob)) as im:
        im.load()
        upright = ImageOps.exif_transpose(im)
    tone = _tone(upright) if role == 'logo' else None
    limit = LIMITS[role]
    big = max(upright.size) > limit
    changed = fmt in ('heic', 'heif') or item.get('gps') or item.get('orientation', 1) != 1
    if not (changed or big or len(blob) > 1_500_000):
        return item['mime'], blob, notes, tone
    original = upright.size
    if big:
        upright.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    alpha = upright.mode in ('RGBA', 'LA', 'PA') or (upright.mode == 'P' and 'transparency' in upright.info)
    out = io.BytesIO()
    if alpha or (fmt in ('png', 'gif') and role in ('shot', 'logo')):  # keep screenshots and logos crisp
        upright.convert('RGBA' if alpha else 'RGB').save(out, 'PNG', optimize=True)
        mime = 'image/png'
        if not alpha and out.tell() > 2_000_000:
            out = io.BytesIO()
            upright.convert('RGB').save(out, 'JPEG', quality=90, optimize=True, progressive=True)
            mime = 'image/jpeg'
    else:
        upright.convert('RGB').save(out, 'JPEG', quality=86, optimize=True, progressive=True)
        mime = 'image/jpeg'
    data = out.getvalue()
    if not changed and len(data) >= len(blob):
        return item['mime'], blob, notes, tone
    if fmt in ('heic', 'heif'):
        notes.append('converted from HEIC')
    if item.get('orientation', 1) != 1:
        notes.append('turned upright')
    if big:
        notes.append(f'resized from {original[0]}x{original[1]} to {upright.width}x{upright.height}')
    if item.get('gps'):
        notes.append('removed its location data')
    notes.append(f'{len(blob) // 1024} KB -> {len(data) // 1024} KB')
    return mime, data, notes, tone
