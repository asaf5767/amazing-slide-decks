import json, os, unittest
from helpers import temp_root, LiveServer
from studio import editing, deck, runner

SLIDE = ('<section class="slide l-grid"><p class="kicker"><span class="num">01</span> פתיחה</p>'
         '<h2 class="headline md" data-anim="words">ה-AI הזיז את <span class="accent">העבודה</span></h2>'
         '<div class="cards"><div class="card"><i data-icon="target" class="icon-lg"></i><h3>מטרה</h3><p>להגדיר.</p></div></div>'
         '<figure class="viz" data-viz="flow" data-data=\'{"steps":["א","ב"]}\'></figure>'
         '<div class="meta"><span>אסף</span><span>2027</span></div></section>')


class EditingTests(unittest.TestCase):
    def test_editable_order(self):
        texts = [t for _, t in editing.editable_texts(SLIDE)]
        self.assertEqual(texts, ['01 פתיחה', 'ה-AI הזיז את העבודה', 'מטרה', 'להגדיר.', 'אסף', '2027'])

    def test_component_text_not_editable(self):  # Review Focus 2
        texts = [t for _, t in editing.editable_texts(SLIDE)]
        self.assertNotIn('א', texts)

    def test_edit_keeps_accent_drops_bdi(self):  # Review Focus 1
        out = editing.apply_text_edits(SLIDE, [{'n': 1, 'html': 'ה-<bdi>AI</bdi> שינה את <span class="accent">הכול</span>'}])
        self.assertIn('ה-AI שינה את <span class="accent">הכול</span>', out)
        self.assertIn('data-anim="words"', out)
        self.assertIn('data-viz="flow"', out)

    def test_edit_strips_unsafe_markup(self):
        out = editing.apply_text_edits(SLIDE, [{'n': 2, 'html': '<img src=x onerror=alert(1)>יעד<script>x</script>'}])
        self.assertNotIn('<img', out)
        self.assertNotIn('onerror', out)
        self.assertIn('<h3>יעד', out)

    def test_runtime_split_words_removed(self):
        out = editing.apply_text_edits(SLIDE, [{'n': 1, 'html': '<span class="w"><span class="wi">שלום</span></span> <span class="w"><span class="wi">עולם</span></span>'}])
        self.assertIn('data-anim="words">שלום עולם</h2>', out)

    def test_bad_index(self):
        with self.assertRaises(editing.EditError):
            editing.apply_text_edits(SLIDE, [{'n': 40, 'html': 'x'}])


VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}


class EditorApiTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        from test_runner import fake_claude
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        self.live = LiveServer()
        self.pid = deck.create('t', 'he', 'm', VALID)
        for k in range(3):
            deck.add_slide(self.pid, f'h{k}', SLIDE.replace('פתיחה', f'שקף {k}'))

    def tearDown(self):
        self.live.close()
        os.environ.pop('DECK_CLAUDE', None)

    def post(self, path, body):
        status, raw = self.live.request('POST', path, body)
        return status, json.loads(raw or b'{}')

    def test_slides_route(self):
        status, raw = self.live.request('GET', f'/api/slides?id={self.pid}')
        body = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(len(body['slides']), 3)
        self.assertIn('editable', body['slides'][0])

    def test_slide_text(self):
        status, _ = self.post('/api/slide-text', {'project': self.pid, 'i': 2, 'edits': [{'n': 2, 'html': 'יעד חדש'}]})
        self.assertEqual(status, 200)
        html = (deck.folder(self.pid) / 'slides' / '02.html').read_text(encoding='utf-8')
        self.assertIn('<h3>יעד חדש</h3>', html)

    def test_notes(self):
        self.post('/api/notes', {'project': self.pid, 'i': 1, 'notes': 'לפתוח בשאלה'})
        self.assertEqual(deck.load(self.pid)['slides'][0]['notes'], 'לפתוח בשאלה')

    def test_reorder(self):
        ids = [s['id'] for s in deck.load(self.pid)['slides']]
        status, _ = self.post('/api/reorder', {'project': self.pid, 'order': [ids[2], ids[0], ids[1]]})
        self.assertEqual(status, 200)
        self.assertEqual([s['id'] for s in deck.load(self.pid)['slides']], [ids[2], ids[0], ids[1]])

    def test_reorder_partial_refused(self):  # Review Focus 3
        ids = [s['id'] for s in deck.load(self.pid)['slides']]
        status, _ = self.post('/api/reorder', {'project': self.pid, 'order': ids[:2]})
        self.assertEqual(status, 400)
        self.assertEqual(len(deck.load(self.pid)['slides']), 3)

    def test_delete_keeps_at_least_one(self):
        self.post('/api/delete-slide', {'project': self.pid, 'i': 1})
        self.post('/api/delete-slide', {'project': self.pid, 'i': 1})
        status, _ = self.post('/api/delete-slide', {'project': self.pid, 'i': 1})
        self.assertEqual(status, 400)
        self.assertEqual(len(deck.load(self.pid)['slides']), 1)

    def test_look_switch(self):
        status, _ = self.post('/api/look', {'project': self.pid, 'look': 'poster-grid'})
        self.assertEqual(status, 200)
        self.assertEqual(deck.load(self.pid)['look'], 'poster-grid')
        status, _ = self.post('/api/look', {'project': self.pid, 'look': 'nope'})
        self.assertEqual(status, 404)

    def test_ask_starts_notes_run(self):
        status, body = self.post('/api/ask', {'project': self.pid, 'notes': [{'i': 2, 'note': 'יותר ויזואלי'}]})
        self.assertEqual(status, 200, body)
        saved = json.loads((deck.folder(self.pid) / 'notes.json').read_text(encoding='utf-8'))
        self.assertEqual(saved, [{'i': 2, 'note': 'יותר ויזואלי'}])
        self.assertEqual(runner.latest(self.pid)['mode'], 'notes')


if __name__ == '__main__':
    unittest.main()
