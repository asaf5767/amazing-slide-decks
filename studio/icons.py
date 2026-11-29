"""Icon library (Lucide subset, ISC): <i data-icon="name" class="..."></i> in a slide becomes an
inline <svg class="icon ..."> in the assembled deck. Unknown names become a visible marker the
checks report as `unknown_icon`."""
import functools
import json
import re

from studio.paths import ROOT

LIBRARY = ROOT / 'assets' / 'icons' / 'icons.json'
TAG = re.compile(r'<i\s+([^>]*?)data-icon="([a-z0-9-]+)"([^>]*)>\s*</i>', re.I)
CLASS = re.compile(r'class="([^"]*)"')
STYLE = re.compile(r'style="([^"]*)"')
DATA = re.compile(r'(data-(?:anim|delay|duration|step|key|layer)="[^"]*")')


@functools.lru_cache(maxsize=1)
def _library():
    return json.loads(LIBRARY.read_text(encoding='utf-8'))


def names():
    return sorted(_library())


def svg(name, extra_class='', attrs=''):
    inner = _library().get(name)
    if inner is None:
        return None
    cls = ('icon ' + extra_class).strip()
    return (f'<svg class="{cls}" {attrs}viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{inner}</svg>')


def expand(html):
    def swap(match):
        rest = match.group(1) + ' ' + match.group(3)
        cls = CLASS.search(rest)
        style = STYLE.search(rest)
        keep = ' '.join(DATA.findall(rest))
        attrs = (f'style="{style.group(1)}" ' if style else '') + (keep + ' ' if keep else '')
        found = svg(match.group(2), cls.group(1) if cls else '', attrs)
        return found if found else f'<span class="icon-missing" data-missing="{match.group(2)}"></span>'
    return TAG.sub(swap, html)
