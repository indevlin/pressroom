"""brand/brand.toml: a business's colours, fonts and logos, in one place.

    name = "Larkfield"

    [colors]                 light (default) palette, CSS custom properties
    color1 = "#d8d9d8"       page background        color2  body text
    color3 = "#c9d2ca"       borders, panels        color4  headings, links
    accent = "#55b389"       highlights             paper   inset surfaces
    ok / danger / muted      status and quiet text  (any other name is kept)

    [colors.dark]            optional; used when the reader's system is dark
    enabled = true

    [fonts]
    primary = '"Lexend", system-ui, sans-serif'      body and headings
    mono = '"JetBrains Mono", ui-monospace, monospace'

    [[fonts.face]]           self-hosted files in brand/fonts/
    family = "Lexend"
    weight = 400
    file = "Lexend-400.woff2"

    [vars]                   anything else, emitted as --name

    [logo]                   files in brand/logo/, by role
    mark = "mark.svg"        square mark: favicons, app icons
    lockup = "lockup.svg"    mark + name: site header, documents

From this the application writes brand/brand.css (website, documents and
the brand's own logo tools all read it) and fonts.css for the website.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ...tomlw import dumps

BRAND_FILE = 'brand.toml'

#: The palette every theme relies on, with what each is for.
CORE_COLORS = {
    'color1': 'Page background',
    'color2': 'Text',
    'color3': 'Borders and panels',
    'color4': 'Headings and links',
    'accent': 'Highlights',
    'paper': 'Inset surfaces',
    'muted': 'Quiet text',
    'ok': 'Success',
    'danger': 'Warning',
}

DEFAULTS = {
    'color1': '#f7f7f5',
    'color2': '#1b1d1f',
    'color3': '#d9dbdd',
    'color4': '#2d5f8a',
    'accent': '#4f8fc0',
    'paper': '#ececea',
    'muted': '#5d6166',
    'ok': '#2b6b3a',
    'danger': '#a32626',
}


@dataclass
class Face:
    family: str
    file: str
    weight: int = 400
    style: str = 'normal'


@dataclass
class Brand:
    name: str = ''
    colors: dict[str, str] = field(default_factory=dict)
    dark: dict[str, str] = field(default_factory=dict)
    dark_enabled: bool = False
    fonts: dict[str, str] = field(default_factory=dict)
    faces: list[Face] = field(default_factory=list)
    vars: dict[str, str] = field(default_factory=dict)
    logo: dict[str, str] = field(default_factory=dict)
    path: Optional[Path] = None

    @property
    def folder(self) -> Path:
        return self.path.parent if self.path else Path('.')

    def color(self, key: str) -> str:
        return self.colors.get(key) or DEFAULTS.get(key, '#000000')

    def logo_path(self, role: str) -> Optional[Path]:
        name = self.logo.get(role)
        if not name:
            return None
        p = self.folder / 'logo' / name
        return p if p.is_file() else None

    # -- files -----------------------------------------------------------------

    @classmethod
    def load(cls, path: Path) -> 'Brand':
        data = tomllib.loads(Path(path).read_text(encoding='utf-8'))
        colors = dict(data.get('colors', {}))
        dark = colors.pop('dark', {}) if isinstance(colors.get('dark'), dict) else {}
        fonts = dict(data.get('fonts', {}))
        faces = [
            Face(family=str(f['family']), file=str(f['file']), weight=int(f.get('weight', 400)), style=str(f.get('style', 'normal')))
            for f in fonts.pop('face', [])
        ]
        return cls(
            name=str(data.get('name', '')),
            colors={k: str(v) for k, v in colors.items()},
            dark={k: str(v) for k, v in dark.items() if k != 'enabled'},
            dark_enabled=bool(dark.get('enabled', bool(dark))),
            fonts={k: str(v) for k, v in fonts.items()},
            faces=faces,
            vars={k: str(v) for k, v in data.get('vars', {}).items()},
            logo={k: str(v) for k, v in data.get('logo', {}).items()},
            path=Path(path),
        )

    def to_dict(self) -> dict:
        colors: dict = dict(self.colors)
        if self.dark:
            colors['dark'] = {'enabled': self.dark_enabled, **self.dark}
        fonts: dict = dict(self.fonts)
        if self.faces:
            fonts['face'] = [{'family': f.family, 'weight': f.weight, 'style': f.style, 'file': f.file} for f in self.faces]
        out: dict = {'name': self.name, 'colors': colors, 'fonts': fonts}
        if self.vars:
            out['vars'] = self.vars
        if self.logo:
            out['logo'] = self.logo
        return out

    def save(self, path: Optional[Path] = None) -> Path:
        target = Path(path or self.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        head = (
            '# Brand: colours, fonts and logos. The application writes brand.css from\n'
            '# this file; edit here (or in the Brand page of the app), not in brand.css.\n\n'
        )
        target.write_text(head + dumps(self.to_dict()), encoding='utf-8')
        self.path = target
        return target

    # -- CSS -------------------------------------------------------------------------

    #: Plain CSS properties allowed in [vars], written without the "--".
    PROPERTIES = ('color-scheme',)

    def _decls(self, values: dict[str, str], indent: str = '  ') -> list[str]:
        return [f'{indent}{"" if k in self.PROPERTIES else "--"}{k}: {v};' for k, v in values.items()]

    def css(self) -> str:
        font_vars = {f'font-{k}' if not k.startswith('font-') else k: v for k, v in self.fonts.items()}
        lines = [f'/* {self.name or "Brand"} — generated from brand.toml. Edit that file, not this one. */', '', ':root {']
        lines += self._decls({**self.colors, **readable(self.colors, self.vars)})
        lines += self._decls(font_vars)
        lines += self._decls(self.vars)
        lines.append('}')
        if self.dark and self.dark_enabled:
            lines += ['', '@media (prefers-color-scheme: dark) {', '  :root {']
            lines += self._decls({**self.dark, **readable({**self.colors, **self.dark}, {**self.vars, **self.dark})}, '    ')
            lines += ['  }', '}']
        return '\n'.join(lines) + '\n'

    def fonts_css(self, url_prefix: str = '/fonts/') -> str:
        out = [f'/* {self.name or "Brand"} webfonts — generated from brand.toml. */', '']
        for f in self.faces:
            fmt = {'woff2': 'woff2', 'woff': 'woff', 'ttf': 'truetype', 'otf': 'opentype'}.get(f.file.rsplit('.', 1)[-1].lower(), 'woff2')
            out += [
                '@font-face {',
                f'  font-family: "{f.family}";',
                f'  src: url("{url_prefix}{f.file}") format("{fmt}");',
                f'  font-weight: {f.weight}; font-style: {f.style}; font-display: swap;',
                '}',
            ]
        return '\n'.join(out) + '\n'

    def write_css(self) -> Path:
        target = self.folder / 'brand.css'
        target.write_text(self.css(), encoding='utf-8')
        return target


# ---------------------------------------------------------------------------
# Readable colours: text on the accent, and quieter text, worked out to pass WCAG AA (4.5:1)
# ---------------------------------------------------------------------------

def _rgb(value: str):
    v = str(value).strip().lstrip('#')
    if len(v) == 3:
        v = ''.join(c * 2 for c in v)
    if not re.fullmatch(r'[0-9a-fA-F]{6}', v):
        return None
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t: float) -> str:
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(a, b, strict=True))


def readable(colors: dict, given: dict) -> dict:
    """--on-accent and --muted, when brand.toml doesn't set them: the first in black or white,
    the second the body text eased toward the page until it would drop below 4.5:1."""
    out = {}
    page, ink, accent = colors.get('color1'), colors.get('color2'), colors.get('accent')
    if accent and _rgb(accent) and 'on-accent' not in given and 'on-accent' not in colors:
        out['on-accent'] = max(('#ffffff', '#111111'), key=lambda c: contrast(c, accent))
    if page and ink and _rgb(page) and _rgb(ink) and 'muted' not in given and 'muted' not in colors:
        p, i = _rgb(page), _rgb(ink)
        t = 0.45
        while t > 0 and contrast(_mix(i, p, t), page) < 4.6:
            t -= 0.05
        out['muted'] = _mix(i, p, max(t, 0))
    return out


# ---------------------------------------------------------------------------
# Reading existing CSS (migration)
# ---------------------------------------------------------------------------

_DECL = re.compile(r'--([\w-]+)\s*:\s*([^;]+);')
_COMMENT = re.compile(r'/\*.*?\*/', re.S)


def _is_color(v: str) -> bool:
    return bool(re.match(r'^(#[0-9a-fA-F]{3,8}|rgba?\(|hsla?\()', v.strip()))


def from_css(css: str, name: str = '', fonts_css: str = '') -> Brand:
    """A Brand from a hand-written brand CSS file (one :root block, and an
    optional dark-mode block, live or commented out)."""
    dark_block = ''
    dark_enabled = False
    m = re.search(r'@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root\s*\{(.*?)\}\s*\}', css, re.S)
    commented = re.search(r'/\*\s*@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root\s*\{(.*?)\}\s*\}\s*\*/', css, re.S)
    if commented:
        dark_block = commented.group(1)
    elif m:
        dark_block, dark_enabled = m.group(1), True
    live = _COMMENT.sub('', css)
    live = re.sub(r'@media[^{]*\{\s*:root\s*\{.*?\}\s*\}', '', live, flags=re.S)
    root = re.search(r':root\s*\{(.*?)\}', live, re.S)
    brand = Brand(name=name)
    for key, value in _DECL.findall((root.group(1) + ';') if root else ''):
        value = value.strip()
        if key.startswith('font-'):
            brand.fonts[key[5:]] = value
        elif _is_color(value):
            brand.colors[key] = value
        else:
            brand.vars[key] = value
    if root:
        for prop, value in re.findall(r'(?<![-\w])(color-scheme)\s*:\s*([^;]+);', root.group(1) + ';'):
            brand.vars[prop] = value.strip()
    for key, value in _DECL.findall(dark_block + ';'):
        brand.dark[key] = value.strip()
    brand.dark_enabled = dark_enabled
    for block in re.findall(r'@font-face\s*\{(.*?)\}', fonts_css or '', re.S):
        fam = re.search(r"font-family:\s*['\"]?([^;'\"]+)", block)
        src = re.search(r"url\(['\"]?([^)'\"]+)", block)
        wt = re.search(r'font-weight:\s*(\d+)', block)
        st = re.search(r'font-style:\s*(\w+)', block)
        if fam and src:
            brand.faces.append(
                Face(
                    family=fam.group(1).strip(),
                    file=src.group(1).rsplit('/', 1)[-1],
                    weight=int(wt.group(1)) if wt else 400,
                    style=st.group(1) if st else 'normal',
                )
            )
    return brand


# ---------------------------------------------------------------------------
# Contrast
# ---------------------------------------------------------------------------


def _lum(hex_color: str) -> float:
    h = hex_color.strip().lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))

    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    try:
        la, lb = _lum(a), _lum(b)
    except (ValueError, IndexError):
        return 21.0
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def problems(brand: Brand) -> list[str]:
    out = []
    pairs = [
        ('color2', 'color1', 4.5, 'text on the page'),
        ('color4', 'color1', 4.5, 'links on the page'),
        ('color2', 'paper', 4.5, 'text on panels'),
        ('muted', 'color1', 4.5, 'quiet text on the page'),
    ]
    for palette, label in ((brand.colors, 'light'), (brand.dark if brand.dark_enabled else {}, 'dark')):
        if not palette:
            continue
        for fg, bg, need, what in pairs:
            a, b = palette.get(fg), palette.get(bg)
            if a and b and _is_color(a) and _is_color(b) and a.startswith('#') and b.startswith('#'):
                ratio = contrast(a, b)
                if ratio < need:
                    out.append(f'{label}: {what} is {ratio:.1f}:1 (needs {need}:1)')
    for f in brand.faces:
        if not (brand.folder / 'fonts' / f.file).is_file():
            out.append(f'font file missing: brand/fonts/{f.file}')
    for role, name in brand.logo.items():
        if not (brand.folder / 'logo' / name).is_file():
            out.append(f'logo missing: brand/logo/{name} ({role})')
    return out
