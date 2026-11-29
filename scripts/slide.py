"""Add or replace a slide from a draft file you wrote inside the deck folder.

    python scripts/slide.py add <deck folder> <draft.html> --headline "..." [--notes "..."]
    python scripts/slide.py replace <deck folder> <slide number> <draft.html> --headline "..." [--notes "..."]

The draft must be one <section class="slide ..."> element (see the build-deck skill).
Prints the slide record as JSON. Exit 2 when refused."""
import argparse
import json
import re
import sys
from pathlib import Path

from _common import deck_from_folder, fail, jobscope
from studio import deck

SECTION = re.compile(r'^\s*<section\s+[^>]*class="[^"]*\bslide\b[^"]*"[^>]*>.*</section>\s*$', re.S | re.I)


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('add', 'replace'))
    parser.add_argument('folder')
    parser.add_argument('rest', nargs='+')
    parser.add_argument('--headline', required=True)
    parser.add_argument('--notes', default=None)
    args = parser.parse_args(argv)
    try:
        project_id = deck_from_folder(args.folder)
        if args.action == 'add':
            if len(args.rest) != 1:
                fail('add needs exactly one draft file')
            draft, number = args.rest[0], None
        else:
            if len(args.rest) != 2 or not args.rest[0].isdigit():
                fail('replace needs a slide number and a draft file')
            number, draft = int(args.rest[0]), args.rest[1]
        draft = Path(jobscope.confine(draft, exists=True))
    except jobscope.JobScopeError as error:
        fail(str(error))
    html = Path(draft).read_text(encoding='utf-8')
    if not SECTION.match(html) or html.lower().count('<section') != html.lower().count('</section>'):
        fail('the draft must be exactly one <section class="slide ..."> ... </section>')
    try:
        if number is None:
            record = deck.add_slide(project_id, args.headline, html, args.notes or '')
        else:
            record = deck.replace_slide(project_id, number, args.headline, html, args.notes)
    except deck.DeckError as error:
        fail(error.key)
    print(json.dumps(record, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
