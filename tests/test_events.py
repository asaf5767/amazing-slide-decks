import os, unittest, subprocess, sys, json
from pathlib import Path
from helpers import temp_root, ROOT
from studio import events


class EventTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.d = self.root / 'projects' / 'abc'
        self.d.mkdir(parents=True)
        os.environ.pop('STUDIO_JOB_DIR', None)

    def test_seq_increments(self):
        events.append(self.d, 'material', items=3)
        events.append(self.d, 'idea', text='א')
        self.assertEqual([e['seq'] for e in events.read(self.d)], [1, 2])

    def test_has_time(self):
        self.assertIn('t', events.append(self.d, 'material', items=1))

    def test_unknown_type_rejected(self):
        with self.assertRaises(events.EventError):
            events.append(self.d, 'progress', pct=50)

    def test_missing_field_rejected(self):
        with self.assertRaises(events.EventError):
            events.append(self.d, 'slide_written', i=1)

    def test_read_after(self):
        events.append(self.d, 'material', items=3)
        events.append(self.d, 'idea', text='א')
        self.assertEqual([e['type'] for e in events.read(self.d, after_seq=1)], ['idea'])

    def test_read_missing_file_is_empty(self):
        self.assertEqual(events.read(self.d), [])

    def test_outside_job_dir_refused(self):
        os.environ['STUDIO_JOB_DIR'] = str(self.root / 'projects' / 'other')
        (self.root / 'projects' / 'other').mkdir()
        try:
            with self.assertRaises(events.EventError):
                events.append(self.d, 'material', items=1)
        finally:
            os.environ.pop('STUDIO_JOB_DIR')

    def test_long_text_clipped(self):
        e = events.append(self.d, 'idea', text='x' * 1000)
        self.assertLessEqual(len(e['text']), events.MAX_TEXT)

    def test_cli(self):
        out = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'event.py'), str(self.d), 'outline',
                              json.dumps({'slides': [{'i': 1, 'headline': 'שלום'}]})],
                             capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(ROOT)})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(events.read(self.d)[0]['slides'][0]['headline'], 'שלום')

    def test_cli_bad_json_exit_2(self):
        out = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'event.py'), str(self.d), 'outline', '{nope'],
                             capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(ROOT)})
        self.assertEqual(out.returncode, 2)


if __name__ == '__main__':
    unittest.main()


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.d = self.root / 'projects' / 'abc'
        self.d.mkdir(parents=True)

    def test_cli_idea_list(self):
        out = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'event.py'), str(self.d), 'idea',
                              json.dumps(['א', 'ב', 'ג'])], capture_output=True, text=True,
                             env={**os.environ, 'PYTHONPATH': str(ROOT)})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual([e['text'] for e in events.read(self.d)], ['א', 'ב', 'ג'])
