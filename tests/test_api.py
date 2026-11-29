import json, os, sys, time, unittest
from helpers import temp_root, LiveServer
from studio import deck, events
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

    def test_looks(self):
        status, body = self.get('/api/looks')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(body), 3)

    def test_unknown_deck_404(self):
        status, _ = self.get('/api/deck?id=000000000000')
        self.assertEqual(status, 404)


if __name__ == '__main__':
    unittest.main()
