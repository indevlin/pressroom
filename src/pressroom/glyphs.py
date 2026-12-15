"""Icons from the glyphs set, vendored under assets/glyphs/svg.

Refresh with scripts/vendor-glyphs.sh after building the glyphs repo.
"""

from __future__ import annotations

from functools import lru_cache

from markupsafe import Markup

from .paths import bundled


@lru_cache(maxsize=None)
def svg(name: str) -> str:
    path = bundled('assets', 'glyphs', 'svg', f'{name}.svg')
    return path.read_text(encoding='utf-8').strip() if path.is_file() else ''


def names() -> list[str]:
    folder = bundled('assets', 'glyphs', 'svg')
    return sorted(p.stem for p in folder.glob('*.svg')) if folder.is_dir() else []


def glyph(name: str, cls: str = '', label: str = '') -> Markup:
    """Inline SVG for templates: {{ glyph('mail') }}. Unknown names print nothing."""
    body = svg(name)
    if not body:
        # A glyph not in the set yet (brand marks arrive from their owners'
        # kits): show the label as text so the link still reads.
        return Markup('<span class="glyph-text">{}</span>').format(label) if label else Markup('')
    attrs = f' class="glyph{(" " + cls) if cls else ""}" width="1em" height="1em"'
    attrs += f' role="img" aria-label="{Markup.escape(label)}"' if label else ' aria-hidden="true"'
    return Markup(body.replace('<svg ', f'<svg{attrs} ', 1))
