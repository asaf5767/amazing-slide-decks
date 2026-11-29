"""Embed the look's fonts into an exported .pptx so PowerPoint shows the real typefaces on any
computer. Our fonts ship as Hebrew + Latin woff/woff2 subsets; each family is decompressed and
merged into one TrueType font, then embedded the standard OOXML way (ppt/fonts/*.fntdata +
<p:embeddedFontLst>). Structure adapted from Hasasasa/html-to-editable-pptx embed_fonts.py (MIT)."""
import io
import zipfile

from lxml import etree

from studio import looks

NS_P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
NS_R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS_RELS = 'http://schemas.openxmlformats.org/package/2006/relationships'
NS_CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
PRES_ORDER = ['sldMasterIdLst', 'notesMasterIdLst', 'handoutMasterIdLst', 'sldIdLst', 'sldSz', 'notesSz', 'smartTags',
              'embeddedFontLst', 'custShowLst', 'photoAlbum', 'custDataLst', 'kinsoku', 'defaultTextStyle',
              'modifyVerifier', 'extLst']


def _static(path, weight):
    """A static TrueType copy of one font file; variable fonts are instanced at `weight`."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    font = TTFont(str(path))
    font.flavor = None
    if 'fvar' in font:
        axes = {a.axisTag: (a.minValue, a.maxValue) for a in font['fvar'].axes}
        lo, hi = axes.get('wght', (weight, weight))
        font = instancer.instantiateVariableFont(font, {'wght': max(lo, min(hi, weight))})
    if 'CFF ' in font or 'CFF2' in font:  # PowerPoint embeds TrueType outlines only
        return None
    return font


def family_ttf(look, family, weight=400):
    """One TrueType font (bytes) holding every subset a look declares for `family`, or None."""
    from fontTools.merge import Merger
    files = looks.font_files(look, family) if look else []
    fonts = [f for f in (_static(path, weight) for path in files) if f is not None]
    if not fonts:
        return None
    blobs = []
    for font in fonts:
        buf = io.BytesIO()
        font.save(buf)
        blobs.append(buf)
    if len(blobs) == 1:
        return blobs[0].getvalue()
    from fontTools.ttLib import TTFont
    try:
        merged = Merger().merge([io.BytesIO(b.getvalue()) for b in blobs])
    except Exception:  # noqa: BLE001 - incompatible subsets: embed the first (Hebrew) one alone
        return blobs[0].getvalue()
    out = io.BytesIO()
    merged.save(out)
    return out.getvalue()


def _is_variable(look, family):
    from fontTools.ttLib import TTFont
    return any('fvar' in TTFont(str(p)) for p in looks.font_files(look, family))


def embed(pptx_path, look, families):
    blobs = {}  # family -> {"regular": bytes, "bold": bytes?}
    for family in sorted(set(families)):
        regular = family_ttf(look, family, 400)
        if not regular:
            continue
        blobs[family] = {'regular': regular}
        if _is_variable(look, family):
            bold = family_ttf(look, family, 700)
            if bold:
                blobs[family]['bold'] = bold
    if not blobs:
        return []
    with zipfile.ZipFile(pptx_path) as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}
    rels = etree.fromstring(entries['ppt/_rels/presentation.xml.rels'])
    for old in rels.findall(f'{{{NS_RELS}}}Relationship'):
        if old.get('Type', '').endswith('/font'):
            rels.remove(old)
    pres = etree.fromstring(entries['ppt/presentation.xml'])
    for old in pres.findall(f'{{{NS_P}}}embeddedFontLst'):
        pres.remove(old)
    font_list = etree.SubElement(pres, f'{{{NS_P}}}embeddedFontLst')
    k = 0
    for family, slots in blobs.items():
        embedded = etree.SubElement(font_list, f'{{{NS_P}}}embeddedFont')
        font = etree.SubElement(embedded, f'{{{NS_P}}}font')
        font.set('typeface', family)
        font.set('pitchFamily', '2')
        font.set('charset', '0')
        for slot in ('regular', 'bold'):
            if slot not in slots:
                continue
            k += 1
            entries[f'ppt/fonts/font{k}.fntdata'] = slots[slot]
            rel = etree.SubElement(rels, f'{{{NS_RELS}}}Relationship')
            rel.set('Id', f'rIdDeckFont{k}')
            rel.set('Type', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/font')
            rel.set('Target', f'fonts/font{k}.fntdata')
            element = etree.SubElement(embedded, f'{{{NS_P}}}{slot}')
            element.set(f'{{{NS_R}}}id', f'rIdDeckFont{k}')
    rank = {name: i for i, name in enumerate(PRES_ORDER)}
    children = sorted(list(pres), key=lambda el: rank.get(etree.QName(el.tag).localname, len(PRES_ORDER)))
    for el in children:
        pres.remove(el)
        pres.append(el)
    ct = etree.fromstring(entries['[Content_Types].xml'])
    if not any(d.get('Extension') == 'fntdata' for d in ct.findall(f'{{{NS_CT}}}Default')):
        default = etree.Element(f'{{{NS_CT}}}Default')
        default.set('Extension', 'fntdata')
        default.set('ContentType', 'application/x-fontdata')
        ct.insert(0, default)
    entries['ppt/_rels/presentation.xml.rels'] = etree.tostring(rels, xml_declaration=True, encoding='UTF-8', standalone=True)
    entries['ppt/presentation.xml'] = etree.tostring(pres, xml_declaration=True, encoding='UTF-8', standalone=True)
    entries['[Content_Types].xml'] = etree.tostring(ct, xml_declaration=True, encoding='UTF-8', standalone=True)
    with zipfile.ZipFile(pptx_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)
    return list(blobs)
