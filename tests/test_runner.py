import json, os, sys, time, unittest, stat
from pathlib import Path
from helpers import temp_root, ROOT
from studio import runner, deck, events

VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}


def fake_claude(root, code=0, body=''):
    path = root / ('fake-claude-%d.py' % code)
    path.write_text('#!%s\nimport sys, os, time, json\n%s\ntime.sleep(0.3)\nsys.exit(%d)\n' % (sys.executable, body, code))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


class RuleTests(unittest.TestCase):
    def test_allowed_rules_exact(self):
        rules = runner.allowed_rules('projects/abc', root='/studio')
        self.assertIn('Read(./**)', rules)
        self.assertIn('Edit(./projects/abc/**)', rules)
        bash = [r for r in rules if r.startswith('Bash(')]
        self.assertEqual(len(bash), len(runner.HELPERS) * 2)
        self.assertIn('Bash(python3 "/studio/scripts/event.py" *)', bash)

    def test_denied_rules(self):
        rules = runner.denied_rules('projects/abc')
        self.assertIn('Read(.env)', rules)
        self.assertIn('Edit(./projects/abc/choice.json)', rules)
        self.assertIn('Edit(./projects/abc/**/*.js)', rules)
        self.assertIn('Bash(cat:*)', rules)

    def test_command(self):
        cmd = runner.command_for('/bin/claude', 'projects/abc', 'plan', 'he', root='/studio')
        prompt = cmd[2]
        self.assertTrue(prompt.startswith('/build-deck projects/abc plan'))
        self.assertIn('Hebrew', prompt)
        self.assertIn('--permission-mode', cmd)
        self.assertEqual(cmd[cmd.index('--permission-mode') + 1], 'dontAsk')

    def test_bad_mode(self):
        with self.assertRaises(runner.RunnerError):
            runner.command_for('/bin/claude', 'projects/abc', 'party', 'he')


class StartTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.pid = deck.create('t', 'he', 'm', VALID)

    def wait(self, job):
        for _ in range(100):
            st = runner.status(job)
            if st['state'] != 'running':
                return st
            time.sleep(0.1)
        return runner.status(job)

    def test_successful_run(self):
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        job = runner.start(self.pid, 'plan')['job']
        self.assertEqual(self.wait(job)['state'], 'done')

    def test_failed_run_appends_failed_event(self):  # Review Focus 3
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 1)
        job = runner.start(self.pid, 'plan')['job']
        self.assertEqual(self.wait(job)['state'], 'failed')
        self.assertEqual(events.read(deck.folder(self.pid))[-1]['type'], 'failed')

    def test_busy(self):
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        runner.start(self.pid, 'plan')
        with self.assertRaises(runner.RunnerError) as ctx:
            runner.start(self.pid, 'plan')
        self.assertEqual(ctx.exception.status, 409)

    def test_child_gets_job_dir(self):
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0, "open(os.environ['STUDIO_JOB_DIR'] + '/seen.txt','w').write('ok')")
        job = runner.start(self.pid, 'plan')['job']
        self.wait(job)
        self.assertTrue((deck.folder(self.pid) / 'seen.txt').is_file())

    def test_latest(self):
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        job = runner.start(self.pid, 'plan')['job']
        self.assertEqual(runner.latest(self.pid)['job'], job)

    def tearDown(self):
        os.environ.pop('DECK_CLAUDE', None)


if __name__ == '__main__':
    unittest.main()
