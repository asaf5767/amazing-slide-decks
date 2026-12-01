import json, os, sys, time, unittest
from unittest.mock import patch
from helpers import temp_root, LiveServer
from studio import deck, demo, events
from test_runner import fake_claude

NEW = {'title': 'מצגת', 'lang': 'he', 'material': 'חומר על הנושא',
       'choices': {'audience': 'צוות', 'length': 6, 'purpose': 'present', 'tone': 'חם'}}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        self.live = LiveServer()

    def tearDown(self):
        self.live.close()
        os.environ.pop('DECK_CLAUDE', None)

    def post(self, path, body):
        status, raw = self.live.request('POST', path, body)
        return status, json.loads(raw or b'{}')

    def get(self, path):
        status, raw = self.live.request('GET', path)
        return status, json.loads(raw or b'{}')

    def new(self):
        status, body = self.post('/api/new-deck', NEW)
        self.assertEqual(status, 200, body)
        return body['id']

    def test_demo_opens_independent_local_projects_without_a_worker_or_browser(self):
        with patch('subprocess.Popen', side_effect=AssertionError('demo started a subprocess')):
            status, first = self.post('/api/demo', {})
            self.assertEqual(status, 200, first)
            status, second = self.post('/api/demo', {'id': first['id'], 'source': 'other'})
            self.assertEqual(status, 200, second)
        pid = first['id']
        self.assertNotEqual(pid, second['id'])
        folder = deck.folder(pid)
        expected = {'deck.json', 'material.md', 'directions.json', 'outline.json', 'choice.json', 'events.jsonl',
                    *[f'slides/{n:02d}.html' for n in range(1, 7)],
                    *[f'directions/{k}.html' for k in 'abc'], *[f'out/directions/{k}.html' for k in 'abc']}
        self.assertEqual({p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}, expected)
        source_events = (demo.SOURCE / 'events.jsonl').read_bytes()
        self.assertEqual((folder / 'events.jsonl').read_bytes(), source_events)
        status, history = self.get(f'/api/events?project={pid}')
        self.assertEqual((status, history['job'], history['events'][-1]['type']), (200, None, 'done'))
        for k in 'abc':
            status, html = self.live.request('GET', f'/deck-files/{pid}/out/directions/{k}.html')
            self.assertEqual(status, 200)
            self.assertIn(f'data-deck="{pid}"'.encode(), html)
            self.assertIn(b'deck-stage', html)
        self.assertEqual(self.post('/api/notes', {'project': pid, 'i': 1, 'notes': 'Only in this copy'})[0], 200)
        self.assertIn(b'Only in this copy', self.live.request('GET', f'/present/{pid}')[1])
        self.assertNotEqual(deck.load(second['id'])['slides'][0]['notes'], 'Only in this copy')

    def test_missing_demo_does_not_leave_an_empty_deck(self):
        with patch.object(demo, 'SOURCE', self.root / 'absent'):
            status, body = self.post('/api/demo', {})
        self.assertEqual((status, body['error']), (500, 'demo.unavailable'))
        self.assertEqual(list((self.root / 'projects').iterdir()), [])

    def test_logged_out_new_deck_has_actionable_failure(self):
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 1, "print('Not logged in \\u00b7 Please run /login')")
        pid = self.new()
        self._wait_idle(pid)
        result = self.get(f'/api/events?project={pid}')[1]
        self.assertEqual(result['job']['state'], 'failed')
        self.assertEqual(result['events'][-1]['reason'], 'claude.login-required')

    def test_new_deck_starts_plan(self):
        pid = self.new()
        status, body = self.get(f'/api/deck?id={pid}')
        self.assertEqual(status, 200)
        self.assertEqual(body['deck']['title'], 'מצגת')
        self.assertEqual(body['job']['mode'], 'plan')

    def test_new_deck_bad_choices(self):
        status, body = self.post('/api/new-deck', {**NEW, 'choices': {**NEW['choices'], 'length': 2}})
        self.assertEqual(status, 400)
        self.assertEqual(body['error'], 'deck.bad-length')

    def test_events_after(self):
        pid = self.new()
        folder = deck.folder(pid)
        events.append(folder, 'material', items=2)
        events.append(folder, 'idea', text='א')
        status, body = self.get(f'/api/events?project={pid}&after=1')
        self.assertEqual(status, 200)
        self.assertEqual([e['type'] for e in body['events']], ['idea'])
        self.assertIn('job', body)

    def _wait_idle(self, pid):
        for _ in range(60):
            if self.get(f'/api/deck?id={pid}')[1]['job']['state'] != 'running':
                return
            time.sleep(0.1)

    def test_direction_before_directions_conflict(self):
        pid = self.new()
        self._wait_idle(pid)
        status, body = self.post('/api/direction', {'project': pid, 'pick': 'a'})
        self.assertEqual(status, 409)

    def test_direction_bad_pick(self):
        pid = self.new()
        status, _ = self.post('/api/direction', {'project': pid, 'pick': 'd'})
        self.assertEqual(status, 400)

    def test_direction_sets_look_and_starts_build(self):
        pid = self.new()
        self._wait_idle(pid)
        events.append(deck.folder(pid), 'directions', a={'look': 'ink-paper', 'preview': 'out/directions/a.html'},
                      b={'look': 'night-signal', 'preview': 'out/directions/b.html'},
                      c={'look': 'poster-grid', 'preview': 'out/directions/c.html'})
        status, body = self.post('/api/direction', {'project': pid, 'pick': 'b', 'note': 'יותר כהה'})
        self.assertEqual(status, 200, body)
        self.assertEqual(deck.load(pid)['look'], 'night-signal')
        choice = json.loads((deck.folder(pid) / 'choice.json').read_text(encoding='utf-8'))
        self.assertEqual(choice, {'pick': 'b', 'note': 'יותר כהה'})
        self.assertEqual(self.get(f'/api/deck?id={pid}')[1]['job']['mode'], 'build')

    def test_deck_files_only_out_folder(self):
        pid = self.new()
        out = deck.folder(pid) / 'out' / 'directions'
        out.mkdir(parents=True)
        (out / 'a.html').write_text('<html>x</html>', encoding='utf-8')
        status, _ = self.live.request('GET', f'/deck-files/{pid}/out/directions/a.html')
        self.assertEqual(status, 200)
        status, _ = self.live.request('GET', f'/deck-files/{pid}/deck.json')
        self.assertEqual(status, 404)
        status, _ = self.live.request('GET', f'/deck-files/{pid}/out/../deck.json')
        self.assertEqual(status, 404)

    def test_present_assembles(self):
        pid = self.new()
        deck.add_slide(pid, 'h', '<section class="slide"><h1>שלום</h1></section>')
        status, raw = self.live.request('GET', f'/present/{pid}')
        self.assertEqual(status, 200)
        self.assertIn(b'dir="rtl"', raw)

    def test_live_views_work_while_offline_export_is_open(self):
        from studio import assemble
        pid = deck.create('Talk', 'he', 'Brief', NEW['choices'])
        deck.add_slide(pid, 'Old', '<section class="slide">Old headline</section>')
        saved = assemble.assemble(pid)
        with saved.open('rb') as offline:
            deck.replace_slide(pid, 1, 'New', '<section class="slide">New headline</section>')
            for view in ('', '?presenter=1', '?edit=1'):
                status, raw = self.live.request('GET', f'/present/{pid}{view}')
                self.assertEqual(status, 200)
                self.assertIn(b'New headline', raw)
            self.assertIn(b'Old headline', offline.read())
        self.assertIn(b'Old headline', saved.read_bytes())

    def test_looks(self):
        status, body = self.get('/api/looks')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(body), 3)

    def test_unknown_deck_404(self):
        status, _ = self.get('/api/deck?id=000000000000')
        self.assertEqual(status, 404)


if __name__ == '__main__':
    unittest.main()
