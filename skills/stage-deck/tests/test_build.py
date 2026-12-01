"""Tests for the skill's scripts.  python -m unittest discover -s tests   (from the skill folder)

The render tests need Node 22+ and Chrome/Edge/Chromium; they are skipped otherwise."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
import build  # noqa: E402

MATERIALS = SKILL / 'examples' / 'pulse'
PULSE = json.loads((SKILL / 'examples' / 'pulse.deck.json').read_text(encoding='utf-8'))
EN = json.loads((SKILL / 'tests' / 'en.deck.json').read_text(encoding='utf-8'))
MATS = build.Materials(MATERIALS)


def at(deck, kind):
    return next(s for s in deck['slides'] if s['kind'] == kind)


def check(deck):
    rep = build.Report()
    return build.build(copy.deepcopy(deck), MATS, rep), rep


class BuildTests(unittest.TestCase):
    def test_examples_build_clean(self):
        for deck in (PULSE, EN):
            resolved, rep = check(deck)
            self.assertEqual((rep.errors, rep.warnings), ([], []), deck['title'])
            self.assertEqual(len(resolved['slides']), len(deck['slides']))

    def test_chart_values_come_from_the_file(self):
        resolved, _ = check(PULSE)
        trend = next(s for s in resolved['slides'] if s['kind'] == 'trend')
        self.assertEqual([p['value'] for p in trend['series']], [18, 21, 23, 28, 38, 43])
        self.assertEqual(trend['jump'], [3, 4])
        number = next(s for s in resolved['slides'] if s['kind'] == 'number')
        self.assertEqual((number['display']['prefix'], number['display']['to']), ('×', 43 / 18))
        bars = next(s for s in resolved['slides'] if s['kind'] == 'bars')
        self.assertEqual([b['label'] for b in bars['items']][:2], ['מוצר', 'עיצוב'])

    def test_evidence_pixels_and_optional_spark(self):
        resolved, _ = check(PULSE)
        ev = next(s for s in resolved['slides'] if s['kind'] == 'evidence')
        self.assertEqual(ev['focus'], {'x': 310, 'y': 251, 'w': 910, 'h': 92})
        self.assertNotIn('spark', ev, 'the spark is opt-in')
        deck = copy.deepcopy(PULSE)
        at(deck, 'evidence')['spark'] = True
        ev = next(s for s in check(deck)[0]['slides'] if s['kind'] == 'evidence')
        self.assertEqual(ev['spark']['jump'], [3, 4])

    def test_invented_number_and_wrong_quote_are_reported(self):
        deck = copy.deepcopy(PULSE)
        at(deck, 'trend')['headline'] = 'השימוש עלה פי 3.7 בחצי שנה'
        at(deck, 'evidence')['sources'][0]['quote'] = 'משפט שלא כתוב בשום מקום'
        at(deck, 'timeline')['items'][0]['detail'] = '4,000 עובדים'
        _, rep = check(deck)
        self.assertTrue(any('3.7' in w for w in rep.warnings), rep.warnings)
        self.assertTrue(any('4000' in w for w in rep.warnings), rep.warnings)
        self.assertTrue(any('quote not found in notes.md' in w for w in rep.warnings), rep.warnings)

    def test_derived_numbers_pass(self):
        deck = copy.deepcopy(PULSE)
        at(deck, 'trend')['headline'] = 'פי 2.4, ועלייה של 139%'  # 43/18 and (43-18)/18
        at(deck, 'evidence')['body'] = 'במאי השימוש קפץ ב־10 נקודות.'  # one month to the next
        _, rep = check(deck)
        self.assertFalse(any('numbers not found' in w for w in rep.warnings), rep.warnings)

    def test_numbers_from_unrelated_pairs_are_caught(self):
        # 50 is the percent change between two points nobody compares; deriving from every pair let it pass.
        deck = copy.deepcopy(PULSE)
        at(deck, 'evidence')['body'] = 'בזכותו השימוש קפץ ב־50 נקודות.'
        _, rep = check(deck)
        self.assertTrue(any('50' in w and 'numbers not found' in w for w in rep.warnings), rep.warnings)

    def test_errors_stop_the_build(self):
        cases = {
            'spotlight': lambda d: at(d, 'trend').update(spotlight=['ינואר', 'יוני']),
            'column': lambda d: at(d, 'trend')['data'].update(value='Z'),
            'sheet': lambda d: at(d, 'trend')['data'].update(sheet='nope'),
            'image': lambda d: at(d, 'evidence').update(image='missing.png'),
            'items': lambda d: at(d, 'list').update(items=['רק אחד']),
            'kind': lambda d: d['slides'][0].update(kind='agenda'),
            'unread file': lambda d: at(d, 'trend')['data'].update(file='nps-survey-scan.pdf'),
            'paraphrased quote': lambda d: at(d, 'quote').update(quote='אני לא יודעת איך להתחיל ולכן לא נכנסת.'),
            'quote without source': lambda d: at(d, 'quote').pop('source'),
            'quote from an image': lambda d: at(d, 'quote').update(source={'file': 'home-april.png'}),
            'timeline too short': lambda d: at(d, 'timeline').update(items=at(d, 'timeline')['items'][:2]),
            'theme': lambda d: d.update(theme='neon'),
        }
        for name, change in cases.items():
            deck = copy.deepcopy(PULSE)
            change(deck)
            _, rep = check(deck)
            self.assertTrue(rep.errors, name)

    def test_region_outside_the_image_is_dropped(self):
        deck = copy.deepcopy(PULSE)
        at(deck, 'evidence')['focus'] = {'x': .8, 'y': .3, 'w': .5, 'h': .1}
        resolved, rep = check(deck)
        ev = next(s for s in resolved['slides'] if s['kind'] == 'evidence')
        self.assertIsNone(ev['focus'])
        self.assertIsNone(ev['click'])
        self.assertTrue(any('outside the image' in w for w in rep.warnings))

    def test_regions_in_pixels_match_fractions(self):
        deck = copy.deepcopy(PULSE)
        at(deck, 'evidence')['focus'] = {'x': 310, 'y': 251, 'w': 910, 'h': 92}
        at(deck, 'evidence')['click'] = {'x': 1134, 'y': 297}
        resolved, rep = check(deck)
        ev = next(s for s in resolved['slides'] if s['kind'] == 'evidence')
        self.assertEqual((ev['focus'], ev['click'], rep.warnings), ({'x': 310, 'y': 251, 'w': 910, 'h': 92}, {'x': 1134, 'y': 297}, []))
        at(deck, 'evidence')['focus'] = {'x': 1000, 'y': 251, 'w': 910, 'h': 92}
        self.assertTrue(any('outside the image' in w for w in check(deck)[1].warnings))

    def test_new_kinds_resolve(self):
        resolved, _ = check(EN)
        kinds = {s['kind']: s for s in resolved['slides']}
        self.assertEqual(resolved['theme'], 'ocean')
        self.assertEqual(kinds['photo']['focus'], {'x': 310, 'y': 251, 'w': 910, 'h': 92})
        self.assertEqual((kinds['timeline']['highlight'], len(kinds['timeline']['items'])), (2, 3))
        self.assertEqual((kinds['steps']['reveal'], kinds['steps']['highlight']), ('each', 0))
        self.assertEqual(kinds['quote']['sources'], ['interviews.md'])
        he = {s['kind']: s for s in check(PULSE)[0]['slides']}
        self.assertEqual(he['timeline']['highlight'], 2, 'highlight by date label')

    def test_small_photo_and_bad_highlight_warn(self):
        deck = copy.deepcopy(EN)
        at(deck, 'timeline')['highlight'] = 'December'
        deck['slides'].insert(1, {'kind': 'photo', 'headline': 'Small', 'image': 'tiny.png',
                                  'sources': [{'file': 'notes.md', 'where': 'L1', 'quote': 'Pulse'}]})
        mats = build.Materials(MATERIALS)
        mats.items.append({'file': 'tiny.png', 'status': 'read', 'kind': 'image', 'mime': 'image/png', 'width': 640, 'height': 400, 'sha256': ''})
        mats.by_path['tiny.png'] = mats.items[-1]
        rep = build.Report()
        build.build(deck, mats, rep)
        self.assertTrue(any('look soft' in w for w in rep.warnings), rep.warnings)
        self.assertTrue(any('"highlight"' in w for w in rep.warnings), rep.warnings)

    def test_output_is_one_offline_file(self):
        out = Path(tempfile.mkdtemp()) / 'deck.html'
        try:
            done = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'build.py'), str(SKILL / 'examples' / 'pulse.deck.json'),
                                   '--materials', str(MATERIALS), '--out', str(out), '--strict'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            html = out.read_text(encoding='utf-8')
            self.assertIn("default-src 'none'", html)
            self.assertIn('data:font/woff;base64,', html)
            self.assertEqual(html.count('data:image/png;base64,'), 1)
            self.assertNotRegex(html.split('<script id="deck-data"')[0], r'https?://')
            self.assertTrue((out.parent / 'deck-notes.md').is_file())
        finally:
            shutil.rmtree(out.parent, ignore_errors=True)


def can_render():
    try:
        version = subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip()
        return int(version.lstrip('v').split('.')[0]) >= 22
    except (OSError, ValueError):
        return False


@unittest.skipUnless(can_render(), 'needs Node 22+ and a Chromium browser')
class RenderTests(unittest.TestCase):
    def test_examples_render_without_layout_problems(self):
        work = Path(tempfile.mkdtemp())
        try:
            for name, deck in (('pulse', SKILL / 'examples' / 'pulse.deck.json'), ('en', SKILL / 'tests' / 'en.deck.json')):
                html = work / f'{name}.html'
                subprocess.run([sys.executable, str(SKILL / 'scripts' / 'build.py'), str(deck), '--materials', str(MATERIALS), '--out', str(html)],
                               check=True, capture_output=True)
                done = subprocess.run(['node', str(SKILL / 'scripts' / 'render.mjs'), str(html), '--out', str(work / name), '--no-motion'],
                                      capture_output=True, text=True, encoding='utf-8', timeout=300)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                report = json.loads((work / name / 'report.json').read_text(encoding='utf-8'))
                self.assertEqual(report['problems'], [])
                self.assertTrue((work / name / 'overview-stage.png').stat().st_size > 50_000)
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
