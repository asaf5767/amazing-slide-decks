"""Reproductions for source checks and live stage behavior, using the shipping renderer."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_build import SKILL, MATS, PULSE, at, build, can_render


class CitationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.materials = self.root / 'materials'
        self.materials.mkdir()
        (self.materials / 'study.md').write_text('There were 12 trials.\nFollow-up: 51 days.')
        (self.materials / 'office.md').write_text('Office number 837.')
        (self.materials / 'data.csv').write_text('Name,Units,Cost\nMay,19,33\nJune,44,85\n')

    def strict(self, claim, source, success):
        deck = self.root / 'test.json'
        deck.write_text(json.dumps({'title': 'Study', 'lang': 'en', 'slides': [
            {'kind': 'statement', 'headline': claim, 'sources': [source]}]}))
        result = subprocess.run([sys.executable, '-X', 'utf8', str(SKILL / 'scripts/build.py'), str(deck),
                                 '--strict', '--materials', str(self.materials)], capture_output=True, encoding='utf8')
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        if not success:
            self.assertIn('WARNING', result.stdout)

    def test_only_cited_evidence_supports_numbers(self):
        src = {'file': 'study.md', 'where': 'L1', 'quote': 'There were 12 trials.'}
        self.strict('There were 12 trials.', src, True)
        for count in (837, 51, 3):
            with self.subTest(count=count):
                self.strict(f'There were {count} trials.', src, False)

    def test_locators_constrain_quotes_and_numbers(self):
        for loc in ('L0', 'L999', 'L2', 'L1-L3', 'Page 1', 'L2-L1', ''):
            with self.subTest(where=loc):
                self.strict('Study results', {'file': 'study.md', 'where': loc, 'quote': 'There were 12 trials.'}, False)
        self.strict('Follow-up: 51 days.', {'file': 'study.md', 'where': 'L1–L2', 'quote': 'Follow-up: 51 days.'}, True)
        src = {'file': 'data.csv', 'where': 'R2, B', 'quote': 'May 19'}
        self.strict('May: 19', src, True)
        for n in (33, 44):
            with self.subTest(value=n):
                self.strict(f'May: {n}', src, False)
        self.strict('May: 19', dict(src, where='R2, Z'), False)

    def test_quote_source_must_match_actual_line(self):
        slide = dict(at(PULSE, 'quote'), source={'file': 'interviews.md', 'where': 'L7'})
        report = build.Report()
        build.build({'title': 'Quote', 'slides': [slide]}, MATS, report)
        self.assertTrue(report.errors)

    def test_no_derived_numbers_leak_between_unrelated_slides(self):
        slide = {'kind': 'statement', 'headline': 'There were 139 trials.',
                 'sources': [{'file': 'study.md', 'where': 'L1', 'quote': 'There were 12 trials.'}]}
        report = build.Report()
        chart = {'kind': 'trend', 'headline': 'Trend', 'data': {'file': 'data.csv', 'label': 'A', 'value': 'B'},
                 'sources': [{'file': 'data.csv', 'where': 'R2-R4', 'quote': 'May 19'}]}
        (self.materials / 'data.csv').write_text('Name,Units\nMay,19\nJune,22\nJuly,158\n')
        build.build({'title': 'Study', 'slides': [chart, slide]}, build.Materials(self.materials), report)
        self.assertTrue(any('139' in w for w in report.warnings), report.warnings)


@unittest.skipUnless(can_render(), 'needs Node 22+ and a Chromium browser')
class BrowserTests(unittest.TestCase):
    def render(self, slides, checks, before='', motion=False):
        # Keep assertions in the browser. render.mjs reports any thrown exception as a test failure.
        deck = {'title': 'Test', 'lang': 'he', 'dir': 'rtl', 'mode': 'stage', 'slides': slides}
        html = build.html(deck, MATS).replace('<body>', f'<body><script>{before}</script>')
        html = html.replace('</body>', '''<script>
          document.fonts.ready.then(() => {
            const assert = (ok, msg) => { if (!ok) throw Error(msg); };
            const d = SlideDeck;
        ''' + checks + '});</script></body>')
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / 'check.html'
            page.write_text(html, encoding='utf8')
            args = ['node', str(SKILL / 'scripts/render.mjs'), str(page), '--modes', 'stage,quiet']
            result = subprocess.run(args + ([] if motion else ['--no-motion']), capture_output=True, encoding='utf8', timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads((Path(tmp) / 'check-render/report.json').read_text(encoding='utf8'))

    def test_trend_geometry_and_return_to_baseline(self):
        def trend(values, spotlight=False):
            return {'kind': 'trend', 'headline': 'Inventory', 'chartTitle': 'Stock', 'question': 'Why?',
                    'series': [{'label': k, 'value': v} for k, v in zip('ABC', values)],
                    'jump': [0, 1] if spotlight else None}
        self.render([trend([10, 32, 10], True), trend([0, 0, 0]), trend([-4, 7, 12]), trend([-10, -24, -8]),
                     trend([0, 0, 0], True), trend([0, 16, 0], True)], '''
          d.setMotion(false);
          assert(d.beatsOf().filter(b => b.slide === 0).length === 2, 'missing spotlight');
          d.go(1);
          const flag = document.querySelector('.slide.on .flag');
          assert(flag && getComputedStyle(flag).opacity === '1', 'hidden spotlight');
          for (const plot of document.querySelectorAll('.plot')) {
            assert(plot.querySelector('.trace').getTotalLength() > 0, 'invalid trace');
            for (const pt of plot.querySelectorAll('.dot')) {
              const y = Number(pt.getAttribute('cy'));
              assert(y >= 40 && y <= 560, 'point outside plot: ' + y);
            }
          }
          d.go(0);
        ''')

    def test_mixed_title_preserves_word_order(self):
        self.render([{'kind': 'title', 'headline': 'בדיקה בעברית AI Brain Fry?'}], '''
          d.setMotion(false);
          const head = document.querySelector('.headline');
          const words = [...head.querySelectorAll('.w')].filter(w => /[A-Za-z]/.test(w.textContent));
          assert(words.length === 3, 'keep the word-by-word animation');
          const [a,b,c] = words.map(w => w.getBoundingClientRect());
          assert(a.left < b.left && b.left < c.left && Math.abs(a.top-c.top) < 2, 'Latin phrase reversed or split');
        ''')

    def test_explicit_motion_and_keyboard_toggle(self):
        self.render([{'kind': 'title', 'headline': 'Hello'}], '''
          assert(d.running.size > 0, 'explicit motion ignored');
          const key = () => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'm'}));
          key(); assert(d.running.size === 0 && document.querySelector('#stage').dataset.motion === 'reduce', 'motion not stopped');
          key(); assert(d.running.size > 0, 'motion did not replay');
        ''', '''window.matchMedia = () => ({matches: true, addEventListener() {}});
                history.replaceState(null, '', '?motion=1#stage');''')

    def test_default_reduction(self):
        # render.mjs emulates no OS preference: reduced motion must still start on.
        self.render([{'kind': 'title', 'headline': 'Hello'}, {'kind': 'title', 'headline': 'Next'}], '''
          const button = [...document.querySelectorAll('.tools button')].find(b => b.textContent === 'הפחתת תנועה');
          assert(button.getAttribute('aria-pressed') === 'true', 'Reduce motion not selected');
          assert(!d.running.size && document.querySelector('#stage').dataset.motion === 'reduce', 'animated on load');
          d.go(1);
          assert(!d.running.size, 'animated on advance');
          button.click();
          assert(button.getAttribute('aria-pressed') === 'false' && d.running.size > 0, 'cannot opt in');
          d.go(0);
        ''')

    def test_handoff_samples_include_the_animated_cursor(self):
        deck = build.build(PULSE, MATS, build.Report())
        report = self.render([at(deck, 'trend'), at(deck, 'evidence')], '''
          d.setMotion(false); d.go(2); d.setMotion(true); d.go(3);
          assert(document.querySelector('.leaving'), 'handoff did not start');
          d.go(2);
          assert(!document.querySelector('.leaving') && !d.running.size, 'stale transition');
          assert(getComputedStyle(document.querySelector('.cursor')).opacity === '0', 'stale cursor');
          d.go(0);
        ''', motion=True)
        samples = report['modes']['stage'][-1]['motion']
        self.assertEqual(len(samples), 3)
        self.assertFalse(samples[0]['cursorVisible'])
        self.assertTrue(any(s['cursorVisible'] for s in samples[1:]))
