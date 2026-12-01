import shutil, unittest
from helpers import temp_root, ROOT
from studio import pptx_export

SMOKE = '0000000005e0'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


class PptxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pptx import Presentation
        root = temp_root()
        shutil.copytree(ROOT / 'examples' / 'smoke-deck', root / 'projects' / SMOKE)
        cls.path = pptx_export.export_pptx(SMOKE)
        cls.prs = Presentation(str(cls.path))

    def frames(self, slide):
        return [s.text_frame for s in slide.shapes if s.has_text_frame and s.text_frame.text.strip()]

    def test_slide_count_and_size(self):
        self.assertEqual(len(self.prs.slides), 6)
        self.assertEqual(self.prs.slide_width * 9, self.prs.slide_height * 16)

    def test_background_picture_on_every_slide(self):
        for slide in self.prs.slides:
            self.assertTrue(any(s.shape_type == 13 for s in slide.shapes))

    def test_text_is_editable_text(self):
        texts = ' '.join(f.text for f in self.frames(self.prs.slides[0]))
        self.assertIn('הזיז', texts)

    def test_hebrew_paragraph_rtl_and_lang(self):
        frame = next(f for f in self.frames(self.prs.slides[0]) if 'הזיז' in f.text)
        p = frame.paragraphs[0]._p
        self.assertEqual(p.find(f'{A}pPr').get('rtl'), '1')
        runs = p.findall(f'{A}r')
        hebrew = [r for r in runs if any('֐' <= ch <= '׿' for ch in r.find(f'{A}t').text)]
        self.assertTrue(hebrew)
        for r in hebrew:
            rpr = r.find(f'{A}rPr')
            self.assertEqual(rpr.get('lang'), 'he-IL')
            self.assertIsNotNone(rpr.find(f'{A}cs'))

    def test_mixed_run_order_preserved(self):  # Review Focus 4
        frame = next(f for f in self.frames(self.prs.slides[0]) if 'הזיז' in f.text)
        self.assertTrue(frame.text.replace('\n', ' ').startswith('ה-AI לא לקח לכם את העבודה.'))

    def test_accent_run_keeps_its_colour(self):
        frame = next(f for f in self.frames(self.prs.slides[0]) if 'הזיז' in f.text)
        colors = {str(r.font.color.rgb) for p in frame.paragraphs for r in p.runs if r.text.strip()}
        self.assertGreaterEqual(len(colors), 2)

    def test_speaker_notes(self):
        self.assertEqual(self.prs.slides[0].notes_slide.notes_text_frame.text, 'פתיחה.')


if __name__ == '__main__':
    unittest.main()


class FontEmbedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import zipfile
        root = temp_root()
        shutil.copytree(ROOT / 'examples' / 'smoke-deck', root / 'projects' / SMOKE)
        cls.path = pptx_export.export_pptx(SMOKE)
        cls.zip = zipfile.ZipFile(cls.path)

    def test_fonts_embedded(self):
        parts = [n for n in self.zip.namelist() if n.startswith('ppt/fonts/') and n.endswith('.fntdata')]
        self.assertGreaterEqual(len(parts), 2)
        pres = self.zip.read('ppt/presentation.xml').decode('utf-8')
        self.assertIn('embeddedFontLst', pres)
        self.assertIn('typeface="Secular One"', pres)
        self.assertIn('typeface="Heebo"', pres)

    def test_embedded_font_has_hebrew_and_latin(self):
        import io
        from fontTools.ttLib import TTFont
        pres = self.zip.read('ppt/presentation.xml').decode('utf-8')
        self.assertIn('fntdata', self.zip.read('[Content_Types].xml').decode('utf-8'))
        blob = next(self.zip.read(n) for n in self.zip.namelist() if n.endswith('.fntdata'))
        cmap = TTFont(io.BytesIO(blob)).getBestCmap()
        self.assertIn(ord('א'), cmap)
        self.assertIn(ord('A'), cmap)


class BoxPlacementTests(unittest.TestCase):
    def test_rtl_box_keeps_its_start_edge(self):
        from studio.pptx_export import EMU_PER_PX
        root = temp_root()
        shutil.copytree(ROOT / 'examples' / 'smoke-deck', root / 'projects' / SMOKE)
        from pptx import Presentation
        prs = Presentation(str(pptx_export.export_pptx(SMOKE)))
        measured = pptx_export._measure(root / 'projects' / SMOKE / 'out' / 'deck.html', root / 'm')
        block = next(b for b in measured[0]['blocks'] if any('הזיז' in r.get('text', '') for r in b['runs']))
        box = next(s for s in prs.slides[0].shapes if s.has_text_frame and 'הזיז' in s.text_frame.text)
        right_px = (box.left + box.width) / EMU_PER_PX
        self.assertAlmostEqual(right_px, block['x'] + block['w'], delta=2)
