"""Join a deck's slide fragments into one self-contained HTML file.

    python -m studio.assemble <project id>

Output: projects/<id>/out/deck.html with the stage CSS, the look CSS (fonts and images inlined
as data URIs), GSAP and the runtime inlined -- nothing is fetched when presenting, so the file
works offline. Slides lose any <script> and any http(s) reference. In right-to-left decks every
Latin/number run inside text is wrapped in <bdi> so "32%", "Q3" or "Penn State" keep their
order inside Hebrew sentences."""
import base64
import html as htmllib
import json
import mimetypes
import re
import sys
from pathlib import Path

from studio import deck, icons, paths, visuals
from studio.paths import ROOT
from studio.atomic import atomic_write

RUNTIME = ROOT / 'deck-runtime'
GSAP = ROOT / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js'
GSAP_PLUGINS = [ROOT / 'node_modules' / 'gsap' / 'dist' / f'{name}.min.js' for name in ('Flip', 'DrawSVGPlugin', 'MotionPathPlugin')]
LOOKS = ROOT / 'looks'
DATA_TYPES = {'.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
              '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml',
              '.webp': 'image/webp', '.gif': 'image/gif'}
EXTERNAL = re.compile(r'''(\s(?:src|href|srcset|poster)\s*=\s*)(["'])\s*(?:https?:)?//[^"']*\2''', re.I)
EXTERNAL_URL = re.compile(r'''url\(\s*(["']?)\s*(?:https?:)?//[^)]*\)''', re.I)
SCRIPT = re.compile(r'<script\b[^>]*>.*?</script\s*>', re.I | re.S)
TAG = re.compile(r'(<[^>]+>)')
LTR_RUN = re.compile(r'(?<![&#\w])[A-Za-z0-9][A-Za-z0-9%$€₪.,:/+\'\- ]*[A-Za-z0-9%$€₪]|(?<![&#\w])[A-Za-z0-9]')


class AssembleError(Exception):
    pass


def _data_uri(path):
    mime = DATA_TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def inline_urls(css, base):
    """Replace url(relative) with data URIs; drop external url(...)."""
    css = EXTERNAL_URL.sub('none', css)

    def swap(match):
        target = match.group(2).strip()
        if target.startswith('data:') or target.startswith('#'):
            return match.group(0)
        path = (base / target).resolve()
        allowed = (ROOT.resolve(), paths.data().resolve())
        if not any(str(path).startswith(str(root)) for root in allowed) or not path.is_file():
            return 'none'
        return f'url({_data_uri(path)})'
    return re.sub(r'''url\(\s*(["']?)([^"')]+)\1\s*\)''', swap, css)


def isolate_ltr(fragment):
    """Wrap LTR runs in text nodes with <bdi> (skips tags, style/script content, existing bdi)."""
    out, skip, bdi = [], 0, 0
    for part in TAG.split(fragment):
        if part.startswith('<'):
            name = re.match(r'</?\s*([a-zA-Z0-9-]+)', part)
            name = name.group(1).lower() if name else ''
            closing = part.startswith('</')
            if name in ('style', 'script', 'svg', 'code', 'pre'):
                skip += -1 if closing else (0 if part.endswith('/>') else 1)
            if name == 'bdi':
                bdi += -1 if closing else 1
            out.append(part)
        elif skip > 0 or bdi > 0 or not part.strip():
            out.append(part)
        else:
            out.append(LTR_RUN.sub(lambda m: f'<bdi>{m.group(0)}</bdi>', part))
    return ''.join(out)


MEDIA_REF = re.compile(r'''(src=["']|url\(\s*["']?)(media/[^"')\s]+)''')


def inline_media(fragment, project_dir):
    """src="media/x.png" / url(media/x.png) -> data URIs from the deck's media folder."""
    if project_dir is None:
        return fragment
    base = (Path(project_dir) / 'media').resolve()

    def swap(match):
        path = (Path(project_dir) / match.group(2)).resolve()
        if not path.is_relative_to(base) or not path.is_file():
            return match.group(1) + 'data:,'
        return match.group(1) + _data_uri(path)
    return MEDIA_REF.sub(swap, fragment)


def clean_slide(fragment, rtl, project_dir=None):
    fragment = SCRIPT.sub('', fragment)
    fragment = inline_media(fragment, project_dir)
    fragment = visuals.expand(fragment, rtl)
    fragment = icons.expand(fragment)
    fragment = EXTERNAL.sub(lambda m: f'{m.group(1)}{m.group(2)}{m.group(2)}', fragment)
    fragment = EXTERNAL_URL.sub('none', fragment)
    return isolate_ltr(fragment) if rtl else fragment


def look_css(slug, looks_dir=None):
    folder = Path(looks_dir or LOOKS)
    css_file = folder / (slug or '_base') / 'look.css'
    if not css_file.is_file():
        css_file = folder / '_base' / 'look.css'
        if not css_file.is_file():
            return ''
    return inline_urls(css_file.read_text(encoding='utf-8'), css_file.parent)


def _js(path):
    return path.read_text(encoding='utf-8').replace('</script', '<\\/script')


def render(data, project_dir, looks_dir=None, slide_files=None):
    rtl = data['dir'] == 'rtl'
    files = slide_files or [project_dir / s['file'] for s in data['slides']]
    media_dir = project_dir
    try:
        media_dir = deck.folder(data['id'])
    except deck.DeckError:
        pass
    slides = '\n'.join(clean_slide(f.read_text(encoding='utf-8'), rtl, media_dir) for f in files)
    gsap = '\n'.join(_js(f) for f in [GSAP, *GSAP_PLUGINS] if f.is_file())
    notes = json.dumps([s.get('notes', '') for s in data.get('slides', [])] if slide_files is None else [], ensure_ascii=False)
    notes = notes.replace('<', '\\u003c')
    return (f'<!doctype html>\n<html lang="{data["lang"]}" dir="{data["dir"]}">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{htmllib.escape(data["title"])}</title>\n'
            f'<style>{(RUNTIME / "stage.css").read_text(encoding="utf-8")}\n{(RUNTIME / "layout.css").read_text(encoding="utf-8")}</style>\n'
            f'<style>{look_css(data.get("look"), looks_dir)}</style>\n</head>\n'
            f'<body data-deck="{htmllib.escape(data["id"])}">\n<div class="deck-viewport"><div class="deck-stage">\n'
            f'{slides}\n</div></div>\n<div class="deck-progress"></div>\n'
            f'<script type="application/json" id="deck-notes">{notes}</script>\n'
            f'<script>{gsap}</script>\n<script>{_js(RUNTIME / "runtime.js")}</script>\n</body>\n</html>\n')


def assemble(project_id, looks_dir=None):
    data = deck.load(project_id)
    project_dir = deck.folder(project_id)
    out = project_dir / 'out'
    out.mkdir(exist_ok=True)
    target = out / 'deck.html'
    atomic_write(target, render(data, project_dir, looks_dir).encode('utf-8'))
    return target


def assemble_files(data, files, target, looks_dir=None):
    """Assemble arbitrary slide files (direction previews, look samples) with deck settings."""
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(target, render(data, target.parent, looks_dir, [Path(f) for f in files]).encode('utf-8'))
    return target


if __name__ == '__main__':
    print(assemble(sys.argv[1]))
