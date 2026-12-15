"""Responsive images: smaller WebP copies of large local images.

``srcset`` (a template filter) takes an image URL; for a local image wider
than the smallest target it writes WebP copies at the target widths under
/_img/ and returns a srcset string. Copies are cached in build/cache/img
by content hash, so unchanged images are not converted twice.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

WIDTHS = (480, 960, 1440)


class Images:
    def __init__(self, builder):
        self.b = builder
        self.cache = builder.ws.build_dir / 'cache' / 'img'
        self._memo: dict[str, str] = {}

    def _source(self, url: str) -> Path | None:
        rel = url.split('?', 1)[0].lstrip('/')
        if '/' + rel in self.b.asset_sources:
            return self.b.asset_sources['/' + rel]
        for root in (self.b.site_dir / 'static', self.b.site_dir / 'content', *(t / 'static' for t in self.b.themes)):
            path = root / rel
            if path.is_file():
                return path
        return None

    def srcset(self, url) -> str:
        url = str(url or '')
        if url in self._memo:
            return self._memo[url]
        result = ''
        if url.startswith('/') and url.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
            src = self._source(url)
            if src is not None:
                try:
                    result = self._make(url, src)
                except Exception as exc:  # a bad image must not stop the build
                    self.b.warn(f'image {url}: {exc}')
        self._memo[url] = result
        return result

    def _make(self, url: str, src: Path) -> str:
        from PIL import Image

        with Image.open(src) as im:
            width, height = im.size
            widths = [w for w in WIDTHS if w < width]
            if not widths:
                return ''
            digest = hashlib.sha1(src.read_bytes()).hexdigest()[:10]
            self.cache.mkdir(parents=True, exist_ok=True)
            parts = []
            for w in widths:
                name = f'{src.stem}-{digest}-{w}.webp'
                cached = self.cache / name
                if not cached.is_file():
                    copy = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
                    copy = copy.resize((w, max(1, round(height * w / width))), Image.LANCZOS)
                    copy.save(cached, 'WEBP', quality=82, method=5)
                self.b.copy(cached, f'_img/{name}')
                parts.append(f'/_img/{name} {w}w')
            parts.append(f'{url} {width}w')
            return ', '.join(parts)

    def finish(self) -> None:
        pass
