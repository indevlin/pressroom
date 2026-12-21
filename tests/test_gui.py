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
from indevlin.appkit.gui import threads  # noqa: E402

from indevlin.appkit.gui import records  # noqa: E402

from pressroom.gui import shell  # noqa: E402
from pressroom.gui.main import MainWindow  # noqa: E402
from pressroom.gui.look import start  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv('PRESSROOM_CONFIG_DIR', str(tmp_path / 'config'))
    start(['test'])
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
    assert list(window.panels) == ['pages', 'news', 'comic', 'cast', 'labels', 'catalog', 'brand', 'glyphs', 'schedule', 'publish', 'settings']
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
    assert 'thumb' not in data, 'a blank thumbnail is not written'
    panel.inputs['thumb'].setText('one.png')
    assert panel.dirty and panel.save()
    assert DocFile.read(item.path).data['thumb'] == 'one.png'
    panel.inputs['thumb'].setText('')
    assert panel.save() and 'thumb' not in DocFile.read(item.path).data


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


# ── the tree, and categories ─────────────────────────────────────────────────────────────


@pytest.fixture
def pages(tmp_path, monkeypatch):
    """The Pages panel of a site with folders in it."""
    monkeypatch.setenv('PRESSROOM_CONFIG_DIR', str(tmp_path / 'config'))
    start(['test'])
    project = starter.create(tmp_path / 'site', 'Larkfield', 'https://larkfield.example', 'standard', 'UTC', [])
    for name, text in {
        'projects.md': 'title: Projects', 'projects/garden/plants.md': 'title: Plants\ncategories: [Outdoors/Garden]', 'projects/shed.md': 'title: Shed',
        'news/one.md': 'title: One\ndate: 2026-01-01\ntags: [a, b]',
    }.items():
        path = project.site_dir / 'content' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'---\n{text}\n---\n\nText of {name}.\n', encoding='utf-8')
    w = MainWindow()
    assert w.open_folder(project.root)
    monkeypatch.setattr('pressroom.gui.content.discard', lambda path: False)
    yield w.made['pages'], project.site_dir / 'content', w
    threads.wait()


def shown(tree, node=None):
    nodes = [tree.topLevelItem(n) for n in range(tree.topLevelItemCount())] if node is None else [node.child(n) for n in range(node.childCount())]
    return [(n.text(0), shown(tree, n)) if n.childCount() else n.text(0) for n in nodes]


def test_pages_are_a_tree(pages):
    panel, content, _ = pages
    assert shown(panel.tree) == ['Front page', ('News', ['One']), ('Projects', [('Garden', ['Plants']), 'Shed']), 'About']
    panel.tree.select(str(content / 'projects'))
    assert panel.title.text() == 'Projects' and panel.doc.path == content / 'projects.md'
    panel.search.setText('plants.md')
    assert shown(panel.tree) == [('Projects', [('Garden', ['Plants'])])]
    panel.search.clear()


def test_a_post_has_its_fields_among_the_pages(pages):
    panel, content, _ = pages
    panel.tree.select(str(content / 'news/one.md'))
    assert panel.shown.id == 'post' and not panel.at.isHidden() and panel.labels['tags'].values() == ['a', 'b']
    before = (content / 'news/one.md').read_text()
    assert panel.save() and DocFile.read(content / 'news/one.md').data == {'title': 'One', 'date': __import__('datetime').date(2026, 1, 1), 'tags': ['a', 'b']} and before
    panel.tree.select(str(content / 'about.md'))
    assert panel.shown.id == 'page' and panel.at.isHidden()


def test_a_folder_gets_its_page_when_saved(pages):
    panel, content, _ = pages
    panel.tree.select(str(content / 'projects/garden'))
    assert not panel.current.written and not (content / 'projects/garden/_index.md').exists()
    panel.description.setText('Green things')
    assert panel.save()
    assert DocFile.read(content / 'projects/garden/_index.md').data == {'title': 'Garden', 'description': 'Green things'}


def test_things_are_dragged_renamed_made_and_deleted(pages, monkeypatch):
    from pressroom.gui import content as mod

    panel, content, _ = pages
    shed, garden = str(content / 'projects/shed.md'), str(content / 'projects/garden')
    assert panel.can_drop(shed, garden) and not panel.can_drop(garden, garden) and not panel.can_drop(str(content / 'news'), garden) and not panel.can_drop(shed, str(content / 'projects'))
    panel.drop(shed, garden)
    assert panel.current.path == content / 'projects/garden/shed.md' and DocFile.read(panel.current.path).data['aliases'] == ['/projects/shed/']
    monkeypatch.setattr(mod, 'ask_text', lambda *a, **k: 'Pond life')
    panel.new()
    assert panel.current.path == content / 'projects/garden/pond-life.md'
    panel.new_folder()
    assert panel.current.path == content / 'projects/garden/pond-life' and panel.doc.path == content / 'projects/garden/pond-life.md'

    def rename(dialog):
        dialog.name.setText('pond')
        dialog.tree.select('projects')
        return 1

    monkeypatch.setattr(mod.MoveDialog, 'exec', rename)
    panel.rename()
    assert panel.current.path == content / 'projects/pond' and (content / 'projects/pond.md').is_file()
    monkeypatch.setattr(mod, 'confirm', lambda *a: True)
    panel.tree.select(str(content / 'projects/garden'))
    panel.delete()
    assert not (content / 'projects/garden').exists() and (content / 'projects/pond').is_dir()
    assert [e[0] for e in panel.menu_for(str(content / 'about.md')) if e][:2] == ['New page here…', 'New folder here…']


