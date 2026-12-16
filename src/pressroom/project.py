"""A site on disk.

    site/            site.toml, content/, static/, templates/, themes/
    build/  dist/    written by the builder

site.toml may also sit at the top of the folder, with content/ and the rest beside it.

The builder works on any host object with the attributes of Project: root, site_dir,
build_dir, dist_dir, profile, plugins() and, optionally, watch_paths(). The brand and catalog
plugins also read brand_dir, records_dir, records() and enabled().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .config import SITE_FILE, SiteConfig
from .plugin import installed


class ProjectError(ValueError):
    pass


@dataclass
class Owner:
    """site.toml [owner]: who the site belongs to, for the business shortcode."""

    name: str = ''
    legal_name: str = ''
    email: str = ''
    phone: str = ''
    address: str = ''
    hours: str = ''
    social: dict[str, str] = field(default_factory=dict)


@dataclass
class Project:
    root: Path
    site_dir: Path
    profile: Owner
    plugin_names: list[str] = field(default_factory=list)
    brand: str = ''

    @property
    def config_path(self) -> Path:
        return self.site_dir / SITE_FILE

    @property
    def build_dir(self) -> Path:
        return self.root / 'build'

    @property
    def dist_dir(self) -> Path:
        return self.root / 'dist'

    @property
    def records_dir(self) -> Path:
        """Catalog items and categories."""
        return self.root / 'records'

    @property
    def brand_dir(self) -> Path:
        """site.toml brand, from the site's folder; else brand/."""
        return (self.root / Path(self.brand or 'brand').expanduser()).resolve()

    def records(self, kind: str) -> Path:
        return self.records_dir / kind

    def enabled(self, plugin: str) -> bool:
        return plugin in self.plugin_names

    def config(self) -> SiteConfig:
        return SiteConfig.load(self.config_path)

    def plugins(self) -> list:
        try:
            return installed(self.plugin_names)
        except LookupError as exc:
            raise ProjectError(str(exc)) from exc

    def watch_paths(self) -> list[Path]:
        return [self.site_dir, self.records_dir, self.brand_dir]

    @staticmethod
    def locate(folder: Path) -> Optional[Path]:
        for path in (folder / 'site' / SITE_FILE, folder / SITE_FILE):
            if path.is_file():
                return path
        return None

    @classmethod
    def open(cls, folder: Path) -> 'Project':
        root = Path(folder).expanduser().resolve()
        path = cls.locate(root)
        if path is None:
            raise ProjectError(f'{root} has no site/{SITE_FILE} or {SITE_FILE}')
        cfg = SiteConfig.load(path)
        if path.parent.name == 'site' and root == path.parent:
            root = root.parent
        known = {k: v for k, v in cfg.owner.items() if k in Owner.__dataclass_fields__}
        return cls(root=root, site_dir=path.parent, profile=Owner(**known), plugin_names=list(cfg.plugins), brand=cfg.brand)

    @classmethod
    def find(cls, start: Path) -> Optional['Project']:
        here = Path(start).expanduser().resolve()
        for folder in (here, *here.parents):
            if cls.locate(folder):
                return cls.open(folder)
        return None
