"""Render the deck and check every slide (or one).

    python scripts/check_slides.py <deck folder> [slide number]

Prints {"issues": [...], "png": [paths]}. Read the PNGs to look at your slides."""
import json
import sys

from _common import deck_from_folder, fail, jobscope
from studio import checks, deck


def main(argv):
    if len(argv) not in (1, 2):
        fail(__doc__)
    try:
        project_id = deck_from_folder(argv[0])
    except jobscope.JobScopeError as error:
        fail(str(error))
    number = int(argv[1]) if len(argv) == 2 and argv[1].isdigit() else None
    try:
        issues = checks.check(project_id, number)
    except checks.CheckError as error:
        fail(f'check failed: {error}')
    png_dir = deck.folder(project_id) / 'out' / 'png'
    count = len(deck.load(project_id)['slides'])
    pngs = [str(png_dir / f'{i:02d}.png') for i in range(1, count + 1) if number in (None, i)]
    print(json.dumps({'issues': issues, 'png': pngs}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
