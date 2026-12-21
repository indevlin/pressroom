"""Building a site: content + plugin pages -> theme templates -> files.

    Builder(ws).build()                     dist/site, ready to publish
    Builder(ws, preview=True).build()       build/preview, drafts included

Output for a page at "/news/hello/" is news/hello/index.html; a page with
an explicit file URL ("/404.html") is written there. Every list page also
gets an RSS feed (index.xml); the site gets sitemap.xml and robots.txt.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html as _html
import json
import os
import re
import shutil
import time
import tomllib
from dataclasses import dataclass, field
from email.utils import format_datetime
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, TemplateNotFound, pass_context
from markupsafe import Markup

from . import markdown as md
from . import embeds, glyphs, identity, schedule, youtube
from .config import SITE_FILE, SiteConfig
from .content import Page, humanize, load_content, urlize
from .paths import bundled
from .shortcodes import Call, Processor

#: The dot names in static/ that are published; the rest stay behind.
SERVED = ('.htaccess', '.well-known')


class BuildError(RuntimeError):
    pass


def theme_dir(name: str, site_dir: Path) -> Path:
    for candidate in (site_dir / 'themes' / name, bundled('themes', name)):
        if (candidate / 'templates').is_dir():
            return candidate
    raise BuildError(f'theme {name!r} not found (looked in site/themes/ and the built-in themes)')


def theme_info(folder: Path) -> dict:
    """theme.toml: description, parent, types. Empty when the theme has none."""
    path = folder / 'theme.toml'
    return tomllib.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def theme_chain(name: str, site_dir: Path) -> list[Path]:
    """The theme, then the themes it builds on."""
    chain: list[Path] = []
    while name:
        folder = theme_dir(name, site_dir)
        if folder in chain:
            raise BuildError(f'theme {name!r} is its own parent')
        chain.append(folder)
        name = str(theme_info(folder).get('parent', ''))
    return chain


def available_themes(site_dir: Optional[Path] = None) -> list[str]:
    names = set()
    roots = [bundled('themes')] + ([site_dir / 'themes'] if site_dir else [])
    for root in roots:
        if root.is_dir():
            names.update(p.name for p in root.iterdir() if (p / 'templates').is_dir())
    return sorted(names)


@dataclass
class Result:
    out: Path
    pages: int = 0
    files: int = 0
    seconds: float = 0.0
    warnings: list[str] = field(default_factory=list)


def default_home(host, plugins, theme: str = '') -> list[str]:
    """The front page's blocks while site.toml lists none: a plugin's, else the theme's, else intro and news."""
    blocks = None
    for plugin in plugins:
        hook = getattr(plugin, 'default_home', None)
        blocks = (hook(host) if hook else None) or blocks
    if not blocks and theme:
        for folder in theme_chain(theme, host.site_dir):
            blocks = theme_info(folder).get('home')
            if blocks:
                break
    return list(blocks or ['intro', 'news'])


def home_blocks(host, theme: str) -> list:
    """Every block the front page can have: the theme's, then the plugins'. None for a theme that lays it out itself."""
    from .plugin import HomeBlock

    found: dict[str, HomeBlock] = {}
    for folder in reversed(theme_chain(theme, host.site_dir)):
        info = theme_info(folder)
        if info.get('front_page') == 'fixed':
            return []
        found.update({k: HomeBlock(k, *v) for k, v in info.get('blocks', {}).items()})
    for plugin in host.plugins():
        found.update({b.id: b for b in (plugin.home_blocks() if hasattr(plugin, 'home_blocks') else [])})
    return list(found.values())


class SiteView:
    """What templates see as ``site``."""

    def __init__(self, builder: 'Builder'):
        self._b = builder
        cfg = builder.config
        self.config = cfg
        self.title = cfg.title
        self.base_url = cfg.base_url
        self.params = _Attr(cfg.params)
        self.menu = cfg.menu
        self.language = cfg.language
        self.business = builder.ws.profile
        self.social = builder.ws.profile.social
        self.now = builder.now.astimezone(builder.tz)
        self.year = self.now.year
        self.css: list[str] = []
        self.preview = builder.preview
        self.version = ''
        for vf in (builder.site_dir / 'version', builder.ws.root / 'version'):
            if vf.is_file():
                self.version = vf.read_text(encoding='utf-8').strip()
                break

    @property
    def home(self) -> Page:
        return self._b.home

    @property
    def default_home(self) -> list[str]:
        return default_home(self._b.ws, self._b.plugins, self._b.config.theme)

    @property
    def theme_css(self) -> list[str]:
        """Each theme's own stylesheets, the one it builds on first: ``css`` in theme.toml."""
        out: list[str] = []
        for folder in reversed(self._b.themes):
            for rel in theme_info(folder).get('css', []):
                out.append('/' + str(rel).lstrip('/'))
        return out

    @property
    def pages(self) -> list[Page]:
        return self._b.listed_pages()

    @property
    def sections(self) -> dict[str, Page]:
        return {p.path.strip('/'): p for p in self._b.pages if p.kind == 'section'}

    @property
    def taxonomies(self) -> dict[str, Page]:
        return self._b.taxonomy_pages

    def get_page(self, path: str) -> Optional[Page]:
        return self._b.by_path.get('/' + str(path).strip('/') + '/' if str(path).strip('/') else '/')

    def has(self, section: str) -> bool:
        return self.get_page(section) is not None

    def regular_pages(self, section: Optional[str] = None) -> list[Page]:
        pages = [p for p in self._b.listed_pages() if section is None or p.section == section]
        return by_date(pages)

    def articles(self) -> list[Page]:
        """Pages inside a section, newest first: not the site's own pages at the top, such as About."""
        return [p for p in self.regular_pages() if p.section]

    def ordered(self, section: str) -> list[Page]:
        """A section's pages in their own order, first to last."""
        return self._b.ordered.get(section, [])

    def plural(self, name: str) -> str:
        """A taxonomy's plural, from either form."""
        return self._b.taxonomies().get(name, name)

    def next_in(self, section: str) -> Optional[dt.datetime]:
        """When the section's next scheduled page goes live."""
        times = [schedule.page_times(p, self._b.tz)[0] for p in self._b.withheld if p.section == section]
        times = [t for t in times if t and t > self._b.now]
        return min(times).astimezone(self._b.tz) if times else None

    def file_exists(self, rel: str) -> bool:
        return self._b.output_exists(rel)


