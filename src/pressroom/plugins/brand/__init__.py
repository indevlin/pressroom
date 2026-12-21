"""Brand: one palette, font set and logo set for site, documents and print."""

from __future__ import annotations

from typing import Optional

from ...plugin import SitePlugin
from .model import BRAND_FILE, Brand, problems, start


def load(ws) -> Optional[Brand]:
    path = ws.brand_dir / BRAND_FILE
    return Brand.load(path) if path.is_file() else None


class BrandPlugin(SitePlugin):
    id = 'brand'
    name = 'Brand'
    summary = 'Colours, fonts and logos, shared by the website, documents and print.'
    glyph = 'palette'

    def initialise(self, ws) -> None:
        start(ws.brand_dir, ws.profile.name)

    def write_assets(self, ws, builder) -> None:
        brand = load(ws)
        if brand is None:
            builder.warn("brand/brand.toml not found: the site uses the theme's fallback colours")
            return
        builder.write('res/brand.css', brand.css())
        if brand.faces:
            builder.write('res/fonts.css', brand.fonts_css())
            for f in brand.faces:
                src = brand.folder / 'fonts' / f.file
                if src.is_file():
                    builder.write(f'fonts/{f.file}', src.read_bytes())
                else:
                    builder.warn(f'font file missing: brand/fonts/{f.file}')
            for lic in (brand.folder / 'fonts').glob('LICENSE*'):
                builder.write(f'fonts/{lic.name}', lic.read_bytes())
        for role in ('mark', 'lockup'):
            src = brand.logo_path(role)
            if src is not None and src.suffix.lower() in ('.svg', '.png', '.webp', '.jpg', '.jpeg'):
                builder.write(f'logo/{role}{src.suffix.lower()}', src.read_bytes())

    def checks(self, ws) -> list[str]:
        brand = load(ws)
        if brand is None:
            return ['brand/brand.toml is missing']
        return problems(brand)


PLUGIN = BrandPlugin()
