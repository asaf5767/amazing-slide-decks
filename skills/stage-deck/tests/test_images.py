"""Pictures: formats, phone rotation, location data, shrinking, HEIC, logos and the gallery.
python -m unittest discover -s tests   (from the skill folder)

HEIC tests need pillow-heif and are skipped without it; render tests need Node 22+ and Chrome."""
import base64
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402
import image_fixtures  # noqa: E402
import images  # noqa: E402
import materials  # noqa: E402

try:
    import pillow_heif  # noqa: F401
    HEIC = True
except ImportError:
    HEIC = False
from PIL import Image  # noqa: E402

DECK = json.loads((SKILL / 'tests' / 'images.deck.json').read_text(encoding='utf-8'))


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix='stage-deck-images-'))
        image_fixtures.make(cls.dir, heic=HEIC)
        cls.read = {p.name: materials.read(p.name, p.read_bytes()) for p in cls.dir.iterdir()}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_formats_and_sizes(self):
        r = self.read
        self.assertEqual((r['workshop.webp']['width'], r['workshop.webp']['height'], r['workshop.webp']['mime']), (1600, 1000, 'image/webp'))
        self.assertTrue(r['loading.gif']['animated'])
        self.assertEqual((r['acme-logo.svg']['width'], r['acme-logo.svg']['height']), (360, 100))
        self.assertEqual((r['phone-checkout.png']['width'], r['phone-checkout.png']['height']), (1170, 2532))

    def test_sideways_phone_photo_reports_upright_size_and_location(self):
        photo = self.read['team-day.jpg']
        self.assertEqual((photo['width'], photo['height'], photo['orientation'], photo['gps']), (1512, 2016, 6, True))

    @unittest.skipUnless(HEIC, 'needs pillow-heif')
    def test_heic_is_read(self):
        self.assertEqual((self.read['IMG_0412.HEIC']['status'], self.read['IMG_0412.HEIC']['width']), ('read', 4032))

    def test_heic_without_pillow_heif_says_what_to_install(self):
        blob = b'\x00\x00\x00\x18ftypheic' + b'\x00' * 64
        with mock.patch.dict(sys.modules, {'pillow_heif': None}):
            item = materials.read('IMG_1.HEIC', blob)
        self.assertEqual(item['status'], 'unread')
        self.assertIn('pip install pillow-heif', item['reason'])

    def test_broken_and_sizeless_images_are_reported(self):
        self.assertIn('not a valid', materials.read('x.webp', b'RIFF0000WEBPjunk')['reason'])
        self.assertIn('without a size', materials.read('x.svg', b'<svg xmlns="http://www.w3.org/2000/svg"/>')['reason'])

    def test_prepare_turns_upright_shrinks_and_removes_location(self):
        item = self.read['team-day.jpg']
        mime, data, notes, _ = images.prepare((self.dir / 'team-day.jpg').read_bytes(), item, 'photo')
        out = Image.open(io.BytesIO(data))
        self.assertEqual((mime, out.size), ('image/jpeg', (1512, 2016)))
        self.assertNotIn(0x8825, out.getexif())
        self.assertNotIn(0x0112, out.getexif())
        self.assertIn('removed its location data', notes)
        big = self.read['offsite.jpg']
        mime, data, notes, _ = images.prepare((self.dir / 'offsite.jpg').read_bytes(), big, 'gallery')
        self.assertEqual(max(Image.open(io.BytesIO(data)).size), 1600)
        self.assertLess(len(data), big['size'])

    def test_small_clean_images_and_svg_pass_through(self):
        for name, role in (('phone-checkout.png', 'shot'), ('acme-logo.svg', 'logo'), ('loading.gif', 'gallery')):
            blob = (self.dir / name).read_bytes()
            mime, data, _, _ = images.prepare(blob, self.read[name], role)
            self.assertEqual((mime, data), (self.read[name]['mime'], blob), name)

    def test_without_pillow_originals_are_kept(self):
        blob = (self.dir / 'team-day.jpg').read_bytes()
        with mock.patch.dict(sys.modules, {'PIL': None}):
            mime, data, notes, _ = images.prepare(blob, self.read['team-day.jpg'], 'photo')
        self.assertEqual((mime, data), ('image/jpeg', blob))
        self.assertIn('Pillow is not installed', notes[0])

    def test_logo_tone(self):
        png = self.read['acme-logo.png']
        self.assertEqual(images.prepare((self.dir / 'acme-logo.png').read_bytes(), png, 'logo')[3], 'dark')
        self.assertEqual(images._svg_tone(b'<svg><path fill="#ffffff"/></svg>'), 'light')
        self.assertEqual(images._svg_tone((self.dir / 'acme-logo.svg').read_bytes()), 'dark')

    def build_deck(self, deck):
        mats = build.Materials(self.dir)
        rep = build.Report()
        resolved = build.build(json.loads(json.dumps(deck)), mats, rep)
        return resolved, rep, mats

    @unittest.skipUnless(HEIC, 'needs pillow-heif')
    def test_image_deck_builds_clean_with_logo_and_gallery(self):
        resolved, rep, mats = self.build_deck(DECK)
        self.assertEqual(rep.errors, [])
        self.assertEqual([w for w in rep.warnings if 'loading.gif' not in w], [])
        self.assertEqual(resolved['logo']['image'], 'acme-logo.png')
        gallery = next(s for s in resolved['slides'] if s['kind'] == 'gallery')
        self.assertEqual([p['image'] for p in gallery['images']], ['IMG_0412.HEIC', 'workshop.webp', 'loading.gif'])
        page = build.html(resolved, mats, rep=rep)
        self.assertEqual(resolved['logo']['tone'], 'dark')
        uris = json.loads(re.search(r'id="deck-data" type="application/json">(.*?)</script>', page).group(1).replace('<\\/', '</'))['images']
        self.assertTrue(uris['IMG_0412.HEIC'].startswith('data:image/jpeg;base64,'), 'HEIC becomes JPEG')
        team = Image.open(io.BytesIO(base64.b64decode(uris['team-day.jpg'].split(',', 1)[1])))
        self.assertEqual(team.size, (1512, 2016))
        self.assertNotIn(0x8825, team.getexif())
        self.assertTrue(any('removed its location data' in n for n in rep.notes))

    def test_gps_warning_without_pillow(self):
        deck = {'title': 't', 'lang': 'en', 'slides': [{'kind': 'photo', 'headline': 'A day out', 'image': 'team-day.jpg',
                                                         'sources': [{'file': 'notes.md', 'where': 'L1', 'quote': 'Offsite 2026'}]}]}
        resolved, rep, mats = self.build_deck(deck)
        with mock.patch.dict(sys.modules, {'PIL': None}):
            build.html(resolved, mats, rep=rep)
        self.assertTrue(any('location (GPS)' in w for w in rep.warnings), rep.warnings)

    def test_gallery_and_logo_errors(self):
        deck = json.loads(json.dumps(DECK))
        deck['logo'] = 'missing.png'
        next(s for s in deck['slides'] if s['kind'] == 'gallery')['images'] = [{'image': 'workshop.webp'}]
        _, rep, _ = self.build_deck(deck)
        self.assertTrue(any('deck logo' in e for e in rep.errors))
        self.assertTrue(any('2 to 4 pictures' in e for e in rep.errors))


def can_render():
    try:
        return int(subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip().lstrip('v').split('.')[0]) >= 22
    except (OSError, ValueError):
        return False


@unittest.skipUnless(can_render() and HEIC, 'needs Node 22+, a Chromium browser and pillow-heif')
class ImageRenderTests(unittest.TestCase):
    def test_image_deck_renders_without_layout_problems(self):
        work = Path(tempfile.mkdtemp(prefix='stage-deck-img-render-'))
        try:
            image_fixtures.make(work / 'materials')
            html = work / 'images.html'
            done = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'build.py'), str(SKILL / 'tests' / 'images.deck.json'),
                                   '--materials', str(work / 'materials'), '--out', str(html)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            done = subprocess.run(['node', str(SKILL / 'scripts' / 'render.mjs'), str(html), '--out', str(work / 'render'), '--no-motion'],
                                  capture_output=True, text=True, encoding='utf-8', timeout=300)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertEqual(json.loads((work / 'render' / 'report.json').read_text(encoding='utf-8'))['problems'], [])
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