def test_a_page_is_filed_under_a_new_category(pages):
    panel, content, _ = pages
    panel.tree.select(str(content / 'about.md'))
    panel.labels['categories'].entry.setText('House/Kitchen')
    panel.labels['categories']._add_typed()
    assert panel.dirty and panel.save() and DocFile.read(content / 'about.md').data['categories'] == ['House/Kitchen']
    panel.tree.select(str(content / 'projects/shed.md'))
    assert 'Outdoors/Garden' in panel.labels['categories']._chips and 'House/Kitchen' in panel.labels['categories']._chips


def test_categories_are_managed(pages, monkeypatch):
    from pressroom.gui import labels_panel as mod

    _, content, w = pages
    w.go('labels')
    panel = w.made['labels']
    assert shown(panel.tree) == [('Outdoors', ['Garden'])]
    panel.tree.select('outdoors')
    monkeypatch.setattr(mod, 'ask_text', lambda *a, **k: 'Pond')
    panel.new()
    assert shown(panel.tree) == [('Outdoors', ['Garden', 'Pond'])] and panel.current.name == 'Outdoors/Pond'
    monkeypatch.setattr(mod.PagePicker, 'exec', lambda d: d.list.item(0).setCheckState(mod.Qt.Checked) or 1)
    panel.add_pages()
    assert panel.current.total == 1
    panel.tree.select('outdoors')
    panel.f_name.setText('Outside')
    panel.f_desc.setText('Under the sky')
    assert panel.save() and DocFile.read(content / 'projects/garden/plants.md').data['categories'] == ['Outside/Garden']
    assert DocFile.read(content / 'categories/outside/_index.md').data['description'] == 'Under the sky'
    assert panel.can_drop('outside/garden', '') and not panel.can_drop('outside', 'outside/garden')
    panel.drop('outside/garden', '')
    assert DocFile.read(content / 'projects/garden/plants.md').data['categories'] == ['Garden']
    monkeypatch.setattr(mod, 'confirm', lambda *a: True)
    panel.delete()
    assert 'categories' not in DocFile.read(content / 'projects/garden/plants.md').data
    panel.switch('tags')
    assert shown(panel.tree) == ['a', 'b'] and panel.new_btn.text() == 'New tag' and panel.inside_field.isHidden()


def test_the_catalog_is_a_tree(window, monkeypatch):
    from pressroom.gui import catalog_panel as mod

    window.go('catalog')
    panel = window.made['catalog']
    panel.cats.ensure('Goods/Boxes', 'general')
    panel.cats.ensure('Software/Games', 'software')
    panel.cats.save()
    panel.reload()
    panel.tree.select('category:Goods/Boxes')
    assert panel.right_stack.currentIndex() == 2 and panel.g_name.text() == 'Boxes'
    panel.new()
    panel.f_title.setText('Walnut box')
    panel.f_listed.setChecked(True)
    assert panel.save()
    key = panel.key_of(panel.current)
    assert DocFile.read(panel.current.path).data['category'] == 'Goods/Boxes' and panel.can_drop(key, 'category:Software') and not panel.can_drop(key, 'category:Goods/Boxes')
    panel.drop(key, 'category:Software/Games')
    data = DocFile.read(panel.current.path).data
    assert data['category'] == 'Software/Games' and data['aliases'] == ['/goods/new-item/'] and panel.current.path.parent.name == 'software'
    panel.drop('category:Software/Games', 'category:Goods')
    assert DocFile.read(panel.current.path if panel.current else next(window.host.records('catalog').rglob('new-item.md'))).data['category'] == 'Goods/Games'
    said = []
    monkeypatch.setattr(mod, 'warn', lambda *a: said.append(a[1]))
    panel.delete_category()
    assert said == ['Not empty']


def test_nothing_after_it_opens_the_window(monkeypatch, capsys):
    from pressroom.admin import cli

    opened = []
    monkeypatch.setattr(cli, 'cmd_gui', lambda *a: opened.append(a) or 0)
    monkeypatch.setattr('sys.argv', ['pressroom'])
    assert cli.main() == 0 and len(opened) == 1
    for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'QT_QPA_PLATFORM'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr('sys.platform', 'linux')
    assert cli.main() == 2 and len(opened) == 1 and 'usage' in capsys.readouterr().out


def test_help_shows_pictures(window):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QTextDocument

    window.help()
    assert window.help_window.open('window')
    picture = window.help_window.view.document().resource(QTextDocument.ImageResource, QUrl('images/pages.png'))
    assert 0 < picture.width() <= 680
