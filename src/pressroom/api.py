"""What another application builds on. docs/plugins.md describes it.

A host gives Pressroom its project (see project.py) and shows whatever panels(), actions(),
settings.ALL and command() offer, so new ones appear there when the version it uses moves.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Protocol

#: Goes up when something here changes in a way a host has to follow.
API = 2


class Window(Protocol):
    """What a panel asks of the window it is in."""

    def preview(self, path: str = '') -> None:
        """Starts the preview if need be and opens the page at ``path`` in a browser."""

    def publish(self) -> None: ...

    def go(self, panel: str, action: str = '') -> None:
        """Shows a panel; ``action`` is passed to its do()."""

    def refresh(self, panel: str = '') -> None:
        """Has a panel, or all of them, read its files again when next shown."""


@dataclass
class Panel:
    id: str
    title: str
    glyph: str
    factory: Callable  # (host, window) -> QWidget
    group: str = 'write'  # write | sell | look | publish
    order: int = 50
    summary: str = ''


@dataclass
class Action:
    """A menu entry."""

    id: str
    title: str
    glyph: str
    run: Callable  # (host, window) -> None
    shortcut: str = ''


def require(version: int) -> None:
    if version != API:
        from . import __version__
        from .identity import NAME

        raise SystemExit(f'{NAME} {__version__} has interface {API}; this application was made for {version}')


def panels(host) -> list[Panel]:
    """The panels for a project, in order. Qt is imported when a panel is made."""

    def made(module: str, name: str, *args):
        def factory(host, window):
            from importlib import import_module

            return getattr(import_module(f'.gui.{module}', __package__), name)(host, window, *args)

        return factory

    from .admin import types

    out = [Panel('pages', 'Pages', 'file-text', made('content', 'ContentPanel', 'page'), 'write', 10, 'Home, about and other pages.')]
    seen = {''}
    for n, t in enumerate(types.load(host, host.config()).values()):
        if t.section and t.section not in seen:
            seen.add(t.section)
            out.append(Panel(t.section, t.plural, t.glyph, made('content', 'ContentPanel', t.id), 'write', 11 + n, f'content/{t.section}'))
    if host.config().taxonomies:
        out.append(Panel('labels', 'Categories and tags', 'tag', made('labels_panel', 'LabelsPanel'), 'write', 29, 'What pages are filed under.'))
    if host.enabled('catalog'):
        out.append(Panel('catalog', 'Catalog', 'store', made('catalog_panel', 'CatalogPanel'), 'sell', 30, 'What you make, sell or publish.'))
    if host.enabled('brand'):
        out.append(Panel('brand', 'Brand', 'palette', made('brand_panel', 'BrandPanel'), 'look', 40, 'Colours, fonts and logos.'))
    out += [
        Panel('glyphs', 'Icons', 'sparkles', made('glyphs_panel', 'GlyphsPanel'), 'look', 41, 'Every icon the site can use.'),
        Panel('schedule', 'Schedule', 'calendar', made('schedule_panel', 'SchedulePanel'), 'publish', 60, 'What goes live when.'),
        Panel('publish', 'Publish', 'upload', made('publish_panel', 'PublishPanel'), 'publish', 61, 'Checks, publishing and the server.'),
        Panel('settings', 'Site settings', 'settings', made('settings_panel', 'SettingsPanel'), 'publish', 62, 'Name, menu, front page, look, where it goes.'),
    ]
    return out


def actions(host) -> list[Action]:
    def bring(host, window) -> None:
        from .gui.cutaway_dialog import bring as run

        run(host, window)

    return [
        Action('preview', 'Preview in browser', 'eye', lambda host, window: window.preview(), 'Ctrl+Shift+P'),
        Action('publish', 'Publish…', 'upload', lambda host, window: window.publish(), 'Ctrl+Shift+U'),
        Action('cutaway', 'Import from Cutaway…', 'video', bring),
    ]


def command(host, argv: list[str], program: str, name: str = '') -> int:
    """Runs one of Pressroom's commands on the host's project."""
    from .admin.cli import main

    return main(argv, host=host, program=program, name=name)


def book():
    from .helpdocs import Book
    from .identity import NAME
    from .paths import docs

    return Book(docs(), NAME)


def initialise(host, plugins: Optional[list[str]] = None) -> None:
    """Creates what the named built-in plugins need in a project."""
    from .plugin import built_in

    for name in plugins or []:
        built_in(name).initialise(host)
