import base64, json, os, unittest
from helpers import temp_root, LiveServer
from studio import deck, media, assemble

VALID = {"audience": "a", "length": 5, "purpose": "present", "tone": ""}
PNG = base64.b64encode(bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8cfc0f01f0005000201ff0d0a2db40000000049454e44ae426082')).decode()


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.pid = deck.create('t', 'he', 'm', VALID)

    def test_save_and_list(self):
        media.save(self.pid, 'photo.png', PNG)
        self.assertEqual([m['name'] for m in media.list_media(self.pid)], ['photo.png'])

    def test_name_sanitised(self):
        saved = media.save(self.pid, '../../evil name!.png', PNG)
        self.assertEqual(saved['name'], 'evil-name.png')

    def test_wrong_type_refused(self):
        with self.assertRaises(media.MediaError):
            media.save(self.pid, 'run.exe', PNG)

    def test_content_must_match_type(self):
        with self.assertRaises(media.MediaError):
            media.save(self.pid, 'fake.png', base64.b64encode(b'not an image').decode())

    def test_too_big_refused(self):  # Review Focus 5
        big = 'A' * (media.MAX_BYTES * 4 // 3 + 400)
        with self.assertRaises(media.MediaError) as ctx:
            media.save(self.pid, 'big.png', big)
        self.assertEqual(ctx.exception.key, 'media.too-big')

    def test_too_many_files(self):
        for k in range(media.MAX_FILES):
            media.save(self.pid, f'p{k}.png', PNG)
        with self.assertRaises(media.MediaError):
            media.save(self.pid, 'one-more.png', PNG)

    def test_assemble_inlines_media(self):
        media.save(self.pid, 'photo.png', PNG)
        deck.add_slide(self.pid, 'h', '<section class="slide"><img class="img-cover" src="media/photo.png" alt=""><div style="background-image:url(media/photo.png)"></div></section>')
        html = assemble.assemble(self.pid).read_text(encoding='utf-8')
        self.assertIn('src="data:image/png;base64,', html)
        self.assertNotIn('media/photo.png', html)

    def test_missing_media_reference_dropped(self):
        deck.add_slide(self.pid, 'h', '<section class="slide"><img src="media/nope.png" alt=""></section>')
        html = assemble.assemble(self.pid).read_text(encoding='utf-8')
        self.assertNotIn('media/nope.png', html)


class MediaApiTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        from test_runner import fake_claude
        os.environ['DECK_CLAUDE'] = fake_claude(self.root, 0)
        self.live = LiveServer()

    def tearDown(self):
        self.live.close()
        os.environ.pop('DECK_CLAUDE', None)

    def test_new_deck_with_media_saved_before_run(self):
        body = {'title': 'x', 'lang': 'he', 'material': 'm', 'choices': VALID,
                'media': [{'name': 'logo.png', 'data': PNG, 'role': 'logo'}, {'name': 'team.png', 'data': PNG}]}
        status, raw = self.live.request('POST', '/api/new-deck', body)
        self.assertEqual(status, 200, raw)
        pid = json.loads(raw)['id']
        names = sorted(m['name'] for m in media.list_media(pid))
        self.assertEqual(names, ['logo.png', 'team.png'])

    def test_new_deck_bad_media_refused_whole(self):
        body = {'title': 'x', 'lang': 'he', 'material': 'm', 'choices': VALID, 'media': [{'name': 'a.exe', 'data': PNG}]}
        status, raw = self.live.request('POST', '/api/new-deck', body)
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(raw)['error'], 'media.bad-type')


if __name__ == '__main__':
    unittest.main()
