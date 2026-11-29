import re, unittest
from pathlib import Path
from helpers import temp_root, ROOT
from studio import looks, checks

FIELDS = {'slug', 'name_he', 'name_en', 'mood', 'tone', 'best_for', 'avoid_for', 'formality', 'density',
          'scheme', 'fonts', 'palette', 'signature'}


class LookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp_root()

    def test_at_least_three_looks(self):
        self.assertGreaterEqual(len(looks.list_looks()), 3)

    def test_base_hidden_from_list(self):
        self.assertNotIn('_base', [l['slug'] for l in looks.list_looks()])

    def test_card_fields(self):
        for card in looks.list_looks():
            self.assertTrue(FIELDS <= set(card), f"{card.get('slug')}: missing {FIELDS - set(card)}")
            self.assertTrue({'display', 'body'} <= set(card['fonts']))
            self.assertTrue({'bg', 'ink', 'accent'} <= set(card['palette']))

    def test_scheme_mix(self):
        schemes = {l['scheme'] for l in looks.list_looks()}
        self.assertEqual(schemes >= {'light', 'dark'}, True)

    def test_display_and_body_fonts_cover_hebrew(self):
        for card in looks.list_looks():
            css = (ROOT / 'looks' / card['slug'] / 'look.css').read_text(encoding='utf-8')
            for role in ('display', 'body'):
                family = card['fonts'][role]
                files = looks.font_files(card['slug'], family)
                self.assertTrue(files, f'{card["slug"]}: no @font-face for {family}')
                self.assertTrue(any(checks._covers_hebrew(f.read_bytes()) for f in files),
                                f'{card["slug"]}: {family} lacks Hebrew')

    def test_samples_pass_checks(self):
        for card in looks.list_looks():
            sample = ROOT / 'looks' / card['slug'] / 'sample.html'
            issues = checks.check_fragments([sample], look=card['slug'])
            self.assertEqual(issues, [], f"{card['slug']}: {issues}")

    def test_look_css_has_no_banned_fonts(self):
        for card in looks.list_looks():
            css = (ROOT / 'looks' / card['slug'] / 'look.css').read_text(encoding='utf-8').lower()
            for banned in ('inter', 'roboto', 'arial'):
                self.assertIsNone(re.search(r'font-family\s*:[^;]*\b' + banned + r'\b', css), f"{card['slug']}: {banned}")

    def test_unknown_look(self):
        with self.assertRaises(looks.LookError):
            looks.card('nope')


if __name__ == '__main__':
    unittest.main()
