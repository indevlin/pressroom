"""A list on the left and a form on the right: the base of the panels that edit files."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from .widgets import Header, button, confirm, hbox, label, scroll, warn


class ListEditor(QWidget):
    """Subclasses supply items(), title_of(), build_form(), load_form(), save_form() and create()."""

    TITLE = ''
    SUBTITLE = ''
    NEW_LABEL = 'New'
    EMPTY = 'Nothing here yet.'

    def __init__(self, host, window):
        super().__init__()
        self.host = self.ws = host
        self.window = window
        self.current = None
        self.dirty = False
        self._loading = False
        self._items: dict[str, object] = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(Header(self.TITLE, self.SUBTITLE, *self.header_buttons(), button(self.NEW_LABEL, 'plus', 'primary', on_click=self.new)))
        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        self.build_left(ll)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search…')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.reload)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._picked)
        ll.addWidget(self.search)
        ll.addWidget(self.list, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        self.form = QWidget()
        self.form_layout = QVBoxLayout(self.form)
        self.form_layout.setContentsMargins(0, 0, 8, 0)
        self.form_layout.setSpacing(10)
        self.build_form(self.form_layout)
        rl.addWidget(scroll(self.form), 1)
        self.status = label('', 'hint')
        self.save_btn = button('Save', 'save', 'primary', 'Ctrl+S', on_click=self.save)
        self.delete_btn = button('Delete', 'trash', 'danger', on_click=self.delete)
        rl.addLayout(hbox(self.delete_btn, self.status, None, *self.extra_buttons(), self.save_btn))
        self.right_stack = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        self.empty_label = label(self.EMPTY, 'subtitle', wrap=True)
        self.empty_label.setAlignment(Qt.AlignCenter)
        el.addWidget(self.empty_label)
        self.empty_btn = button(self.NEW_LABEL, 'plus', 'primary', on_click=self.new)
        el.addWidget(self.empty_btn, 0, Qt.AlignCenter)
        el.addStretch(2)
        self.right_stack.addWidget(empty)
        self.right_stack.addWidget(right)
        split.addWidget(self.right_stack)
        split.setSizes([280, 820])
        outer.addWidget(split, 1)
        QShortcut(QKeySequence.Save, self, activated=self.save, context=Qt.WidgetWithChildrenShortcut)
        self.form.setEnabled(False)
        self.reload()

    # ── hooks ────────────────────────────────────────────────────────────────────────────

    def header_buttons(self) -> list:
        return []

    def build_left(self, lay) -> None:
        pass

    def items(self) -> list:
        return []

    def title_of(self, item) -> str:
        return str(item)

    def key_of(self, item) -> str:
        return str(getattr(item, 'path', item))

    def searched(self, item) -> str:
        """The text a search looks in."""
        return self.title_of(item)

    def dim(self, item) -> bool:
        return False

    def build_form(self, lay) -> None:
        pass

    def load_form(self, item) -> None:
        pass

    def save_form(self, item) -> None:
        pass

    def create(self) -> Optional[object]:
        return None

    def remove(self, item) -> None:
        Path(item.path).unlink()

    def extra_buttons(self) -> list:
        return []

    # ── the list ─────────────────────────────────────────────────────────────────────────

    def watch(self, *widgets) -> None:
        for w in widgets:
            for name in ('textChanged', 'toggled', 'currentTextChanged', 'valueChanged', 'dateTimeChanged', 'changed'):
                signal = getattr(w, name, None)
                if signal is not None and hasattr(signal, 'connect'):
                    signal.connect(self._mark)

    def _mark(self, *_) -> None:
        if self.current is not None and not self._loading:
            self.dirty = True
            self.status.setText('Unsaved changes')

    def refresh(self) -> None:
        """Reads the files again, unless something is being edited."""
        if not self.dirty:
            keep = self.key_of(self.current) if self.current is not None else ''
            self.reload()
            if keep in self._items:
                self.show_item(self._items[keep])

    def reload(self, *_) -> None:
        keep = self.key_of(self.current) if self.current is not None else None
        self.list.blockSignals(True)
        self.list.clear()
        q = self.search.text().lower().strip()
        select = None
        self._items = {}
        for it in self.items():
            if q and q not in self.searched(it).lower():
                continue
            li = QListWidgetItem(self.title_of(it))
            key = self.key_of(it)
            li.setData(Qt.UserRole, key)
            if self.dim(it):
                li.setForeground(Qt.darkGray)
            self._items[key] = it
            self.list.addItem(li)
            if key == keep:
                select = li
        self.right_stack.setCurrentIndex(1 if self.list.count() or self.dirty else 0)
        self.empty_label.setText(self.EMPTY if not q else 'Nothing matches your search.')
        self.empty_btn.setVisible(not q)
        if select:
            self.list.setCurrentItem(select)
        self.list.blockSignals(False)
        if not select and self.list.count() and not self.dirty:
            self.list.setCurrentRow(0)

    def _picked(self, li, _prev) -> None:
        if li is None:
            return
        key = li.data(Qt.UserRole)
        if self.dirty and self.current is not None:
            if key == self.key_of(self.current):
                return
            if not confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
                QTimer.singleShot(0, self._back_to_current)
                return
        self.show_item(self._items[key])

    def _back_to_current(self) -> None:
        self.list.blockSignals(True)
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == self.key_of(self.current):
                self.list.setCurrentRow(i)
        self.list.blockSignals(False)

    def show_item(self, item) -> None:
        self.current = item
        self._loading = True
        try:
            self.load_form(item)
        finally:
            self._loading = False
        self.form.setEnabled(True)
        self.dirty = False
        self.status.setText('')

    # ── saving ───────────────────────────────────────────────────────────────────────────

    def save(self) -> bool:
        if self.current is None:
            return True
        try:
            self.save_form(self.current)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            warn(self, 'Could not save', str(exc))
            return False
        self.dirty = False
        self.status.setText('Saved')
        QTimer.singleShot(2500, self, lambda: self.status.setText('') if not self.dirty else None)
        self.reload()
        return True

    def leave(self) -> bool:
        """Asks about unsaved changes; False keeps the panel open."""
        if not self.dirty:
            return True
        if confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
            self.dirty = False
            if self.current is not None:
                self.current = None
                self.reload()
            return True
        return False

    def new(self, *_) -> None:
        if self.dirty and not self.leave():
            return
        try:
            item = self.create()
        except (OSError, ValueError) as exc:
            warn(self, 'Could not make it', str(exc))
            return
        if item is None:
            return
        self.search.clear()
        self.current = item
        self.reload()
        self.show_item(self._items.get(self.key_of(item), item))

    def do(self, action: str) -> None:
        if action == 'new':
            self.new()
        elif action.startswith('open:'):
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.UserRole) == action[5:]:
                    self.list.setCurrentRow(i)

    def delete(self) -> None:
        if self.current is not None and confirm(self, 'Delete', f'Delete “{self.title_of(self.current).splitlines()[0]}”? This cannot be undone.'):
            self.remove(self.current)
            self.current = None
            self.dirty = False
            self.form.setEnabled(False)
            self.reload()


def unique(folder: Path, slug: str) -> Path:
    path = folder / f'{slug}.md'
    n = 2
    while path.exists():
        path = folder / f'{slug}-{n}.md'
        n += 1
    return path
