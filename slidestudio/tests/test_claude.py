"""Claude author: the locked-down run, the job lifecycle, and the checks on what comes back.
Uses tests/fake_claude.py in place of Claude Code; no network, no model calls."""
import copy
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from slidestudio import claude_author, projects
from slidestudio.tests.test_studio import FIXTURE, sample_materials

HERE = Path(__file__).parent
FAKE = json.loads((HERE / 'fake_storyboard.json').read_text(encoding='utf-8'))


class ChecksTests(unittest.TestCase):
    def setUp(self):
        self.mats = sample_materials()

    def board(self, change=None, brief=''):
        raw = copy.deepcopy(FAKE)
        if change:
            change(raw)
        return claude_author.to_storyboard(raw, self.mats, brief)

    def test_chart_numbers_come_from_the_spreadsheet(self):
        trend = self.board()['beats'][1]
        self.assertEqual(trend['series']['values'], [18, 21, 23, 28, 38, 43])
        self.assertEqual(trend['series']['labels'][0], 'ינואר')
        self.assertEqual(trend['spotlight'], [3, 4])
        self.assertEqual(trend['warnings'], [])

    def test_quotes_are_checked_against_the_files(self):
        beats = self.board()['beats']
        self.assertTrue(all(e['verified'] for e in beats[0]['evidence']))
        self.assertTrue(beats[1]['evidence'][0]['verified'], 'cell values ינואר 18, יוני 43 are in the table')
        self.assertIsNone(beats[2]['evidence'][1]['verified'], 'what Claude saw in an image cannot be checked as text')
        listed = beats[3]
        self.assertEqual([e['verified'] for e in listed['evidence']], [True, False])
        self.assertIn('לא מצאתי את הציטוט ב־notes.md', listed['warnings'][0])

    def test_image_region_becomes_pixels_inside_the_image(self):
        ev = self.board()['beats'][2]
        self.assertEqual(ev['image'], 'start-screen-may.png')
        self.assertEqual(ev['focus'], {'x': 310, 'y': 251, 'w': 910, 'h': 92})
        self.assertEqual(ev['click'], {'x': 1134, 'y': 297})

    def test_region_outside_the_image_is_dropped(self):
        def outside(raw):
            raw['beats'][2]['focus'] = {'x': .8, 'y': .3, 'w': .5, 'h': .1}
        ev = self.board(outside)['beats'][2]
        self.assertIsNone(ev['focus'])
        self.assertIsNone(ev['click'])
        self.assertIn('ההדגשה', ev['warnings'][0])

    def test_invented_numbers_are_marked(self):
        def invent(raw):
            raw['beats'][1]['headline'] = 'השימוש עלה פי 3.1 בחצי שנה'
            raw['beats'][2]['body'] = 'באותו חודש השימוש עלה ב־10 נקודות אחוז אצל 7,500 עובדים.'
        beats = self.board(invent)['beats']
        self.assertIn('3.1', beats[1]['warnings'][-1])
        self.assertIn('7500', beats[2]['warnings'][-1])
        self.assertNotIn('10', beats[2]['warnings'][-1].replace('7500', ''))

    def test_derived_numbers_are_allowed(self):
        beats = self.board()['beats']
        self.assertEqual(beats[1]['warnings'], [], 'פי 2.4 is 43 / 18')
        self.assertEqual(beats[2]['warnings'], [], '10 points is 38 − 28')

    def test_unread_or_unknown_files_cannot_be_cited(self):
        def cite(raw):
            raw['beats'][0]['evidence'].append({'file': 'nps-survey-scan.pdf', 'where': 'Page 1', 'quote': 'NPS 62'})
            raw['beats'][0]['evidence'].append({'file': 'secret.docx', 'where': '1', 'quote': 'x'})
        title = self.board(cite)['beats'][0]
        self.assertEqual([e['file'] for e in title['evidence']], ['notes.md', 'notes.md'])
        self.assertEqual(len(title['warnings']), 2)

    def test_bad_spotlight_and_column_fall_back_with_a_warning(self):
        def bad(raw):
            raw['beats'][1]['spotlight'] = {'from': 'ינואר', 'to': 'יוני'}
            raw['beats'][1]['series']['valueColumn'] = 'Z'
        trend = self.board(bad)['beats'][1]
        self.assertEqual(trend['spotlight'], [3, 4])
        self.assertEqual(trend['series']['values'][-1], 43)
        self.assertEqual(len(trend['warnings']), 2)

    def test_brief_wins_and_flags_pass_through(self):
        board = self.board(brief='לצוות המוצר: מה למדנו')
        self.assertEqual((board['purpose'], board['purposeSource'], board['author']), ('לצוות המוצר: מה למדנו', 'brief', 'claude'))
        self.assertEqual([f['kind'] for f in board['flags']], ['unsupported', 'gap'])

    def test_nothing_usable_is_an_error(self):
        with self.assertRaises(claude_author.ClaudeError):
            self.board(lambda raw: raw.update(beats=[{'kind': 'title', 'headline': 'x', 'visual': '', 'notes': '', 'evidence': []}]))

    def test_extract_has_locators_and_no_image_bytes(self):
        text = claude_author.extract(self.mats)
        self.assertIn('L9: - מאי: נוסף מסך התחלה', text)
        self.assertIn('R2: A=ינואר | B=1200 | C=216 | D=18', text)
        self.assertIn('Slide 2: 21% מהעובדים פעילים בפברואר', text)
        self.assertIn('Not readable: אין ב־PDF טקסט', text)
        self.assertIn('Image: images/start-screen-may.png (1280x820 px)', text)


