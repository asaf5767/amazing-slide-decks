"""Shared bits for the skill's helper scripts: locate the deck from its folder and keep every
path inside the job folder (studio/jobscope.py). Exit code 2 = refused call."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import jobscope  # noqa: E402


def deck_from_folder(folder):
    """(project id) for a projects/<id> folder; points the studio at that data root."""
    folder = Path(folder).resolve()
    jobscope.confine(folder)
    if folder.parent.name != 'projects' or not (folder / 'deck.json').is_file():
        fail(f'{folder} is not a deck folder')
    os.environ['DECK_STUDIO_DATA'] = str(folder.parent.parent)
    return folder.name


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(2)
