"""The look library: looks/<slug>/{card.json, look.css, sample.html}. `_base` is the default
look and is not offered to users."""
import json
import re

from studio.paths import ROOT

LOOKS = ROOT / 'looks'
SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{1,40}$')
FACE = re.compile(r'@font-face\s*\{([^}]*)\}', re.S)


class LookError(Exception):
    pass


def list_looks():
    found = []
    for folder in sorted(LOOKS.iterdir()):
        if SLUG.fullmatch(folder.name) and (folder / 'card.json').is_file():
            found.append(json.loads((folder / 'card.json').read_text(encoding='utf-8')))
    return found


def card(slug):
    if not isinstance(slug, str) or not SLUG.fullmatch(slug) or not (LOOKS / slug / 'card.json').is_file():
        raise LookError('look.unknown')
    return json.loads((LOOKS / slug / 'card.json').read_text(encoding='utf-8'))


def look_css(slug):
    card(slug)
    return (LOOKS / slug / 'look.css').read_text(encoding='utf-8')


def font_files(slug, family):
    """Font files a look's @font-face rules declare for `family`."""
    folder = LOOKS / slug
    files = []
    for body in FACE.findall((folder / 'look.css').read_text(encoding='utf-8')):
        name = re.search(r'font-family\s*:\s*["\']?([^;"\']+)', body)
        if name and name.group(1).strip().lower() == family.lower():
            for url in re.findall(r'url\(\s*["\']?([^"\')]+)', body):
                path = (folder / url).resolve()
                if path.is_file():
                    files.append(path)
    return files


def index():
    """A compact index for the build-deck skill (what to pick from without reading every file)."""
    return [{k: c[k] for k in ('slug', 'name_en', 'mood', 'tone', 'best_for', 'avoid_for', 'formality', 'density', 'scheme')}
            for c in list_looks()]