class _Attr(dict):
    """A dict whose keys read as attributes, recursively, missing as empty."""

    def __getattr__(self, name):
        value = self.get(name)
        return _Attr(value) if isinstance(value, dict) else value


def leading_paragraphs(html: str, words: int) -> str:
    """The opening paragraphs of rendered HTML, until they hold ``words`` words."""
    out, count = [], 0
    for chunk in html.split('</p>'):
        if '<p>' not in chunk:
            break
        para = chunk[chunk.index('<p>') :] + '</p>'
        out.append(para)
        count += len(md.plain(para).split())
        if count >= words:
            break
    text = ''.join(out)
    if text.startswith('<p>') and text.count('<p>') == 1:
        text = text[3:-4]
    return text


def cut_short(summary: str, content: str) -> bool:
    """Whether a summary leaves out words, pictures, players or code that the page has."""
    if md.plain(summary).split() != md.plain(content).split():
        return True
    rich = r'<(img|iframe|video|audio|figure|table|pre|ul|ol|blockquote)\b'
    return len(re.findall(rich, content)) > len(re.findall(rich, summary))


def sequence_value(value) -> tuple:
    """Numbers in order, then text, then nothing."""
    try:
        return (0, float(value), '')
    except (TypeError, ValueError):
        return (2, 0, '') if value is None else (1, 0, str(value))


def rebase(html: str, base: str) -> str:
    """Makes relative src, href and poster values start at ``base``."""
    return _REL.sub(lambda m: f'{m.group(1)}{base}{m.group(2)}{m.group(3)}', html or '')


#: A stylesheet, script or image a page loads from the site itself.
_LOADED = re.compile(r'(<(?:link|script|img)\b[^>]*?\s(?:href|src)=")(/(?!/)[^"?#]+\.(?:css|js|svg|png|jpe?g|gif|webp|avif|ico))(")', re.I)

VIDEO_SHORTCODE = re.compile(r'\{\{<\s*video\s+(?:src=)?["\']?([^"\'\s>]+)[^>]*>\}\}')
_REL = re.compile(r'(\b(?:src|href|poster)=")(?!/|#|[a-z][a-z0-9+.-]*:)([^"]+)(")')


def groupby_run(pages, key: str) -> list[dict]:
    """Splits a list into runs that share a front matter value."""
    runs: list[dict] = []
    for p in pages:
        name = p.params.get(key) or ''
        if not runs or runs[-1]['name'] != name:
            runs.append({'name': name, 'pages': []})
        runs[-1]['pages'].append(p)
    return runs


_HEADING = re.compile(r'<h([23])[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>', re.S)


def toc(html) -> list[dict]:
    """The h2 and h3 headings of rendered HTML that have an id: level, id and text, for a table of contents."""
    return [{'level': int(level), 'id': hid, 'text': md.plain(text)} for level, hid, text in _HEADING.findall(str(html or ''))]


