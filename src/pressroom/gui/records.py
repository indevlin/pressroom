"""A tree on the left and a form on the right: the base of the panels that edit files."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLineEdit, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from indevlin.appkit.gui.tree import Row, Tree
from .widgets import Header, button, confirm, hbox, label, scroll, warn


class ListEditor(QWidget):
    """Subclasses supply items() and title_of(), or rows() where there are folders; and build_form(), load_form(), save_form() and create()."""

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
        self.new_btn = button(self.NEW_LABEL, 'plus', 'primary', on_click=self.new)
        outer.addWidget(Header(self.TITLE, self.SUBTITLE, *self.header_buttons(), self.new_btn))
        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        self.build_left(ll)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search…')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.reload)
        self.tree = Tree()
        self.tree.picked.connect(self._picked)
        self.tree.dropped.connect(self.drop)
        self.tree.rename.connect(lambda _: self.rename())
        self.tree.remove.connect(lambda _: self.delete())
        self.tree.can_drop = self.can_drop
        self.tree.menu_for = self.menu_for
        ll.addWidget(self.search)
        ll.addWidget(self.tree, 1)
        self.build_under(ll)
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
        self.group_page = QWidget()
        self.build_group(QVBoxLayout(self.group_page))
        self.right_stack.addWidget(self.group_page)
        split.setSizes([330, 800])
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)
        QShortcut(QKeySequence.Save, self, activated=self.save, context=Qt.WidgetWithChildrenShortcut)
        self.form.setEnabled(False)
        self.reload()

    # ── hooks ────────────────────────────────────────────────────────────────────────────

    def header_buttons(self) -> list:
        return []

    def build_left(self, lay) -> None:
        """Above the search."""

    def build_under(self, lay) -> None:
        """Under the tree."""

    def build_group(self, lay) -> None:
        """What is shown for a row that can be picked and has no item."""

    def show_group(self, key: str) -> None:
        """Fills it in."""

    def rows(self) -> list[Row]:
        """The tree, parents before what is in them."""
        out = []
        for it in self.items():
            title, _, sub = self.title_of(it).partition('\n')
            out.append(Row(self.key_of(it), title, sub, item=it, dim=self.dim(it)))
        return out

    def menu_for(self, key: str) -> list:
        """(text, glyph, function) for each entry of a row's menu; None for a line. '' is the empty space."""
        return []

    def can_drop(self, what: str, where: str) -> bool:
        return False

    def drop(self, what: str, where: str) -> None:
        pass

    def rename(self) -> None:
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
        keep = self.key_of(self.current) if self.current is not None else self.tree.key(self.tree.currentItem())
        q = self.search.text().lower().strip()
        rows = self.rows()
        self._items = {r.key: r.item for r in rows if r.item is not None}
        if q:
            above = {r.key: r.parent for r in rows}
            wanted = set()
            for r in rows:
                if q in (self.searched(r.item) if r.item is not None else r.title).lower():
                    key = r.key
                    while key and key not in wanted:
                        wanted.add(key)
                        key = above.get(key, '')
            rows = [r for r in rows if r.key in wanted]
        self.tree.fill(rows, keep, bool(q))
        found = self.tree.row()
        self.empty_label.setText(self.EMPTY if not q else 'Nothing matches your search.')
        self.empty_btn.setVisible(not q)
        self.right_stack.setCurrentIndex(0 if not rows and not self.dirty else 2 if found and found.item is None and self.current is None else 1)
        if found is None and rows and not self.dirty:
            first = next((r.key for r in rows if r.item is not None and not self.closed(r, rows)), '')
            if first:
                self.tree.select(first)
            elif self.current is None:
                self.right_stack.setCurrentIndex(0)

    def closed(self, row: Row, rows: list[Row]) -> bool:
        """Whether it is in a folder that is shut."""
        node = self.tree.nodes[row.key].parent()
        while node is not None:
            if not node.isExpanded():
                return True
            node = node.parent()
        return False

    def _picked(self, key: str) -> None:
        if self.dirty and self.current is not None:
            if key == self.key_of(self.current):
                return
            if not confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
                QTimer.singleShot(0, self, lambda: self.tree.mark(self.key_of(self.current)))
                return
        if key in self._items:
            self.show_item(self._items[key])
        elif (row := self.tree.row(key)) and row.picks:
            self.current, self.dirty = None, False
            self.show_group(key)
            self.right_stack.setCurrentIndex(2)

    def show_item(self, item) -> None:
        self.current = item
        self._loading = True
        try:
            self.load_form(item)
        finally:
            self._loading = False
        self.form.setEnabled(True)
        self.right_stack.setCurrentIndex(1)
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
            self.search.clear()
            self.tree.select(action[5:])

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
