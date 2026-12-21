"""Pages from what Cutaway publishes. docs/cutaway.md shows it from the user's side.

Cutaway writes two JSON files; their format is its docs/format.md:

    PROJECT/cutaway.json                              cast, channels and the scenes
    PROJECT/scenes/SCENE/render/SCENE.cutaway.json    one scene: films, addresses, poster, transcript

Paths in either are relative to the file they are in.
"""

from __future__ import annotations

import json
import re
import shutil
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit

from . import embeds, posters, youtube
from .docfile import DocFile

VERSION = 1
PROJECT, SCENE = 'cutaway-project', 'cutaway-scene'
Fetch = Callable[[str], str]


class CutawayError(ValueError):
    pass


@dataclass
class Scene:
    path: Path
    data: dict

    def __getattr__(self, key):
        if key.startswith('_'):
            raise AttributeError(key)
        return self.data.get(key)

    @property
    def id(self) -> str:
        return str(self.data['scene']['id'])

    @property
    def key(self) -> str:
        """What a page keeps, to be found again."""
        return f'{self.data["project"]["id"]}/{self.id}'

    @property
    def title(self) -> str:
        return str(self.data['scene'].get('title') or self.id)

    @property
    def number(self) -> int:
        return int(self.data['scene'].get('number') or 0)

    def file(self, name) -> Optional[Path]:
        """A file the manifest names, if it is there and inside the scene's project."""
        if not name:
            return None
        p = (self.path.parent / str(name)).resolve()
        return p if p.is_file() and p.is_relative_to(self.path.resolve().parents[3] if len(self.path.parents) > 3 else self.path.parent) else None

    @property
    def transcript(self) -> str:
        p = self.file((self.data.get('transcript') or {}).get('file'))
        return p.read_text(encoding='utf-8').strip() if p else ''


@dataclass
class Found:
    scenes: list[Scene] = field(default_factory=list)
    project: dict = field(default_factory=dict)
    folder: Optional[Path] = None


def read_json(path: Path, kind: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise CutawayError(f'{path}: {exc}') from exc
    if not isinstance(data, dict) or data.get('format') != kind:
        raise CutawayError(f'{path} is not a {kind} file')
    if int(data.get('version', 0)) > VERSION:
        raise CutawayError(f'{path} is version {data["version"]}, newer than this program reads ({VERSION}): update it')
    return data


def scene_file(path: Path) -> Scene:
    data = read_json(path, SCENE)
    if not (data.get('scene') or {}).get('id') or not (data.get('project') or {}).get('id'):
        raise CutawayError(f'{path} does not say which scene it is')
    return Scene(path, data)


def read(where: Path) -> Found:
    """A project's folder, a scene's, or either JSON file."""
    where = Path(where).expanduser()
    if where.is_file() and where.name != 'cutaway.json':
        return Found([scene_file(where)])
    folder = where.parent if where.is_file() else where
    if (folder / 'cutaway.json').is_file():
        data = read_json(folder / 'cutaway.json', PROJECT)
        scenes = [scene_file(p) for p in (folder / str(s) for s in data.get('scenes') or []) if p.is_file()]
        return Found(sorted(scenes, key=lambda s: (s.number, s.id)), data, folder)
    files = sorted([*folder.glob('*.cutaway.json'), *folder.glob('render/*.cutaway.json')])
    if not files:
        raise CutawayError(f'nothing published from Cutaway in {folder}: run cutaway export there first')
    return Found([scene_file(p) for p in files])


# ── addresses ──────────────────────────────────────────────────────────────────────────────


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'en'})
    with urllib.request.urlopen(request, timeout=15) as r:
        return r.read(3_000_000).decode('utf-8', 'replace')


def feed_for(channel: str, get: Fetch = fetch) -> str:
    """The feed of a YouTube channel or playlist. A @handle's page is read for its channel id."""
    found = embeds.playlist(channel)
    if found:
        return found
    if urlsplit(str(channel)).hostname not in youtube.HOSTS:
        raise CutawayError(f'{channel!r} is not a YouTube channel or playlist')
    m = re.search(r'feeds/videos\.xml\?channel_id=(UC[\w-]{22})', get(channel))
    if not m:
        raise CutawayError(f'no channel id on {channel}; give its /channel/UC… address')
    return f'https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}'


