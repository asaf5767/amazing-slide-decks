"""Where the studio's code and the user's data live.

ROOT is the installed studio (code, looks, runtime, fonts). DATA holds the user's decks;
it defaults to ROOT and can be pointed elsewhere with DECK_STUDIO_DATA (tests use this).
Read DATA through data() so a changed environment variable takes effect."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def data():
    return Path(os.environ.get('DECK_STUDIO_DATA') or ROOT).resolve()


def projects():
    folder = data() / 'projects'
    folder.mkdir(parents=True, exist_ok=True)
    return folder
