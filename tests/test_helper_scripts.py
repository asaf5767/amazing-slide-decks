import json, os, subprocess, sys, unittest
from unittest.mock import patch
from pathlib import Path
from helpers import temp_root, ROOT
from studio import deck

VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}
SLIDE = '<section class="slide l-statement"><h1 class="headline">משפט אחד חזק</h1></section>'


def run(script, *args, job=None):
    env = {**os.environ, 'PYTHONPATH': str(ROOT)}
    env.pop('STUDIO_JOB_DIR', None)
    if job:
        env['STUDIO_JOB_DIR'] = str(job)
    return subprocess.run([sys.executable, str(ROOT / 'scripts' / script), *map(str, args)],
                          capture_output=True, text=True, env=env, encoding='utf-8')


class SlideScriptTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.pid = deck.create('t', 'he', 'm', VALID)
        self.dir = deck.folder(self.pid)
        (self.dir / 'drafts').mkdir()
        self.draft = self.dir / 'drafts' / '01.html'
        self.draft.write_text(SLIDE, encoding='utf-8')

    def test_add(self):
        with patch.dict(os.environ, {'PYTHONIOENCODING': 'cp1252'}):
            out = run('slide.py', 'add', self.dir, self.draft, '--headline', 'משפט', job=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)['headline'], 'משפט')
        self.assertEqual(deck.load(self.pid)['slides'][0]['headline'], 'משפט')

    def test_replace(self):
        run('slide.py', 'add', self.dir, self.draft, '--headline', 'a', job=self.dir)
        self.draft.write_text(SLIDE.replace('חזק', 'חזק יותר'), encoding='utf-8')
        out = run('slide.py', 'replace', self.dir, '1', self.draft, '--headline', 'b', job=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('יותר', (self.dir / 'slides' / '01.html').read_text(encoding='utf-8'))

    def test_draft_outside_job_refused(self):
        other = self.root / 'outside.html'
        other.write_text(SLIDE, encoding='utf-8')
        out = run('slide.py', 'add', self.dir, other, '--headline', 'x', job=self.dir)
        self.assertEqual(out.returncode, 2)

    def test_not_a_slide_refused(self):
        self.draft.write_text('<div>no section</div>', encoding='utf-8')
        out = run('slide.py', 'add', self.dir, self.draft, '--headline', 'x', job=self.dir)
        self.assertEqual(out.returncode, 2)

    def test_check_slides(self):
        run('slide.py', 'add', self.dir, self.draft, '--headline', 'a', job=self.dir)
        out = run('check_slides.py', self.dir, job=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(result['issues'], [])
        self.assertTrue(Path(result['png'][0]).is_file())

    def test_directions(self):
        d = self.dir / 'directions'
        d.mkdir()
        for k, look in zip('abc', ('ink-paper', 'night-signal', 'poster-grid')):
            (d / f'{k}.html').write_text(SLIDE, encoding='utf-8')
        (self.dir / 'directions.json').write_text(json.dumps(
            {k: {'look': look, 'file': f'directions/{k}.html'} for k, look in zip('abc', ('ink-paper', 'night-signal', 'poster-grid'))}))
        out = run('directions.py', self.dir, job=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(sorted(result), ['a', 'b', 'c'])
        self.assertTrue((self.dir / 'out' / 'directions' / 'a.html').is_file())
        self.assertEqual(result['b']['issues'], [])


if __name__ == '__main__':
    unittest.main()
