"""End-to-end smoke test without Claude: the example deck goes through assemble, every check,
the event log, the API and the present route.

    python scripts/smoke_deck.py      ->  prints SMOKE OK (exit 0) or the failure (exit 1)"""
import json
import os
import shutil
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DECK_ID = '0000000005e0'


def main():
    data = Path(tempfile.mkdtemp(prefix='deck-smoke-'))
    os.environ['DECK_STUDIO_DATA'] = str(data)
    from studio import assemble, checks, events, serve
    folder = data / 'projects' / DECK_ID
    shutil.copytree(ROOT / 'examples' / 'smoke-deck', folder)
    for kind, fields in [('material', {'items': 3}), ('idea', {'text': 'רעיון'}),
                         ('outline', {'slides': [{'i': 1, 'headline': 'כותרת'}]}), ('slide_started', {'i': 1}),
                         ('slide_written', {'i': 1, 'path': 'slides/01.html'}), ('slide_checked', {'i': 1, 'issues': []}),
                         ('done', {})]:
        events.append(folder, kind, **fields)
    html = assemble.assemble(DECK_ID).read_text(encoding='utf-8')
    assert 'dir="rtl"' in html, 'deck is not RTL'
    assert 'https://' not in html.split('<script>')[0], 'external URL in deck head'
    issues = checks.check(DECK_ID)
    assert issues == [], f'checks found issues: {issues}'
    server = serve.make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_port

    def get(path):
        request = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers={'Host': f'127.0.0.1:{port}'})
        with urllib.request.urlopen(request) as response:
            return response.read()
    log = json.loads(get(f'/api/events?project={DECK_ID}&after=0'))['events']
    assert [e['type'] for e in log][-1] == 'done', 'event log incomplete'
    assert b'dir="rtl"' in get(f'/present/{DECK_ID}'), 'present route broken'
    assert b'<html' in get('/'), 'UI not served'
    server.shutdown()
    shutil.rmtree(data, ignore_errors=True)
    print('SMOKE OK')


if __name__ == '__main__':
    try:
        main()
    except AssertionError as error:
        print(f'SMOKE FAILED: {error}')
        sys.exit(1)
