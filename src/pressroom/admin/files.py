"""The files under content/ as a tree, and what can be done to them.

A folder's own page is its _index.md, or the page of the same name beside it
(projects.md beside projects/). Moving or renaming a published page adds its old
address to its ``aliases``, and the site redirects it.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..content import Page, humanize, load_content, load_file, urlize
from ..docfile import DocFile, put_key
from .ops import Item, OpError, Ops

INDEX = '_index.md'


@dataclass
class Node:
    """A folder or a page. ``path`` is the folder, or the page's file (a bundle's index.md)."""

    path: Path
    title: str
    folder: bool = False
    home: bool = False
    item: Optional[Item] = None  # its page; for a folder without one, what it would be
    written: bool = True  # False while a folder has no page
    children: list['Node'] = field(default_factory=list)

    @property
    def thing(self) -> Path:
        """What moves: the folder, a bundle's folder, or the file."""
        return self.path.parent if self.path.name == 'index.md' else self.path

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


def taxonomy_folders(ops: Ops) -> set[str]:
    return set(ops.site.taxonomies.values())


def tree(ops: Ops, below: str = '') -> list[Node]:
    """What is in content/, or in one folder of it: the folder's own page first, folders, then pages."""
    items = {i.path: i for i in ops.items()}
    base = ops.content / below if below else ops.content

    def own(folder: Path, beside: dict[str, Item]) -> tuple[Item, bool]:
        if folder.name in beside:
            return beside.pop(folder.name), True
        path = folder / INDEX
        there = path.is_file()
        page = load_file(path, path.relative_to(ops.content)) if there else Page('section', f'/{folder.relative_to(ops.content).as_posix()}/', source=path)
        page.section = page.section or folder.relative_to(ops.content).parts[0]
        return Item(page, INDEX, page.section, page.title, 'draft' if page.draft else 'live', None), there

    def scan(folder: Path) -> list[Node]:
        folders, pages = [], {}
        for p in sorted(folder.iterdir()):
            if p.name.startswith('.') or (folder == ops.content and p.is_dir() and p.name in taxonomy_folders(ops)):
                continue
            if p.is_dir() and (p / 'index.md').is_file():
                pages[p.name] = items.get(p / 'index.md')
            elif p.is_dir():
                folders.append(p)
            elif p.suffix.lower() in ('.md', '.markdown') and p.stem != '_index':
                pages[p.stem] = items.get(p)
        pages = {k: v for k, v in pages.items() if v is not None}
        out = []
        for f in folders:
            item, there = own(f, pages)
            out.append(Node(f, item.title, folder=True, item=item, written=there, children=scan(f)))
        out.sort(key=lambda n: n.title.lower())
        return out + [Node(i.path, i.title, item=i) for i in order(ops, list(pages.values()))]

    if not base.is_dir():
        return []
    found = scan(base)
    index = base / INDEX
    if not below:
        page = load_file(index, Path(INDEX)) if index.is_file() else Page('home', '/', source=index)
        found.insert(0, Node(index, 'Front page', home=True, item=Item(page, INDEX, '', 'Front page', 'live', None), written=index.is_file()))
    elif index.is_file():
        item, _ = own(base, {})
        found.insert(0, Node(index, f'{item.title}: top of the list', item=item))
    return found


def order(ops: Ops, items: list[Item]) -> list[Item]:
    """Posts newest first, numbered pages from the highest, anything else by title."""
    typed = {t.section: t for t in ops.types.values() if t.section}
    if not items or items[0].section not in typed:
        return sorted(items, key=lambda i: i.title.lower())
    number = typed[items[0].section].sequence
    return sorted(
        items,
        key=lambda i: (i.state != 'waiting', i.order if number and isinstance(i.order, (int, float)) else 0, i.publish.timestamp() if i.publish else 0.0),
        reverse=True,
    )


def label_of(ops: Ops, path: Path) -> str:
    return path.relative_to(ops.content).as_posix() if path != ops.content else 'content'


def folders(ops: Ops) -> list[tuple[str, Path]]:
    """Every folder a page can go in, as (names from the top, path)."""
    out = [('The top', ops.content)]

    def add(nodes: list[Node], above: str) -> None:
        for n in nodes:
            if n.folder:
                name = f'{above}{n.title}'
                out.append((name, n.path))
                add(n.children, f'{name} / ')

    add(tree(ops), '')
    return out


# ── changing ─────────────────────────────────────────────────────────────────────────────


def new_folder(ops: Ops, above: Path, title: str, name: str = '') -> Path:
    """Makes a folder with a page of its own, named after its title unless ``name`` is given."""
    name = urlize(re.sub(r'[^\w\s-]', '', name or title))
    if not name:
        raise OpError(f'{title!r} has no letters or digits to name a folder after')
    path = above / name
    if path.exists() or path.relative_to(ops.content).as_posix() in taxonomy_folders(ops):
        raise OpError(f'content/{label_of(ops, path)} is taken')
    path.mkdir(parents=True)
    beside = above / f'{name}.md'
    if not beside.is_file():
        DocFile(path / INDEX, {'title': title.strip()}).write()
    return path


