"""Build and check the three opening-slide directions.

    python scripts/directions.py <deck folder>

Reads <deck>/directions.json: {"a": {"look": "<slug>", "file": "directions/a.html"}, "b": ..., "c": ...}.
Writes out/directions/<k>.html (a one-slide preview in that look) and out/directions/<k>/01.png.
Prints {"a": {"issues": [...], "png": "...", "preview": "out/directions/a.html"}, ...}."""
import json
import shutil
import sys
from pathlib import Path

from _common import deck_from_folder, fail, jobscope
from studio import assemble, checks, deck, looks


def main(argv):
    if len(argv) != 1:
        fail(__doc__)
    try:
        project_id = deck_from_folder(argv[0])
    except jobscope.JobScopeError as error:
        fail(str(error))
    folder = deck.folder(project_id)
    try:
        plan = json.loads((folder / 'directions.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        fail('write directions.json first')
    if sorted(plan) != ['a', 'b', 'c']:
        fail('directions.json needs exactly a, b and c')
    data = deck.load(project_id)
    result = {}
    for key, item in sorted(plan.items()):
        try:
            looks.card(item.get('look'))
            draft = Path(jobscope.confine(folder / item['file'], exists=True))
        except (looks.LookError, jobscope.JobScopeError, KeyError, TypeError) as error:
            fail(f'{key}: {error}')
        out = folder / 'out' / 'directions'
        png_dir = out / key
        if png_dir.exists():
            shutil.rmtree(png_dir)
        issues = checks.check_fragments([draft], lang=data['lang'], look=item['look'], png_dir=png_dir)
        assemble.assemble_files({**data, 'look': item['look']}, [draft], out / f'{key}.html')
        result[key] = {'look': item['look'], 'issues': issues, 'png': str(png_dir / '01.png'),
                       'preview': f'out/directions/{key}.html'}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
