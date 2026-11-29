"""Deterministic slide checks: render each slide in a real browser and flag what a designer
would reject before anyone sees it.

Issue: {"slide": 1-based, "kind": overflow|collision|min_font|contrast|banned_font|banned_text|
missing_glyphs, "detail": short text}. Thresholds (at 1920x1080): min font 24px; contrast 4.5:1
(3:1 from 48px); anything outside the stage is overflow; elements under [data-layer="bg"] are
decorative and skip overflow/size/contrast/collision checks.

    python -m studio.checks <project id> [slide number]"""
import base64
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from studio import assemble, deck, tools
from studio.paths import ROOT

RENDER = ROOT / 'scripts' / 'render_slides.mjs'
HEBREW = range(0x05D0, 0x05EB)
GENERIC = {'serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui'}
FACE = re.compile(r'@font-face\s*\{([^}]*)\}', re.S)


class CheckError(Exception):
    pass


def _faces(html):
    """family (lowercase) -> list of font bytes declared in the document's @font-face rules."""
    from fontTools.ttLib import TTFont  # noqa: F401  (imported lazily: only needed here)
    faces = {}
    for body in FACE.findall(html):
        family = re.search(r'font-family\s*:\s*["\']?([^;"\']+)', body)
        data = re.search(r'url\(\s*["\']?data:[^;]+;base64,([A-Za-z0-9+/=]+)', body)
        if family and data:
            faces.setdefault(family.group(1).strip().lower(), []).append(base64.b64decode(data.group(1)))
    return faces


def _covers_hebrew(font_bytes):
    from fontTools.ttLib import TTFont
    try:
        cmap = TTFont(io.BytesIO(font_bytes)).getBestCmap() or {}
    except Exception:
        return False
    return all(code in cmap for code in HEBREW)


def _glyph_issues(html, slides):
    """Hebrew text is fine when some embedded family in its font stack (before any generic
    family) has Hebrew letters -- the browser falls back glyph by glyph along the stack."""
    faces = _faces(html)
    issues = []
    for slide in slides:
        for stack in slide.get('hebrewFamilies', []):
            names = [n.strip().strip('"\'') for n in stack.split(',') if n.strip()]
            covered = False
            for name in names:
                key = name.lower()
                if key in GENERIC:
                    break
                if key in faces and any(_covers_hebrew(f) for f in faces[key]):
                    covered = True
                    break
            if not covered:
                issues.append({'slide': slide['i'], 'kind': 'missing_glyphs',
                               'detail': f'no font in "{names[0] if names else stack}" stack has Hebrew letters'})
    return issues


def check_html(deck_html, slide_index=None, png_dir=None):
    deck_html = Path(deck_html)
    try:
        node = tools.resolve('node')
    except tools.ToolMissing:
        raise CheckError('node.missing') from None
    argv = [node, str(RENDER), str(deck_html), str(png_dir) if png_dir else '-'] + ([str(slide_index)] if slide_index else [])
    done = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', cwd=ROOT, timeout=600)
    if done.returncode != 0:
        raise CheckError(done.stderr.strip()[-300:] or 'render.failed')
    slides = json.loads(done.stdout)['slides']
    issues = [{'slide': s['i'], **issue} for s in slides for issue in s['issues']]
    return issues + _glyph_issues(deck_html.read_text(encoding='utf-8'), slides)


def check(project_id, slide_index=None):
    target = assemble.assemble(project_id)
    return check_html(target, slide_index, png_dir=deck.folder(project_id) / 'out' / 'png')


def check_fragments(fragments, lang='he', look='_base', extra_css='', png_dir=None):
    """Check loose slide files (fixtures, look samples, direction previews)."""
    data = {'id': 'check', 'title': 'check', 'lang': lang, 'dir': 'rtl' if lang == 'he' else 'ltr', 'look': look}
    folder = Path(tempfile.mkdtemp(prefix='deck-check-'))
    html = assemble.render(data, folder, slide_files=[Path(f) for f in fragments])
    if extra_css:
        html = html.replace('</head>', f'<style>{assemble.inline_urls(extra_css, folder)}</style>\n</head>', 1)
    target = folder / 'deck.html'
    target.write_text(html, encoding='utf-8')
    return check_html(target, png_dir=png_dir)


if __name__ == '__main__':
    found = check(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
    print(json.dumps(found, ensure_ascii=False, indent=1))
