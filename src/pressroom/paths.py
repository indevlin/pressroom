"""Per-user locations and files shipped inside the package."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .identity import ENV_PREFIX, NAME, SLUG


def config_dir() -> Path:
    override = os.environ.get(f'{ENV_PREFIX}_CONFIG_DIR')
    if override:
        return Path(override).expanduser()
    if sys.platform == 'win32':
        return Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming')) / NAME
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / NAME
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / SLUG


def bundled(*parts: str) -> Path:
    here = Path(__file__).resolve().parent
    candidate = here.joinpath(*parts)
    meipass = getattr(sys, '_MEIPASS', None)
    if not candidate.exists() and meipass:
        candidate = Path(meipass, SLUG, *parts)
    return candidate


def docs() -> Path:
    """The documentation: inside a built package, else beside src/."""
    inside = bundled('docs')
    return inside if inside.is_dir() else Path(__file__).resolve().parent.parent.parent / 'docs'
