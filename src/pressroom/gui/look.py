"""Pressroom's look: the shared palettes, light first, with the site icons as the window's icons."""

from __future__ import annotations

from indevlin.appkit.gui import style

from .. import glyphs
from ..identity import app

style.use(default='light', glyphs=glyphs.svg, icon_size=20)


def start(argv: list[str]):
    """The application object, with this look. Call it before importing the window, which reads the colours as it loads."""
    return style.start(argv, app())
