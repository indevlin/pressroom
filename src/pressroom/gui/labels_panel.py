"""Categories, tags and the site's other labels: make, describe, nest, rename, join, and file pages under them."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QButtonGroup, QComboBox, QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..admin.labels import Label, Labels
from ..admin.ops import OpError, Ops
from indevlin.appkit.gui.records import ListEditor
from indevlin.appkit.gui.style import MUTED
from indevlin.appkit.gui.tree import Row
from .widgets import Field, MarkdownEditor, ask_text, button, confirm, hbox, label, warn


class PagePicker(QDialog):
    """Pages with a tick beside each."""

    def __init__(self, parent, title: str, pages: list[tuple[Path, str]]):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(520, 560)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search…')
        self.search.textChanged.connect(self.look)
        self.list = QListWidget()
        for path, text in pages:
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, str(path))
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.list.addItem(item)
        self.list.itemClicked.connect(lambda i: i.setCheckState(Qt.Unchecked if i.checkState() == Qt.Checked else Qt.Checked) if not self._boxed() else None)
        lay = QVBoxLayout(self)
        lay.addWidget(self.search)
        lay.addWidget(self.list, 1)
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Add them', 'check', 'primary', on_click=self.accept)))

    def _boxed(self) -> bool:
        """Whether the click was on the box, which changes by itself."""
        at = self.list.viewport().mapFromGlobal(self.cursor().pos())
        return at.x() < 28

    def look(self, text: str) -> None:
        for n in range(self.list.count()):
            self.list.item(n).setHidden(text.lower() not in self.list.item(n).text().lower())

    def chosen(self) -> list[Path]:
        return [Path(i.data(Qt.UserRole)) for i in (self.list.item(n) for n in range(self.list.count())) if i.checkState() == Qt.Checked]


class LabelsPanel(ListEditor):
    TITLE = 'Categories and tags'
    SUBTITLE = 'What pages are filed under. Each has a page on the site that lists them.'

    def __init__(self, host, window):
        self.ops = Ops(host.root.name, host)
        self.set = Labels(self.ops, next(iter(self.ops.site.taxonomies)))
        self._words()
        super().__init__(host, window)

    def _words(self) -> None:
        self.NEW_LABEL = f'New {self.set.singular}'
        self.EMPTY = f'No {self.set.plural} yet. Make one here, or type one on a page.'

    # ── the tree ─────────────────────────────────────────────────────────────────────────

    def build_left(self, lay) -> None:
        self.kinds = QButtonGroup(self)
        row = []
        for plural in self.ops.site.taxonomies.values():
            b = button(plural.capitalize(), role='tab', on_click=lambda _=False, p=plural: self.switch(p))
            b.setCheckable(True)
            b.setChecked(plural == self.set.plural)
            self.kinds.addButton(b)
            row.append(b)
        lay.addLayout(hbox(*row, None, spacing=4))

    def switch(self, plural: str) -> None:
        if plural == self.set.plural:
            return
        if self.dirty and not self.leave():
            for b in self.kinds.buttons():
                b.setChecked(b.text().lower() == self.set.plural.lower())
            return
        self.set = Labels(self.ops, plural)
        self._words()
        self.new_btn.setText(self.NEW_LABEL)
        self.empty_btn.setText(self.NEW_LABEL)
        self.search.clear()
        self.current = None
        self.tree.fill([])
        self.reload()

    def rows(self) -> list[Row]:
        self.ops.reload()
        self.set = Labels(self.ops, self.set.plural)
        out = []
        for x in self.set.all():
            inside = self.set.nests and '/' in x.name
            out.append(Row(
                self.key_of(x), x.title or (x.last if self.set.nests else x.name), note=str(x.total or 'unused'), glyph='tag', item=x, dim=not x.total,
                parent=self.set.key(x.above) if inside else '', open=True, moves=self.set.nests, tip=self.set.url(x.name),
            ))
        return out

    def key_of(self, x: Label) -> str:
        return self.set.key(x.name)

    def title_of(self, x: Label) -> str:
        return x.name

    def menu_for(self, key: str) -> list:
        x = self._items.get(key)
        if x is None:
            return [(self.NEW_LABEL + '…', 'plus', self.new)]
        return [
            *([(f'New {self.set.singular} inside it…', 'plus', self.new)] if self.set.nests else [(self.NEW_LABEL + '…', 'plus', self.new)]),
            ('File pages under it…', 'file-text', self.add_pages), ('Join it with another…', 'layers', self.join), None,
            ('View on site', 'external-link', self.view, not x.total), ('Delete…', 'trash', self.delete),
        ]

    def can_drop(self, what: str, where: str) -> bool:
        return self.set.nests and bool(what) and what != where and not where.startswith(what + '/') and what.rpartition('/')[0] != where

    def drop(self, what: str, where: str) -> None:
        x, to = self._items[what], self._items.get(where)
        if not self.dirty or self.leave():
            self.move(x, f'{to.name}/{x.last}' if to else x.last)

    def move(self, x: Label, name: str) -> bool:
        """Renames it, after asking when that joins two."""
        there = next((y for y in self._items.values() if self.key_of(y) == self.set.key(name) and y is not x), None)
        if there and not confirm(self, 'Join them', f'There is already a “{there.name}”. Put everything from “{x.name}” in it?', 'Join them'):
            return False
        try:
            self.set.rename(x.name, name)
        except (OpError, OSError) as exc:
            warn(self, 'Not changed', str(exc))
            return False
        self.show_name(name)
        return True

    def show_name(self, name: str) -> None:
        self.current, self.dirty = None, False
        self.tree.mark('')
        self.reload()
        self.tree.mark('')
        self.tree.select(self.set.key(name))

    # ── the form ─────────────────────────────────────────────────────────────────────────

    def build_form(self, lay) -> None:
        self.f_name, self.f_inside, self.f_desc = QLineEdit(), QComboBox(), QLineEdit()
        self.f_desc.setPlaceholderText('One sentence for search engines and shared links')
        self.inside_field = Field('Inside', self.f_inside)
        lay.addLayout(hbox(Field('Name', self.f_name), self.inside_field))
        self.where = label('', 'hint')
        lay.addWidget(self.where)
        lay.addWidget(Field('Description', self.f_desc))
        lay.addWidget(label('Pages filed under it', 'section'))
        self.f_pages = QListWidget()
        self.f_pages.setMinimumHeight(150)
        self.f_pages.itemDoubleClicked.connect(self.open_page)
        lay.addWidget(self.f_pages, 1)
        lay.addLayout(hbox(
            button('File pages under it…', 'plus', on_click=self.add_pages), button('Open', 'file-text', on_click=self.open_page),
            button('Take it off this page', 'close', on_click=self.drop_page), None,
        ))
        self.f_body = MarkdownEditor(self.host.site_dir / 'static', 'labels')
        self.f_body.setMinimumHeight(170)
        lay.addWidget(label('Text above the list, if you want any', 'section'))
        lay.addWidget(self.f_body, 1)
        self.watch(self.f_name, self.f_inside, self.f_desc, self.f_body)

    def load_form(self, x: Label) -> None:
        self.inside_field.setVisible(self.set.nests)
        self.f_name.setText(x.title or (x.last if self.set.nests else x.name))
        self.f_inside.clear()
        self.f_inside.addItem('(at the top)', '')
        key = self.key_of(x)
        for y in self._items.values():
            if self.set.nests and self.key_of(y) != key and not self.key_of(y).startswith(key + '/'):
                self.f_inside.addItem('    ' * y.name.count('/') + (y.title or y.last), y.name)
        at = next((n for n in range(self.f_inside.count()) if self.set.key(self.f_inside.itemData(n) or '') == self.set.key(x.above)), 0) if self.set.nests else 0
        self.f_inside.setCurrentIndex(at)
        self.where.setText(f'{self.set.url(x.name)}' if x.total else 'Not on the site until a page is filed under it.')
        self.f_desc.setText(x.description)
        self.f_body.set_text(x.body)
        self.f_pages.clear()
        titles = self.titles()
        for path in sorted(x.files, key=lambda p: titles.get(p, p.stem).lower()):
            item = QListWidgetItem(titles.get(path, f'{path.stem} (in the catalog)'))
            item.setData(Qt.UserRole, str(path))
            self.f_pages.addItem(item)
        listed = set(x.files)
        for y in self._items.values():  # those filed under a category inside it
            for path in y.files if self.set.nests and self.key_of(y).startswith(key + '/') else []:
                if path not in listed:
                    listed.add(path)
                    item = QListWidgetItem(f'{titles.get(path, path.stem)}   in {y.name[len(x.name):].strip("/") or y.last}')
                    item.setData(Qt.UserRole, str(path))
                    item.setData(Qt.UserRole + 1, y.name)
                    item.setForeground(QColor(MUTED))
                    self.f_pages.addItem(item)

    def titles(self) -> dict[Path, str]:
        return {i.path: i.title + (f'   {folder}/' if (folder := self.ops.folder_of(i)) else '') for i in self.ops.items()}

    def save_form(self, x: Label) -> None:
        name = self.f_name.text().strip()
        if self.set.nests:
            name = name.replace('/', '-')
        self.set.check(name)
        above = self.f_inside.currentData() if self.set.nests else ''
        whole = f'{above}/{name}' if above else name
        if whole != x.name:
            if self.set.key(whole) in self._items and self.set.key(whole) != self.key_of(x):
                raise OpError(f'There is already a “{whole}”. To put the two together, right-click one and choose Join.')
            self.set.rename(x.name, whole)
        if x.described or self.f_desc.text().strip() or self.f_body.text().strip():
            self.set.describe(whole, name, self.f_desc.text().strip(), self.f_body.text())
        self.current = self.set.find(whole)

    def save(self) -> bool:
        done = super().save()
        if done and self.current is not None:
            self.show_name(self.current.name)
            self.status.setText('Saved')
        return done

    def create(self):
        picked = self._items.get(self.tree.key(self.tree.currentItem())) if self.set.nests else None
        name = ask_text(self, self.NEW_LABEL, 'Name' + (f', inside {picked.name}' if picked else ''), '')
        if not name:
            return None
        made = self.set.add(f'{picked.name}/{name}' if picked else name)
        return self.set.find(made)

    def delete(self) -> None:
        x = self.current
        if x is None:
            return
        more = [y for y in self._items.values() if self.key_of(y).startswith(self.key_of(x) + '/')]
        text = f'Delete “{x.name}”' + (f' and the {len(more)} inside it' if more else '') + '? '
        text += f'It comes off {x.total} page(s). The pages stay.' if x.total else 'Nothing is filed under it.'
        if confirm(self, 'Delete', text):
            try:
                self.set.remove(x.name)
            except (OpError, OSError) as exc:
                warn(self, 'Not deleted', str(exc))
                return
            self.current, self.dirty = None, False
            self.tree.mark('')
            self.form.setEnabled(False)
            self.reload()

    def join(self) -> None:
        x = self.current
        others = [y for y in self._items.values() if x and self.key_of(y) != self.key_of(x) and not self.key_of(y).startswith(self.key_of(x) + '/')]
        if x is None or not others or (self.dirty and not self.leave()):
            return
        from PySide6.QtWidgets import QInputDialog

        name, ok = QInputDialog.getItem(self, 'Join', f'Put everything from “{x.name}” in', [y.name for y in others], 0, False)
        if ok and name:
            self.set.rename(x.name, name)
            self.show_name(name)

    # ── its pages ────────────────────────────────────────────────────────────────────────

    def add_pages(self) -> None:
        x = self.current
        if x is None or (self.dirty and not self.save()):
            return
        x = self.current
        dlg = PagePicker(self, f'File pages under “{x.name}”', sorted(((p, t) for p, t in self.titles().items() if p not in x.files), key=lambda pair: pair[1].lower()))
        if dlg.exec():
            self.set.file(x.name, dlg.chosen())
            self.show_name(x.name)

    def drop_page(self) -> None:
        item = self.f_pages.currentItem()
        if item is not None and (not self.dirty or self.save()):
            x, path = self.current, Path(item.data(Qt.UserRole))
            if not x.described and len(x.files) == 1 and x.total == 1:
                self.set.describe(x.name)  # so that it stays here with nothing under it
            self.set.file(item.data(Qt.UserRole + 1) or x.name, [path], False)
            self.show_name(x.name)

    def open_page(self, *_) -> None:
        item = self.f_pages.currentItem()
        if item is None:
            return
        path = Path(item.data(Qt.UserRole))
        inside = self.ops.content in path.parents
        self.window.go('pages' if inside else 'catalog', f'open:{path}')

    def extra_buttons(self) -> list:
        return [button('View on site', 'external-link', on_click=self.view)]

    def view(self) -> None:
        if self.current is not None and self.current.total:
            self.window.preview(self.set.url(self.current.name))


__all__ = ['LabelsPanel', 'PagePicker']
