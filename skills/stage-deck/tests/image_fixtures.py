"""Synthetic test pictures with the traits real ones have: a phone photo stored sideways with GPS,
a 4K landscape photo, an iPhone HEIC, WebP, an animated GIF, a tall phone screenshot, and PNG
and SVG logos. Each photo shows sky on top and ground below, so a wrong rotation is obvious.

    make(folder, heic=True) -> list of file names written
"""
import io
import random
from pathlib import Path


def _scene(w, h, sky, ground, sun):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new('RGB', (w, h), sky)
    d = ImageDraw.Draw(im)
    for y in range(h // 2):  # sky fades toward the horizon
        t = y / (h / 2)
        d.line([(0, y), (w, y)], fill=tuple(int(c + (255 - c) * .45 * t) for c in sky))
    d.ellipse([w * .68, h * .12, w * .82, h * .12 + w * .14], fill=sun)
    d.polygon([(0, h * .62), (w * .3, h * .45), (w * .55, h * .6), (w * .8, h * .42), (w, h * .58), (w, h), (0, h)], fill=ground)
    for _ in range(9):  # a few "people" so the photo has subjects
        x = random.uniform(.1, .9) * w
        d.ellipse([x - w * .012, h * .7, x + w * .012, h * .7 + w * .024], fill=(40, 30, 30))
        d.rectangle([x - w * .016, h * .7 + w * .026, x + w * .016, h * .85], fill=(60, 50, 90))
    noise = Image.effect_noise((w, h), 18).convert('RGB')
    return Image.blend(im, noise, .06).filter(ImageFilter.SMOOTH)


def make(folder, heic=True):
    from PIL import Image, ImageDraw
    random.seed(7)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []

    # A phone photo, portrait, stored sideways (EXIF orientation 6) with location data.
    upright = _scene(1512, 2016, (70, 130, 200), (70, 120, 60), (255, 210, 90))
    stored = upright.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[0x0112] = 6
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2], gps[3], gps[4] = 'N', (32.0, 4.0, 30.0), 'E', (34.0, 46.0, 50.0)
    stored.save(folder / 'team-day.jpg', 'JPEG', quality=95, exif=exif.tobytes())
    written.append('team-day.jpg')

    # A big landscape photo, the way cameras save them (and large on disk).
    _scene(4000, 2600, (30, 60, 120), (40, 70, 50), (250, 160, 80)).save(folder / 'offsite.jpg', 'JPEG', quality=97)
    written.append('offsite.jpg')

    # WebP and an animated GIF.
    _scene(1600, 1000, (120, 90, 160), (90, 60, 80), (255, 230, 150)).save(folder / 'workshop.webp', 'WEBP', quality=88)
    frames = []
    for k in range(6):
        f = Image.new('RGB', (480, 300), (24, 20, 44))
        ImageDraw.Draw(f).rectangle([40 + k * 60, 120, 100 + k * 60, 180], fill=(201, 128, 26))
        frames.append(f)
    frames[0].save(folder / 'loading.gif', save_all=True, append_images=frames[1:], duration=120, loop=0)
    written += ['workshop.webp', 'loading.gif']

    # An iPhone HEIC (landscape), if pillow-heif is available to write it.
    if heic:
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
            _scene(4032, 3024, (90, 150, 210), (110, 140, 70), (255, 240, 160)).save(folder / 'IMG_0412.HEIC', 'HEIF', quality=80)
            written.append('IMG_0412.HEIC')
        except ImportError:
            pass

    # A tall phone screenshot.
    shot = Image.new('RGB', (1170, 2532), (250, 249, 255))
    d = ImageDraw.Draw(shot)
    d.rectangle([0, 0, 1170, 160], fill=(236, 232, 246))
    for k in range(5):
        y = 360 + k * 300
        d.rounded_rectangle([60, y, 1110, y + 240], radius=36, outline=(210, 200, 232), width=6, fill=(255, 255, 255))
        d.rounded_rectangle([110, y + 60, 650, y + 110], radius=14, fill=(60, 50, 90))
        d.rounded_rectangle([110, y + 140, 900, y + 180], radius=12, fill=(190, 182, 212))
    d.rounded_rectangle([60, 2240, 1110, 2400], radius=40, fill=(103, 70, 203))
    shot.save(folder / 'phone-checkout.png')
    written.append('phone-checkout.png')

    # Logos: dark marks on transparency (PNG) and a vector one (SVG).
    logo = Image.new('RGBA', (900, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(logo)
    d.ellipse([20, 30, 220, 230], fill=(28, 24, 56, 255))
    d.rectangle([260, 90, 860, 170], fill=(28, 24, 56, 255))
    logo.save(folder / 'acme-logo.png')
    (folder / 'acme-logo.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 100"><circle cx="50" cy="50" r="40" fill="#1c1838"/>'
        '<rect x="110" y="34" width="230" height="32" rx="6" fill="#1c1838"/></svg>', encoding='utf-8')
    written += ['acme-logo.png', 'acme-logo.svg']

    (folder / 'notes.md').write_text(
        '# Offsite 2026\n\n- 60 people came to the offsite.\n- The workshop produced 3 launch ideas.\n'
        '- New checkout flow on the phone.\n- Next: pick one idea by March.\n', encoding='utf-8')
    written.append('notes.md')
    return written


if __name__ == '__main__':
    import sys
    print(make(sys.argv[1]))
