"""The build event log: projects/<id>/events.jsonl, one JSON object per line.

Claude appends events (through scripts/event.py) as it really does the work; the Build
Theater only animates what is in this log, so it never shows progress that did not happen.
Each event: {"seq": int (1..), "t": ISO time, "type": one of SCHEMA, ...its fields}."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from studio import jobscope

SCHEMA = {
    'material': {'items'},
    'idea': {'text'},
    'outline': {'slides'},
    'directions': {'a', 'b', 'c'},
    'slide_started': {'i'},
    'slide_written': {'i', 'path'},
    'slide_checked': {'i', 'issues'},
    'slide_fixed': {'i'},
    'done': set(),
    'failed': {'reason'},
}
MAX_TEXT = 300
NAME = 'events.jsonl'
RETRIES = 20


class EventError(Exception):
    pass


def _clip(value):
    if isinstance(value, str):
        return value[:MAX_TEXT]
    if isinstance(value, list):
        return [_clip(v) for v in value]
    if isinstance(value, dict):
        return {k: _clip(v) for k, v in value.items()}
    return value


def read(project_dir, after_seq=0):
    path = Path(project_dir) / NAME
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue  # a half-written last line is skipped, not fatal
        if event.get('seq', 0) > after_seq:
            found.append(event)
    return found


def append(project_dir, type, **data):
    if type not in SCHEMA:
        raise EventError(f'unknown event type {type!r}')
    missing = SCHEMA[type] - set(data)
    if missing:
        raise EventError(f'{type} needs {sorted(missing)}')
    path = Path(project_dir) / NAME
    try:
        jobscope.confine(path, write=True)
    except jobscope.JobScopeError as error:
        raise EventError(str(error)) from None
    for attempt in range(RETRIES):
        try:
            previous = read(project_dir)
            event = {'seq': (previous[-1]['seq'] if previous else 0) + 1,
                     't': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                     'type': type, **_clip(data)}
            with open(path, 'a', encoding='utf-8') as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + '\n')
            return event
        except PermissionError:  # Windows: the studio is reading the file right now
            time.sleep(0.05 * (attempt + 1))
    raise EventError('events file is busy')
