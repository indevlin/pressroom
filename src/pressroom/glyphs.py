"""The icon set: drawn from geometry in assets/glyphs, and from a site's own glyphs/ folder.

    {{ glyph('mail') }}            in templates, inline and in the text's colour
    {{< glyph "mail" >}}           in pages
    place(site_dir, 'mail')        as a file, static/images/glyphs/mail.svg

A source holds shapes only. Stroke, fill, caps and joins are added when it is drawn.
Interface glyphs sit on a 24 x 24 grid; brand marks are filled and keep their own box.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from typing import Optional

from markupsafe import Markup

from .paths import bundled

SVG_NS = 'http://www.w3.org/2000/svg'
GRID = '0 0 24 24'
NAME = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
NUMBER = re.compile(r'^-?(\d+(\.\d*)?|\.\d+)$')
PATH = re.compile(r'^[MmLlHhVvCcSsQqTtAaZz0-9eE.,\s+-]+$')
POINTS = re.compile(r'^[0-9.,\s-]+$')
STROKED = ' fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
FILLED = ' fill="currentColor"'
SHAPES = {
    'path': {'d'},
    'circle': {'cx', 'cy', 'r'},
    'ellipse': {'cx', 'cy', 'rx', 'ry'},
    'rect': {'x', 'y', 'width', 'height', 'rx', 'ry'},
    'line': {'x1', 'y1', 'x2', 'y2'},
    'polyline': {'points'},
    'polygon': {'points'},
}
COLOUR = re.compile(r'^(#[0-9a-fA-F]{3,8}|[a-zA-Z]+)$')


class GlyphError(ValueError):
    pass


def local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def shapes(parent: ET.Element, brand: bool, out: list[str]) -> list[str]:
    for el in parent:
        tag = local(el.tag)
        if tag == 'g':
            if el.attrib:
                raise GlyphError('<g> may not carry attributes')
            shapes(el, brand, out)
            continue
        if tag in ('title', 'desc'):
            continue
        if tag not in SHAPES:
            raise GlyphError(f'<{tag}> is not allowed')
        extra = set(el.attrib) - SHAPES[tag] - ({'fill-rule', 'clip-rule'} if brand else set())
        if extra:
            raise GlyphError(f'<{tag}> has attributes that are not allowed: {", ".join(sorted(extra))}')
        for key, value in el.attrib.items():
            rule = {'d': PATH, 'points': POINTS}.get(key) or (None if key.endswith('-rule') else NUMBER)
            if rule and not rule.match(value.strip()):
                raise GlyphError(f'<{tag}> {key} is not plain geometry')
        out.append(f'<{tag}' + ''.join(f' {k}="{escape(el.attrib[k])}"' for k in sorted(el.attrib)) + '/>')
    return out


def draw(source: Path, brand: bool = False) -> str:
    """One source as a complete <svg>. Raises GlyphError when it breaks the rules above."""
    if not NAME.match(source.stem):
        raise GlyphError('a name is lower-case words joined by hyphens')
    try:
        root = ET.fromstring(source.read_text(encoding='utf-8'))
    except ET.ParseError as exc:
        raise GlyphError(f'not well-formed: {exc}') from None
    if local(root.tag) != 'svg':
        raise GlyphError('the root element is not <svg>')
    box = ' '.join(root.attrib.get('viewBox', '').split())
    if len(box.split()) != 4 or not all(NUMBER.match(n) for n in box.split()):
        raise GlyphError(f'bad viewBox {box!r}')
    if not brand and box != GRID:
        raise GlyphError(f'viewBox is {box!r}, not {GRID!r}')
    body = shapes(root, brand, [])
    if not body:
        raise GlyphError('no shapes')
    return f'<svg xmlns="{SVG_NS}" viewBox="{box}"{FILLED if brand else STROKED}>{"".join(body)}</svg>'


#: dropped from an owner's file: they set colour and looks, which the site sets itself
LOOKS = {'fill', 'stroke', 'style', 'class', 'id', 'opacity', 'fill-opacity', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'color'}
SKIPPED = {'title', 'desc', 'defs', 'metadata', 'style', 'namedview'}


def tidy_brand(text: str) -> str:
    """An owner's monochrome mark as a brand source: geometry only, in one <svg>. Raises GlyphError for what it can't keep."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise GlyphError(f'not well-formed: {exc}') from None
    if local(root.tag) != 'svg':
        raise GlyphError('the root element is not <svg>')
    box = ' '.join(root.attrib.get('viewBox', '').split())
    if not box:
        w, h = (re.sub(r'(px|pt)$', '', root.attrib.get(k, '')) for k in ('width', 'height'))
        if not (NUMBER.match(w or '') and NUMBER.match(h or '')):
            raise GlyphError('it has no viewBox, and no width and height to make one from')
        box = f'0 0 {w} {h}'
    out: list[str] = []

    def walk(parent: ET.Element) -> None:
        for el in parent:
            tag = local(el.tag)
            if tag in SKIPPED or el.tag.startswith('{') and 'svg' not in el.tag:
                continue
            if 'transform' in el.attrib:
                raise GlyphError(f'<{tag}> has a transform: apply it in a drawing program first (Inkscape: Path > Object to Path, then save as plain SVG)')
            if tag in ('g', 'a', 'switch'):
                walk(el)
                continue
            if tag not in SHAPES:
                raise GlyphError(f'<{tag}> is not a plain shape; convert it to a path first')
            keep = {k: v for k, v in el.attrib.items() if k in SHAPES[tag] or k in ('fill-rule', 'clip-rule')}
            out.append(f'<{tag}' + ''.join(f' {k}="{escape(keep[k])}"' for k in sorted(keep)) + '/>')

    walk(root)
    if not out:
        raise GlyphError('no shapes')
    return f'<svg xmlns="{SVG_NS}" viewBox="{box}">{"".join(out)}</svg>\n'


