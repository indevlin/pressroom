"""Another application using Pressroom on its own project, and the parts that come with it."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from pressroom import api, settings
from pressroom.admin.cli import main
from pressroom.build import Builder
from pressroom.config import SiteConfig
from pressroom.plugin import built_in

ITEM = """---
kind: item
category: Goods/Boxes
title: Walnut box
listing: {price: 95, featured: true, internal_cost: 31.5}
materials: {walnut: {name: Walnut, cost: 18.25, supplier: Hidden Lumber}}
lines: [{what: Sanding, hours: 2, rate: 41.75}]
---
A box.
"""


@pytest.fixture
def shop(tmp_path):
    """A host that is not Pressroom's own Project."""
    root = tmp_path / 'shop'
    for d in ('site/content', 'records/catalog/goods', 'brand'):
        (root / d).mkdir(parents=True)
    (root / 'site/site.toml').write_text('title = "Shop"\nbase_url = "https://shop.example/"\n')
    (root / 'site/content/_index.md').write_text('---\ntitle: Shop\n---\n')
    (root / 'records/catalog.toml').write_text('[categories."Goods"]\nkind = "made-to-order"\n[categories."Goods/Boxes"]\n')
    (root / 'records/catalog/goods/box.md').write_text(ITEM)
    host = SimpleNamespace(
        root=root, site_dir=root / 'site', build_dir=root / 'build', dist_dir=root / 'dist', records_dir=root / 'records', brand_dir=root / 'brand',
        profile=SimpleNamespace(name='Shop', social={}), records=lambda kind: root / 'records' / kind, enabled=lambda p: p in ('brand', 'catalog'),
        config=lambda: SiteConfig.load(root / 'site/site.toml'), plugins=lambda: [built_in('brand'), built_in('catalog')],
    )
    api.initialise(host, ['brand', 'catalog'])
    return host


def test_the_lists_a_host_shows(shop):
    assert [p.id for p in api.panels(shop)] == ['pages', 'news', 'labels', 'catalog', 'brand', 'glyphs', 'schedule', 'publish', 'settings']
    assert {a.id for a in api.actions(shop)} >= {'preview', 'publish', 'cutaway'}
    assert len(api.book().pages()) > 12
    api.require(api.API)
    with pytest.raises(SystemExit, match='made for 1'):
        api.require(1)


def test_commands_run_on_the_host(shop, capsys):
    assert api.command(shop, ['settings', 'tagline', 'Made by hand'], 'shop site') == 0
    assert shop.config().tagline == 'Made by hand'
    assert api.command(shop, ['build', '--local'], 'shop site') == 0
    with pytest.raises(SystemExit):
        api.command(shop, ['sites'], 'shop site')
    assert 'shop site' in capsys.readouterr().err


def test_costs_never_reach_the_site(shop):
    Builder(shop).build()
    text = ''.join(p.read_text(errors='replace') for p in (shop.dist_dir / 'site').rglob('*') if p.is_file())
    assert 'Walnut box' in text and '95' in text
    for secret in ('18.25', '31.5', 'Hidden Lumber', '41.75', 'Sanding'):
        assert secret not in text, secret


def test_a_site_of_its_own_with_the_same_parts(tmp_path, capsys, monkeypatch):
    assert main(['init', str(tmp_path / 's'), 'My: site', '--plugins', 'brand,catalog']) == 0
    monkeypatch.chdir(tmp_path / 's')
    assert main(['brand', 'check']) == 0 and main(['catalog']) == 0 and main(['build', '--local']) == 0
    assert main(['init', str(tmp_path / 't'), 'T', '--plugins', 'nothing']) == 1
    assert not (tmp_path / 't').exists()


def test_settings_are_checked(shop):
    for key, value in (('timezone', 'Mars/Base'), ('theme', 'nothing'), ('deploy.target', 'sftp://me:pw@host/x'), ('deploy.keep', 'many')):
        with pytest.raises(ValueError):
            settings.put(shop, shop.config(), key, value)
    cfg = shop.config()
    settings.put(shop, cfg, 'deploy.target', 'sftp://me@host.example/~/www')
    settings.put(shop, cfg, 'deploy.target', '')
    assert cfg.deploy == {}
