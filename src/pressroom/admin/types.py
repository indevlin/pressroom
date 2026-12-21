"""Content types: what a new page of each kind starts with, and what it must have.

A theme lists its types in theme.toml and a site adds to or overrides them in site.toml:

    [types.comic]
    section = "comic"                  # folder under content/
    bundle = true                      # a folder of its own, with its files beside index.md
    name = "{episode:04}-{slug}"       # folder or file name
    draft = false
    body = "Text the page starts with."
    fields = [
      { key = "episode", label = "Episode", kind = "sequence" },
      { key = "system", label = "System", required = true },
      { key = "galactic_date", kind = "date", default = "{date+1286y}" },
    ]

Kinds: text, number, date, list, flag, media, sequence (one more than the highest in the
section). Defaults may use {today}, {date} (the publish day), and {today+Ny} or {date+Ny}.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from ..build import theme_chain, theme_info

KINDS = ('text', 'number', 'date', 'list', 'flag', 'media', 'sequence', 'picture')
#: added to every type with a media field that has none of its own
THUMB = {'key': 'thumb', 'label': 'Thumbnail', 'kind': 'picture'}


@dataclass
class Field:
    key: str
    label: str = ''
    kind: str = 'text'
    default: Any = None
    required: bool = False
    choices: list = field(default_factory=list)


@dataclass
class ContentType:
    id: str
    label: str = ''
    plural: str = ''  # its name in lists and menus
    glyph: str = 'file-text'
    section: str = ''
    bundle: bool = False
    name: str = '{slug}'
    draft: bool = False
    body: str = ''
    fields: list[Field] = field(default_factory=list)

    def field(self, key: str) -> Optional[Field]:
        return next((f for f in self.fields if f.key == key), None)

    @property
    def sequence(self) -> Optional[Field]:
        return next((f for f in self.fields if f.kind == 'sequence'), None)

    @property
    def media(self) -> Optional[Field]:
        return next((f for f in self.fields if f.kind == 'media'), None)


BASIC = {
    'page': {'label': 'Page', 'fields': [{'key': 'description', 'label': 'Description'}]},
    'post': {'label': 'News post', 'plural': 'News', 'glyph': 'newspaper', 'section': 'news'},
}


def load(project, config) -> dict[str, ContentType]:
    raw: dict[str, dict] = {k: dict(v) for k, v in BASIC.items()}
    for folder in reversed(theme_chain(config.theme, project.site_dir)):
        for key, data in theme_info(folder).get('types', {}).items():
            raw[key] = {**raw.get(key, {}), **data}
    for key, data in config.types.items():
        raw[key] = {**raw.get(key, {}), **data}
    out = {}
    for key, data in raw.items():
        fields = [Field(**{k: v for k, v in f.items() if k in Field.__dataclass_fields__}) for f in data.get('fields', [])]
        if any(f.kind == 'media' for f in fields) and not any(f.key == 'thumb' for f in fields):
            fields.append(Field(**THUMB))
        for f in fields:
            if f.kind not in KINDS:
                raise ValueError(f'type {key}: field {f.key} has unknown kind {f.kind!r}')
        known = {k: v for k, v in data.items() if k in ContentType.__dataclass_fields__ and k != 'fields'}
        out[key] = ContentType(id=key, fields=fields, **known)
        out[key].label = out[key].label or key.capitalize()
        out[key].plural = out[key].plural or f'{out[key].label}s'
    return out


def years(day: dt.date, n: int) -> dt.date:
    try:
        return day.replace(year=day.year + n)
    except ValueError:
        return day.replace(year=day.year + n, day=28)


def expand(default: Any, today: dt.date, date: dt.date) -> Any:
    if not isinstance(default, str):
        return default

    def one(m: re.Match) -> str:
        day = today if m.group(1) == 'today' else date
        return (years(day, int(m.group(2))) if m.group(2) else day).isoformat()

    text = re.sub(r'\{(today|date)(?:\+(\d+)y)?\}', one, default)
    return dt.date.fromisoformat(text) if re.fullmatch(r'\d{4}-\d\d-\d\d', text) else text


def convert(f: Optional[Field], text: str) -> Any:
    """A value typed on the command line, as the field's kind."""
    kind = f.kind if f else ('list' if ',' in text else 'text')
    if f and f.choices and text not in [str(c) for c in f.choices]:
        raise ValueError(f'{f.key} is one of: {", ".join(str(c) for c in f.choices)}')
    if kind == 'list':
        return [x.strip() for x in text.split(',') if x.strip()]
    if kind in ('number', 'sequence'):
        return int(text) if re.fullmatch(r'-?\d+', text) else float(text)
    if kind == 'flag':
        return text.strip().lower() in ('true', 'yes', '1', 'on')
    if kind == 'date':
        return dt.date.fromisoformat(text) if re.fullmatch(r'\d{4}-\d\d-\d\d', text) else text
    return text
