import json, unittest
from helpers import temp_root, LiveServer


class ServeTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.live = LiveServer()

    def tearDown(self):
        self.live.close()

    def test_decks_empty(self):
        status, body = self.live.request('GET', '/api/decks')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), [])

    def test_wrong_host_refused(self):
        status, _ = self.live.request('GET', '/api/decks', headers={'Host': 'evil.example:80'})
        self.assertEqual(status, 403)

    def test_cross_origin_post_refused(self):
        status, _ = self.live.request('POST', '/api/new-deck', {}, headers={'Origin': 'http://evil.example'})
        self.assertEqual(status, 403)

    def test_ui_served(self):
        status, body = self.live.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'<html', body)


if __name__ == '__main__':
    unittest.main()


class StaticTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.live = LiveServer()

    def tearDown(self):
        self.live.close()

    def test_font_served(self):
        status, body = self.live.request('GET', '/assets/fonts/heebo-100-900-hebrew.woff')
        self.assertEqual(status, 200)
        self.assertGreater(len(body), 1000)

    def test_font_traversal_refused(self):
        status, _ = self.live.request('GET', '/assets/fonts/../../studio/serve.py')
        self.assertEqual(status, 404)

    def test_gsap_served(self):
        status, body = self.live.request('GET', '/vendor/gsap.min.js')
        self.assertEqual(status, 200)
        self.assertIn(b'GSAP', body)
