"""Categories, tags and any other taxonomy: what there is, and renaming, joining and filing.

A label exists because a page uses it, or because content/categories/NAME/_index.md
describes it. One nobody uses yet isn't published. Names inside others are written
'Projects/Garden'.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..content import load_content, split_front_matter, urlize
from ..docfile import DocFile, put_key
from .ops import OpError, Ops


@dataclass
class Label:
    taxonomy: str  # its plural
    name: str  # 'Projects/Garden'
    title: str = ''
    description: str = ''
    body: str = ''
    files: list[Path] = field(default_factory=list)  # pages filed straight under it
    total: int = 0  # and under those inside it
    described: Optional[Path] = None

    @property
    def above(self) -> str:
        return self.name.rpartition('/')[0]

    @property
    def last(self) -> str:
        return self.name.rpartition('/')[2]


class Labels:
    def __init__(self, ops: Ops, taxonomy: str):
        self.ops = ops
        singular = {p: s for s, p in ops.site.taxonomies.items()} | {s: s for s in ops.site.taxonomies}
        if taxonomy not in singular:
            raise OpError(f'no {taxonomy!r} here; this site has {", ".join(ops.site.taxonomies.values())}')
        self.singular = singular[taxonomy]
        self.plural = ops.site.taxonomies[self.singular]
        self.nests = self.plural in ops.site.nested
        self.root = ops.content / self.plural

    # ── reading ──────────────────────────────────────────────────────────────────────────

    def clean(self, name: str) -> str:
        parts = [p.strip() for p in str(name).split('/')] if self.nests else [str(name).strip()]
        return '/'.join(p for p in parts if p)

    def last(self, name: str) -> str:
        return name.rpartition('/')[2] if self.nests else name

    def key(self, name: str) -> str:
        return '/'.join(urlize(p) for p in (self.clean(name).split('/') if self.nests else [self.clean(name)]))

    def url(self, name: str) -> str:
        return f'/{self.plural}/{self.key(name)}/'

    def values(self, data: dict) -> tuple[str, list[str]]:
        """(the key a page has it under, its values)."""
        key = self.plural if data.get(self.plural) else self.singular if data.get(self.singular) else self.plural
        value = data.get(key)
        return key, [str(v) for v in (value if isinstance(value, list) else [value]) if v not in (None, '')]

    def sources(self) -> list[tuple[Path, dict]]:
        """Every file with front matter that can carry it: pages, and the catalog's items."""
        out = [(p.source, p.params) for p in load_content(self.ops.content)[0] if p.kind == 'page']
        project = self.ops.project
        if project.enabled('catalog'):
            from ..plugins.catalog.model import items

            out += [(i.path, {k: v for k, v in i.data.items() if k == self.plural}) for i in items(project)]
        return out

    def all(self) -> list[Label]:
        """In order, each after the one it is inside."""
        found: dict[str, Label] = {}

        def at(name: str) -> Optional[Label]:
            name = self.clean(name)
            last = None
            for n in range(1, name.count('/') + 2 if self.nests else 2):
                part = '/'.join(name.split('/')[:n]) if self.nests else name
                if not self.key(part):
                    return None
                known = found.get(self.key(part))
                if known is None:
                    if last is not None:
                        part = f'{last.name}/{part.rpartition("/")[2]}'
                    known = found[self.key(part)] = Label(self.plural, part)
                last = known
            return last

        for path, data in self.sources():
            for value in self.values(data)[1]:
                label = at(value)
                if label and path not in label.files:
                    label.files.append(path)
        for file in sorted(self.root.rglob('_index.md')) if self.root.is_dir() else []:
            if file.parent == self.root:
                continue
            data, body = split_front_matter(file.read_text(encoding='utf-8'))
            rel = file.parent.relative_to(self.root)
            above = at(rel.parent.as_posix()) if rel.parent != Path('.') else None
            title = str(data.get('title') or rel.name.replace('-', ' ').capitalize())
            name = title if urlize(title) == rel.name else rel.name
            label = at(f'{above.name}/{name}' if above else name)
            if label:
                label.title, label.description, label.body, label.described = title, str(data.get('description') or ''), body.strip(), file
        for label in found.values():
            key = self.key(label.name)
            label.total = len({f for k, x in found.items() if k == key or k.startswith(key + '/') for f in x.files})
        return sorted(found.values(), key=lambda x: x.name.lower().split('/'))

    def find(self, name: str) -> Label:
        found = next((x for x in self.all() if self.key(x.name) == self.key(name)), None)
        if found is None:
            raise OpError(f'no {name!r} in {self.plural}')
        return found

    # ── changing ─────────────────────────────────────────────────────────────────────────

    def check(self, name: str) -> str:
        name = self.clean(name)
        if not name or not all(self.key(name).split('/')):
            raise OpError('It needs a name with letters or digits in it.')
        return name

    def describe(self, name: str, title: str = '', description: str = '', body: str = '') -> Path:
        """Writes its page, so that it exists before anything is filed under it."""
        name = self.check(name)
        path = self.root / self.key(name) / '_index.md'
        doc = DocFile.read(path) if path.is_file() else DocFile(path)
        doc.data['title'] = title or self.last(name)
        doc.set('description', description)
        doc.body = body
        return doc.write()

    def add(self, name: str, description: str = '', body: str = '') -> str:
        name = self.check(name)
        known = {self.key(x.name): x.name for x in self.all()}
        if self.key(name) in known:
            raise OpError(f'there is already a {name!r}')
        above = name.rpartition('/')[0] if self.nests else ''
        if above:
            above = known.get(self.key(above)) or self.add(above)
            name = f'{above}/{name.rpartition("/")[2]}'
        self.describe(name, '', description, body)
        return name

    def pinned(self, name: str) -> None:
        """The catalog gives some tags a meaning of their own."""
        if self.ops.project.enabled('catalog') and self.plural == 'tags':
            from ..plugins.catalog.model import DEV, NEW

            if self.key(name) in (self.key(NEW), self.key(DEV)):
                raise OpError(f'The catalog uses {name!r} to mark its items, so it keeps its name.')

    def put(self, path: Path, values: list[str]) -> None:
        data = DocFile.read(path).data
        key, had = self.values(data)
        if values != had:
            single = not isinstance(data.get(key), list) and key in data and len(values) == 1
            put_key(path, key, (values[0] if single else values) or None)

    def rename(self, old: str, new: str) -> int:
        """Renames it, or files it inside another; joins the two if ``new`` is there already. Returns the pages changed."""
        was, new = self.find(old), self.check(new)
        self.pinned(was.name)
        a, b = self.key(was.name), self.key(new)
        if b.startswith(a + '/'):
            raise OpError(f'{was.name} cannot go inside itself')
        labels = self.all()
        there = next((x.name for x in labels if self.key(x.name) == b and b != a), None)
        new = there or new

        def moved(value: str) -> str:
            k = self.key(value)
            if k == a:
                return new
            return f'{new}/{"/".join(self.clean(value).split("/")[a.count("/") + 1 :])}' if k.startswith(a + '/') else value

        n = 0
        for path, data in self.sources():
            had = self.values(data)[1]
            want = list(dict.fromkeys(moved(v) for v in had))
            if want != had:
                self.put(path, want)
                n += 1
        for x in labels:
            k = self.key(x.name)
            if k != a and not k.startswith(a + '/'):
                continue
            to = moved(x.name)
            doc = DocFile.read(x.described) if x.described else DocFile(self.root / k / '_index.md')
            target = self.root / self.key(to) / '_index.md'
            if k == self.key(to):
                if x.described and k == a:
                    doc.data['title'] = self.last(new)
                    doc.write()
                continue
            dest = DocFile.read(target) if target.is_file() else DocFile(target, {**doc.data, 'title': self.last(to)}, doc.body)
            old_urls = [*(doc.data.get('aliases') or []), *([self.url(x.name)] if x.total else [])]
            mine = [u for u in dict.fromkeys([*(dest.data.get('aliases') or []), *old_urls]) if u.strip('/') != self.url(to).strip('/')]
            dest.set('aliases', mine)
            if x.described or mine:
                dest.write()
            if x.described:
                x.described.unlink()
        self.sweep()
        return n

    def remove(self, name: str) -> int:
        """Takes it and those inside it off every page. The pages stay."""
        label = self.find(name)
        self.pinned(label.name)
        a = self.key(label.name)
        n = 0
        for path, data in self.sources():
            had = self.values(data)[1]
            want = [v for v in had if self.key(v) != a and not self.key(v).startswith(a + '/')]
            if want != had:
                self.put(path, want)
                n += 1
        shutil.rmtree(self.root / a, ignore_errors=True)
        self.sweep()
        return n

    def file(self, name: str, paths: list[Path], on: bool = True) -> int:
        """Files pages under it, or takes them out."""
        name = next((x.name for x in self.all() if self.key(x.name) == self.key(name)), self.check(name))
        n = 0
        for path in paths:
            had = self.values(DocFile.read(path).data)[1]
            without = [v for v in had if self.key(v) != self.key(name)]
            want = had if on and len(without) < len(had) else [*had, name] if on else without
            if want != had:
                self.put(path, want)
                n += 1
        return n

    def sweep(self) -> None:
        """Takes out the folders nothing is left in."""
        if self.root.is_dir():
            for d in sorted((p for p in self.root.rglob('*') if p.is_dir()), reverse=True):
                if not any(d.iterdir()):
                    d.rmdir()
            if not any(self.root.iterdir()):
                self.root.rmdir()


def offered(ops: Ops, ctype=None) -> list[Labels]:
    """The taxonomies a page's form asks for: those with no field of their own in any type."""
    fields = {f.key for t in ops.types.values() for f in t.fields}
    return [Labels(ops, p) for s, p in ops.site.taxonomies.items() if s not in fields and p not in fields]
