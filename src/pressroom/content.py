"""Pages: what a site is made of.

Every page has a URL path ("/software/edld/") and a kind:

    home      content/_index.md
    section   a top-level folder of content/, or any folder with _index.md
    page      any other .md file (or a page a plugin supplies)
    taxonomy  /tags/, /categories/, ... (the list of terms)
    term      /tags/<term>/, and /categories/<term>/<term>/ for one inside another

Front matter keys with meaning: title, linkTitle, description, summary,
date, weight, draft, slug, url, aliases, layout, build (render/list:
never), sitemap (disable), plus each taxonomy's plural name. Everything is
also reachable as ``page.params``.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml


def urlize(text: str) -> str:
    """Lower case, spaces to hyphens, punctuation dropped."""
    text = unicodedata.normalize('NFKC', str(text)).strip().lower()
    text = re.sub(r'\s+', '-', text)
    return re.sub(r'[^\w\-.~]', '', text)


def humanize(text: str) -> str:
    text = re.sub(r'[-_]+', ' ', str(text)).strip()
    return text[:1].upper() + text[1:]


def truthy(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ('true', 'yes', '1', 'on')
    return bool(value)


def as_datetime(value: Any) -> Optional[dt.datetime]:
    if value in (None, ''):
        return None
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day)
    text = str(value).strip()
    for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(text[:25] if '%z' in fmt else text[:19], fmt)
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        return None


def split_front_matter(text: str) -> tuple[dict, str]:
    if text.startswith('﻿'):
        text = text[1:]
    if text.startswith('---'):
        m = re.match(r'^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)', text, re.S)
        if m:
            data = yaml.safe_load(m.group(1)) or {}
            return (data if isinstance(data, dict) else {}), text[m.end() :]
        if re.match(r'^---[ \t]*\r?\n---[ \t]*(\r?\n|$)', text):
            return {}, re.sub(r'^---[ \t]*\r?\n---[ \t]*\r?\n?', '', text)
    if text.startswith('+++'):
        import tomllib

        m = re.match(r'^\+\+\+\r?\n(.*?)\r?\n\+\+\+[ \t]*(?:\r?\n|$)', text, re.S)
        if m:
            return tomllib.loads(m.group(1)), text[m.end() :]
    return {}, text


@dataclass(eq=False)
class Page:
    kind: str  # home | section | page | taxonomy | term
    path: str  # URL path, "/" or "/news/hello/"
    params: dict = field(default_factory=dict)
    body: str = ''  # Markdown, before rendering
    source: Optional[Path] = None  # the file it came from, if any
    section: str = ''  # top-level section name ("" for root pages)
    origin: str = 'content'  # content | <plugin id>
    content: str = ''  # rendered HTML (filled by the builder)
    summary_html: str = ''
    truncated: bool = False  # the summary leaves something out
    pages: list = field(default_factory=list)  # for home/section/taxonomy/term
    parent: Optional['Page'] = None
    terms: dict = field(default_factory=dict)  # plural -> [term Page]
    term: str = ''  # for term pages: the spelling used
    taxonomy: str = ''  # for taxonomy/term pages: plural
    children: list = field(default_factory=list)  # for term pages: the terms inside it
    label: str = ''  # for term pages: its whole name, 'Projects/Garden'
    output: str = ''  # explicit output file (url: /404.html)
    files: dict = field(default_factory=dict)  # a bundle's own files: name -> Path
    scheduled: Optional[dt.datetime] = None  # set in previews for a page that is not live yet
    number: int = 0  # 1-based place in its section's order
    first: Optional['Page'] = None
    prev: Optional['Page'] = None
    next: Optional['Page'] = None
    last: Optional['Page'] = None

    # -- front matter ---------------------------------------------------------

    @property
    def title(self) -> str:
        t = self.params.get('title')
        if t:
            return str(t)
        if self.kind == 'term':
            return self.term
        if self.kind in ('section', 'taxonomy'):
            return humanize(self.path.strip('/').split('/')[-1])
        if self.source is not None:
            return humanize(self.source.stem)
        return ''

    @property
    def link_title(self) -> str:
        return str(self.params.get('linkTitle') or self.params.get('linktitle') or self.title)

    @property
    def description(self) -> str:
        return str(self.params.get('description') or '')

    @property
    def date(self) -> Optional[dt.datetime]:
        p = self.params
        return as_datetime(p.get('date') or p.get('publish') or p.get('publishDate') or p.get('publishdate'))

    @property
    def weight(self) -> int:
        try:
            return int(self.params.get('weight') or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def draft(self) -> bool:
        return truthy(self.params.get('draft', False))

    @property
    def layout(self) -> str:
        return str(self.params.get('layout') or '')

    @property
    def build(self) -> dict:
        b = self.params.get('build')
        return b if isinstance(b, dict) else {}

    @property
    def rendered(self) -> bool:
        return self.build.get('render', 'always') != 'never'

    @property
    def listed(self) -> bool:
        return self.build.get('list', 'always') != 'never' and not self.draft

    @property
    def in_sitemap(self) -> bool:
        sm = self.params.get('sitemap')
        return not (isinstance(sm, dict) and truthy(sm.get('disable'))) and self.rendered

    # -- kind ------------------------------------------------------------------

    @property
    def is_home(self) -> bool:
        return self.kind == 'home'

    @property
    def is_page(self) -> bool:
        return self.kind == 'page'

    @property
    def is_list(self) -> bool:
        return self.kind != 'page'

    # -- relations ---------------------------------------------------------------

    @property
    def url(self) -> str:
        return self.output if self.output else self.path

    @property
    def ancestors(self) -> list['Page']:
        out, p = [], self.parent
        while p is not None:
            out.append(p)
            p = p.parent
        return list(reversed(out))

    @property
    def regular_pages(self) -> list['Page']:
        return [p for p in self.pages if p.kind == 'page']

    @property
    def summary(self) -> str:
        return self.summary_html

    def asset(self, name: Any) -> str:
        """The URL of a file beside this page's index.md; other paths pass through."""
        text = str(name or '')
        return self.path + text if text in self.files else text

    def get_terms(self, taxonomy: str) -> list['Page']:
        return self.terms.get(taxonomy, [])

    def param(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.params
        for part in dotted.split('.'):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def __repr__(self) -> str:
        return f'<Page {self.kind} {self.path}>'


# ---------------------------------------------------------------------------
# Loading content/
# ---------------------------------------------------------------------------


def _page_path(rel: Path, params: dict) -> tuple[str, str]:
    """(url path, explicit output file) for a content file."""
    if params.get('url'):
        url = '/' + str(params['url']).lstrip('/')
        if not url.endswith('/') and '.' in url.rsplit('/', 1)[-1]:
            return url, url
        return (url if url.endswith('/') else url + '/'), ''
    parts = list(rel.parent.parts)
    if rel.stem == '_index':
        return ('/' + '/'.join(parts) + '/').replace('//', '/'), ''
    if rel.stem == 'index' and parts:
        parts[-1] = str(params.get('slug') or parts[-1])
        return '/' + '/'.join(parts) + '/', ''
    slug = str(params.get('slug') or rel.stem)
    return '/' + '/'.join([*parts, slug]) + '/', ''


def load_file(path: Path, rel: Path) -> Page:
    data, body = split_front_matter(path.read_text(encoding='utf-8'))
    url, output = _page_path(rel, data)
    kind = 'page'
    if rel.stem == '_index':
        kind = 'home' if rel.parent == Path('.') else 'section'
    depth = 2 if rel.stem == 'index' else 1
    section = rel.parts[0] if len(rel.parts) > depth else ''
    return Page(kind=kind, path=url, params=data, body=body, source=path, section=section, output=output)


def load_content(content_dir: Path) -> tuple[list[Page], list[Path]]:
    """All pages under content/, plus the non-Markdown files to copy."""
    pages: list[Page] = []
    files: list[Path] = []
    if not content_dir.is_dir():
        return pages, files
    for path in sorted(content_dir.rglob('*')):
        if path.is_dir() or any(part.startswith('.') for part in path.relative_to(content_dir).parts):
            continue
        rel = path.relative_to(content_dir)
        if path.suffix.lower() in ('.md', '.markdown'):
            pages.append(load_file(path, rel))
        else:
            files.append(path)
    bundles = {p.source.parent: p for p in pages if p.source.stem == 'index' and p.source.parent != content_dir}
    loose = []
    for path in files:
        owner = next((bundles[d] for d in path.parents if d in bundles), None)
        if owner is None:
            loose.append(path)
        else:
            owner.files[path.relative_to(owner.source.parent).as_posix()] = path
    return pages, loose
