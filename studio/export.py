"""Exports: PDF (and PowerPoint, see pptx_export.py). Files land in projects/<id>/out/."""
import re
import subprocess

from studio import assemble, deck, tools
from studio.paths import ROOT


class ExportError(Exception):
    pass


def safe_title(title):
    clean = re.sub(r'[\\/:*?"<>|\n\r\t]+', ' ', title).strip()[:80]
    return clean or 'deck'


def export_pdf(project_id):
    data = deck.load(project_id)
    source = assemble.assemble(project_id)
    target = source.parent / f'{safe_title(data["title"])}.pdf'
    try:
        node = tools.resolve('node')
    except tools.ToolMissing:
        raise ExportError('node.missing') from None
    done = subprocess.run([node, str(ROOT / 'scripts' / 'export_pdf.mjs'), str(source), str(target)],
                          capture_output=True, text=True, encoding='utf-8', cwd=ROOT, timeout=600)
    if done.returncode != 0 or not target.is_file():
        raise ExportError(done.stderr.strip()[-300:] or 'export.failed')
    return target
