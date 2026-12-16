"""Site plugins. Every hook is optional; see docs/plugins.md.

A host application may pass its own plugin objects: the builder uses only the
methods below and treats a missing one as empty.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path
from typing import Callable, Optional

from .identity import PLUGIN_GROUP


#: Plugins that come with the package: site.toml plugins lists the ones a site uses.
BUILT_IN = ('brand', 'catalog')


@dataclass
class HomeBlock:
    """A section of the front page: template blocks/<id>.html."""

    id: str
    title: str
    summary: str


class SitePlugin:
    id: str = ''
    name: str = ''
    summary: str = ''
    glyph: str = 'package'
    #: Other plugins this one needs.
    requires: tuple[str, ...] = ()

    def initialise(self, host) -> None:
        """Creates what a site needs when the plugin is first turned on."""

    def home_blocks(self) -> list[HomeBlock]:
        return []

    def checks(self, host) -> list[str]:
        """Problems to report, one line each."""
        return []

    def folder(self) -> Path:
        return Path(importlib.import_module(type(self).__module__).__file__).resolve().parent

    def template_dir(self) -> Optional[Path]:
        path = self.folder() / 'templates'
        return path if path.is_dir() else None

    def static_dir(self) -> Optional[Path]:
        path = self.folder() / 'static'
        return path if path.is_dir() else None

    def taxonomies(self, host=None) -> dict[str, str]:
        """Extra taxonomies, singular -> plural."""
        return {}

    def site_pages(self, host, builder) -> list:
        """Pages to add (content.Page)."""
        return []

    def site_ready(self, builder) -> None:
        """Runs once pages are collected and linked, before rendering."""

    def site_helpers(self, builder) -> dict[str, Callable]:
        """Functions templates call as ``site.<name>(...)``."""
        return {}

    def site_css(self, host, builder) -> list[str]:
        """Stylesheet URLs added after the theme's."""
        return []

    def write_assets(self, host, builder) -> None:
        """Writes files into the output with builder.write()."""

    def shortcodes(self) -> dict[str, Callable]:
        """name -> function(call, builder) returning HTML."""
        return {}

    def default_home(self, host) -> Optional[list[str]]:
        """Home page blocks used while site.toml lists none."""
        return None


def built_in(name: str) -> SitePlugin:
    return importlib.import_module(f'{__package__}.plugins.{name}').PLUGIN


def installed(names: list[str]) -> list[SitePlugin]:
    """The named add-on plugins, in order. Raises LookupError for one that is missing."""
    found = {ep.name: ep for ep in entry_points(group=PLUGIN_GROUP)}
    out = []
    for name in names:
        if name in BUILT_IN:
            out.append(built_in(name))
            continue
        if name not in found:
            raise LookupError(f'plugin {name!r} is not installed')
        cls = found[name].load()
        out.append(cls() if isinstance(cls, type) else cls)
    return out
