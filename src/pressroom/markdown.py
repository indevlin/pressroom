"""Markdown to HTML: CommonMark plus tables, footnotes, strikethrough,
definition lists, heading anchors, smart quotes and dashes, raw HTML."""

from __future__ import annotations

import re
import unicodedata

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.attrs import attrs_block_plugin


def heading_id(text: str) -> str:
    """Lower case, punctuation dropped, spaces to hyphens."""
    text = unicodedata.normalize('NFKC', text).lower()
    text = re.sub(r'[^\w\- ]', '', text)
    return re.sub(r'\s', '-', text.strip())


def make(unsafe_html: bool = True, typographer: bool = True) -> MarkdownIt:
    md = MarkdownIt('commonmark', {'html': unsafe_html, 'typographer': typographer, 'linkify': False})
    md.enable(['table', 'strikethrough'])
    if typographer:
        md.enable(['replacements', 'smartquotes'])
    md.use(footnote_plugin).use(deflist_plugin).use(attrs_block_plugin)
    md.use(anchors_plugin, min_level=1, max_level=6, slug_func=heading_id, permalink=False)
    for rule in ('fence', 'code_block'):
        _focusable(md, rule)
    return md


def _focusable(md: MarkdownIt, rule: str) -> None:
    """Code blocks can be reached by the keyboard, so a wide one can be scrolled without a mouse."""
    draw = md.renderer.rules[rule]

    def drawn(tokens, idx, options, env):
        return draw(tokens, idx, options, env).replace('<pre>', '<pre tabindex="0">', 1)

    md.add_render_rule(rule, lambda self, tokens, idx, options, env: drawn(tokens, idx, options, env))


_default: MarkdownIt | None = None


def render(text: str, md: MarkdownIt | None = None) -> str:
    global _default
    if md is None:
        if _default is None:
            _default = make()
        md = _default
    return md.render(text or '')


def render_inline(text: str) -> str:
    """One line of Markdown without the wrapping paragraph."""
    html = render(str(text or '')).strip()
    if html.startswith('<p>') and html.endswith('</p>') and html.count('<p>') == 1:
        html = html[3:-4]
    return html


_TAG = re.compile(r'<[^>]+>')


def plain(html: str) -> str:
    import html as _h

    return _h.unescape(_TAG.sub('', html or '')).strip()
