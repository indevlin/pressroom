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
    assert {'standard', 'webcomic', 'blog', 'docs', 'portfolio', 'event', 'landing', 'restaurant', 'workshop'} <= set(THEMES)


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


def test_brand_logos_become_the_icon_and_header(tmp_path):
    project = starter.create(tmp_path / 's', 'Logo site', 'https://example.com/', 'standard')
    brand = project.brand_dir
    (brand / 'logo').mkdir(parents=True, exist_ok=True)
    (brand / 'logo' / 'mark.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>')
    (brand / 'logo' / 'lockup.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 8"/>')
    (brand / 'brand.toml').write_text('name = "Logo"\n[colors]\ncolor1 = "#ffffff"\ncolor2 = "#111111"\n[logo]\nmark = "mark.svg"\nlockup = "lockup.svg"\n')
    cfg = project.site_dir / 'site.toml'
    cfg.write_text(cfg.read_text().replace('robots = true', 'robots = true\nplugins = ["brand"]', 1))
    project = type(project).open(project.root)
    out = Builder(project, now=NOW).build().out
    home = (out / 'index.html').read_text()
    assert re.search(r'<link rel="icon" href="/logo/mark\.svg(\?v=\w+)?" type="image/svg\+xml">', home) and 'lockup' not in home
    cfg.write_text(cfg.read_text().replace('theme = ', 'header_logo = true\ntheme = ', 1))
    out = Builder(project, now=NOW).build().out
    assert re.search(r'<img src="/logo/lockup\.svg(\?v=\w+)?" alt="Logo site">', (out / 'index.html').read_text())


def test_every_page_title_sits_in_the_same_thin_band(tmp_path):
    for theme in ('standard', 'blog', 'docs', 'portfolio', 'event', 'restaurant', 'landing', 'workshop'):
        project = starter.create(tmp_path / theme, f'Example {theme}', 'https://example.com/', theme)
        out = Builder(project, now=NOW).build().out
        for page in out.rglob('index.html'):
            html = page.read_text(encoding='utf-8')
            if page.parent == out or 'http-equiv="refresh"' in html or '<h1 class="title">' not in html:
                continue
            band = html[html.find('<div class="article-meta">'):]
            assert html.count('<div class="article-meta">') >= 1 and band.find('<h1 class="title">') < 80, (theme, page)
            assert '<br/><br/>' not in band[:600], (theme, page)


def test_a_theme_can_be_tried_and_then_adopted(tmp_path):
    from pressroom.config import SiteConfig
    from pressroom.docfile import DocFile
    from pressroom.starter import adopt

    project = starter.create(tmp_path / 's', 'Mine', 'https://example.com/', 'standard')
    site = project.site_dir
    cfg = SiteConfig.load(site / 'site.toml')
    cfg.home = ['intro', 'news']
    cfg.save()
    (site / 'content' / 'about.md').write_text('---\ntitle: About me\n---\nMine.\n', encoding='utf-8')
    tried = Builder(project, now=NOW, theme='event', out=tmp_path / 'try').build().out
    assert 'class="event-hero' in (tried / 'index.html').read_text() or 'Get tickets' in (tried / 'index.html').read_text()
    assert SiteConfig.load(site / 'site.toml').theme == 'standard'
    added = adopt(project, 'landing')
    cfg = SiteConfig.load(site / 'site.toml')
    assert cfg.theme == 'landing' and cfg.home == [] and 'theme: landing' in added
    front = DocFile.read(site / 'content' / '_index.md').data
    assert front['title'] == 'Mine' and 'hero' in front and any(a.startswith('front page:') for a in added)
    assert (site / 'content' / 'about.md').read_text().startswith('---\ntitle: About me')
    assert 'class="lp-hero"' in (Builder(project, now=NOW).build().out / 'index.html').read_text()
    assert adopt(project, 'landing') == []