def ics_date(value) -> str:
    """A date or time as iCalendar writes it, in UTC."""
    if not value:
        return ''
    if isinstance(value, str):
        value = dt.datetime.fromisoformat(value)
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            return value.strftime('%Y%m%dT%H%M%S')
        return value.astimezone(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    return value.strftime('%Y%m%d')


def by_date(pages: list[Page]) -> list[Page]:
    floor = dt.datetime.min
    return sorted(pages, key=lambda p: ((p.date.replace(tzinfo=None) if p.date else floor), p.title), reverse=True)


def by_weight(pages: list[Page]) -> list[Page]:
    """Weight (0 last), then date newest first, then title."""
    floor = dt.datetime.min
    dated = sorted(pages, key=lambda p: p.link_title.lower())
    dated = sorted(dated, key=lambda p: p.date.replace(tzinfo=None) if p.date else floor, reverse=True)
    return sorted(dated, key=lambda p: (p.weight == 0, p.weight))


class Builder:
    def __init__(
        self,
        ws,
        preview: bool = False,
        out: Optional[Path] = None,
        base_url: Optional[str] = None,
        local: bool = False,
        now: Optional[dt.datetime] = None,
        link_from: Optional[Path] = None,
        theme: Optional[str] = None,
    ):
        """theme: build with another theme than site.toml's, as a trial; nothing is written to the site."""
        self.ws = ws
        self.preview = preview
        self.local = local
        self.link_from = Path(link_from) if link_from else None
        self.site_dir = ws.site_dir
        cfg_path = self.site_dir / SITE_FILE
        if not cfg_path.is_file():
            raise BuildError(f'{cfg_path} not found')
        self.config = SiteConfig.load(cfg_path)
        if base_url:
            self.config.base_url = base_url if base_url.endswith('/') else base_url + '/'
        if local:
            self.config.base_url = '/'
        if theme and theme != self.config.theme:
            from .starter import trial

            trial(self.config, theme, ws.site_dir)
        default = ws.build_dir / 'preview' if preview else ws.dist_dir / ('site-local' if local else 'site')
        self.out = Path(out) if out else default
        self.themes = theme_chain(self.config.theme, self.site_dir)
        self.theme = self.themes[0]
        try:
            self.tz = schedule.zone(self.config.timezone)
        except schedule.ScheduleError as exc:
            raise BuildError(str(exc)) from exc
        self.now = now or dt.datetime.now(dt.timezone.utc)
        self.plugins = [p for p in ws.plugins()]
        self.warnings: list[str] = []
        self.pages: list[Page] = []
        self.by_path: dict[str, Page] = {}
        self.taxonomy_pages: dict[str, Page] = {}
        self.home: Optional[Page] = None
        self.withheld: list[Page] = []
        self.ordered: dict[str, list[Page]] = {}
        self.asset_sources: dict[str, Path] = {}
        self._outputs: set[str] = set()
        self._stamps: dict[str, str] = {}
        self._base_path = ''
        self.md = md.make(unsafe_html=self.config.markdown.get('unsafe_html', True), typographer=self.config.markdown.get('typographer', True))
        self.shortcode_funcs: dict = {'policy': policy_shortcode}
        for p in self.plugins:
            self.shortcode_funcs.update(p.shortcodes())
        self.processor = Processor(self._render_shortcode, lambda text: md.render(text, self.md))

    # -- messages -----------------------------------------------------------

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    # -- collecting -----------------------------------------------------------

    def taxonomies(self) -> dict[str, str]:
        tax = dict(self.config.taxonomies)
        for p in self.plugins:
            try:
                tax.update(p.taxonomies(self.ws))
            except TypeError:
                tax.update(p.taxonomies())
        return tax

    def listed_pages(self) -> list[Page]:
        return [p for p in self.pages if p.kind == 'page' and p.listed and p.rendered]

    def collect(self) -> None:
        pages, self.copy_files = load_content(self.site_dir / 'content')
        self.view = SiteView(self)
        for plugin in self.plugins:
            for key, func in plugin.site_helpers(self).items():
                setattr(self.view, key, func)
        for plugin in self.plugins:
            for page in plugin.site_pages(self.ws, self):
                page.origin = page.origin if page.origin != 'content' else plugin.id
                pages.append(page)
        pages = self._release(pages)
        for p in pages:
            self.asset_sources.update({p.path + name: path for name, path in p.files.items()})

        # Home and sections
        home = next((p for p in pages if p.kind == 'home'), None)
        if home is None:
            home = Page(kind='home', path='/', params={'title': self.config.title})
            pages.insert(0, home)
        self.home = home
        # content/categories/projects/_index.md describes a term, and is not a section.
        tax = self.taxonomies()
        described = {p.path: p for p in pages if p.kind == 'section' and p.path.count('/') > 2 and p.path.split('/')[1] in tax.values()}
        pages = [p for p in pages if described.get(p.path) is not p]
        sections = {p.path: p for p in pages if p.kind == 'section'}
        for p in pages:
            if p.kind == 'page' and p.section:
                top = f'/{p.section}/'
                if top not in sections:
                    sections[top] = Page(kind='section', path=top, section=p.section)
                    pages.append(sections[top])
        for path, s in sections.items():
            s.section = path.strip('/').split('/')[0]

        # A regular page at a section's URL (content/projects.md beside
        # content/projects/) takes the place of an untitled section list.
        regular_paths = {p.path: p for p in pages if p.kind == 'page' and not p.output}
        for path, s in list(sections.items()):
            if path in regular_paths and s.source is None:
                s.params['build'] = {'render': 'never'}

        # Parents
        section_list = sorted(sections.values(), key=lambda s: -len(s.path))

        def owner(p: Page) -> Page:
            base = p.path
            if p.source is not None and p.kind == 'page':
                rel = p.source.relative_to(self.site_dir / 'content') if p.origin == 'content' else None
                if rel is not None:
                    base = '/' + '/'.join(rel.parent.parts) + '/'
            elif p.kind == 'page':
                base = p.path.rstrip('/').rsplit('/', 1)[0] + '/'
            for s in section_list:
                if s is p:
                    continue
                if base.startswith(s.path) and (p.kind == 'page' or len(s.path) < len(p.path)):
                    return s
            return home

        for p in pages:
            if p.kind in ('page', 'section'):
                p.parent = owner(p)
        for p in pages:
            if p.parent is not None and p.listed:
                p.parent.pages.append(p)
        for p in pages:
            if p.kind in ('home', 'section'):
                p.pages = by_weight(p.pages)
        self._sequence(pages)

        # Taxonomies
        listed = [p for p in pages if p.kind == 'page' and p.listed]
        term_pages: dict[str, Page] = {}
        tax_pages: dict[str, Page] = {}

        def term(plural: str, value: str) -> Optional[Page]:
            """The page for a term, with those it is inside."""
            parts = [x.strip() for x in value.split('/') if x.strip()] if plural in self.config.nested else [value]
            above, path, found = tax_pages[plural], f'/{plural}/', None
            for n, part in enumerate(parts):
                path += f'{urlize(part)}/'
                found = term_pages.get(path)
                if found is None:
                    about = described.get(path)
                    params, body = (about.params, about.body) if about else ({}, '')
                    found = Page(
                        kind='term', path=path, term=str(params.get('title') or part), taxonomy=plural, parent=above, params=params, body=body,
                        source=about.source if about else None, label='/'.join(parts[: n + 1]),
                    )
                    term_pages[path] = found
                    tax_pages[plural].pages.append(found)
                    if above.kind == 'term':
                        above.children.append(found)
                above = found
            return found

        for singular, plural in tax.items():
            tp = Page(kind='taxonomy', path=f'/{plural}/', taxonomy=plural, parent=home)
            tax_pages[plural] = tp
            for page in listed:
                values = page.params.get(plural) or (page.params.get(singular) if page.origin == 'content' else None)
                if isinstance(values, str):
                    values = [values]
                if not isinstance(values, list):
                    continue
                for value in values:
                    if value in (None, ''):
                        continue
                    tpg = term(plural, str(value))
                    if tpg is None:
                        continue
                    page.terms.setdefault(plural, [])
                    if tpg not in page.terms[plural]:
                        page.terms[plural].append(tpg)
                    while tpg.kind == 'term':
                        if page not in tpg.pages:
                            tpg.pages.append(page)
                        tpg = tpg.parent
            tp.pages.sort(key=lambda t: t.label.lower().split('/'))
        for t in term_pages.values():
            t.pages = by_date(t.pages)
            t.children.sort(key=lambda c: c.term.lower())
        # A taxonomy's own _index.md (content/tags/_index.md) titles it.
        for plural, tp in tax_pages.items():
            existing = sections.get(tp.path)
            if existing is not None:
                tp.params = existing.params
                tp.body = existing.body
                pages.remove(existing)
        self.taxonomy_pages = tax_pages
        pages.extend(tax_pages.values())
        pages.extend(term_pages.values())

        self.pages = pages
        self.by_path = {}
        for p in pages:
            if p.kind == 'page' and p.path in self.by_path and self.by_path[p.path].kind == 'page':
                self.warn(f'two pages share {p.path}: {self.by_path[p.path].source} and {p.source}')
            if p.kind == 'page' or p.path not in self.by_path or not self.by_path[p.path].rendered:
                self.by_path[p.path] = p
        for plugin in self.plugins:
            hook = getattr(plugin, 'site_ready', None)
            if hook:
                hook(self)

    def _release(self, pages: list[Page]) -> list[Page]:
        """Drops drafts and pages outside their publish window; a preview keeps and marks them."""
        keep, hidden = [], []
        for p in pages:
            try:
                start, _ = schedule.page_times(p, self.tz)
                up = schedule.live(p, self.now, self.tz)
            except schedule.ScheduleError as exc:
                raise BuildError(f'{p.source or p.path}: {exc}') from exc
            if self._undated(p) and not p.draft:
                self.warn(f'{p.path}: no publish time, so it is held back (the queue command gives it one)')
                up = False
            if not up and start and start > self.now:
                p.scheduled = start
            if self.preview or p.kind == 'home':
                keep.append(p)
            elif not up:
                self.withheld.append(p)
                if p.kind == 'section':
                    hidden.append(p.path)
            elif not p.draft or p.kind != 'page':
                keep.append(p)
        if hidden:
            below = [p for p in keep if any(p.path.startswith(h) for h in hidden)]
            self.withheld.extend(below)
            keep = [p for p in keep if p not in below]
        return keep

    def _undated(self, p: Page) -> bool:
        """A page with no publish time, in a section that publishes to a cadence."""
        cadence = self.config.sections.get(p.section, {}).get('cadence')
        return bool(cadence) and p.kind == 'page' and schedule.page_times(p, self.tz)[0] is None

    def change_points(self) -> list[dt.datetime]:
        """Future times at which the published site changes, earliest first."""
        times = set()
        for p in load_content(self.site_dir / 'content')[0]:
            if p.draft:
                continue
            try:
                times.update(t for t in schedule.page_times(p, self.tz) if t and t > self.now)
            except schedule.ScheduleError as exc:
                raise BuildError(f'{p.source}: {exc}') from exc
        return sorted(times)

    def _sequence(self, pages: list[Page]) -> None:
        """Puts each section's pages in order and links neighbours.

        The order is the section's ``sequence`` key, or date, oldest first.
        """
        groups: dict[str, list[Page]] = {}
        for p in pages:
            if p.kind == 'page' and p.section and p.listed:
                groups.setdefault(p.section, []).append(p)
        for section, group in groups.items():
            key = self.config.sections.get(section, {}).get('sequence')
            if key:
                group.sort(key=lambda p: sequence_value(p.params.get(key)))
                seen: dict = {}
                for p in group:
                    value = p.params.get(key)
                    if value is None:
                        self.warn(f'{p.path}: no {key!r}, so it sorts last')
                    elif value in seen:
                        self.warn(f'{p.path} and {seen[value]} share {key} {value}')
                    seen[value] = p.path
            else:
                group = list(reversed(by_date(group)))
            for n, p in enumerate(group):
                p.number = n + 1
                p.first, p.last = group[0], group[-1]
                p.prev = group[n - 1] if n else None
                p.next = group[n + 1] if n + 1 < len(group) else None
            self.ordered[section] = group

    def view_url(self, p: Page) -> str:
        return self.env.filters['rel_url'](p.url)

    # -- rendering Markdown -------------------------------------------------------

    def _render_shortcode(self, call: Call) -> str:
        func = self.shortcode_funcs.get(call.name)
        if func is not None:
            try:
                return str(func(call, self))
            except Exception as exc:
                self.warn(f'{getattr(call.page, "path", "?")}: shortcode {call.name}: {exc}')
                return ''
        try:
            template = self.env.get_template(f'shortcodes/{call.name}.html')
        except TemplateNotFound:
            self.warn(f'{getattr(call.page, "path", "?")}: unknown shortcode {call.name!r}')
            return ''
        return template.render(args=call.args, kw=call.kw, inner=Markup(call.inner or ''), page=call.page, site=self.view, call=call)

    def render_markdown(self) -> None:
        for p in self.pages:
            if not p.body:
                continue
            body = p.body
            try:
                p.content = self.processor.render_page(body, page=p, site=self.view)
            except Exception as exc:
                raise BuildError(f'{p.source or p.path}: {exc}') from exc
            if '<!--more-->' in body:
                p.summary_html = self.processor.render_page(body.split('<!--more-->')[0], page=p, site=self.view)
                p.truncated = bool(body.split('<!--more-->', 1)[1].strip())
            else:
                p.summary_html = leading_paragraphs(p.content, 70)
                p.truncated = cut_short(p.summary_html, p.content)

    # -- templates ------------------------------------------------------------------

    def make_env(self) -> Environment:
        # Site overrides theme, theme overrides plugins' defaults.
        dirs = [self.site_dir / 'templates', *(t / 'templates' for t in self.themes)]
        for plugin in self.plugins:
            d = plugin.template_dir()
            if d:
                dirs.append(d)
        env = Environment(
            loader=ChoiceLoader([FileSystemLoader(str(d)) for d in dirs if d.is_dir()]), autoescape=True, trim_blocks=True, lstrip_blocks=True
        )
        base_path = '/' + self.config.base_url.split('://', 1)[-1].split('/', 1)[-1] if '://' in self.config.base_url else self.config.base_url
        base_path = base_path.rstrip('/')
        self._base_path = base_path

        def rel_url(value) -> str:
            v = str(value or '')
            if '://' in v or v.startswith(('mailto:', 'tel:', '#', '//')):
                return v
            return base_path + '/' + v.lstrip('/') if v.startswith('/') or base_path else ('/' + v.lstrip('/'))

        def abs_url(value) -> str:
            v = str(value or '')
            if '://' in v:
                return v
            return self.config.base_url.rstrip('/') + '/' + v.lstrip('/')

        def markdownify(value) -> Markup:
            return Markup(md.render_inline(str(value or '')))

        def date_long(value) -> str:
            return f'{value:%B} {value.day}, {value.year}' if value else ''

        def iso_date(value) -> str:
            return value.strftime('%Y-%m-%d') if value else ''

        def truncate(value, length: int = 160) -> str:
            v = str(value or '')
            return v if len(v) <= length else v[: length - 1].rstrip() + '…'

        @pass_context
        def term_title(ctx, page) -> str:
            return page.term or page.title

        from .images import Images
        from .posters import Posters

        self.images = Images(self)
        self.posters = Posters(self.ws.build_dir / 'cache')
        env.filters.update(
            rel_url=rel_url,
            abs_url=abs_url,
            markdownify=markdownify,
            plainify=lambda v: md.plain(str(v or '')),
            date_long=date_long,
            iso_date=iso_date,
            truncate_text=truncate,
            urlize=urlize,
            humanize=humanize,
            term_title=term_title,
            by_date=by_date,
            groupby_run=groupby_run,
            markdown=lambda v: Markup(md.render(str(v or ''), self.md)),
            rebase=lambda v, base: Markup(rebase(str(v or ''), str(base))),
            by_weight=by_weight,
            srcset=self.images.srcset,
            youtube=youtube.player,
            embed=lambda v: embeds.find(v, self.config.base_url),
            urlquery=lambda v: quote(str(v or '')),
            toc=toc,
            ics_date=ics_date,
        )
        env.globals.update(picture=self.picture, glyph=glyphs.for_site(self.site_dir).inline, site=None, pressroom={'name': identity.NAME, 'url': identity.HOME})
        return env

    #: front-matter lists that hold a page's pictures and videos
    MEDIA_KEYS = ('panels', 'media', 'photos', 'videos', 'gallery', 'portrait')

    def picture(self, page) -> str:
        """A page's one picture, for lists and shared links: thumb, image or cover when set, else the first
        video's poster, else the picture its video site shows for it, else its first picture."""
        if page is None:
            return ''
        p = page.params
        for key in ('thumb', 'image', 'cover'):
            if p.get(key):
                return page.asset(p[key])
        items: list = []
        for key in self.MEDIA_KEYS:
            v = p.get(key)
            items += v if isinstance(v, list) else [v] if v else []
        for m in VIDEO_SHORTCODE.finditer(page.body or ''):
            poster = re.search(r'poster=["\']([^"\']+)', m.group(0))
            items.append({'src': m.group(1), 'poster': poster.group(1) if poster else ''})
        for m in items:
            m = m if isinstance(m, dict) else {'src': str(m)}
            src = str(m.get('src') or '')
            if m.get('poster'):
                return page.asset(m['poster'])
            if embeds.find(src):
                found = self.posters.of(src)
                if found:
                    return found
            elif re.search(r'\.(png|jpe?g|webp|gif|avif)$', src, re.I):
                return page.asset(src)
        return ''

    def template_for(self, p: Page) -> str:
        names: list[str] = []
        if p.kind == 'home':
            names = ['home.html', 'list.html']
        elif p.kind == 'section':
            names = ([f'{p.layout}.html'] if p.layout else []) + [f'{p.section}/list.html', 'list.html']
        elif p.kind == 'taxonomy':
            names = [f'{p.taxonomy}/terms.html', 'terms.html']
        elif p.kind == 'term':
            names = [f'{p.taxonomy}/taxonomy.html', 'taxonomy.html']
        else:
            if p.layout:
                names += [f'{p.section}/{p.layout}.html', f'{p.layout}.html']
            names += [f'{p.section}/single.html', 'single.html']
        for name in names:
            try:
                self.env.get_template(name)
                return name
            except TemplateNotFound:
                continue
        raise BuildError(f'no template for {p.kind} {p.path} (tried {", ".join(names)})')

    # -- output ------------------------------------------------------------------------

    def output_exists(self, rel: str) -> bool:
        return rel.lstrip('/') in self._outputs

    def write(self, rel: str, data) -> None:
        """Writes text or bytes to the output."""
        rel = rel.lstrip('/')
        raw = data if isinstance(data, bytes) else str(data).encode('utf-8')
        target = self._target(rel)
        old = self.link_from / rel if self.link_from else None
        if old and old.is_file() and old.stat().st_size == len(raw) and old.read_bytes() == raw:
            os.link(old, target)
        else:
            target.write_bytes(raw)

    def copy(self, src: Path, rel: str) -> None:
        """Copies a file to the output, linking to an unchanged copy in ``link_from``."""
        rel = rel.lstrip('/')
        target = self._target(rel)
        old = self.link_from / rel if self.link_from else None
        if old and old.is_file():
            a, b = src.stat(), old.stat()
            if a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns:
                os.link(old, target)
                return
        shutil.copy2(src, target)

    def _target(self, rel: str) -> Path:
        target = self.out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.unlink(missing_ok=True)
        self._outputs.add(rel)
        return target

    def _copy_tree(self, src: Optional[Path]) -> int:
        if not src or not src.is_dir():
            return 0
        n = 0
        for path in sorted(src.rglob('*')):
            rel = path.relative_to(src)
            if path.is_file() and not any(part.startswith('.') and part not in SERVED for part in rel.parts):
                self.copy(path, rel.as_posix())
                n += 1
        return n

    def page_file(self, p: Page) -> str:
        if p.output:
            return p.output.lstrip('/')
        return (p.path.strip('/') + '/index.html').lstrip('/')

    def render_page(self, p: Page) -> str:
        template = self.env.get_template(self.template_for(p))
        return self.stamp(template.render(page=p, site=self.view))

    def stamp(self, html: str) -> str:
        """Adds ?v=HASH to the styles, scripts and images a page loads, so a cache never
        serves an old copy of one that changed."""
        if self.local:
            return html

        def version(m):
            rel = m.group(2).removeprefix(self._base_path).lstrip('/')
            if rel not in self._stamps:
                path = self.out / rel
                known = rel in self._outputs and path.is_file()
                self._stamps[rel] = hashlib.sha256(path.read_bytes()).hexdigest()[:8] if known else ''
            v = self._stamps[rel]
            return f'{m.group(1)}{m.group(2)}?v={v}{m.group(3)}' if v else m.group(0)

        return _LOADED.sub(version, html)

    def feed(self, p: Page) -> str:
        if p.kind == 'home':
            source = self.listed_pages()
        elif p.kind == 'section':
            source = self._recursive(p)
        elif p.kind == 'taxonomy':
            source = p.pages
        else:
            source = p.regular_pages
        items = by_date([x for x in source if x.kind == 'page' or p.kind == 'taxonomy'])
        base = self.config.base_url.rstrip('/')
        title = self.config.title if p.kind == 'home' else f'{p.term or p.title} on {self.config.title}'
        out = [
            '<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
            '  <channel>',
            f'    <title>{_html.escape(title)}</title>',
            f'    <link>{base}{p.path}</link>',
            f'    <description>Recent content on {_html.escape(self.config.title)}</description>',
            f'    <language>{self.config.language}</language>',
            f'    <atom:link href="{base}{p.path}index.xml" rel="self" type="application/rss+xml" />',
        ]
        for x in items:
            out += ['    <item>', f'      <title>{_html.escape(x.term or x.title)}</title>', f'      <link>{base}{x.url}</link>']
            if x.date:
                d = x.date if x.date.tzinfo else x.date.replace(tzinfo=self.tz)
                out.append(f'      <pubDate>{format_datetime(d)}</pubDate>')
            out += [
                f'      <guid>{base}{x.url}</guid>',
                f'      <description>{_html.escape(self.feed_body(x))}</description>',
                '    </item>',
            ]
        out += ['  </channel>', '</rss>']
        return '\n'.join(out) + '\n'

    def feed_body(self, p: Page) -> str:
        """A page in a feed: the <section>/feed.html or feed.html template, else its summary."""
        base = self.config.base_url.rstrip('/')
        for name in (f'{p.section}/feed.html', 'feed.html'):
            try:
                body = self.env.get_template(name).render(page=p, site=self.view)
                break
            except TemplateNotFound:
                continue
        else:
            body = p.summary_html or p.description
        return re.sub(r'(\b(?:src|href|poster)=")/(?!/)', rf'\g<1>{base}/', rebase(body, base + p.path))

    def _recursive(self, section: Page) -> list[Page]:
        out, stack, seen = [], [section], set()
        while stack:
            s = stack.pop()
            for x in s.pages:
                if id(x) in seen:
                    continue
                seen.add(id(x))
                if x.kind == 'page':
                    out.append(x)
                elif x.kind == 'section':
                    stack.append(x)
        return out

    def search_index(self) -> list[dict]:
        """Every listed page's words: title, address from the site's top, section, date, and text with any transcript."""
        out = []
        for p in self.listed_pages():
            if p.kind != 'page' or not p.rendered:
                continue
            words = [p.description, md.plain(p.content)]
            transcript = p.params.get('transcript')
            if isinstance(transcript, str) and transcript.strip():
                words.append(md.plain(md.render(transcript, self.md)))
            out.append({
                't': p.title, 'u': p.url.lstrip('/'), 's': p.section.replace('-', ' ').replace('_', ' ').capitalize() if p.section else '',
                'd': p.date.strftime('%Y-%m-%d') if p.date else '', 'x': ' '.join(' '.join(w for w in words if w).split()),
            })
        return out

    def write_search(self) -> int:
        """/search/, its index and its script. 1 when the theme has a search.html."""
        try:
            t = self.env.get_template('search.html')
        except TemplateNotFound:
            self.warn('search is on, but the theme has no search.html')
            return 0
        self.write('res/search-index.js', 'window.PRESSROOM_SEARCH = ' + json.dumps(self.search_index(), ensure_ascii=False) + ';\n')
        self.write('res/search.js', (Path(__file__).parent / 'assets' / 'search.js').read_text(encoding='utf-8'))
        page = Page(kind='page', path='/search/', params={'title': 'Search'})
        self.write('search/index.html', self.stamp(t.render(page=page, site=self.view)))
        return 1

    def sitemap(self) -> str:
        base = self.config.base_url.rstrip('/')
        out = ['<?xml version="1.0" encoding="utf-8" standalone="yes"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for p in sorted(self.pages, key=lambda x: x.path):
            if not p.rendered or not p.in_sitemap or p.draft or p.output == '/404.html':
                continue
            if self.by_path.get(p.path) is not p and not p.output:
                continue
            out.append('  <url>')
            out.append(f'    <loc>{base}{p.url}</loc>')
            if p.date:
                out.append(f'    <lastmod>{p.date:%Y-%m-%d}</lastmod>')
            out.append('  </url>')
        out.append('</urlset>')
        return '\n'.join(out) + '\n'

    def redirect(self, target: str) -> str:
        url = _html.escape(self.config.base_url.rstrip('/') + target)
        return (
            f'<!DOCTYPE html><html lang="{self.config.language}"><head><title>{url}</title>'
            f'<link rel="canonical" href="{url}"><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0; url={url}"></head></html>\n'
        )

    # -- the build ------------------------------------------------------------------------

    def build(self) -> Result:
        start = time.monotonic()
        if self.out.exists():
            for child in self.out.iterdir():
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        self.out.mkdir(parents=True, exist_ok=True)
        self.env = self.make_env()
        self.collect()
        self.env.globals['site'] = self.view

        files = sum(self._copy_tree(t / 'static') for t in reversed(self.themes))
        for plugin in self.plugins:
            files += self._copy_tree(plugin.static_dir())
        for plugin in self.plugins:
            hook = getattr(plugin, 'write_assets', None)
            if hook:
                hook(self.ws, self)
            self.view.css.extend(plugin.site_css(self.ws, self))
        files += self._copy_tree(self.site_dir / 'static')
        content_dir = self.site_dir / 'content'
        for path in self.copy_files:
            rel = path.relative_to(content_dir).as_posix()
            self.copy(path, rel)
            files += 1
        for url, path in self.asset_sources.items():
            self.copy(path, url)
            files += 1

        self.render_markdown()
        count = 0
        for p in self.pages:
            if not p.rendered or (self.by_path.get(p.path) is not p and not p.output):
                continue
            self.write(self.page_file(p), self.render_page(p))
            count += 1
            for alias in p.params.get('aliases') or []:
                a = '/' + str(alias).strip('/') + '/'
                taken = self.by_path.get(a)
                if taken is not None and taken.rendered:
                    if taken is not p:
                        self.warn(f'{p.path}: its old address {a} is another page now')
                    continue
                self.write(a.strip('/') + '/index.html', self.redirect(p.url))
            if p.kind in ('home', 'section', 'taxonomy', 'term'):
                self.write(p.path.strip('/') + '/index.xml' if p.path != '/' else 'index.xml', self.feed(p))
        if not self.output_exists('404.html'):
            try:
                t = self.env.get_template('404.html')
                self.write('404.html', self.stamp(t.render(page=Page(kind='page', path='/404.html', params={'title': 'Page not found'}), site=self.view)))
                count += 1
            except TemplateNotFound:
                pass
        if self.config.search:
            count += self.write_search()
        for section, ordered in self.ordered.items():
            if self.config.sections.get(section, {}).get('sequence'):
                self.write(f'{section}/pages.json', json.dumps([self.view_url(p) for p in ordered]))
        self.write('sitemap.xml', self.sitemap())
        if self.config.robots and not self.output_exists('robots.txt'):
            self.write('robots.txt', 'User-agent: *\n')
        self.images.finish()
        if self.local:
            localize(self.out)
        return Result(out=self.out, pages=count, files=files, seconds=time.monotonic() - start, warnings=list(self.warnings))


_ATTR = re.compile(r'(\b(?:href|src|action|poster)=")(/[^"]*)(")')
_SRCSET = re.compile(r'(\bsrcset=")([^"]*)(")')
_CSSURL = re.compile(r'(url\(\s*["\']?)(/[^)"\']*)(["\']?\s*\))')
_REFRESH = re.compile(r'(content="0; url=)(/[^"]*)(")')


def _relative(target: str, here: str, out: Path) -> str:
    """target ("/a/b/") as seen from the folder `here` (relative to out)."""
    if target.startswith('//'):
        return target
    cut = min([i for i in (target.find('#'), target.find('?')) if i >= 0], default=len(target))
    path, rest = target[:cut], target[cut:]
    rel = path.lstrip('/')
    if path.endswith('/') or (out / rel).is_dir():
        rel = (rel.rstrip('/') + '/index.html').lstrip('/')
    return os.path.relpath(out / rel, out / here).replace(os.sep, '/') + rest


def localize(out: Path) -> None:
    """Rewrite root-relative links so the site opens straight from disk."""
    for path in out.rglob('*'):
        if path.suffix not in ('.html', '.css', '.xml') or not path.is_file():
            continue
        here = path.parent.relative_to(out).as_posix()
        text = path.read_text(encoding='utf-8')
        fix = lambda m: m.group(1) + _relative(m.group(2), here, out) + m.group(3)  # noqa: E731

        def srcset(m):
            parts = []
            for entry in m.group(2).split(','):
                bits = entry.strip().split(' ', 1)
                if bits and bits[0].startswith('/'):
                    bits[0] = _relative(bits[0], here, out)
                parts.append(' '.join(bits))
            return m.group(1) + ', '.join(parts) + m.group(3)

        new = _CSSURL.sub(fix, text)
        if path.suffix == '.html':
            new = _REFRESH.sub(fix, _SRCSET.sub(srcset, _ATTR.sub(fix, new)))
        if new != text:
            path.write_text(new, encoding='utf-8')


def policy_shortcode(call, builder) -> str:
    """{{< policy "name" ["https://repo/blob/main/docs/"] >}}

    Prints a document kept outside the site, word for word: site.toml [mounts] maps
    "policies/<name>.md" to the file. The file's "# Title" line is left out, since the page
    prints its own title. A second argument resolves the document's relative links against
    that URL.
    """
    name = call.get(0)
    key = f'policies/{name}.md'
    rel = builder.config.mounts.get(key)
    if not rel:
        raise ValueError(f'no [mounts] entry for {key!r} in site.toml')
    path = Path(rel).expanduser()
    path = path if path.is_absolute() else (builder.site_dir / rel).resolve()
    if not path.is_file():
        raise FileNotFoundError(f'{key} -> {path} not found')
    text = path.read_text(encoding='utf-8').replace('\r\n', '\n')
    lines = text.split('\n')
    if lines and lines[0].startswith('# '):
        title = lines[0][2:].strip()
        if call.page is not None and title != call.page.title:
            builder.warn(f"policy {name!r}: page title {call.page.title!r} differs from the policy's own {title!r}")
        lines = lines[1:]
    body = '\n'.join(lines)
    straight = len(re.findall(r"""['"]""", re.sub(r'`[^`]*`|\]\([^)]*\)', '', body)))
    if straight:
        builder.warn(f'policy {name!r}: {straight} straight quote(s); use \u2019 \u201c \u201d so the page reads as the document does')
    rel_link = re.compile(r'\]\(([^):/#][^):]*)\)')
    base = call.get(1)
    if base:
        body = rel_link.sub(lambda m: f']({base}{m.group(1)})', body)
    elif rel_link.search(body):
        builder.warn(f'policy {name!r}: relative links would 404; pass the document\u2019s folder URL as a second argument')
    return md.render(body, builder.md)


def build(ws, preview: bool = False, out: Optional[Path] = None) -> Result:
    return Builder(ws, preview=preview, out=out).build()