def videos(channel: str, get: Fetch = fetch) -> list[tuple[str, str]]:
    """(title, address) of a channel's newest public videos. YouTube lists 15."""
    try:
        root = ET.fromstring(get(feed_for(channel, get)))
    except (OSError, ET.ParseError) as exc:
        raise CutawayError(f'could not read {channel}: {exc}') from exc
    ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
    out = []
    for e in root.findall('a:entry', ns):
        link = e.find('a:link', ns)
        href = link.get('href', '') if link is not None else ''
        out.append((e.findtext('a:title', '', ns), href or f'https://www.youtube.com/watch?v={e.findtext("yt:videoId", "", ns)}'))
    return out


def words(text: str) -> str:
    return ' '.join(re.findall(r'\w+', str(text).lower()))


def match(title: str, listed: list[tuple[str, str]]) -> list[str]:
    """The addresses of videos with this title, else of ones whose title has it in."""
    wanted = words(title)
    exact = [u for t, u in listed if words(t) == wanted]
    return exact or [u for t, u in listed if wanted and f' {wanted} ' in f' {words(t)} ']


# ── importing ──────────────────────────────────────────────────────────────────────────────


@dataclass
class Brought:
    scene: str
    path: Path
    new: bool
    notes: list[str] = field(default_factory=list)


