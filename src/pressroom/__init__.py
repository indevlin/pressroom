"""A static site generator with scheduled publishing, and the client that runs its sites."""

import sys
from pathlib import Path

from .identity import NAME, SLUG


def _read_version() -> str:
    here = Path(__file__).resolve().parent
    places = [here.parent.parent / 'version', here / 'version']
    if getattr(sys, '_MEIPASS', None):
        places.insert(0, Path(sys._MEIPASS) / SLUG / 'version')
    for path in places:
        if path.is_file():
            return path.read_text(encoding='utf-8').strip()
    return '0'


__version__ = _read_version()
__all__ = ['NAME', 'SLUG', '__version__']