def fixed(ops: Ops, path: Path) -> str:
    """Why something can't be moved or renamed; empty if it can."""
    if path in (ops.content, ops.content / INDEX):
        return 'The front page stays where it is.'
    if path.name == INDEX:
        return f"{INDEX} is its folder's own page. Move the folder instead."
    rel = path.relative_to(ops.content).as_posix()
    named = {t.section for t in ops.types.values() if t.section} | set(ops.site.sections)
    if path.is_dir() and rel in named:
        return f'{humanize(rel)} is a kind of content the theme or site.toml names, so its folder keeps its name and place.'
    return ''


def relocate(ops: Ops, path: Path, target: Path) -> Path:
    """Moves a page or a folder to ``target``, the twin beside a folder included. Returns where the page or folder is now."""
    thing = path.parent if path.name == 'index.md' else path
    if why := fixed(ops, thing):
        raise OpError(why)
    if target == thing:
        return path
    if thing.is_dir() and thing in (target, *target.parents):
        raise OpError(f'{thing.name} cannot go inside itself')
    if target.relative_to(ops.content).parts[0] in taxonomy_folders(ops):
        raise OpError(f'content/{target.relative_to(ops.content).parts[0]} is for categories and tags, not pages')
    moves = [(thing, target)]
    twin = thing.with_name(f'{thing.name}.md')
    if thing.is_dir() and path.name != 'index.md' and twin.is_file():
        moves.append((twin, target.with_name(f'{target.name}.md')))
    if thing.is_file() and thing.with_suffix('').is_dir() and not (thing.with_suffix('') / 'index.md').is_file():
        moves.append((thing.with_suffix(''), target.with_suffix('')))
    # A name that differs only in its capitals is the same file on some systems.
    taken = [t for s, t in moves if t.exists() and not (t.parent == s.parent and t.name.lower() == s.name.lower() and os.path.samefile(s, t))]
    if taken:
        raise OpError(f'content/{label_of(ops, taken[0])} is taken')
    before = addresses(ops, [s for s, _ in moves])
    for source, dest in moves:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, dest)
    after = addresses(ops, [t for _, t in moves])
    for source, dest in moves:
        for file, url in before.items():
            if file == source or source in file.parents:
                now = dest / file.relative_to(source) if file != source else dest
                keep_address(now, url, after.get(now, url))
    return target / 'index.md' if path.name == 'index.md' else target


def move(ops: Ops, path: Path, folder: Path) -> Path:
    thing = path.parent if path.name == 'index.md' else path
    return relocate(ops, path, folder / thing.name)


def rename(ops: Ops, path: Path, name: str) -> Path:
    """Gives a page or folder another file name, which is the last part of its address."""
    thing = path.parent if path.name == 'index.md' else path
    slug = urlize(re.sub(r'[^\w\s.-]', '', name.strip().removesuffix('.md')))
    if not slug:
        raise OpError(f'{name!r} cannot be a file name')
    return relocate(ops, path, thing.with_name(slug if thing.is_dir() else f'{slug}{thing.suffix}'))


def addresses(ops: Ops, things: list[Path]) -> dict[Path, str]:
    """The address of each published page in some files and folders."""
    return {
        p.source: p.url for p in load_content(ops.content)[0]
        if any(p.source == t or t in p.source.parents for t in things) and not p.draft and not p.params.get('url')
    }


def keep_address(file: Path, old: str, new: str) -> None:
    page = DocFile.read(file)
    had = [str(a) for a in page.data.get('aliases') or []]
    same = lambda a, b: a.strip('/') == b.strip('/')  # noqa: E731
    want = [a for a in had if not same(a, new)]
    if not same(old, new) and not any(same(a, old) for a in want):
        want.append(old)
    if want != had:
        put_key(file, 'aliases', want or None)


def inside(path: Path) -> list[Path]:
    """The pages in a folder, its own left out."""
    return [p for p in sorted(path.rglob('*.md')) if p != path / INDEX] if path.is_dir() else []


def remove(ops: Ops, path: Path, discard=None) -> None:
    """Deletes a page with its files, or a folder with everything in it. ``discard(path)`` can do it, to a wastebasket say."""
    thing = path.parent if path.name == 'index.md' else path
    if thing in (ops.content, ops.content / INDEX):
        raise OpError('The front page stays.')
    things = [thing]
    if path.is_dir() and (twin := thing.with_name(f'{thing.name}.md')).is_file():
        things.append(twin)
    for t in things:
        if discard is not None and discard(t):
            continue
        shutil.rmtree(t) if t.is_dir() else t.unlink()


def copy(ops: Ops, path: Path) -> Path:
    """A second copy of a page beside it, as a draft."""
    thing = path.parent if path.name == 'index.md' else path
    n = 2
    while (to := thing.with_name(f'{thing.name}-{n}' if thing.is_dir() else f'{thing.stem}-{n}{thing.suffix}')).exists():
        n += 1
    shutil.copytree(thing, to) if thing.is_dir() else shutil.copy2(thing, to)
    page = to / 'index.md' if to.is_dir() else to
    data = DocFile.read(page).data
    put_key(page, 'title', f'{data.get("title") or humanize(thing.stem)} (copy)')
    for key in ('aliases', 'slug', 'url'):
        if key in data:
            put_key(page, key, None)
    put_key(page, 'draft', True)
    return page
