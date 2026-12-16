"""The window, off screen: every panel opens, and what it saves is what was typed."""

from __future__ import annotations

import os

import pytest

pytest.importorskip('PySide6')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PIL import Image  # noqa: E402
from PySide6.QtCore import QDateTime  # noqa: E402

from pressroom import starter  # noqa: E402
from pressroom.admin.ops import Ops  # noqa: E402
from pressroom.docfile import DocFile  # noqa: E402
from pressroom.gui import records, shell, threads  # noqa: E402
from pressroom.gui.main import MainWindow  # noqa: E402
from pressroom.gui.style import start  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv('PRESSROOM_CONFIG_DIR', str(tmp_path / 'config'))
    start(['test'], 'test')
    project = starter.create(tmp_path / 'site', 'Larkfield: a comic', 'https://larkfield.example', 'webcomic', 'UTC', ['brand', 'catalog'])
    ops = Ops('x', project)
    Image.new('RGB', (80, 50), '#4a7').save(tmp_path / 'one.png')
    ops.new('comic', 'Kettle', {'characters': 'Ada, Mo'}, media=[str(tmp_path / 'one.png')], publish='2026-01-01 09:00')
    ops.new('comic', 'Night shift')
    w = MainWindow()
    assert w.open_folder(project.root)
    yield w
    threads.wait()
    w.stop_preview()


def test_every_panel_opens(window):
    assert list(window.panels) == ['pages', 'news', 'comic', 'cast', 'catalog', 'brand', 'glyphs', 'schedule', 'publish', 'settings']
    for name in window.panels:
        window.go(name)
        assert type(window.made[name]).__name__.endswith('Panel'), name
    assert threads.wait()
    assert 'no alt text' in window.made['publish'].checks.text()


def test_an_untouched_page_is_saved_as_it_was(window):
    window.go('comic')
    panel = window.made['comic']
    for item in list(panel._items.values()):
        before = DocFile.read(item.path)
        panel.show_item(item)
        assert panel.save()
        after = DocFile.read(item.path)
        assert (after.data, after.body) == (before.data, before.body)


def test_what_is_typed_is_saved(window):
    window.go('comic')
    panel = window.made['comic']
    item = next(i for i in panel._items.values() if i.title == 'Kettle')
    panel.show_item(item)
    panel.title.setText('The kettle')
    panel.inputs['storyline'].setText('Arrival')
    panel.inputs['panels'].table.item(0, 1).setText('A kettle')
    panel.at.setDateTime(QDateTime(2027, 2, 3, 10, 30, 0))
    assert panel.dirty and panel.save() and not panel.dirty
    data = DocFile.read(item.path).data
    assert (data['title'], data['storyline'], data['panels']) == ('The kettle', 'Arrival', [{'src': 'one.png', 'alt': 'A kettle'}])
    assert str(data['publish']).startswith('2027-02-03 10:30') and data['characters'] == ['Ada', 'Mo']


def test_unsaved_changes_are_asked_about(window, monkeypatch):
    asked = []
    monkeypatch.setattr(records, 'confirm', lambda *a: asked.append(a[1]) or False)
    window.go('comic')
    window.made['comic'].title.setText('Changed')
    window.go('brand')
    assert asked and window.pages.currentWidget() is window.made['comic']


def test_the_queue_gives_times(window, monkeypatch):
    from pressroom.gui import schedule_panel

    monkeypatch.setattr(schedule_panel, 'confirm', lambda *a: True)
    window.go('schedule')
    panel = window.made['schedule']
    assert not panel.fill_btn.isHidden()
    panel.queue()
    assert panel.fill_btn.isHidden() and [i.state for i in panel.rows if i.title == 'Night shift'] == ['scheduled']


def test_settings_are_saved_and_wrong_ones_are_not(window, monkeypatch):
    from pressroom.gui import settings_panel

    said = []
    monkeypatch.setattr(settings_panel, 'warn', lambda *a: said.append(a[2]))
    window.go('settings')
    panel = window.made['settings']
    before = window.host.config()
    assert panel.save() and window.host.config() == before
    panel.inputs['timezone'].setText('Nowhere/Land')
    assert not panel.save() and 'Nowhere/Land' in said[0]
    panel.inputs['timezone'].setText('Europe/London')
    panel.inputs['deploy.target'].setText('sftp://me@host.example/www')
    assert panel.save()
    assert window.host.config().timezone == 'Europe/London' and window.host.config().deploy['target'] == 'sftp://me@host.example/www'


def test_the_brand_follows_the_file(window):
    window.go('brand')
    panel = window.made['brand']
    other = type(panel.brand).load(panel.file)
    other.colors['accent'] = '#123456'
    other.save()
    os.utime(panel.file, (1, 1))
    panel.refresh()
    assert panel.swatches['accent'].value == '#123456' and not panel.dirty
    panel.swatches['accent'].set('#654321')
    panel.edited()
    other.save()
    os.utime(panel.file, (2, 2))
    panel.changed_on_disk()
    assert panel.swatches['accent'].value == '#654321' and 'another application' in panel.status.text()


def test_the_brand_can_be_another_folders(window, tmp_path, monkeypatch):
    from pressroom.gui import brand_panel

    theirs = tmp_path / 'shop' / 'brand'
    theirs.mkdir(parents=True)
    (theirs / 'brand.toml').write_text('name = "Shop"\n[colors]\naccent = "#abcdef"\n', encoding='utf-8')
    monkeypatch.setattr(brand_panel.QFileDialog, 'getExistingDirectory', lambda *a: str(tmp_path / 'shop'))
    window.go('brand')
    window.made['brand'].share()
    assert window.host.config().brand == '../shop/brand' and window.host.brand_dir == theirs


def test_a_catalog_item(window):
    window.go('catalog', 'new')
    panel = window.made['catalog']
    panel.f_title.setText('Walnut box')
    panel.f_price.setValue(45)
    panel.f_listed.setChecked(True)
    assert panel.save()
    data = DocFile.read(panel.current.path).data
    assert data['title'] == 'Walnut box' and data['listing']['price'] == 45 and 'draft' not in data


def test_a_glyph_is_put_in_the_site(window):
    window.go('glyphs')
    panel = window.made['glyphs']
    panel.search.setText('mail')
    panel.place()
    assert (window.host.site_dir / 'static/images/glyphs/mail-1f2a24.svg').is_file()


def test_help_shows_every_page(window):
    window.help()
    assert window.help_window.books[0].pages()
    for page in window.help_window.books[0].pages():
        assert window.help_window.open(page.name) and window.help_window.view.toPlainText().strip()
    window.help_window.search.setText('timezone')
    assert window.help_window.tree.topLevelItem(0).childCount()


def test_preview_opens_the_page(window, monkeypatch):
    seen = []
    monkeypatch.setattr(shell.QDesktopServices, 'openUrl', lambda url: seen.append(url.toString()))
    window.preview('/about/')
    assert threads.wait()
    assert seen and seen[0].endswith('/about/')


def test_jobs_come_back_on_the_window_thread(window):
    import threading

    seen = []
    threads.start(window, lambda job: (job.line.emit('one'), 2)[1], lambda s: seen.append((s, threading.current_thread())), lambda r: seen.append((r, threading.current_thread())))
    threads.wait()
    assert seen == [('one', threading.main_thread()), (2, threading.main_thread())]
