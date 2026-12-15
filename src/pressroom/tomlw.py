"""A small TOML writer for the files the application owns.

Handles tables, arrays of tables, strings (multi-line where needed),
numbers, booleans, dates and lists of scalars. Keys keep their order.
"""

from __future__ import annotations

import datetime as _dt
from decimal import Decimal
from typing import Any


def _key(k: str) -> str:
    return k if k.replace('_', '').replace('-', '').isalnum() else _string(k)


def _string(s: str) -> str:
    if '\n' in s:
        body = s.replace('\\', '\\\\').replace('"""', '\\"""')
        return '"""\n' + body + '"""'
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _scalar(v: Any) -> str:
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (_dt.date, _dt.datetime)):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return '[' + ', '.join(_scalar(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{_key(k)} = {_scalar(x)}' for k, x in v.items()) + ' }'
    return _string(str(v))


def _is_table_array(v: Any) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) for x in v)


def dumps(data: dict, _prefix: str = '') -> str:
    lines: list[str] = []
    tables: list[tuple[str, Any]] = []
    for k, v in data.items():
        if v is None:
            continue
        if isinstance(v, dict) or _is_table_array(v):
            tables.append((k, v))
        else:
            lines.append(f'{_key(k)} = {_scalar(v)}')
    for k, v in tables:
        name = f'{_prefix}{_key(k)}'
        if isinstance(v, dict):
            sub = dumps(v, name + '.')
            scalars = any(not (isinstance(x, dict) or _is_table_array(x)) for x in v.values() if x is not None)
            if lines or scalars or not v:
                lines.append('')
            if scalars or not v:
                lines.append(f'[{name}]')
            if v:
                lines.append(sub.strip('\n'))
        else:
            for item in v:
                lines.append('')
                lines.append(f'[[{name}]]')
                lines.append(dumps(item, name + '.').strip('\n'))
    return '\n'.join(l for l in lines if l is not None).strip('\n') + '\n'
