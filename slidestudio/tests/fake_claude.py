"""A stand-in for `claude -p` that tests point SLIDESTUDIO_CLAUDE at.

It checks it was started the locked-down way, emits the same stream-json events Claude Code
does, and returns tests/fake_storyboard.json as the structured result. FAKE_CLAUDE picks a
failure: "login" (not signed in), "401" (proxy refuses the token), "slow" (sleeps, for cancel).
"""
import json
import os
import sys
import time
from pathlib import Path

args = sys.argv[1:]
mode = os.environ.get('FAKE_CLAUDE', 'ok')
pause = float(os.environ.get('FAKE_CLAUDE_DELAY') or 0)  # seconds between steps, so a browser test can watch progress


def emit(event):
    print(json.dumps(event, ensure_ascii=False), flush=True)
    time.sleep(pause)


def value(flag):
    return args[args.index(flag) + 1] if flag in args else None


here = Path.cwd()
Path(here / 'fake-args.json').write_text(json.dumps({
    'tools': value('--tools'), 'allowed': value('--allowedTools'), 'permission': value('--permission-mode'),
    'sources': value('--setting-sources'), 'strict_mcp': '--strict-mcp-config' in args, 'settings': value('--settings'),
    'schema': bool(value('--json-schema')), 'no_persist': '--no-session-persistence' in args,
    'files': sorted(str(p.relative_to(here)).replace('\\', '/') for p in here.rglob('*') if p.is_file() and p.name not in ('claude.log', 'claude.err')),
    'claudecode_env': 'CLAUDECODE' in os.environ,
}, ensure_ascii=False), encoding='utf-8')

emit({'type': 'system', 'subtype': 'init', 'model': 'fake'})
if mode == '401':
    for attempt in (1, 2):
        emit({'type': 'system', 'subtype': 'api_retry', 'attempt': attempt, 'error_status': 401, 'error': 'authentication_failed'})
        time.sleep(.05)
    time.sleep(5)
    sys.exit(1)
if mode == 'login':
    emit({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'Not logged in · Please run /login'}]}})
    emit({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'Not logged in · Please run /login'})
    sys.exit(1)
emit({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Read', 'input': {'file_path': str(here / 'materials.md')}}]}})
assert (here / 'materials.md').is_file()
for image in sorted((here / 'images').iterdir()):
    emit({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Read', 'input': {'file_path': str(image)}}]}})
if mode == 'slow':
    time.sleep(30)
emit({'type': 'assistant', 'message': {'content': [{'type': 'thinking', 'thinking': ''}]}})
board = json.loads((Path(__file__).parent / 'fake_storyboard.json').read_text(encoding='utf-8'))
emit({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': '', 'structured_output': board})
