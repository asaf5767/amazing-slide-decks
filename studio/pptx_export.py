"""Editable PowerPoint: each slide = a full-bleed background picture (shapes, icons, charts and
colour blocks as rendered) + native text boxes for every text block, placed where the browser
put them. Hebrew paragraphs are right-to-left (rtl="1"), Hebrew runs carry lang="he-IL" and the
font as the complex-script typeface (a:cs), so PowerPoint shapes and orders them correctly.
Speaker notes go to the notes pages. Animations stay in the HTML deck."""
import json
import subprocess
from pathlib import Path

from lxml import etree

from studio import assemble, deck, tools
from studio.export import ExportError, safe_title
from studio.paths import ROOT

EMU_PER_PX = 12192000 // 1920  # 13.333 in wide = 1920 px
PT_PER_PX = 0.5
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'


def _hebrew(text):
    return any('֐' <= ch <= '׿' for ch in text)


def _set_cs(run, family, hebrew):
    rpr = run._r.get_or_add_rPr()
    if hebrew:
        rpr.set('lang', 'he-IL')
        rpr.set('altLang', 'en-US')
    latin = rpr.find(f'{{{A}}}latin')
    cs = rpr.find(f'{{{A}}}cs')
    if cs is None:
        cs = etree.SubElement(rpr, f'{{{A}}}cs')
        anchor = rpr.find(f'{{{A}}}ea')
        if anchor is None:
            anchor = latin
        if anchor is not None:
            anchor.addnext(cs)
    cs.set('typeface', family)


def _align(css_align, rtl):
    from pptx.enum.text import PP_ALIGN
    start, end = (PP_ALIGN.RIGHT, PP_ALIGN.LEFT) if rtl else (PP_ALIGN.LEFT, PP_ALIGN.RIGHT)
    return {'center': PP_ALIGN.CENTER, 'justify': PP_ALIGN.JUSTIFY, 'left': PP_ALIGN.LEFT, 'right': PP_ALIGN.RIGHT,
            'end': end, '-webkit-right': PP_ALIGN.RIGHT, '-webkit-left': PP_ALIGN.LEFT}.get(css_align, start)


def _paragraphs(runs):
    paras, current = [], []
    for run in runs:
        if run.get('br'):
            paras.append(current)
            current = []
        else:
            current.append(run)
    paras.append(current)
    return [p for p in paras if any(r['text'].strip() for r in p)] or [[]]


def _measure(deck_html, out_dir):
    try:
        node = tools.resolve('node')
    except tools.ToolMissing:
        raise ExportError('node.missing') from None
    done = subprocess.run([node, str(ROOT / 'scripts' / 'measure_pptx.mjs'), str(deck_html), str(out_dir)],
                          capture_output=True, text=True, encoding='utf-8', cwd=ROOT, timeout=900)
    if done.returncode != 0:
        raise ExportError(done.stderr.strip()[-300:] or 'measure.failed')
    return json.loads(done.stdout)['slides']


def export_pptx(project_id):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Emu, Pt

    data = deck.load(project_id)
    source = assemble.assemble(project_id)
    work = source.parent / 'pptx'
    measured = _measure(source, work)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(1920 * EMU_PER_PX), Emu(1080 * EMU_PER_PX)
    blank = prs.slide_layouts[6]
    for record, page in zip(data['slides'], measured):
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(page['bg'], 0, 0, prs.slide_width, prs.slide_height)
        for block in page['blocks']:
            rtl = block['dir'] == 'rtl'
            # Grow the box a little on the line-END side only (PowerPoint metrics differ slightly
            # from the browser), so text never shifts onto bullets or icons at the line start.
            pad = block['fontSize'] * 0.3
            left = block['x'] - pad if rtl else block['x']
            box = slide.shapes.add_textbox(Emu(int(left * EMU_PER_PX)), Emu(int(block['y'] * EMU_PER_PX)),
                                           Emu(int((block['w'] + pad) * EMU_PER_PX)), Emu(int(block['h'] * 1.08 * EMU_PER_PX)))
            frame = box.text_frame
            frame.word_wrap = True
            frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
            for k, runs in enumerate(_paragraphs(block['runs'])):
                para = frame.paragraphs[0] if k == 0 else frame.add_paragraph()
                para.alignment = _align(block['align'], rtl)
                if block['fontSize']:
                    para.line_spacing = round(block['lineHeight'] / block['fontSize'], 2)
                if rtl:
                    para._p.get_or_add_pPr().set('rtl', '1')
                for run_data in runs:
                    run = para.add_run()
                    run.text = run_data['text']
                    font = run.font
                    font.size = Pt(round(run_data['size'] * PT_PER_PX, 1))
                    font.bold = run_data['bold']
                    font.italic = run_data['italic']
                    font.name = run_data['family']
                    font.color.rgb = RGBColor(*run_data['color'])
                    _set_cs(run, run_data['family'], _hebrew(run_data['text']) or rtl)
        notes = record.get('notes') or ''
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    target = source.parent / f'{safe_title(data["title"])}.pptx'
    prs.save(str(target))
    from studio import pptx_fonts
    families = {run['family'] for page in measured for block in page['blocks'] for run in block['runs'] if run.get('family')}
    pptx_fonts.embed(target, data.get('look'), families)
    return target
