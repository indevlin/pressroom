"""Operations shared by the command line and the full-screen interface."""

from __future__ import annotations

import datetime as dt
import re
import shutil
import subprocess
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from .. import csp, embeds, glyphs, posters, schedule
from ..build import Builder
from ..content import Page, load_content, urlize
from ..deploy import Copy, Server, Status, push, server_for
from ..docfile import DocFile, put_key
from ..preview import Preview
from . import types as types_mod
from . import vhost
from .config import Config

VIDEO = ('.mp4', '.webm', '.mov')
IMAGE = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.avif', '.svg')


class OpError(Exception):
    pass


@dataclass
class Item:
    """One content file as the lists show it."""

    page: Page
    slug: str
    section: str
    title: str
    state: str  # live | scheduled | waiting | draft | expired
    publish: Optional[dt.datetime]
    order: Any = None

    @property
    def path(self) -> Path:
        return self.page.source


class Ops:
    def __init__(self, name: str, project, cfg: Optional[Config] = None):
        self.name, self.project, self.cfg = name, project, cfg or Config.load()
        self.hosted = cfg is None
        self.reload()
        self._preview: Optional[Preview] = None

    def reload(self) -> None:
        self.site = self.project.config()
        self.tz = schedule.zone(self.site.timezone)
        self.types = types_mod.load(self.project, self.site)

    @property
    def content(self) -> Path:
        return self.project.site_dir / 'content'

    def now(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc)

    # ── content ────────────────────────────────────────────────────────────────────────────

    def items(self, section: Optional[str] = None) -> list[Item]:
        now, out = self.now(), []
        for p in load_content(self.content)[0]:
            if p.kind != 'page' or (section is not None and p.section != section):
                continue
            try:
                start, end = schedule.page_times(p, self.tz)
            except schedule.ScheduleError as exc:
                raise OpError(f'{p.source}: {exc}') from exc
            settings = self.site.sections.get(p.section, {})
            if p.draft:
                state = 'draft'
            elif start is None and settings.get('cadence'):
                state = 'waiting'
            elif start and start > now:
                state = 'scheduled'
            elif end and end <= now:
                state = 'expired'
            else:
                state = 'live'
            name = p.source.parent.name if p.source.stem == 'index' else p.source.stem
            out.append(Item(p, name, p.section, p.title, state, start, p.params.get(settings.get('sequence', ''))))
        floor = dt.datetime.min.replace(tzinfo=dt.timezone.utc)
        out.sort(key=lambda i: (i.section, i.order if isinstance(i.order, (int, float)) else 0, i.publish or floor, i.title))
        return out

    def folder_of(self, item: Item) -> str:
        """Where a page is, below content/."""
        folder = item.path.parent.parent if item.path.stem == 'index' else item.path.parent
        rel = folder.relative_to(self.content).as_posix()
        return '' if rel == '.' else rel

    def find(self, which: str) -> Item:
        """By file name, path, title, or sequence number."""
        items = self.items()
        wanted = which.strip().strip('/')
        for test in (
            lambda i: i.slug == wanted or i.page.path.strip('/') == wanted,
            lambda i: i.order is not None and str(i.order) == wanted,
            lambda i: i.title.lower() == wanted.lower(),
            lambda i: wanted.lower() in i.slug.lower(),
        ):
            hits = [i for i in items if test(i)]
            if len(hits) == 1:
                return hits[0]
            if hits:
                raise OpError(f'{which!r} matches several: {", ".join(i.slug for i in hits[:6])}')
        raise OpError(f'no page matches {which!r}')

    def next_number(self, ctype: types_mod.ContentType) -> int:
        key = ctype.sequence.key
        used = [p.params.get(key) for p in load_content(self.content)[0] if p.section == ctype.section]
        return int(max([u for u in used if isinstance(u, (int, float))], default=0)) + 1

    def new(
        self, type_id: str, title: str, values: Optional[dict[str, str]] = None, media: tuple = (), publish: str = '', draft: bool = False,
        poster: str = '', folder: str = '',
    ) -> Path:
        """``folder`` is below content/, and inside the type's own folder if it has one."""
        ctype = self.types.get(type_id)
        if ctype is None:
            raise OpError(f'no content type {type_id!r}; this site has {", ".join(self.types)}')
        slug = urlize(re.sub(r'[^\w\s-]', '', title)) or 'untitled'
        lists = {*self.site.taxonomies, *self.site.taxonomies.values()}
        try:
            given = {k: types_mod.convert(ctype.field(k) or (types_mod.Field(k, kind='list') if k in lists else None), v) for k, v in (values or {}).items()}
        except ValueError as exc:
            raise OpError(str(exc)) from exc
        when = self.parse_when(publish) if publish else None
        cadence = self.site.sections.get(ctype.section, {}).get('cadence')
        if when is None and ctype.section and not cadence:
            when = self.now().astimezone(self.tz)
        today = self.now().astimezone(self.tz).date()
        data: dict[str, Any] = {'title': title}
        if when:
            data['publish'] = schedule.stamp(when)
        for f in ctype.fields:
            if f.key in given:
                data[f.key] = given.pop(f.key)
            elif f.kind == 'sequence':
                data[f.key] = self.next_number(ctype)
            elif f.kind == 'media':
                data[f.key] = []
            elif f.kind == 'picture' and not f.default:
                continue
            elif isinstance(f.default, str) and '{date' in f.default and when is None:
                data[f.key] = ''
            else:
                value = types_mod.expand(f.default, today, when.date() if when else today)
                data[f.key] = value if value is not None else ([] if f.kind == 'list' else '')
        data.update(given)
        if draft or ctype.draft:
            data['draft'] = True
        try:
            name = ctype.name.format(**{**{k: v for k, v in data.items() if v not in ('', [])}, 'slug': slug})
        except (KeyError, ValueError) as exc:
            raise OpError(f'type {type_id}: cannot make a name from {ctype.name!r}: {exc}') from exc
        place = self.content / (folder.strip('/') or ctype.section)
        if ctype.section and Path(ctype.section) not in (place.relative_to(self.content), *place.relative_to(self.content).parents):
            raise OpError(f'{ctype.label} pages go in content/{ctype.section}, or a folder inside it')
        path = place / name / 'index.md' if ctype.bundle else place / f'{name}.md'
        if path.exists() or (ctype.bundle and path.parent.exists()):
            raise OpError(f'{path.relative_to(self.content)} exists')
        DocFile(path, data, ctype.body).write()
        if media or poster:
            try:
                self.add_media(path, media, poster)
            except OpError:
                shutil.rmtree(path.parent) if ctype.bundle else path.unlink()
                raise
        return path

    def type_of(self, page: Page) -> Optional[types_mod.ContentType]:
        wanted = page.params.get('type')
        if wanted in self.types:
            return self.types[wanted]
        return next((t for t in self.types.values() if t.section and t.section == page.section), None)

    def add_media(self, path: Path, files, poster: str = '') -> list[str]:
        """Copies files in beside a bundle's index.md and lists them in its media field, with any video links.

        ``poster`` is the picture for the videos added.
        """
        doc = DocFile.read(path)
        if path.stem != 'index':
            raise OpError(f'{path.name} is a single file; only a page with its own folder holds media')
        page = next((p for p in load_content(self.content)[0] if p.source == path), None)
        ctype = self.type_of(page) if page else None
        if poster and Path(poster).suffix.lower() not in IMAGE:
            raise OpError(f'{poster}: a poster is an image')

        def bring(file) -> str:
            src = Path(file).expanduser()
            if not src.is_file():
                raise OpError(f'{src} not found')
            if src.suffix.lower() not in VIDEO + IMAGE:
                raise OpError(f'{src.name}: not an image or a video')
            name = re.sub(r'[^\w.-]+', '-', src.name)
            if src.resolve() != (path.parent / name).resolve():
                shutil.copy2(src, path.parent / name)
            return name

        added = []
        for file in files:
            if str(file).startswith(('http://', 'https://')):
                if not embeds.find(file):
                    raise OpError(f'{file}: not a link to a video on {", ".join(embeds.NAMES.values())}')
                added.append(str(file))
            else:
                added.append(bring(file))
        cover = bring(poster) if poster else ''
        if ctype and ctype.media:
            listed = doc.data.get(ctype.media.key) or []
            have = {m.get('src') if isinstance(m, dict) else m for m in listed}
            fresh = [{'src': n, 'alt': ''} for n in added if n not in have]
            for m in fresh:
                if cover and (embeds.find(m['src']) or m['src'].lower().endswith(VIDEO)):
                    m['poster'] = cover
            doc.data[ctype.media.key] = listed + fresh
            doc.write()
        return added

    def bring_picture(self, path: Path, file) -> str:
        """Copies a picture in beside a bundle's index.md. Its name there."""
        src = Path(file).expanduser()
        if path.stem != 'index':
            raise OpError(f'{path.name} is a single file; only a page with its own folder holds pictures')
        if not src.is_file() or src.suffix.lower() not in IMAGE:
            raise OpError(f'{src.name}: not a picture')
        name = re.sub(r'[^\w.-]+', '-', src.name)
        if src.resolve() != (path.parent / name).resolve():
            shutil.copy2(src, path.parent / name)
        return name

    def set_key(self, path: Path, key: str, value: Any) -> None:
        put_key(path, key, value)

    # ── schedule ───────────────────────────────────────────────────────────────────────────

    def parse_when(self, text: str) -> dt.datetime:
        if text.strip().lower() == 'now':
            return self.now().astimezone(self.tz)
        try:
            when = schedule.moment(text, self.tz)
        except schedule.ScheduleError as exc:
            raise OpError(str(exc)) from exc
        return when.astimezone(self.tz)

    def schedule(self, item: Item, when: dt.datetime) -> None:
        self.set_key(item.path, 'publish', schedule.stamp(when))
        if item.page.draft:
            self.set_key(item.path, 'draft', None)
        self.fill_dates(item.path, when)

    def fill_dates(self, path: Path, when: dt.datetime) -> None:
        """Fills empty fields whose default depends on the publish day."""
        page = next((p for p in load_content(self.content)[0] if p.source == path), None)
        ctype = self.type_of(page) if page else None
        for f in ctype.fields if ctype else []:
            if isinstance(f.default, str) and '{date' in f.default and page.params.get(f.key) in (None, ''):
                self.set_key(path, f.key, types_mod.expand(f.default, self.now().date(), when.date()))

    def hold(self, item: Item, on: bool = True) -> None:
        self.set_key(item.path, 'draft', True if on else None)

    def queue_plan(self, section: Optional[str] = None, after: Optional[dt.datetime] = None) -> list[tuple[Item, dt.datetime]]:
        """Times for pages waiting for one, in sequence order, after everything already scheduled."""
        plan = []
        for name, settings in self.site.sections.items():
            cadence = settings.get('cadence')
            if not cadence or (section and name != section):
                continue
            items = self.items(name)
            taken = [i.publish for i in items if i.publish and i.state != 'draft']
            start = max([self.now(), *taken, *([after] if after else [])])
            try:
                free = schedule.slots(cadence, start, self.tz)
                plan += [(i, next(free)) for i in items if i.state == 'waiting']
            except schedule.ScheduleError as exc:
                raise OpError(f'[sections.{name}] {exc}') from exc
        return plan

    # ── what the site takes from other sites ─────────────────────────────────────────────────

    IMAGE_KEYS = ('poster', 'thumb', 'cover', 'image', 'photo', 'portrait')

    def needs(self) -> csp.Needs:
        """Players, pictures and scripts from other sites that the published pages use."""
        n = csp.Needs()
        pictures = re.compile(r'!\[[^\]]*\]\((https?://[^)\s]+)|<img\b[^>]*\bsrc=["\'](https?://[^"\']+)')
        for item in self.items():
            if item.state in ('draft',):
                continue
            values = [item.page.params]
            while values:
                v = values.pop()
                if isinstance(v, dict):
                    for key, inner in v.items():
                        if isinstance(inner, (dict, list)):
                            values.append(inner)
                        elif isinstance(inner, str) and key in ('src', *self.IMAGE_KEYS):
                            self._need(n, key, inner, item.slug)
                elif isinstance(v, list):
                    for inner in v:
                        if isinstance(inner, (dict, list)):
                            values.append(inner)
                        elif isinstance(inner, str):
                            self._need(n, 'src', inner, item.slug)
            for link in re.findall(r'\{\{<\s*video\s+(?:src=)?["\']?([^"\'\s>]+)', item.page.body or ''):
                self._need(n, 'src', link, item.slug)
            for m in pictures.finditer(item.page.body or ''):
                o = csp.origin(m.group(1) or m.group(2))
                if o:
                    n.add('img-src', o, f'a picture in {item.slug}')
        if self.site.deploy.get('analytics'):
            n.analytics(str(self.site.deploy['analytics']))
        return n

    def _need(self, n: csp.Needs, key: str, value: str, slug: str) -> None:
        player = embeds.find(value, self.site.base_url)
        if player:
            n.add('frame-src', player.origin, f'the {player.name} player in {slug}')
            for o in posters.ORIGINS.get(player.service, ()):
                n.add('img-src', o, f'{player.name} posters')
            return
        o = csp.origin(value)
        if o and (key in self.IMAGE_KEYS or re.search(r'\.(png|jpe?g|webp|gif|avif|svg)(\?|$)', value, re.I)):
            n.add('img-src', o, f'the {key} of {slug}')

    def policy(self) -> str:
        """The Content-Security-Policy the server sends: [deploy] csp, worked out when it is "auto"."""
        written = str(self.site.deploy.get('csp', '')).strip()
        return csp.auto(self.needs()) if written.lower() == 'auto' else written

    # ── checks ─────────────────────────────────────────────────────────────────────────────

    def check(self) -> list[str]:
        problems: list[str] = []
        for item in self.items():
            ctype = self.type_of(item.page)
            for f in ctype.fields if ctype else []:
                value = item.page.params.get(f.key)
                if f.required and value in (None, '', []):
                    problems.append(f'{item.slug}: {f.label or f.key} is empty')
                if f.kind == 'media':
                    for m in [value] if isinstance(value, (str, dict)) and value else value or []:
                        src = m.get('src') if isinstance(m, dict) else m
                        if not src:
                            problems.append(f'{item.slug}: a {f.key} entry has no src')
                        elif '/' not in str(src) and src not in item.page.files:
                            problems.append(f'{item.slug}: {src} is not in its folder')
                        if isinstance(m, dict) and not m.get('alt'):
                            problems.append(f'{item.slug}: {src} has no alt text')
                        player = embeds.find(src, self.site.base_url)
                        if player:
                            if player.service not in posters.ORIGINS and not (isinstance(m, dict) and m.get('poster')) and not item.page.params.get('thumb'):
                                problems.append(f'{item.slug}: {player.name} gives no picture for its videos and this one has no poster, so lists and shared links have none')
                        elif str(src).startswith(('http://', 'https://')):
                            problems.append(f'{item.slug}: {src} is not a link to a video it can show')
            if item.state in ('scheduled', 'draft', 'waiting'):
                text = item.path.read_text(encoding='utf-8')
                for name in set(re.findall(r'(?<![\w:/])/([\w./-]+\.(?:png|jpe?g|webp|gif|mp4|webm|avif|svg))', text)):
                    if (self.project.site_dir / 'static' / name).is_file():
                        problems.append(f'{item.slug}: /{name} is in static/, which is public before the page is')
        written = str(self.site.deploy.get('csp', '')).strip()
        if written and written.lower() != 'auto':
            for directive, origin, why in csp.blocked(written, self.needs()):
                problems.append(f'site.toml [deploy] csp blocks {origin} ({why}): add it to {directive}, or set csp = "auto"')
        own = glyphs.for_site(self.project.site_dir)
        problems += [f'site/glyphs/{p}' for p in own.check()]
        known = set(own.names())
        for path in sorted(self.content.rglob('*.md')):
            for name in re.findall(r'\{\{<\s*glyph\s+"?([\w-]+)', path.read_text(encoding='utf-8')):
                if name not in known:
                    problems.append(f'{path.relative_to(self.content)}: no glyph called {name!r}')
        for plugin in self.project.plugins():
            problems += [f'{plugin.name or plugin.id}: {p}' for p in (plugin.checks(self.project) if hasattr(plugin, 'checks') else [])]
        b = Builder(self.project, out=self.project.build_dir / 'check')
        problems += b.build().warnings
        return problems

    # ── preview and push ───────────────────────────────────────────────────────────────────

    def preview(self, port: int = 1313, theme: Optional[str] = None) -> str:
        if self._preview is None:
            p = Preview(self.project, port=port)
            p.theme = theme
            self._preview = p.start()
        if self._preview.last_error:
            raise OpError(f'could not build: {self._preview.last_error}')
        return self._preview.url

    def stop_preview(self) -> None:
        if self._preview:
            self._preview.stop()
            self._preview = None

    def browse(self, url: str) -> bool:
        if not self.cfg.browser:
            return webbrowser.open(url)
        argv = self.cfg.browser_argv(url)
        if not shutil.which(argv[0]):
            return False
        subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def edit(self, path: Path) -> bool:
        before = path.read_bytes()
        subprocess.run(self.cfg.editor_argv(path))
        return path.read_bytes() != before

    @property
    def server(self) -> Server:
        return server_for(self.project)

    def status(self) -> Status:
        return self.server.status()

    def server_config(self) -> str:
        """The Apache configuration site.toml asks for."""
        srv = self.server
        return vhost.render(self.site.base_url, self.site.deploy, srv.root, srv.name, self.policy())

    def apply_server(self, log: Callable[[str], None] = lambda s: None) -> str:
        """Re-deploys the server's settings: Pressroom's Cloudflare file where it is used, then the site's configuration."""
        srv = self.server
        include = vhost.proxy_include(self.site.deploy)
        if include == vhost.CLOUDFLARE_INCLUDE:
            srv.write_file(include, vhost.cloudflare_conf(vhost.cloudflare_ranges()), 'if command -v a2enmod >/dev/null; then a2enmod -q remoteip >/dev/null 2>&1 || true; fi')
            log(f'wrote {include}')
        return srv.apply_config(self.server_config())

    def server_drift(self) -> Optional[str]:
        """Why the server's configuration isn't what site.toml asks for; None when it is."""
        have = self.server.current_config()
        if have is None:
            return f'the server has no {self.server.config_file}'
        if have.strip() != self.server_config().strip():
            return f'{self.server.config_file} on the server is not what site.toml asks for'
        return None

    def push(self, log: Callable[[str], None]) -> list[Copy]:
        return push(self.project, log)

    def git_changes(self) -> Optional[int]:
        """Uncommitted files in the site's repository, or None outside one."""
        if not shutil.which('git'):
            return None
        p = subprocess.run(['git', '-C', str(self.project.root), 'status', '--porcelain'], capture_output=True, text=True)
        return len(p.stdout.splitlines()) if p.returncode == 0 else None
