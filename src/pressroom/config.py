"""site.toml: a website's settings."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .tomlw import dumps

SITE_FILE = 'site.toml'


@dataclass
class MenuItem:
    name: str
    url: str


@dataclass
class SiteConfig:
    title: str = ''
    base_url: str = '/'
    theme: str = 'standard'
    language: str = 'en-us'
    description: str = ''
    tagline: str = ''
    author: str = ''
    footer: str = ''
    notice: str = ''
    #: A last line in the footer that names Pressroom.
    credit: bool = True
    #: The brand's logo with name in the header, in place of the site's name.
    header_logo: bool = False
    #: A search page at /search/ over every page's words, transcripts included.
    search: bool = False
    robots: bool = True
    analytics_id: str = ''
    #: Home page blocks, top to bottom. Empty: the theme's default for the
    #: plugins that are on.
    home: list[str] = field(default_factory=list)
    menu: list[MenuItem] = field(default_factory=list)
    taxonomies: dict[str, str] = field(default_factory=lambda: {'category': 'categories', 'tag': 'tags'})
    #: Taxonomies whose terms can hold others, written 'Projects/Garden'.
    nested: list[str] = field(default_factory=lambda: ['categories'])
    params: dict = field(default_factory=dict)
    #: Files from outside the site, by the name templates and shortcodes use.
    mounts: dict[str, str] = field(default_factory=dict)
    deploy: dict = field(default_factory=dict)
    markdown: dict = field(default_factory=dict)
    #: IANA zone for publish times; empty uses this computer's.
    timezone: str = ''
    #: Add-on plugins, by entry point name.
    plugins: list[str] = field(default_factory=list)
    #: Per-section settings: sequence (front matter key) and cadence.
    sections: dict = field(default_factory=dict)
    #: Content types, added to and overriding the theme's.
    types: dict = field(default_factory=dict)
    owner: dict = field(default_factory=dict)
    #: The brand folder, shared with whatever else uses it. Empty: brand/ beside site/.
    brand: str = ''
    #: How imported Cutaway scenes become pages.
    cutaway: dict = field(default_factory=dict)
    path: Path | None = None

    @classmethod
    def load(cls, path: Path) -> 'SiteConfig':
        data = tomllib.loads(Path(path).read_text(encoding='utf-8'))
        known = {f for f in cls.__dataclass_fields__ if f not in ('menu', 'path')}
        cfg = cls(**{k: v for k, v in data.items() if k in known})
        cfg.menu = [MenuItem(str(m.get('name', '')), str(m.get('url', '/'))) for m in data.get('menu', [])]
        cfg.path = Path(path)
        if not cfg.base_url.endswith('/'):
            cfg.base_url += '/'
        return cfg

    def to_dict(self) -> dict:
        out = {}
        for name in self.__dataclass_fields__:
            if name in ('path', 'menu'):
                continue
            value = getattr(self, name)
            if value in ('', [], {}, None) and name not in ('title', 'base_url', 'theme'):
                continue
            if name == 'credit' and value or name == 'nested' and value == ['categories'] or name in ('header_logo', 'search') and not value:
                continue
            out[name] = value
        if self.menu:
            out['menu'] = [{'name': m.name, 'url': m.url} for m in self.menu]
        # tables last, so scalars stay at the top of the file
        order = [
            'title',
            'base_url',
            'theme',
            'language',
            'description',
            'tagline',
            'author',
            'footer',
            'notice',
            'credit',
            'header_logo',
            'search',
            'robots',
            'analytics_id',
            'timezone',
            'plugins',
            'home',
        ]
        return {k: out[k] for k in order if k in out} | {k: v for k, v in out.items() if k not in order}

    def save(self, path: Path | None = None) -> Path:
        target = Path(path or self.path)
        target.write_text('# Website settings. Edited by the application; safe to edit by hand.\n\n' + dumps(self.to_dict()), encoding='utf-8')
        self.path = target
        return target
