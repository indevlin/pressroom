"""Markdown files with YAML front matter, read and written whole.

Keys keep their order; keys the editor does not touch are written back as
they were read.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .content import split_front_matter


class _Dumper(yaml.SafeDumper):
    pass


def _str(dumper, value: str):
    if '\n' in value:
        style = '|'
    else:
        a = dumper.analyze_scalar(value)
        style = (
            None
            if (
                a.allow_block_plain
                and a.allow_flow_plain
                and value.strip() == value
                and value.lower() not in ('true', 'false', 'yes', 'no', 'null', 'on', 'off', '')
                and not value.replace('.', '', 1).isdigit()
            )
            else '"'
        )
    return dumper.represent_scalar('tag:yaml.org,2002:str', value, style=style)


def _list(dumper, value: list):
    flow = all(isinstance(v, (str, int, float, bool)) for v in value) and len(value) <= 12
    return dumper.represent_sequence('tag:yaml.org,2002:seq', value, flow_style=flow)


_Dumper.add_representer(str, _str)
_Dumper.add_representer(list, _list)


@dataclass
class DocFile:
    path: Path
    data: dict = field(default_factory=dict)
    body: str = ''

    @classmethod
    def read(cls, path: Path) -> 'DocFile':
        data, body = split_front_matter(Path(path).read_text(encoding='utf-8'))
        return cls(path=Path(path), data=data, body=body.lstrip('\n'))

    def write(self) -> Path:
        clean = {k: v for k, v in self.data.items() if v is not None}
        head = yaml.dump(clean, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=4096)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(f'---\n{head}---\n\n{self.body.rstrip()}\n', encoding='utf-8')
        return self.path

    def get(self, dotted: str, default=None):
        node = self.data
        for part in dotted.split('.'):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted: str, value) -> None:
        parts = dotted.split('.')
        node = self.data
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict):
                node[part] = {}
            node = node[part]
        if value in ('', None, [], {}):
            node.pop(parts[-1], None)
        else:
            node[parts[-1]] = value

    @property
    def date(self):
        v = self.data.get('date')
        if isinstance(v, dt.datetime):
            return v.date()
        if isinstance(v, dt.date):
            return v
        try:
            return dt.date.fromisoformat(str(v)[:10]) if v else None
        except ValueError:
            return None
