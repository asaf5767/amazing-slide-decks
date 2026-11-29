import json, os, re, unittest
from helpers import temp_root, LiveServer, ROOT
from studio import deck, export
import shutil

SMOKE = '0000000005e0'


def smoke(root):
    shutil.copytree(ROOT / 'examples' / 'smoke-deck', root / 'projects' / SMOKE)


class PdfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = temp_root()
        smoke(cls.root)
        cls.pdf = export.export_pdf(SMOKE)

    def test_one_page_per_slide(self):
        raw = self.pdf.read_bytes()
        self.assertTrue(raw.startswith(b'%PDF'))
        self.assertEqual(len(re.findall(rb'/Type\s*/Page[^s]', raw)), 6)

    def test_named_after_deck(self):
        self.assertEqual(self.pdf.suffix, '.pdf')
        self.assertIn('AI', self.pdf.stem)


class ExportRouteTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        smoke(self.root)
        self.live = LiveServer()

    def tearDown(self):
        self.live.close()

    def test_pdf_route(self):
        status, body = self.live.request('GET', f'/api/export?id={SMOKE}&format=pdf')
        self.assertEqual(status, 200)
        self.assertTrue(body.startswith(b'%PDF'))

    def test_bad_format(self):
        status, _ = self.live.request('GET', f'/api/export?id={SMOKE}&format=doc')
        self.assertEqual(status, 400)


if __name__ == '__main__':
    unittest.main()