def add_brand(site_dir: Path, name: str, source: Path, kit: str = '') -> Path:
    """An owner's mark, from their brand kit, as the site's brand glyph NAME. kit: where it came from, noted beside it."""
    import datetime as dt

    if not NAME.match(name):
        raise GlyphError('a name is lower-case words joined by hyphens')
    folder = Path(site_dir) / 'glyphs' / 'brands'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'{name}.svg'
    target.write_text(tidy_brand(Path(source).read_text(encoding='utf-8')), encoding='utf-8')
    draw(target, True)
    notes = folder / 'SOURCES.txt'
    line = f'{name}\t{kit or source.name}\t{dt.date.today().isoformat()}\n'
    notes.write_text((notes.read_text(encoding='utf-8') if notes.is_file() else 'mark\tfrom\tadded\n') + line, encoding='utf-8')
    return target


#: the social and creator platforms `glyphs brands` puts in a site: our name, the package's
PLATFORMS = {
    'app-store': 'appstore', 'apple-music': 'applemusic', 'apple-podcasts': 'applepodcasts',
    'artstation': 'artstation', 'audiomack': 'audiomack', 'bandcamp': 'bandcamp', 'battle-net': 'battledotnet',
    'behance': 'behance', 'bluesky': 'bluesky', 'buy-me-a-coffee': 'buymeacoffee', 'cash-app': 'cashapp',
    'codeberg': 'codeberg', 'curseforge': 'curseforge', 'deezer': 'deezer', 'dev-to': 'devdotto',
    'deviantart': 'deviantart', 'discord': 'discord', 'dribbble': 'dribbble', 'duolingo': 'duolingo', 'ebay': 'ebay',
    'epic-games': 'epicgames', 'etsy': 'etsy', 'facebook': 'facebook', 'flickr': 'flickr', 'github': 'github',
    'gitlab': 'gitlab', 'goodreads': 'goodreads', 'google-play': 'googleplay', 'gumroad': 'gumroad',
    'hashnode': 'hashnode', 'imdb': 'imdb', 'instagram': 'instagram', 'itch-io': 'itchdotio', 'kakaotalk': 'kakaotalk',
    'keybase': 'keybase', 'kick': 'kick', 'ko-fi': 'kofi', 'lemmy': 'lemmy', 'letterboxd': 'letterboxd',
    'liberapay': 'liberapay', 'line': 'line', 'mastodon': 'mastodon', 'matrix': 'matrix', 'medium': 'medium',
    'modrinth': 'modrinth', 'open-collective': 'opencollective', 'patreon': 'patreon',
    'paypal': 'paypal', 'peertube': 'peertube', 'pinterest': 'pinterest', 'pixelfed': 'pixelfed', 'pixiv': 'pixiv',
    'playstation': 'playstation', 'quora': 'quora', 'reddit': 'reddit', 'roblox': 'roblox', 'rss': 'rss',
    'shopify': 'shopify', 'signal': 'signal', 'snapchat': 'snapchat', 'soundcloud': 'soundcloud',
    'spotify': 'spotify', 'stack-overflow': 'stackoverflow', 'steam': 'steam', 'strava': 'strava',
    'substack': 'substack', 'telegram': 'telegram', 'threads': 'threads', 'tidal': 'tidal', 'tiktok': 'tiktok',
    'tumblr': 'tumblr', 'twitch': 'twitch', 'venmo': 'venmo', 'viber': 'viber', 'vimeo': 'vimeo', 'vk': 'vk',
    'wechat': 'wechat', 'whatsapp': 'whatsapp', 'x': 'x', 'xing': 'xing', 'youtube': 'youtube',
    'youtube-music': 'youtubemusic', 'zoom': 'zoom',
    # not in the package at its owners' request: added from their kits with `glyphs brand`
    'amazon': '', 'linkedin': '', 'nexus-mods': '', 'slack': '', 'xbox': '', 'nintendo': '', 'last-fm': '', 'microsoft-teams': '', 'skype': '',
}
#: where the marks come from: Simple Icons, CC0, each mark traced from its owner's
PACKAGE = 'https://registry.npmjs.org/simple-icons/latest'


