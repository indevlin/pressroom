"""The catalog: a category tree, the items in the chosen category, and a form.

The form shows the field groups of the item's kind: its top-level
category's kind, unless the item overrides it. Switching the category or
the override switches the groups at once; data in hidden groups is kept.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..docfile import DocFile
from ..plugins.catalog.model import KINDS, Categories, Item, items, join, split
from .records import ListEditor, unique
from .widgets import ChipEditor, Field, ImagePicker, MarkdownEditor, button, confirm, hbox, label, warn

PLATFORMS = ['Linux', 'Windows', 'macOS', 'Android', 'Wear OS', 'iOS', 'Web']
NEW, DEV = 'New Releases', 'In Development'


def _to_number(value):
    from ..plugins.catalog import to_number

    return to_number(value)


# ---------------------------------------------------------------------------
# Category dialog
# ---------------------------------------------------------------------------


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
    SUBTITLE = 'Everything you make, sell or publish. Each item gets a page on your website, under its category.'
    NEW_LABEL = 'Add an item'
    EMPTY = 'Nothing here yet. Add an item and it gets its own page on your website.'

    # -- left: the tree ---------------------------------------------------------

    @property
    def online(self) -> bool:
        """False for a host that has a catalog and no website."""
        return getattr(self.host, 'has_site', True)

    def build_left(self, lay) -> None:
        self.cats = Categories.load(self.ws)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.currentItemChanged.connect(self._category_picked)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_category())
        lay.addWidget(self.tree)
        lay.addLayout(
            hbox(
                button('New category', 'plus', on_click=self.new_category),
                button('Edit', 'edit', on_click=self.edit_category),
                button('', 'trash', tip='Delete the category (only when it is empty)', on_click=self.delete_category),
                None,
            )
        )
        self._fill_tree()

    def _fill_tree(self, select: str | None = None) -> None:
        keep = select if select is not None else self.selected_category()
        all_items = items(self.ws)
        counts: dict[str, int] = {}
        for it in all_items:
            parts = split(it.category)
            for i in range(len(parts)):
                counts[join(parts[: i + 1])] = counts.get(join(parts[: i + 1]), 0) + 1
        self.tree.blockSignals(True)
        self.tree.clear()
        root = QTreeWidgetItem([f'All items  ({len(all_items)})'])
        root.setData(0, Qt.UserRole, '')
        self.tree.addTopLevelItem(root)
        nodes = {'': root}
        target = root
        for c in self.cats.all():
            label_ = f'{c.name}  ({counts.get(c.path, 0)})'
            kind_name = KINDS.get(self.cats.kind_of(c.path), '')
            if c.depth == 0 and kind_name.lower() != c.name.lower():
                label_ += f'  · {kind_name}'
            node = QTreeWidgetItem([label_])
            node.setData(0, Qt.UserRole, c.path)
            nodes.get(c.parent, root).addChild(node)
            nodes[c.path] = node
            if c.path == keep:
                target = node
        loose = sum(1 for it in all_items if not it.category)
        if loose:
            node = QTreeWidgetItem([f'No category  ({loose})'])
            node.setData(0, Qt.UserRole, '\0')
            root.addChild(node)
        self.tree.expandAll()
        self.tree.setCurrentItem(target)
        self.tree.blockSignals(False)
        rows = 1 + len(self.cats.all()) + (1 if loose else 0)
        self.tree.setFixedHeight(min(260, 12 + rows * 30))

    def _category_picked(self, node, previous) -> None:
        if self.dirty and not confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(previous)
            self.tree.blockSignals(False)
            return
        self.dirty = False
        self.current = None
        self.reload()

    def selected_category(self) -> str:
        node = self.tree.currentItem() if hasattr(self, 'tree') else None
        return node.data(0, Qt.UserRole) if node is not None else ''

    def new_category(self) -> None:
        under = self.selected_category()
        dlg = CategoryDialog(self, self.cats, under='' if under == '\0' else under)
        if dlg.exec():
            dlg.apply()
            self.cats.save()
            self._fill_tree(dlg.path)
            self._refresh_categories()

    def edit_category(self) -> None:
        path = self.selected_category()
        if not path or path == '\0':
            return
        dlg = CategoryDialog(self, self.cats, path)
        if not dlg.exec():
            return
        old = path
        dlg.apply()
        if dlg.path != old:
            for it in items(self.ws):
                if it.category == old or it.category.startswith(old + '/'):
                    it.data['category'] = dlg.path + it.category[len(old) :]
                    it.doc.write()
        self.cats.save()
        self._fill_tree(dlg.path)
        self._refresh_categories()

    def delete_category(self) -> None:
        path = self.selected_category()
        if not path or path == '\0':
            return
        inside = [it for it in items(self.ws) if it.category == path or it.category.startswith(path + '/')]
        if inside:
            warn(self, 'Not empty', f'{len(inside)} item(s) are filed under “{path}”. Move them first.')
            return
        if confirm(self, 'Delete category', f'Delete the category “{path}” and any below it?'):
            self.cats.remove(path)
            self.cats.save()
            self._fill_tree('')
            self._refresh_categories()

    # -- list ---------------------------------------------------------------------

    def items(self):
        sel = self.selected_category()
        found = items(self.ws)
        if sel == '\0':
            found = [it for it in found if not it.category]
        elif sel:
            inside = set(self.cats.subtree(sel)) | {sel}
            found = [it for it in found if it.category in inside]
        return sorted(found, key=lambda it: it.short.lower())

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

    def remove(self, it) -> None:
        Path(it.path).unlink()
        self._fill_tree()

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
        d.write()
        self._fill_tree()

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
        category = sel if sel and sel != '\0' else (self.cats.tops()[0].path if self.cats.tops() else '')
        if not category:
            self.cats.ensure('Catalog', 'made-to-order')
            self.cats.save()
            category = 'Catalog'
            self._fill_tree(category)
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
        d.write()
        self._fill_tree()
        return Item(d, self.ws.records('catalog'))

    def view(self):
        if self.current is not None:
            self.window.preview(self.current.url(self.cats))
