"""Unit and API tests for the studio loop. Run: python -m unittest discover -s slidestudio/tests -t ."""
import base64
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from slidestudio import author, materials, projects, server

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures' / 'pulse'


def sample_materials():
    return [materials.read(p.name, p.read_bytes()) for p in sorted(FIXTURE.iterdir()) if p.suffix != '.json']


class MaterialsTests(unittest.TestCase):
    def setUp(self):
        self.read = {m['file']: m for m in sample_materials()}

    def test_every_sample_file_is_read_or_explained(self):
        self.assertEqual({f: m['status'] for f, m in self.read.items()}, {
            'adoption.xlsx': 'read', 'home-april.png': 'read', 'notes.md': 'read', 'nps-survey-scan.pdf': 'unread',
            'pulse-q1-review.pptx': 'read', 'start-screen-may.png': 'read'})
        self.assertIn('סריקה', self.read['nps-survey-scan.pdf']['reason'])

    def test_spreadsheet_rows_and_old_deck_text(self):
        rows = self.read['adoption.xlsx']['sheets'][0]['rows']
        self.assertEqual(rows[0][3], 'שיעור פעילים (%)')
        self.assertEqual([r[3] for r in rows[1:]], ['18', '21', '23', '28', '38', '43'])
        self.assertEqual(self.read['pulse-q1-review.pptx']['slides'][1]['texts'][0], '21% מהעובדים פעילים בפברואר')

    def test_image_size_and_type_checks(self):
        self.assertEqual((self.read['start-screen-may.png']['width'], self.read['start-screen-may.png']['height']), (1280, 820))
        jpeg = b'\xff\xd8\xff\xc0\x00\x11\x08\x00\x40\x00\x80\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01'
        self.assertEqual(materials.image_size(jpeg, '.jpg'), (128, 64))
        self.assertEqual(materials.read('fake.png', b'not a png')['status'], 'unread')

    def test_csv_unknown_type_broken_zip_and_names(self):
        csv_item = materials.read('a.csv', 'חודש,שיעור\nינואר,10%\nפברואר,12%\n'.encode('utf-8'))
        self.assertEqual(csv_item['sheets'][0]['rows'][2], ['פברואר', '12%'])
        self.assertIn('עוד לא נתמך', materials.read('talk.m4a', b'x')['reason'])
        self.assertEqual(materials.read('bad.xlsx', b'PK\x03\x04broken')['status'], 'unread')
        self.assertEqual(materials.safe_name('../../etc/pass<wd>.md'), 'pass_wd_.md')

    def test_percent_formatted_cells_become_percent_values(self):
        from openpyxl import Workbook
        book = Workbook()
        book.active.append(['month', 'rate'])
        for label, v in [('Jan', .1), ('Feb', .15), ('Mar', .2)]:
            book.active.append([label, v])
            book.active.cell(book.active.max_row, 2).number_format = '0%'
        blob = io.BytesIO()
        book.save(blob)
        rows = materials.read('r.xlsx', blob.getvalue())['sheets'][0]['rows']
        self.assertEqual([r[1] for r in rows[1:]], ['10%', '15%', '20%'])

    def test_zip_bomb_is_refused(self):
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('xl/workbook.xml', b'0' * (materials.MAX_UNZIPPED + 1))
        self.assertEqual(materials.read('big.xlsx', blob.getvalue())['status'], 'unread')


