"""Shortcodes: ``{{< name arg key="value" >}}`` in page text.

    {{< shot src="/images/x.webp" caption="..." >}}        self-closing
    {{< shots >}} ... {{< /shots >}}                       with inner text
    {{% note %}} *markdown* inside {{% /note %}}           inner rendered as Markdown
    {{</* shot */>}}                                       printed literally

A shortcode is a template ``shortcodes/<name>.html`` (theme, plugin or
site) or a Python function a plugin registers. Templates see ``args``
(positional), ``kw`` (named), ``inner``, ``page`` and ``site``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

_ESCAPED = re.compile(r'\{\{([<%])/\*(.*?)\*/([>%])\}\}', re.S)
_TAG = re.compile(r'\{\{([<%])\s*(/?)\s*([A-Za-z0-9_\-]+)(.*?)\s*/?\s*([>%])\}\}', re.S)
_ARG = re.compile(r"""([A-Za-z0-9_\-]+)=(?:"((?:[^"\\]|\\.)*)"|`([^`]*)`|(\S+))|"((?:[^"\\]|\\.)*)"|`([^`]*)`|(\S+)""")

TOKEN = '⁣SC{}⁣'


class ShortcodeError(ValueError):
    pass


@dataclass
class Call:
    name: str
    args: list = field(default_factory=list)
    kw: dict = field(default_factory=dict)
    inner: Optional[str] = None
    markdown: bool = False  # {{% %}} form
    page: object = None
    site: object = None

    def get(self, key, default=None):
        if isinstance(key, int):
            return self.args[key] if key < len(self.args) else default
        return self.kw.get(key, default)


def parse_args(text: str) -> tuple[list, dict]:
    args, kw = [], {}
    for m in _ARG.finditer(text or ''):
        if m.group(1):
            val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
            kw[m.group(1)] = val.replace('\\"', '"') if m.group(2) is not None else val
        else:
            val = m.group(5) if m.group(5) is not None else (m.group(6) if m.group(6) is not None else m.group(7))
            args.append(val.replace('\\"', '"') if m.group(5) is not None else val)
    return args, kw


class Processor:
    """Turns shortcodes into HTML around a Markdown render."""

    def __init__(self, render: Callable[[Call], str], markdown: Callable[[str], str]):
        self._render = render
        self._markdown = markdown

    def _expand(self, text: str, top: bool, store: list, page, site) -> str:
        out: list[str] = []
        pos = 0
        while True:
            m = _TAG.search(text, pos)
            if not m:
                out.append(text[pos:])
                break
            out.append(text[pos : m.start()])
            delim, closing, name, rest = m.group(1), m.group(2), m.group(3), m.group(4)
            if closing:  # stray closing tag
                pos = m.end()
                continue
            end, inner = self._find_close(text, m.end(), name)
            args, kw = parse_args(rest)
            call = Call(name=name, args=args, kw=kw, markdown=(delim == '%'), page=page, site=site)
            if inner is not None:
                expanded = self._expand(inner, False, store, page, site)
                call.inner = self._markdown(expanded) if call.markdown else expanded
                pos = end
            else:
                pos = m.end()
            html = self._render(call)
            if top:
                store.append(html)
                out.append(TOKEN.format(len(store) - 1))
            else:
                out.append(html)
        return ''.join(out)

    @staticmethod
    def _find_close(text: str, start: int, name: str) -> tuple[int, Optional[str]]:
        depth, pos = 1, start
        while True:
            m = _TAG.search(text, pos)
            if not m:
                return start, None
            if m.group(3) == name:
                if m.group(2):
                    depth -= 1
                    if depth == 0:
                        return m.end(), text[start : m.start()]
                else:
                    depth += 1
            pos = m.end()

    def render_page(self, body: str, page=None, site=None) -> str:
        literals: list[str] = []

        def keep(m: re.Match) -> str:
            literals.append('{{' + m.group(1) + m.group(2) + m.group(3) + '}}')
            return f'⁣LIT{len(literals) - 1}⁣'

        body = _ESCAPED.sub(keep, body or '')
        store: list[str] = []
        body = self._expand(body, True, store, page, site)
        html = self._markdown(body)
        for i, chunk in enumerate(store):
            tok = TOKEN.format(i)
            html = html.replace(f'<p>{tok}</p>', chunk).replace(tok, chunk)
        for i, lit in enumerate(literals):
            html = html.replace(f'⁣LIT{i}⁣', lit.replace('<', '&lt;').replace('>', '&gt;'))
        return html
