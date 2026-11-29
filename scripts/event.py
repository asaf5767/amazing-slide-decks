"""Append one build event for the Build Theater.

    python scripts/event.py <project folder> <type> '<json object of fields>'

Types and their fields: see studio/events.py SCHEMA. Exit 2 on a bad call."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import events  # noqa: E402


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    folder, type = argv[0], argv[1]
    try:
        fields = json.loads(argv[2]) if len(argv) == 3 else {}
        if not isinstance(fields, dict):
            raise ValueError('fields must be a JSON object')
        event = events.append(folder, type, **fields)
    except (ValueError, events.EventError) as error:
        print(f'event refused: {error}', file=sys.stderr)
        return 2
    print(json.dumps({'seq': event['seq']}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