class AuthorTests(unittest.TestCase):
    def setUp(self):
        self.mats = sample_materials()
        self.board = author.draft_storyboard(self.mats)

    def test_story_and_inferred_purpose(self):
        self.assertEqual([b['kind'] for b in self.board['beats']], ['title', 'trend', 'evidence', 'list'])
        self.assertEqual(self.board['purpose'], 'לעזור לצוות ההנהלה להחליט אם להרחיב את Pulse לכל החברה')
        self.assertEqual(self.board['purposeSource'], 'inferred')
        self.assertEqual(self.board['beats'][1]['headline'], 'השימוש ב־Pulse יותר מהוכפל')
        self.assertEqual(self.board['beats'][2]['headline'], 'במאי נוסף מסך התחלה למשתמשים חדשים')
        self.assertEqual(self.board['beats'][3]['headline'], 'שלושה דברים לבדוק לפני ההחלטה')

    def test_every_beat_cites_its_sources(self):
        trend = self.board['beats'][1]['evidence'][0]
        self.assertEqual(trend['file'], 'adoption.xlsx')
        self.assertIn('שורות 2–7', trend['where'])
        self.assertEqual(trend['quote'], 'ינואר 18%, פברואר 21%, מרץ 23%, אפריל 28%, מאי 38%, יוני 43%')
        self.assertEqual({e['file'] for e in self.board['beats'][2]['evidence']}, {'notes.md', 'start-screen-may.png', 'adoption.xlsx'})

    def test_unsupported_claims_are_flagged_and_kept_out(self):
        flags = {f['claim']: f for f in self.board['flags']}
        self.assertEqual(flags['המסך החדש הכפיל את השימוש']['kind'], 'unsupported')
        self.assertIn('nps-survey-scan.pdf', flags['NPS עלה ל־62 לפי הסקר האחרון']['why'])
        deck_text = json.dumps(author.build_deck(self.board, self.mats), ensure_ascii=False)
        self.assertNotIn('הכפיל', deck_text)
        self.assertNotIn('62', deck_text)

    def test_deck_uses_real_values_and_edited_headlines(self):
        self.board['beats'][1]['headline'] = 'פי 2.4 יותר משתמשים פעילים'
        deck = author.build_deck(self.board, self.mats)
        trend = deck['slides'][1]
        self.assertEqual(trend['headline'], 'פי 2.4 יותר משתמשים פעילים')
        self.assertEqual([p['value'] for p in trend['series']], [18, 21, 23, 28, 38, 43])
        self.assertEqual(trend['jump'], [3, 4])
        self.assertEqual(deck['slides'][2]['focus'], {'x': 310, 'y': 251, 'w': 910, 'h': 92})

    def test_unknown_screenshot_gets_no_invented_highlight(self):
        for m in self.mats:
            if m['file'] == 'start-screen-may.png':
                m['sha256'] = '0' * 64
        deck = author.build_deck(author.draft_storyboard(self.mats), self.mats)
        self.assertIsNone(deck['slides'][2]['focus'])
        self.assertIsNone(deck['slides'][2]['click'])

    def test_no_series_is_explained(self):
        with self.assertRaises(author.AuthorError):
            author.draft_storyboard([m for m in self.mats if m.get('kind') != 'table'])


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix='slidestudio-test-')
        os.environ['SLIDESTUDIO_DATA'] = self.data
        self.httpd = server.serve(0)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.httpd.server_address[1]}'

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        os.environ.pop('SLIDESTUDIO_DATA', None)
        shutil.rmtree(self.data, ignore_errors=True)

    def call(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode('utf-8')
        req = urllib.request.Request(self.base + path, data=data, headers={'Content-Type': 'application/json', **(headers or {})})
        try:
            with urllib.request.urlopen(req) as res:
                raw = res.read()
                return res.status, (json.loads(raw) if res.headers.get_content_type() == 'application/json' else raw.decode('utf-8'))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_full_loop_over_http(self):
        files = [{'name': p.name, 'data': base64.b64encode(p.read_bytes()).decode()} for p in sorted(FIXTURE.iterdir()) if p.suffix != '.json']
        status, project = self.call('/api/projects', {'files': files, 'brief': ''})
        self.assertEqual(status, 201)
        pid = project['id']
        self.assertNotIn('materials', project)
        status, html = self.call(f'/preview/{pid}?mode=stage')
        self.assertIn('"value": 43', html)
        status, project = self.call(f'/api/projects/{pid}/storyboard', {'beat': 'b2', 'headline': 'השימוש עלה פי 2.4'})
        self.assertEqual(project['storyboard']['beats'][1]['headline'], 'השימוש עלה פי 2.4')
        self.assertEqual(self.call(f'/deck/{pid}')[0], 409)
        status, project = self.call(f'/api/projects/{pid}/approve', {})
        before = project['deck']['slides']
        self.assertEqual(before[1]['headline'], 'השימוש עלה פי 2.4')
        status, project = self.call(f'/api/projects/{pid}/slide', {'slide': 's3', 'fields': {'headline': 'במאי הוספנו מסך התחלה'}})
        after = project['deck']['slides']
        self.assertEqual(after[2]['headline'], 'במאי הוספנו מסך התחלה')
        self.assertEqual([s for n, s in enumerate(after) if n != 2], [s for n, s in enumerate(before) if n != 2])
        status, html = self.call(f'/deck/{pid}')
        self.assertIn('data:image/png;base64,', html)
        self.assertIn("default-src 'none'", html)
        self.assertNotIn('http://', html.split('<script>')[0])

    def test_refusals(self):
        status, project = self.call('/api/sample', {})
        pid = project['id']
        self.assertEqual(self.call(f'/api/projects/{pid}/slide', {'slide': 's1', 'fields': {'headline': 'x'}})[0], 409)
        self.call(f'/api/projects/{pid}/approve', {})
        self.assertEqual(self.call(f'/api/projects/{pid}/slide', {'slide': 's2', 'fields': {'series': []}})[0], 400)
        self.assertEqual(self.call(f'/api/projects/{pid}/slide', {'slide': 's9', 'fields': {}})[0], 404)
        self.assertEqual(self.call('/api/projects/../../etc')[0], 404)
        self.assertEqual(self.call(f'/api/projects/{pid}/mode', {'mode': 'stage'}, {'Origin': 'http://evil.example'})[0], 403)
        self.assertEqual(self.call(f'/api/projects/{pid}', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.call('/api/projects', {'files': [{'name': 'a.md', 'data': '%%%'}]})[0], 400)


if __name__ == '__main__':
    unittest.main()
