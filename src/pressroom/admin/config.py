"""The client's own settings: which sites it knows, and how to open things."""

from __future__ import annotations

import os
import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from ..identity import SLUG
from ..paths import config_dir
from ..project import Project, ProjectError
from ..tomlw import dumps


class ConfigError(Exception):
    pass


@dataclass
class Config:
    sites: dict[str, str] = field(default_factory=dict)
    last: str = ''
    editor: str = ''
    browser: str = ''

    @staticmethod
    def path() -> Path:
        return config_dir() / 'config.toml'

    @classmethod
    def load(cls) -> 'Config':
        p = cls.path()
        if not p.is_file():
            return cls()
        try:
            d = tomllib.loads(p.read_text(encoding='utf-8'))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f'{p}: {exc}') from exc
        return cls(
            sites={str(k): str(v) for k, v in d.get('sites', {}).items()},
            last=str(d.get('last', '')),
            editor=str(d.get('editor', '')),
            browser=str(d.get('browser', '')),
        )

    def save(self) -> None:
        p = self.path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(dumps({'last': self.last, 'editor': self.editor, 'browser': self.browser, 'sites': self.sites}), encoding='utf-8')

    def add(self, name: str, folder: Path) -> None:
        self.sites[name] = str(Path(folder).expanduser().resolve())
        self.last = self.last or name
        self.save()

    def open(self, which: str = '') -> tuple[str, Project]:
        """The named site, a folder, the one around the current folder, or the last one used."""
        if which:
            folder = self.sites.get(which)
            if folder is None and not Path(which).expanduser().is_dir():
                raise ConfigError(f'no site named {which!r} ({SLUG} sites lists them)')
            project = Project.open(Path(folder or which))
        else:
            found = Project.find(Path.cwd())
            if found is None and not self.sites.get(self.last):
                raise ConfigError(f'not inside a site; use -s NAME or run: {SLUG} sites add FOLDER')
            project = found or Project.open(Path(self.sites[self.last]))
        name = next((n for n, f in self.sites.items() if Path(f) == project.root), project.root.name)
        if name in self.sites and name != self.last:
            self.last = name
            self.save()
        return name, project

    def editor_argv(self, *files: Path) -> list[str]:
        chosen = self.editor or os.environ.get('VISUAL') or os.environ.get('EDITOR') or ('notepad' if os.name == 'nt' else 'vi')
        return [*shlex.split(chosen), *(str(f) for f in files)]

    def browser_argv(self, url: str) -> list[str]:
        return [*shlex.split(self.browser or 'xdg-open'), url]


__all__ = ['Config', 'ConfigError', 'ProjectError']
