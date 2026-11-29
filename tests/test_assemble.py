import re, unittest
from helpers import temp_root
from studio import deck, assemble

VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}


def make(lang='he', slides=('<section class="slide"><h1>שלום</h1></section>',), headline='כותרת'):
    pid = deck.create('t', lang, 'm', VALID)
    for html in slides:
        deck.add_slide(pid, headline, html)
    return pid


class AssembleTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()

    def build(self, **kw):
        return assemble.assemble(make(**kw)).read_text(encoding='utf-8')

    def test_no_external_urls(self):
        html = self.build()
        self.assertIsNone(re.search(r'(src|href)=["\']https?://', html))
        self.assertNotIn('url(http', html)

    def test_rtl_root(self):
        self.assertIn('<html lang="he" dir="rtl">', self.build(lang='he'))

    def test_ltr_root(self):
        self.assertIn('<html lang="en" dir="ltr">', self.build(lang='en'))

    def test_slide_count(self):
        html = self.build(slides=['<section class="slide">%d</section>' % i for i in range(3)])
        self.assertEqual(len(re.findall(r'<section class="slide', html)), 3)

    def test_bidi_isolation(self):
        html = self.build(slides=['<section class="slide"><h1>שיפור של 32% ב-Q3 (לפי Penn State)</h1></section>'])
        self.assertIn('<bdi>32%</bdi>', html)
        self.assertIn('<bdi>Penn State</bdi>', html)

    def test_bidi_leaves_styles_alone(self):
        html = self.build(slides=['<section class="slide"><style>.a{width:50%}</style><p>טקסט ABC</p></section>'])
        self.assertIn('.a{width:50%}', html)
        self.assertIn('<bdi>ABC</bdi>', html)

    def test_no_bidi_in_english_deck(self):
        html = self.build(lang='en', slides=['<section class="slide"><h1>Up 32% in Q3</h1></section>'])
        self.assertNotIn('<bdi>', html)

    def test_inlines_gsap_and_runtime(self):
        html = self.build()
        self.assertIn('gsap', html)
        self.assertIn('DeckRuntime', html)

    def test_external_url_in_slide_removed(self):
        html = self.build(slides=['<section class="slide"><img src="https://x.example/a.png"></section>'])
        self.assertNotIn('https://x.example', html)

    def test_look_fonts_inlined(self):
        pid = make()
        deck.set_look(pid, '_test')
        html = assemble.assemble(pid, looks_dir=self.root / 'looks').read_text(encoding='utf-8')
        self.assertTrue('data:font/woff;base64,' in html, 'font not inlined')

    def setUpLook(self):
        pass


def _make_test_look(root):
    d = root / 'looks' / '_test'
    d.mkdir(parents=True)
    import shutil
    from helpers import ROOT as REPO
    (root / 'assets' / 'fonts').mkdir(parents=True)
    shutil.copy(REPO / 'assets' / 'fonts' / 'heebo-100-900-hebrew.woff', root / 'assets' / 'fonts')
    (d / 'look.css').write_text("@font-face{font-family:H;src:url('../../assets/fonts/heebo-100-900-hebrew.woff') format('woff')}\n.slide{font-family:H}", encoding='utf-8')


_orig = AssembleTests.setUp
def _setup(self):
    _orig(self)
    _make_test_look(self.root)
AssembleTests.setUp = _setup

if __name__ == '__main__':
    unittest.main()


class SanitizeTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()

    def test_scripts_stripped_from_slides(self):
        pid = make(slides=['<section class="slide"><script>alert(1)</script><p>x</p></section>'])
        html = assemble.assemble(pid).read_text(encoding='utf-8')
        self.assertNotIn('alert(1)', html)

    def test_entities_not_broken_by_bidi(self):
        pid = make(slides=['<section class="slide"><p>א &amp; ב</p></section>'])
        html = assemble.assemble(pid).read_text(encoding='utf-8')
        self.assertIn('&amp;', html)


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()

    def test_gsap_plugins_inlined(self):
        html = assemble.assemble(make()).read_text(encoding='utf-8')
        for name in ('Flip', 'DrawSVGPlugin', 'MotionPathPlugin'):
            self.assertTrue(name in html, name)


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()

    def test_notes_embedded_as_json(self):
        import json as _json
        pid = deck.create('t', 'he', 'm', VALID)
        deck.add_slide(pid, 'a', '<section class="slide">1</section>', notes='לפתוח בשאלה')
        deck.add_slide(pid, 'b', '<section class="slide">2</section>')
        html = assemble.assemble(pid).read_text(encoding='utf-8')
        m = re.search(r'<script type="application/json" id="deck-notes">(.*?)</script>', html, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(_json.loads(m.group(1)), ['לפתוח בשאלה', ''])

    def test_notes_cannot_break_out_of_script(self):
        pid = deck.create('t', 'he', 'm', VALID)
        deck.add_slide(pid, 'a', '<section class="slide">1</section>', notes='</script><script>alert(1)</script>')
        html = assemble.assemble(pid).read_text(encoding='utf-8')
        self.assertNotIn('<script>alert(1)', html)
