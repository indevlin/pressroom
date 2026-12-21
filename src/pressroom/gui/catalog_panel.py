"""The catalog: a category tree, the items in the chosen category, and a form.

The form shows the field groups of the item's kind: its top-level
category's kind, unless the item overrides it. Switching the category or
the override switches the groups at once; data in hidden groups is kept.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..docfile import DocFile
from ..plugins.catalog.model import DEV, KINDS, NEW, Categories, Item, items, join, save_item, split
from indevlin.appkit.gui.records import ListEditor, unique
from indevlin.appkit.gui.tree import Row
from .widgets import ChipEditor, Field, ImagePicker, MarkdownEditor, button, confirm, hbox, label, warn

PLATFORMS = ['Linux', 'Windows', 'macOS', 'Android', 'Wear OS', 'iOS', 'Web']


def _to_number(value):
    from ..plugins.catalog import to_number

    return to_number(value)


# ---------------------------------------------------------------------------
# Category dialog
# ---------------------------------------------------------------------------


CATEGORY = 'category:'  # before a category's path, in the keys of the tree


class CategoryDialog(QDialog):
    """Add or edit a category: name, where it sits, its kind (top level) and text."""

    def __init__(self, parent, cats: Categories, path: str = '', under: str = ''):
        super().__init__(parent)
        self.cats = cats
        self.old = path
        c = cats.get(path) if path else None
        self.setWindowTitle('Edit category' if c else 'New category')
        self.resize(520, 0)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        self.f_name = QLineEdit(c.name if c else '')
        self.f_name.setPlaceholderText('e.g. Furniture, Games, Wear OS')
        self.f_parent = QComboBox()
        self.f_parent.addItem('(top level)', '')
        for other in cats.all():
            if c and (other.path == c.path or other.path.startswith(c.path + '/')):
                continue
            self.f_parent.addItem('    ' * other.depth + other.name, other.path)
        start = c.parent if c else under
        self.f_parent.setCurrentIndex(max(0, self.f_parent.findData(start)))
        self.f_kind = QComboBox()
        for key, title in KINDS.items():
            self.f_kind.addItem(title, key)
        self.f_kind.setCurrentIndex(max(0, self.f_kind.findData(c.kind if c and c.kind else 'general')))
        self.f_desc = QPlainTextEdit(c.description if c else '')
        self.f_desc.setFixedHeight(70)
        self.f_slug = QLineEdit(c.slug if c else '')
        self.f_slug.setPlaceholderText('from the name')
        self.kind_field = Field('Kind', self.f_kind, 'Decides the fields its items have. Items can override it.')
        lay.addWidget(Field('Name', self.f_name))
        lay.addWidget(Field('Inside', self.f_parent))
        lay.addWidget(self.kind_field)
        lay.addWidget(Field('Description', self.f_desc, 'Shown on its page when the site has no page text for it'))
        lay.addWidget(Field('Web address', self.f_slug, 'The last part of its URL; changing it moves its pages'))
        self.f_parent.currentIndexChanged.connect(self._sync)
        self._sync()
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Save', 'check', 'primary', on_click=self._ok)))
        self.path = ''

    def _sync(self) -> None:
        self.kind_field.setVisible(not self.f_parent.currentData())

    def _ok(self) -> None:
        name = self.f_name.text().strip().replace('/', '-')
        if not name:
            warn(self, 'Name needed', 'Give the category a name.')
            return
        new = join([*split(self.f_parent.currentData() or ''), name])
        if new != self.old and new in self.cats:
            warn(self, 'Already there', f'There is already a category “{new}”.')
            return
        self.path = new
        self.accept()

    def apply(self) -> None:
        """Write the dialog's values into the category set (caller saves and moves items)."""
        if self.old and self.old != self.path:
            self.cats.rename(self.old, self.path)
        before = self.cats.urls(self.path) if self.path in self.cats else {}
        c = self.cats.ensure(self.path)
        if not c.parent:
            c.kind = self.f_kind.currentData()
        c.description = self.f_desc.toPlainText().strip()
        c.slug = self.f_slug.text().strip()
        self.cats.keep_urls(before)


# ---------------------------------------------------------------------------
# The panel
# ---------------------------------------------------------------------------


