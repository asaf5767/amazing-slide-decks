import json, os, sys, time, unittest, stat
from pathlib import Path
from unittest.mock import patch
from helpers import temp_root, ROOT
from studio import runner, deck, events

VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}


def fake_claude(root, code=0, body=''):
    path = root / ('fake-claude-%d.py' % code)
    path.write_text('#!%s\nimport sys, os, time, json\n%s\ntime.sleep(0.3)\nsys.exit(%d)\n' % (sys.executable, body, code))
    if os.name == 'nt':  # CreateProcess cannot launch a .py file via its shebang.
        launcher = path.with_suffix('.cmd')
        launcher.write_text(f'@"{sys.executable}" "%~dpn0.py"\n@exit /b %errorlevel%\n')
        return str(launcher)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


class RuleTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Windows process handles')
    def test_windows_pid_check_waits_without_signaling(self):
        import _winapi
        with patch('_winapi.OpenProcess', return_value=123) as opened, \
             patch('_winapi.WaitForSingleObject', side_effect=[_winapi.WAIT_TIMEOUT, 0]) as wait, \
             patch('_winapi.CloseHandle') as closed, patch('os.kill', side_effect=AssertionError('sent a signal')):
            self.assertTrue(runner._alive(42))
            self.assertFalse(runner._alive(42))
            opened.assert_called_with(_winapi.SYNCHRONIZE, False, 42)
            wait.assert_called_with(123, 0)
            self.assertEqual(closed.call_count, 2)

    def test_only_a_terminal_login_diagnostic_is_recognized(self):
        root = temp_root()
        message = 'Not logged in · Please run /login'
        error = {'type': 'result', 'is_error': True, 'result': message}
        with patch.object(runner, '_logs', return_value=root):
            for entry, expected in [(error, 'claude.login-required'),
                                    ({**error, 'is_error': False}, 'claude.failed'),
                                    ({**error, 'type': 'assistant'}, 'claude.failed'),
                                    ({**error, 'result': 'The user wrote: ' + message}, 'claude.failed')]:
                with self.subTest(entry=entry):
                    (root / 'claude-example.log').write_text(message + '\n' + json.dumps(entry) + '\n', encoding='utf-8')
                    self.assertEqual(runner._failure_reason('example'), expected)

    def test_allowed_rules_exact(self):
        rules = runner.allowed_rules('projects/abc', root='/studio')
        self.assertIn('Read(./**)', rules)
        self.assertIn('Edit(./projects/abc/**)', rules)
        bash = [r for r in rules if r.startswith('Bash(')]
        self.assertEqual(len(bash), len(runner.HELPERS) * 2)
        expected = Path('/studio/scripts/event.py').resolve().as_posix()
        self.assertIn(f'Bash(python3 "{expected}" *)', bash)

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