class JobTests(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix='slidestudio-claude-')
        os.environ['SLIDESTUDIO_DATA'] = self.data
        os.environ['SLIDESTUDIO_CLAUDE'] = str(HERE / 'fake_claude.py')
        os.environ['CLAUDECODE'] = '1'

    def tearDown(self):
        for key in ('SLIDESTUDIO_DATA', 'SLIDESTUDIO_CLAUDE', 'FAKE_CLAUDE', 'CLAUDECODE'):
            os.environ.pop(key, None)
        shutil.rmtree(self.data, ignore_errors=True)

    def start(self):
        files = [(p.name, p.read_bytes()) for p in sorted(FIXTURE.iterdir()) if p.suffix != '.json']
        return projects.create(files, '', 'stage', 'claude')['id']

    def wait(self, pid):
        for _ in range(200):
            project = projects.load(pid)
            if project['job']['state'] != 'running':
                return project
            time.sleep(.05)
        self.fail('job did not finish')

    def test_claude_job_writes_a_checked_storyboard(self):
        pid = self.start()
        project = self.wait(pid)
        self.assertEqual(project['job']['state'], 'done', project['job']['error'])
        self.assertEqual(project['storyboard']['author'], 'claude')
        events = [e['text'] for e in project['job']['events']]
        self.assertEqual(events[:4], ['Claude התחיל לעבוד', 'קורא את החומרים', 'מסתכל על home-april.png', 'מסתכל על start-screen-may.png'])
        self.assertEqual(events[-1], 'הלוח מוכן ונבדק מול הקבצים')
        deck = projects.approve(pid)['deck']
        self.assertEqual(deck['slides'][2]['focus'], {'x': 310, 'y': 251, 'w': 910, 'h': 92})
        self.assertEqual(deck['slides'][1]['headline'], 'השימוש ב־Pulse עלה פי 2.4 בחצי שנה')

    def test_claude_runs_locked_down_and_sees_only_the_extract(self):
        pid = self.start()
        self.wait(pid)
        seen = json.loads((projects.folder(pid) / 'claude' / 'fake-args.json').read_text(encoding='utf-8'))
        self.assertEqual((seen['tools'], seen['allowed'], seen['permission'], seen['sources']), ('Read', 'Read(./**)', 'dontAsk', 'project'))
        self.assertTrue(seen['strict_mcp'] and seen['schema'] and seen['no_persist'])
        self.assertEqual(json.loads(seen['settings']), {'disableAllHooks': True, 'autoMemoryEnabled': False})
        self.assertEqual(seen['files'], ['images/home-april.png', 'images/start-screen-may.png', 'materials.md'])
        self.assertFalse(seen['claudecode_env'], 'a nested Claude Code marker would change its behaviour')

    def test_not_signed_in_is_explained_and_rules_still_work(self):
        for mode in ('login', '401'):
            os.environ['FAKE_CLAUDE'] = mode
            pid = self.start()
            project = self.wait(pid)
            self.assertEqual(project['job']['state'], 'failed')
            self.assertIn('לא מחובר', project['job']['error'])
            self.assertIsNone(project['storyboard'])
        project = projects.draft(pid, 'rules')
        self.assertEqual(project['storyboard']['author'], 'rules')
        self.assertIsNone(project['job'])

    def test_cancel_stops_the_job(self):
        os.environ['FAKE_CLAUDE'] = 'slow'
        pid = self.start()
        for _ in range(100):
            if pid in projects.PROCS:
                break
            time.sleep(.05)
        projects.cancel(pid)
        project = self.wait(pid)
        self.assertEqual((project['job']['state'], project['job']['error']), ('failed', 'העבודה בוטלה.'))

    def test_no_claude_installed(self):
        os.environ['SLIDESTUDIO_CLAUDE'] = ''
        saved = os.environ.get('PATH', '')
        os.environ['PATH'] = ''
        try:
            self.assertFalse(claude_author.available()['available'])
            files = [(p.name, p.read_bytes()) for p in sorted(FIXTURE.iterdir()) if p.suffix != '.json']
            with self.assertRaises(projects.ProjectError):
                projects.create(files, '', 'stage', 'claude')
        finally:
            os.environ['PATH'] = saved


if __name__ == '__main__':
    unittest.main()