class CatalogPanel(ListEditor):
    TITLE = 'Catalog'
    NEW_LABEL = 'Add an item'
    EMPTY = 'Nothing here yet. Add an item and it gets its own page on your website.'

    SUBTITLE = 'Everything you make, sell or publish, in its categories. Drag to move; right-click for more.'

    # -- the tree ---------------------------------------------------------------

    @property
    def online(self) -> bool:
        """False for a host that has a catalog and no website."""
        return getattr(self.host, 'has_site', True)

    def build_left(self, lay) -> None:
        self.cats = Categories.load(self.ws)

    def header_buttons(self) -> list:
        return [button('New category', 'folder', on_click=self.new_category)]

    def rows(self) -> list[Row]:
        self.cats = Categories.load(self.ws)
        found = sorted(items(self.ws), key=lambda it: it.short.lower())
        out: list[Row] = []

        def filed(path: str) -> None:
            for it in (i for i in found if i.category == path):
                title, _, _ = self.title_of(it).partition('\n')
                name, _, note = title.partition(' · ')
                out.append(Row(self.key_of(it), name, note=note, glyph='app' if it.kind(self.cats) == 'software' else 'package', parent=CATEGORY + path, item=it,
                               dim=it.draft and self.online, moves=True, tip=it.title))

        def add(above: str) -> None:
            for c in (c for c in self.cats.all() if c.parent == above):
                inside = {c.path, *self.cats.subtree(c.path)}
                kind = KINDS.get(self.cats.kind_of(c.path), '') if c.depth == 0 else ''
                note = str(sum(i.category in inside for i in found) or 'empty')
                out.append(Row(CATEGORY + c.path, c.name, note=note, glyph='folder', parent=CATEGORY + above if above else '', folder=True, open=True, picks=True, moves=c.depth > 0, tip=kind))
                add(c.path)
                filed(c.path)

        add('')
        known = {c.path for c in self.cats.all()}
        loose = [i for i in found if i.category not in known]
        if loose:
            out.append(Row(CATEGORY, 'No category', note=str(len(loose)), glyph='folder', folder=True, open=True))
            for it in loose:
                out.append(Row(self.key_of(it), it.short, glyph='package', parent=CATEGORY, item=it, moves=True))
        return out

    def build_group(self, lay) -> None:
        lay.setContentsMargins(24, 8, 0, 0)
        lay.setSpacing(10)
        self.g_name = label('', 'title')
        self.g_about = label('', 'subtitle', wrap=True)
        lay.addWidget(self.g_name)
        lay.addWidget(self.g_about)
        lay.addLayout(
            hbox(
                button(self.NEW_LABEL + ' here', 'plus', 'primary', on_click=self.new), button('New category here', 'folder', on_click=self.new_category),
                button('Edit', 'edit', on_click=self.edit_category), button('Delete', 'trash', 'danger', 'Only when it is empty', on_click=self.delete_category), None,
            )
        )
        lay.addStretch(1)

    def show_group(self, key: str) -> None:
        c = next((c for c in self.cats.all() if c.path == key.removeprefix(CATEGORY)), None)
        self.g_name.setText(c.name if c else '')
        if c:
            lines = [c.description, f'{KINDS.get(self.cats.kind_of(c.path), "")}, at {self.cats.url(c.path)}' if self.online else KINDS.get(self.cats.kind_of(c.path), '')]
            self.g_about.setText('\n'.join(x for x in lines if x))

    def selected_category(self) -> str:
        """The category picked, or the one the picked item is in."""
        key = self.tree.key(self.tree.currentItem())
        if key.startswith(CATEGORY):
            return key.removeprefix(CATEGORY)
        return self._items[key].category if key in self._items else ''

    def show_category(self, path: str) -> None:
        self.current, self.dirty = None, False
        self.reload()
        self.tree.mark('')
        self.tree.select(CATEGORY + path)
        self._refresh_categories()

    def menu_for(self, key: str) -> list:
        new = [(self.NEW_LABEL + ' here…', 'plus', self.new), ('New category here…', 'folder', self.new_category)]
        if key.startswith(CATEGORY):
            return [*new, None, ('Edit…', 'edit', self.edit_category), ('Delete…', 'trash', self.delete_category)] if key != CATEGORY else []
        if key:
            return [*([('View on site', 'external-link', self.view), None] if self.online else []), ('Delete…', 'trash', self.delete)]
        return [(self.NEW_LABEL + '…', 'plus', self.new), ('New category…', 'folder', self.new_category)]

    def _target(self, where: str) -> str | None:
        if where in self._items:
            return self._items[where].category
        return where.removeprefix(CATEGORY) if where.startswith(CATEGORY) and where != CATEGORY else None

    def can_drop(self, what: str, where: str) -> bool:
        to = self._target(where)
        if not to:
            return False
        if what in self._items:
            return self._items[what].category != to
        path = what.removeprefix(CATEGORY)
        return bool(path) and to != path and not to.startswith(path + '/') and split(path)[:-1] != split(to)

    def drop(self, what: str, where: str) -> None:
        to = self._target(where)
        if not to or (self.dirty and not self.leave()):
            return
        if what in self._items:
            it = self._items[what]
            before = it.url(self.cats)
            it.data['category'] = to
            self._place(it, to)
            self._keep_url(it, before)
            save_item(it.doc)
            self.current = None
            self.reload()
            self.tree.mark('')
            self.tree.select(str(it.path))
        else:
            path = what.removeprefix(CATEGORY)
            self._move_category(path, join([*split(to), split(path)[-1]]))

    def rename(self) -> None:
        if self.tree.key(self.tree.currentItem()).startswith(CATEGORY):
            self.edit_category()

    def _move_category(self, old: str, new: str) -> None:
        if any(c.path == new for c in self.cats.all()):
            warn(self, 'Already there', f'There is already a category “{new}”.')
            return
        self.cats.rename(old, new)
        self._refile(old, new)
        self.cats.save()
        self.show_category(new)

    def _refile(self, old: str, new: str) -> None:
        for it in items(self.ws):
            if it.category == old or it.category.startswith(old + '/'):
                it.data['category'] = new + it.category[len(old) :]
                save_item(it.doc)

    def new_category(self) -> None:
        dlg = CategoryDialog(self, self.cats, under=self.selected_category())
        if (not self.dirty or self.leave()) and dlg.exec():
            dlg.apply()
            self.cats.save()
            self.show_category(dlg.path)

    def edit_category(self) -> None:
        path = self.selected_category()
        if not path:
            return
        dlg = CategoryDialog(self, self.cats, path)
        if not dlg.exec():
            return
        dlg.apply()
        if dlg.path != path:
            self._refile(path, dlg.path)
        self.cats.save()
        self.show_category(dlg.path)

    def delete_category(self) -> None:
        path = self.selected_category()
        if not path:
            return
        inside = [it for it in items(self.ws) if it.category == path or it.category.startswith(path + '/')]
        if inside:
            warn(self, 'Not empty', f'{len(inside)} item(s) are filed under “{path}”. Move them first.')
            return
        if confirm(self, 'Delete category', f'Delete the category “{path}” and any below it?'):
            self.cats.remove(path)
            self.cats.save()
            self.current = None
            self.tree.setCurrentItem(None)
            self.reload()
            self._refresh_categories()

    def delete(self) -> None:
        if self.tree.key(self.tree.currentItem()).startswith(CATEGORY):
            self.delete_category()
        else:
            super().delete()

    def items(self):
        return sorted(items(self.ws), key=lambda it: it.short.lower())

    def key_of(self, it):
        return str(it.path)

    def title_of(self, it: Item):
        kind = it.kind(self.cats)
        tags = it.data.get('tags') or []
        if it.draft and self.online:
            note = ' · not on the website'
        elif kind == 'software':
            note = ' · new release' if NEW in tags else (' · in development' if DEV in tags else '')
        else:
            l = it.data.get('listing') or {}
            price = _to_number(l.get('price')) or _to_number(l.get('price_from'))
            note = f' · ${price:,.2f}' if price else ''
        second = it.title if it.short != it.title else (split(it.category)[-1] if it.category else 'No category')
        return f'{it.short}{note}\n{second}'

    def extra_buttons(self):
        return [button('View on site', 'external-link', on_click=self.view)] if self.online else []

    # -- form ------------------------------------------------------------------------

    def build_form(self, lay):
        static = self.ws.site_dir / 'static'
        self.f_title = QLineEdit()
        self.f_short = QLineEdit()
        self.f_category = QComboBox()
        self.f_category.setEditable(True)
        self.f_type = QComboBox()
        self.f_desc = QLineEdit()
        self.f_tags = ChipEditor(placeholder='Add a topic…')
        self.f_listed = QCheckBox('On the website')
        self.f_body = MarkdownEditor(static, 'catalog')
        self.f_body.setMinimumHeight(280)

        lay.addWidget(label('About it', 'section'))
        lay.addLayout(
            hbox(
                Field('Name', self.f_title, 'The full name'),
                Field('Short name', self.f_short, 'Used on cards; leave empty to use the name'),
            )
        )
        lay.addLayout(hbox(Field('Category', self.f_category, 'Type a new one to add it'), Field('Kind', self.f_type, 'Which fields it has')))
        lay.addWidget(Field('Description', self.f_desc, 'One or two sentences for cards and link previews'))
        lay.addWidget(Field('Topics', self.f_tags))
        lay.addWidget(self.f_listed)
        self.f_listed.setVisible(self.online)

        self.g_software = QWidget()
        self._build_software(QVBoxLayout(self.g_software), static)
        lay.addWidget(self.g_software)
        self.g_goods = QWidget()
        self._build_goods(QVBoxLayout(self.g_goods), static)
        lay.addWidget(self.g_goods)
        self.extras = list(getattr(self.host, 'catalog_extras', list)())
        for extra in self.extras:
            lay.addWidget(extra)

        lay.addWidget(label('Page text', 'section'))
        lay.addWidget(self.f_body)
        self.f_category.currentTextChanged.connect(lambda *_: self._show_groups())
        self.f_type.currentIndexChanged.connect(lambda *_: self._show_groups())
        self.watch(self.f_title, self.f_short, self.f_category, self.f_type, self.f_desc, self.f_tags, self.f_listed, self.f_body, *self.extras)
        self._refresh_categories()

    def _build_software(self, lay, static: Path) -> None:
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.f_tagline = QLineEdit()
        self.f_new = QCheckBox('New release (pinned to the top of the home page)')
        self.f_dev = QCheckBox('In development')
        self.f_platforms = ChipEditor(PLATFORMS, 'Other platform…')
        self.f_url = QLineEdit()
        self.f_url.setPlaceholderText('https://… (leave empty if it is not out yet)')
        self.f_url_label = QLineEdit()
        self.f_url_label.setPlaceholderText('Get it')
        self.f_links = QPlainTextEdit()
        self.f_links.setPlaceholderText('Source code | https://github.com/…\nRelease notes | https://…')
        self.f_links.setFixedHeight(80)
        self.f_sw_price = QLineEdit()
        self.f_sw_price.setPlaceholderText('Free')
        self.f_sale = QDoubleSpinBox()
        self.f_sale.setRange(0, 100000)
        self.f_sale.setDecimals(2)
        self.f_sale.setSpecialValueText('Not for sale')
        self.f_version = QLineEdit()
        self.f_license = QLineEdit()
        self.f_requires = QLineEdit()
        self.f_privacy = QLineEdit()
        self.f_privacy.setPlaceholderText('/privacy/<name>/')
        self.f_icon = ImagePicker(static, 'software')
        self.f_hero = ImagePicker(static, 'software', 120)
        self.f_hero_caption = QLineEdit()
        lay.addWidget(Field('Tagline', self.f_tagline, 'A few words under the name'))
        lay.addLayout(hbox(self.f_new, self.f_dev, None))
        lay.addWidget(Field('Runs on', self.f_platforms))
        lay.addWidget(label('Getting it', 'section'))
        lay.addLayout(hbox(Field('Where to get it', self.f_url), Field('Button text', self.f_url_label)))
        lay.addWidget(Field('More links', self.f_links, 'One per line: label | address'))
        lay.addLayout(hbox(Field('Price (as shown)', self.f_sw_price), Field('Sale price', self.f_sale, 'For titles you sell')))
        lay.addWidget(label('Details', 'section'))
        lay.addLayout(hbox(Field('Version', self.f_version), Field('License', self.f_license)))
        lay.addWidget(Field('Requires', self.f_requires))
        lay.addWidget(Field('Privacy policy link', self.f_privacy))
        lay.addWidget(label('Pictures', 'section'))
        lay.addLayout(hbox(Field('Icon', self.f_icon), Field('Main screenshot', self.f_hero)))
        lay.addWidget(Field('Screenshot caption', self.f_hero_caption))
        self.watch(
            self.f_tagline,
            self.f_new,
            self.f_dev,
            self.f_platforms,
            self.f_url,
            self.f_url_label,
            self.f_links,
            self.f_sw_price,
            self.f_sale,
            self.f_version,
            self.f_license,
            self.f_requires,
            self.f_privacy,
            self.f_icon,
            self.f_hero,
            self.f_hero_caption,
        )

    def _build_goods(self, lay, static: Path) -> None:
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.f_featured = QCheckBox('Featured on the home page')
        self.f_price = QDoubleSpinBox()
        self.f_price.setRange(0, 1_000_000)
        self.f_price.setPrefix('$')
        self.f_price.setSpecialValueText('Price on request')
        self.f_from = QCheckBox('Starting price (“From $…”)')
        self.f_note = QLineEdit()
        self.f_note.setPlaceholderText('e.g. plus delivery')
        self.f_made = QCheckBox('Made to order')
        self.f_stock = QSpinBox()
        self.f_stock.setRange(0, 100000)
        self.f_sold = QCheckBox('Sold out')
        self.f_lead = QLineEdit()
        self.f_lead.setPlaceholderText('e.g. 3–4 weeks')
        self.f_dims = QLineEdit()
        self.f_finish = QLineEdit()
        self.f_weight = QLineEdit()
        self.f_sku = QLineEdit()
        self.f_image = ImagePicker(static, 'catalog', 110)
        self.f_more = QPlainTextEdit()
        self.f_more.setPlaceholderText('/images/catalog/other-view.jpg (one per line)')
        self.f_more.setFixedHeight(64)
        lay.addWidget(label('Selling it', 'section'))
        lay.addLayout(hbox(self.f_featured, None))
        lay.addLayout(hbox(Field('Price', self.f_price), Field('Price note', self.f_note), Field('SKU', self.f_sku)))
        lay.addWidget(self.f_from)
        lay.addLayout(hbox(self.f_made, Field('In stock', self.f_stock), self.f_sold, None))
        lay.addWidget(Field('Lead time', self.f_lead))
        lay.addLayout(hbox(Field('Dimensions', self.f_dims), Field('Finish', self.f_finish), Field('Weight', self.f_weight)))
        lay.addWidget(label('Pictures', 'section'))
        lay.addWidget(Field('Main picture', self.f_image))
        lay.addWidget(Field('More pictures', self.f_more))
        self.f_made.toggled.connect(lambda on: self.f_stock.setEnabled(not on))
        self.watch(
            self.f_featured,
            self.f_price,
            self.f_from,
            self.f_note,
            self.f_made,
            self.f_stock,
            self.f_sold,
            self.f_lead,
            self.f_dims,
            self.f_finish,
            self.f_weight,
            self.f_sku,
            self.f_image,
            self.f_more,
        )

    def _refresh_categories(self) -> None:
        if not hasattr(self, 'f_category'):
            return
        text = self.f_category.currentText()
        self.f_category.blockSignals(True)
        self.f_category.clear()
        self.f_category.addItems([c.path for c in self.cats.all()])
        self.f_category.setCurrentText(text)
        self.f_category.blockSignals(False)
        self._type_options()

    def _type_options(self) -> None:
        current = self.f_type.currentData() if self.f_type.count() else ''
        inherited = KINDS.get(self.cats.kind_of(self.f_category.currentText()), '')
        self.f_type.blockSignals(True)
        self.f_type.clear()
        self.f_type.addItem(f'As its category ({inherited})', '')
        for key, title in KINDS.items():
            self.f_type.addItem(title, key)
        self.f_type.setCurrentIndex(max(0, self.f_type.findData(current or '')))
        self.f_type.blockSignals(False)

    def _kind(self) -> str:
        return self.f_type.currentData() or self.cats.kind_of(self.f_category.currentText())

    def _show_groups(self) -> None:
        self._type_options()
        kind = self._kind()
        self.g_software.setVisible(kind == 'software')
        self.g_goods.setVisible(kind != 'software')
        for extra in self.extras:
            extra.setVisible(extra.suits(kind))

    def load_form(self, it: Item):
        d = it.doc
        g = d.get
        self.was_at = it.url(self.cats)
        self._refresh_categories()
        self.f_title.setText(str(g('title') or ''))
        self.f_short.setText(str(g('linkTitle') or ''))
        self.f_category.setCurrentText(it.category)
        self._type_options()
        self.f_type.setCurrentIndex(max(0, self.f_type.findData(it.override)))
        l = g('listing') or {}
        self.f_desc.setText(str(g('description') or l.get('blurb') or g('summary') or ''))
        self.f_desc.setCursorPosition(0)
        tags = [str(t) for t in g('tags') or []]
        self.f_new.setChecked(NEW in tags)
        self.f_dev.setChecked(DEV in tags)
        self.f_tags.set_values([t for t in tags if t not in (NEW, DEV)])
        self.f_listed.setChecked(not it.draft)
        # software
        self.f_tagline.setText(str(g('software.tagline') or ''))
        self.f_platforms.set_values([str(p) for p in g('platforms') or g('software.platforms') or []])
        self.f_url.setText(str(g('software.url') or ''))
        self.f_url_label.setText(str(g('software.url_label') or ''))
        self.f_links.setPlainText('\n'.join(f'{x.get("label", "")} | {x.get("url", "")}' for x in g('software.links') or []))
        self.f_sw_price.setText(str(g('software.price') or ''))
        self.f_sale.setValue(float(g('sale.price') or 0))
        for key, w in (('version', self.f_version), ('license', self.f_license), ('requires', self.f_requires), ('privacy', self.f_privacy)):
            w.setText(str(g(f'software.{key}') or ''))
        self.f_icon.set_value(str(g('software.icon') or ''))
        self.f_hero.set_value(str(g('software.hero.src') or ''))
        self.f_hero_caption.setText(str(g('software.hero.caption') or ''))
        # goods
        self.f_featured.setChecked(bool(l.get('featured')))
        self.f_price.setValue(_to_number(l.get('price')) or _to_number(l.get('price_from')) or 0)
        self.f_from.setChecked('price_from' in l and 'price' not in l)
        self.f_note.setText(str(l.get('price_note') or ''))
        self.f_made.setChecked(not l.get('stock'))
        self.f_stock.setValue(int(l.get('stock') or 0))
        self.f_stock.setEnabled(not self.f_made.isChecked())
        self.f_sold.setChecked(bool(l.get('sold_out')))
        for key, w in (
            ('lead_time', self.f_lead),
            ('dimensions', self.f_dims),
            ('finish', self.f_finish),
            ('weight', self.f_weight),
            ('sku', self.f_sku),
        ):
            w.setText(str(l.get(key) or ''))
        imgs = l.get('images') or []
        self.f_image.set_value(imgs[0] if imgs else '')
        self.f_more.setPlainText('\n'.join(imgs[1:]))
        for extra in self.extras:
            extra.load(it)
        self.f_body.set_text(d.body)
        self._show_groups()

    def save_form(self, it: Item):
        d = it.doc
        s = d.set
        category = join(split(self.f_category.currentText()))
        if category and category not in self.cats:
            self.cats.ensure(category)
            self.cats.save()
        d.data['format'] = d.data.get('format', 1)
        d.data['kind'] = 'item'
        s('category', category)
        kind_override = self.f_type.currentData() or ''
        if kind_override:
            s('type', kind_override)
        else:
            d.data.pop('type', None)
        s('title', self.f_title.text().strip() or d.path.stem)
        s('linkTitle', self.f_short.text().strip())
        s('description', self.f_desc.text().strip())
        if self.f_listed.isChecked():
            d.data.pop('draft', None)
        else:
            d.data['draft'] = True
        kind = kind_override or self.cats.kind_of(category)
        flags = []
        if kind == 'software':
            flags = ([NEW] if self.f_new.isChecked() else []) + ([DEV] if self.f_dev.isChecked() else [])
            self._save_software(d)
        else:
            old = [t for t in d.data.get('tags') or [] if t in (NEW, DEV)]
            flags = old
            self._save_goods(d)
        s('tags', self.f_tags.values() + flags)
        for extra in self.extras:
            if extra.suits(kind):
                extra.save(it)
        d.body = self.f_body.text()
        self._place(it, category)
        self._keep_url(it, self.was_at)
        save_item(d)
        self.was_at = it.url(self.cats)

    def _save_software(self, d: DocFile) -> None:
        s = d.set
        s('platforms', self.f_platforms.values())
        if isinstance(d.data.get('software'), dict):
            d.data['software'].pop('platforms', None)
        s('software.tagline', self.f_tagline.text().strip())
        s('software.url', self.f_url.text().strip())
        s('software.url_label', self.f_url_label.text().strip())
        links = []
        for line in self.f_links.toPlainText().splitlines():
            if '|' in line:
                lab, url = line.split('|', 1)
                if lab.strip() and url.strip():
                    links.append({'label': lab.strip(), 'url': url.strip()})
        s('software.links', links)
        s('software.price', self.f_sw_price.text().strip())
        if self.f_sale.value() > 0:
            s('sale.price', round(self.f_sale.value(), 2))
        else:
            d.data.pop('sale', None)
        for key, w in (('version', self.f_version), ('license', self.f_license), ('requires', self.f_requires), ('privacy', self.f_privacy)):
            s(f'software.{key}', w.text().strip())
        s('software.icon', self.f_icon.value())
        if self.f_hero.value():
            s('software.hero.src', self.f_hero.value())
            s('software.hero.caption', self.f_hero_caption.text().strip())
        elif isinstance(d.data.get('software'), dict):
            d.data['software'].pop('hero', None)
        d.data.setdefault('date', dt.date.today())

    def _save_goods(self, d: DocFile) -> None:
        listing = dict(d.data.get('listing') or {})
        for k in ('price', 'price_from', 'blurb', 'category'):
            listing.pop(k, None)
        if self.f_price.value() > 0:
            listing['price_from' if self.f_from.isChecked() else 'price'] = round(self.f_price.value(), 2)
        vals = {
            'price_note': self.f_note.text().strip(),
            'lead_time': self.f_lead.text().strip(),
            'dimensions': self.f_dims.text().strip(),
            'finish': self.f_finish.text().strip(),
            'weight': self.f_weight.text().strip(),
            'sku': self.f_sku.text().strip(),
        }
        for k, v in vals.items():
            if v:
                listing[k] = v
            else:
                listing.pop(k, None)
        listing['featured'] = self.f_featured.isChecked() or None
        listing['sold_out'] = self.f_sold.isChecked() or None
        listing['stock'] = None if self.f_made.isChecked() else self.f_stock.value()
        imgs = [self.f_image.value()] if self.f_image.value() else []
        imgs += [x.strip() for x in self.f_more.toPlainText().splitlines() if x.strip()]
        listing['images'] = imgs or None
        d.data['listing'] = {k: v for k, v in listing.items() if v not in (None, '', [])}
        d.data.setdefault('id', d.path.stem)
        d.data['updated'] = dt.date.today()

    def _keep_url(self, it: Item, before: str) -> None:
        """An item on the website answers at its old address too."""
        now = it.url(self.cats)
        had = [str(a) for a in it.data.get('aliases') or []]
        want = [a for a in had if a.strip('/') != now.strip('/')]
        if before != now and not it.draft and before not in want:
            want.append(before)
        if want != had:
            it.doc.set('aliases', want)

    def _place(self, it: Item, category: str) -> None:
        """Keep the file under its top-level category's folder, which its URL follows."""
        root = self.ws.records('catalog')
        top = self.cats.slug_parts(category)[:1]
        if not top:
            return
        rel = it.path.relative_to(root)
        if rel.parts and rel.parts[0] == top[0]:
            return
        target = unique(root / top[0], it.path.stem)
        target.parent.mkdir(parents=True, exist_ok=True)
        old = it.path
        it.doc.path = target
        if old.exists():
            old.unlink()

    def create(self):
        sel = self.selected_category()
        category = sel if sel else (self.cats.tops()[0].path if self.cats.tops() else '')
        if not category:
            self.cats.ensure('Catalog', 'made-to-order')
            self.cats.save()
            category = 'Catalog'
        kind = self.cats.kind_of(category)
        root = self.ws.records('catalog') / self.cats.slug_parts(category)[0]
        root.mkdir(parents=True, exist_ok=True)
        path = unique(root, 'new-item')
        data = {'format': 1, 'kind': 'item', 'category': category, 'title': 'New item', 'draft': True}
        if kind == 'software':
            data.update({'date': dt.date.today(), 'tags': [DEV], 'platforms': [], 'software': {'tagline': ''}})
        else:
            data.update({'id': path.stem, 'listing': {}})
        d = DocFile(path=path, data=data, body='')
        save_item(d)
        return Item(d, self.ws.records('catalog'))

    def view(self):
        if self.current is not None:
            self.window.preview(self.current.url(self.cats))
