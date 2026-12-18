"""Every built-in theme starts a site that builds cleanly, with the page structure screen readers and phones rely on."""

import datetime as dt
import re

import pytest

from pressroom import starter
from pressroom.admin.config import Config
from pressroom.admin.ops import Ops
from pressroom.build import Builder, available_themes
from pressroom.plugins.brand.model import contrast, readable

NOW = dt.datetime(2027, 6, 1, tzinfo=dt.timezone.utc)
THEMES = available_themes()


def test_the_themes_are_all_there():
    assert {'standard', 'webcomic', 'blog', 'docs', 'portfolio', 'event', 'landing', 'restaurant'} <= set(THEMES)


@pytest.mark.parametrize('theme', THEMES)
def test_a_new_site_builds_and_holds_together(theme, tmp_path):
    project = starter.create(tmp_path / theme, f'Example {theme}', 'https://example.com/', theme)
    assert Ops(theme, project, Config()).check() == []
    out = Builder(project, now=NOW).build().out
    pages = [p for p in out.rglob('index.html') if 'http-equiv="refresh"' not in p.read_text(encoding='utf-8')]
    assert len(pages) >= 3
    for page in pages:
        html = page.read_text(encoding='utf-8')
        where = page.relative_to(out)
        assert re.search(r'<html lang="[a-z-]+"', html), where
        assert 'name="viewport"' in html, where
        assert re.search(r'<title>[^<]+</title>', html), where
        assert len(re.findall(r'<h1[\s>]', html)) >= 1, where
        assert 'class="skip-link"' in html or theme == 'webcomic', where
        for img in re.findall(r'<img\b[^>]*>', html):
            assert 'alt=' in img, (where, img)
        for href in re.findall(r'href="(/[^"#?]*)', html):
            target = out / href.lstrip('/')
            assert target.is_file() or (target / 'index.html').is_file() or href.endswith('.xml'), (where, href)


def test_text_on_the_accent_and_quiet_text_are_readable():
    for page, ink, accent in (('#f6f4f0', '#1a1a1a', '#6b5d49'), ('#cfc5b3', '#222222', '#2f6f4f'), ('#14171a', '#e8e8e8', '#f5a43a')):
        made = readable({'color1': page, 'color2': ink, 'accent': accent}, {})
        assert contrast(made['on-accent'], accent) >= 4.5
        assert contrast(made['muted'], page) >= 4.5
    assert readable({'color1': '#fff', 'color2': '#000', 'accent': '#123456', 'muted': '#777'}, {}).keys() == {'on-accent'}
