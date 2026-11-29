import unittest
from pathlib import Path
from helpers import temp_root, ROOT
from studio import icons, assemble, checks

FIX = ROOT / 'tests' / 'fixtures' / 'slides'


class IconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp_root()

    def test_library_size(self):
        self.assertGreaterEqual(len(icons.names()), 150)

    def test_known_icon_inlined(self):
        html = icons.expand('<p><i data-icon="rocket" class="big"></i> text</p>')
        self.assertIn('<svg class="icon big"', html)
        self.assertIn('viewBox="0 0 24 24"', html)
        self.assertNotIn('data-icon', html)

    def test_unknown_icon_marked(self):
        html = icons.expand('<i data-icon="unicorn-laser"></i>')
        self.assertIn('data-missing="unicorn-laser"', html)

    def test_unknown_icon_flagged_by_checks(self):
        found = {i['kind'] for i in checks.check_fragments([FIX / 'unknown_icon.html'])}
        self.assertIn('unknown_icon', found)

    def test_assemble_expands_icons(self):
        data = {'id': 'x', 'title': 't', 'lang': 'he', 'dir': 'rtl', 'look': '_base'}
        html = assemble.render(data, FIX, slide_files=[FIX / 'icons_ok.html'])
        self.assertIn('<svg class="icon', html)

    def test_icons_ok_slide_passes(self):
        self.assertEqual(checks.check_fragments([FIX / 'icons_ok.html']), [])


if __name__ == '__main__':
    unittest.main()
