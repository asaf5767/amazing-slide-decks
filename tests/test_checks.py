import unittest
from pathlib import Path
from helpers import temp_root, ROOT
from studio import checks

FIX = ROOT / 'tests' / 'fixtures' / 'slides'
LATIN_ONLY = "@font-face{font-family:LatinOnly;src:url('%s') format('woff')}" % (ROOT / 'assets/fonts/heebo-100-900-latin.woff').as_posix()


def kinds(name, **kw):
    return {issue['kind'] for issue in checks.check_fragments([FIX / f'{name}.html'], **kw)}


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = temp_root()

    def test_ok_slide_is_clean(self):
        self.assertEqual(checks.check_fragments([FIX / 'ok.html']), [])

    def test_overflow(self):
        self.assertIn('overflow', kinds('overflow'))

    def test_banned_font(self):
        self.assertIn('banned_font', kinds('inter', lang='en'))

    def test_missing_glyphs(self):  # Review Focus 5
        self.assertIn('missing_glyphs', kinds('latin_font_on_hebrew', extra_css=LATIN_ONLY))

    def test_min_font(self):
        self.assertIn('min_font', kinds('small_text'))

    def test_contrast(self):
        self.assertIn('contrast', kinds('low_contrast'))

    def test_workflow_text(self):
        self.assertIn('banned_text', kinds('workflow_text', lang='en'))

    def test_png_written(self):
        out = self.root / 'png'
        checks.check_fragments([FIX / 'ok.html'], png_dir=out)
        self.assertTrue((out / '01.png').is_file())

    def test_issue_shape(self):
        issue = checks.check_fragments([FIX / 'overflow.html'])[0]
        self.assertEqual(set(issue) >= {'slide', 'kind', 'detail'}, True)
        self.assertEqual(issue['slide'], 1)


if __name__ == '__main__':
    unittest.main()


class PositionedLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp_root()

    def test_label_outside_its_parent_box_uses_the_real_background(self):
        self.assertNotIn('contrast', kinds('positioned_label'))