class Importer:
    """Uses site.toml [cutaway]: type, channel, target, and fields (a scene's value -> front matter key)."""

    def __init__(self, ops, get: Fetch = fetch):
        self.ops, self.get = ops, get
        self.settings = ops.site.cutaway or {}
        name = str(self.settings.get('type') or '')
        chosen = ops.types.get(name) if name else next((t for t in ops.types.values() if t.bundle and t.media and t.sequence), None)
        if chosen is None:
            raise CutawayError(f'no content type {name!r} for scenes' if name else 'this site has no content type for scenes: set [cutaway] type')
        if not chosen.bundle:
            raise CutawayError(f'type {chosen.id} needs bundle = true, to hold a scene\'s files')
        self.type = chosen
        self._listed: Optional[list[tuple[str, str]]] = None

    def key(self, what: str, *guesses: str) -> str:
        """The front matter key for a scene's value, or nothing when the site has no place for it."""
        given = (self.settings.get('fields') or {}).get(what)
        if given is not None:
            return str(given)
        known = {f.key for f in self.type.fields} | set(self.ops.site.taxonomies) | set(self.ops.site.taxonomies.values())
        return next((g for g in guesses if g in known), '')

    def page_for(self, scene: Scene):
        return next((i for i in self.ops.items() if i.page.params.get('cutaway') == scene.key), None)

    def addresses(self, scene: Scene, channel: str, notes: list[str]) -> list[str]:
        target = str(self.settings.get('target') or '')
        links = [x for x in scene.links or [] if isinstance(x, dict) and embeds.find(x.get('url'))]
        main = [x for x in links if x.get('target') == target] if target else []
        if links:
            return [(main or links)[0]['url']]
        if not channel:
            return []
        if self._listed is None:
            self._listed = videos(channel, self.get)
        hits = match(scene.title, self._listed)
        if len(hits) == 1:
            notes.append(f'found its video on the channel: {hits[0]}')
            return hits
        notes.append(f'{len(hits)} videos on the channel match its title; add the address yourself' if hits else 'no public video on the channel has its title yet')
        return []

    def bring(self, scene: Scene, channel: str = '', url: str = '', film: bool = False, refresh: bool = False) -> Brought:
        """Makes the scene's page, or updates it. What was written in the page since is kept, unless ``refresh``."""
        if url and not embeds.find(url):
            raise CutawayError(f'{url} is not a video this site can show')
        notes: list[str] = []
        there = self.page_for(scene)
        info = scene.data['scene']
        fields = {
            self.key('transcript', 'transcript'): scene.transcript,
            self.key('cast', 'characters', 'character', 'cast'): [str(c.get('name')) for c in scene.cast or [] if c.get('name')],
            self.key('description', 'description') or 'description': str(info.get('description') or ''),
            self.key('tags', 'tags', 'tag'): [str(t) for t in scene.tags or []],
            self.key('project'): str(scene.data['project'].get('name') or ''),
        }
        fields = {k: v for k, v in fields.items() if k and v}
        if there:
            path = there.path
        else:
            sequence = self.key('number') or (self.type.sequence.key if self.type.sequence else '')
            taken = {i.page.params.get(sequence) for i in self.ops.items(self.type.section)} if sequence else set()
            number = {sequence: str(scene.number)} if sequence and scene.number and scene.number not in taken else {}
            if sequence and scene.number in taken:
                notes.append(f'number {scene.number} is taken, so it has the next free one')
            path = self.ops.new(self.type.id, scene.title, number)
        doc = DocFile.read(path)
        doc.data['cutaway'] = scene.key
        if refresh:
            doc.data['title'] = scene.title
        for k, v in fields.items():
            if refresh or doc.data.get(k) in (None, '', []):
                doc.data[k] = v
        links = [url] if url else self.addresses(scene, channel or str(self.settings.get('channel') or ''), notes)
        self.media(doc, scene, links, film, notes)
        doc.write()
        return Brought(scene.key, path, there is None, notes)

    def copy(self, scene: Scene, name, doc: DocFile) -> str:
        src = scene.file(name)
        if src is None:
            return ''
        shutil.copy2(src, doc.path.parent / src.name)
        return src.name

    def media(self, doc: DocFile, scene: Scene, links: list[str], film: bool, notes: list[str]) -> None:
        key = self.type.media.key if self.type.media else ''
        still = (scene.poster or {}).get('file')
        if not key:
            return
        films = [f for f in scene.films or [] if f.get('file')]
        target = str(self.settings.get('target') or '')
        films.sort(key=lambda f: f.get('target') != target)
        pictures = [p for p in scene.images or [] if p.get('file')]
        about = str(scene.data['scene'].get('description') or scene.title)
        fresh: list[dict] = []
        if links:
            fresh = [{'src': u, 'alt': about} for u in links]
        elif film and films:
            name = self.copy(scene, films[0]['file'], doc)
            if name:
                fresh = [{'src': name, 'alt': about}]
                if films[0].get('captions') == 'file' and films[0].get('vtt') and self.copy(scene, films[0]['vtt'], doc):
                    fresh[0]['captions'] = Path(films[0]['vtt']).name
            else:
                notes.append('its film is not rendered')
        elif pictures and not films:
            fresh = [{'src': n, 'alt': str(p.get('alt') or '')} for p in pictures if (n := self.copy(scene, p['file'], doc))]
        # YouTube and Vimeo give their own picture; a film file or another site's video takes the scene's
        poster = ''
        for m in fresh if still else []:
            e = embeds.find(m['src'])
            if not m['src'].lower().endswith(('.png', '.jpg', '.jpeg', '.webp')) and not (e and e.service in posters.ORIGINS):
                poster = poster or self.copy(scene, still, doc)
                if poster:
                    m['poster'] = poster
        before = [m if isinstance(m, dict) else {'src': str(m), 'alt': ''} for m in doc.data.get(key) or []]
        if not fresh:
            if not before:
                notes.append('no address for its film yet: cutaway link, or import it again with the address')
            return
        ours = {Path(str(x['file'])).name for x in [*films, *pictures]} | {m['src'] for m in fresh}
        was = {m.get('src'): m for m in before}
        if links:
            # an address stands in for the film's own file, and for an earlier address of the same service
            service = embeds.find(links[0]).service
            ours |= {m['src'] for m in before if (e := embeds.find(m.get('src'))) and e.service == service}
        doc.data[key] = [{**m, **{k: v for k, v in was.get(m['src'], {}).items() if v}} for m in fresh] + [m for m in before if m.get('src') not in ours]

    def cast(self, found: Found) -> list[Path]:
        """Pages for people in the project's cast who have none, when the site has a type for them."""
        kind = self.ops.types.get(str(self.settings.get('character') or 'character'))
        if kind is None or found.folder is None:
            return []
        have = {i.title.lower() for i in self.ops.items(kind.section)}
        made = []
        for person in found.project.get('cast') or []:
            name = str(person.get('name') or '')
            if not name or name.lower() in have:
                continue
            path = self.ops.new(kind.id, name, {'role': str(person['role'])} if person.get('role') and kind.field('role') else {})
            portrait = (found.folder / str(person.get('portrait') or '')).resolve()
            if person.get('portrait') and portrait.is_file() and portrait.is_relative_to(found.folder.resolve()) and kind.bundle and kind.media:
                self.ops.add_media(path, [portrait])
            doc = DocFile.read(path)
            for m in (doc.data.get(kind.media.key) or []) if kind.media else []:
                m['alt'] = m.get('alt') or name
            doc.body = str(person.get('about') or doc.body)
            doc.write()
            made.append(path)
        return made