def fetch_package(url: str = PACKAGE, timeout: float = 60) -> tuple[str, bytes]:
    """The package's version and its tarball."""
    import urllib.request

    agent = {'User-Agent': 'pressroom'}
    with urllib.request.urlopen(urllib.request.Request(url, headers=agent), timeout=timeout) as r:
        info = json.load(r)
    with urllib.request.urlopen(urllib.request.Request(info['dist']['tarball'], headers=agent), timeout=timeout) as r:
        return str(info['version']), r.read()


def install_brands(site_dir: Path, names=(), force: bool = False, fetch=fetch_package) -> tuple[list[str], list[str], list[str]]:
    """Puts platform marks in site/glyphs/brands: names, or every one in PLATFORMS. A name not listed
    is looked up as the package's own. Marks already there stay unless force.
    Added, kept, and not in the package."""
    import datetime as dt
    import io
    import tarfile

    wanted = {n: PLATFORMS.get(n, n.replace('-', '')) for n in names} if names else dict(PLATFORMS)
    for n in wanted:
        if not NAME.match(n):
            raise GlyphError(f'{n}: a name is lower-case words joined by hyphens')
    folder = Path(site_dir) / 'glyphs' / 'brands'
    kept = [n for n in wanted if (folder / f'{n}.svg').is_file() and not force]
    todo = {n: s for n, s in wanted.items() if n not in kept}
    if not todo:
        return [], kept, []
    version, data = fetch()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        about = {e['slug']: e for e in json.load(tar.extractfile('package/data/simple-icons.json'))}
        drawn = {}
        for n, slug in todo.items():
            if slug and slug in about:
                drawn[n] = (tidy_brand(tar.extractfile(f'package/icons/{slug}.svg').read().decode('utf-8')), about[slug])
    folder.mkdir(parents=True, exist_ok=True)
    notes = folder / 'SOURCES.txt'
    lines = notes.read_text(encoding='utf-8').splitlines() if notes.is_file() else ['mark\tfrom\tadded']
    lines = [line for line in lines if line.split('\t')[0] not in drawn]
    today = dt.date.today().isoformat()
    for n, (svg, e) in drawn.items():
        (folder / f'{n}.svg').write_text(svg, encoding='utf-8')
        lines.append(f'{n}\t{e.get("guidelines") or e.get("source")} (Simple Icons {version})\t{today}')
    notes.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return sorted(drawn), kept, sorted(n for n in todo if n not in drawn)


class Glyphs:
    """The built-in set, with a site's own over it."""

    def __init__(self, own: Optional[Path] = None):
        self.folders = [(bundled('assets', 'glyphs', 'ui'), False), (bundled('assets', 'glyphs', 'brands'), True)]
        if own:
            self.folders = [(own, False), (own / 'brands', True), *self.folders]
        self._drawn: dict[str, str] = {}

    def names(self) -> list[str]:
        return sorted({p.stem for folder, _ in self.folders for p in folder.glob('*.svg')})

    def svg(self, name: str) -> str:
        """The drawing, or nothing for a name that is not in the set."""
        if name not in self._drawn:
            found = next(((f / f'{name}.svg', b) for f, b in self.folders if NAME.match(name) and (f / f'{name}.svg').is_file()), None)
            self._drawn[name] = draw(*found) if found else ''
        return self._drawn[name]

    def inline(self, name: str, cls: str = '', label: str = '') -> Markup:
        body = self.svg(name)
        if not body:
            return Markup('<span class="glyph-text">{}</span>').format(label) if label else Markup('')
        attrs = f' class="glyph{(" " + cls) if cls else ""}" width="1em" height="1em"'
        attrs += f' role="img" aria-label="{Markup.escape(label)}"' if label else ' aria-hidden="true"'
        return Markup(body.replace('<svg ', f'<svg{attrs} ', 1))

    def check(self) -> list[str]:
        problems = []
        for folder, brand in self.folders:
            for p in sorted(folder.glob('*.svg')):
                try:
                    draw(p, brand)
                except GlyphError as exc:
                    problems.append(f'{p.name}: {exc}')
        return problems


def for_site(site_dir: Path) -> Glyphs:
    return Glyphs(Path(site_dir) / 'glyphs')


def place(site_dir: Path, name: str, colour: str = '', size: int = 0) -> str:
    """Draws a glyph into static/images/glyphs/ and returns its address."""
    body = for_site(site_dir).svg(name)
    if not body:
        raise GlyphError(f'no glyph called {name!r}')
    if colour:
        if not COLOUR.match(colour):
            raise GlyphError(f'{colour!r} is not a colour: give #rrggbb or a name')
        body = body.replace('currentColor', colour)
    if size:
        body = body.replace('<svg ', f'<svg width="{size}" height="{size}" ', 1)
    stem = name + (f'-{colour.lstrip("#").lower()}' if colour else '')
    out = Path(site_dir) / 'static' / 'images' / 'glyphs' / f'{stem}.svg'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body + '\n', encoding='utf-8')
    return f'/images/glyphs/{stem}.svg'


BUILT_IN = Glyphs()
svg, names, glyph = BUILT_IN.svg, BUILT_IN.names, BUILT_IN.inline
