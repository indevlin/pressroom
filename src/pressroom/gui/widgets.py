"""Building blocks shared by the panels."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QFile, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QFont, QKeySequence, QPixmap, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QCompleter,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .style import ACCENT, icon
from . import style


def label(text: str = '', role: str = '', wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty('role', role)
    lab.setWordWrap(wrap)
    if wrap:
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        lab.setOpenExternalLinks(True)
    return lab


def button(text: str = '', glyph: str = '', role: str = '', tip: str = '', on_click: Optional[Callable] = None) -> QPushButton:
    b = QPushButton(text)
    if glyph:
        b.setIcon(icon(glyph, style.ON_ACCENT if role == 'primary' else (style.ACCENT if role == 'link' else style.INK), 18))
        b.setIconSize(QSize(18, 18))
    if role:
        b.setProperty('role', role)
    if tip:
        b.setToolTip(tip)
    if on_click:
        b.clicked.connect(on_click)
    b.setCursor(Qt.PointingHandCursor)
    return b


def card() -> QFrame:
    f = QFrame()
    f.setProperty('role', 'card')
    return f


def hbox(*widgets, spacing: int = 8, stretch_end: bool = False) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(0, 0, 0, 0)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif hasattr(w, 'addItem') and not isinstance(w, QWidget):
            lay.addLayout(w)
        elif isinstance(w, Field):
            lay.addWidget(w, 1, Qt.AlignTop)
        else:
            lay.addWidget(w)
    if stretch_end:
        lay.addStretch(1)
    return lay


def scroll(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(widget)
    area.setFrameShape(QFrame.NoFrame)
    return area


def confirm(parent, title: str, text: str, yes: str = 'Delete') -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    ok = box.addButton(yes, QMessageBox.DestructiveRole if yes == 'Delete' else QMessageBox.AcceptRole)
    box.addButton('Cancel', QMessageBox.RejectRole)
    box.exec()
    return box.clickedButton() is ok


def warn(parent, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


class Field(QWidget):
    """A labelled input with an optional hint underneath."""

    def __init__(self, title: str, widget: QWidget, hint: str = ''):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 4)
        lay.setSpacing(3)
        head = QLabel(title)
        head.setStyleSheet('font-weight: 600;')
        lay.addWidget(head)
        lay.addWidget(widget)
        if hint:
            lay.addWidget(label(hint, 'hint', wrap=True))
        self.widget = widget


class Flow(QLayout):
    """Left to right, wrapping like text."""

    def __init__(self, parent=None, gap: int = 6):
        super().__init__(parent)
        self.items: list = []
        self.gap = gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self.items.append(item)

    def count(self) -> int:
        return len(self.items)

    def itemAt(self, i):  # noqa: N802
        return self.items[i] if 0 <= i < len(self.items) else None

    def takeAt(self, i):  # noqa: N802
        return self.items.pop(i) if 0 <= i < len(self.items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self.place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self.place(rect, True)

    def sizeHint(self):  # noqa: N802
        return self.minimumSize()

    def minimumSize(self):  # noqa: N802
        size = QSize()
        for item in self.items:
            size = size.expandedTo(item.minimumSize())
        return size

    def place(self, rect, move: bool) -> int:
        x, y, tall = rect.x(), rect.y(), 0
        for item in self.items:
            if item.widget() and item.widget().isHidden():
                continue
            size = item.sizeHint()
            if x + size.width() > rect.right() + 1 and tall:
                x, y, tall = rect.x(), y + tall + self.gap, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width() + self.gap
            tall = max(tall, size.height())
        return y + tall - rect.y()


class ChipEditor(QWidget):
    """Pick from suggestions or type new values; shown as toggle chips."""

    changed = Signal()

    def __init__(self, suggestions: list[str] = (), placeholder: str = 'Add…'):
        super().__init__()
        self._chips: dict[str, QPushButton] = {}
        self.entry = QLineEdit()
        self.entry.setPlaceholderText(placeholder)
        self.entry.setMaximumWidth(160)
        self.entry.returnPressed.connect(self._add_typed)
        self.flow = Flow(self)
        self.flow.addWidget(self.entry)
        for s in suggestions:
            self._chip(s, False)

    def _chip(self, text: str, on: bool) -> None:
        if text in self._chips:
            self._chips[text].setChecked(on or self._chips[text].isChecked())
            return
        b = QPushButton(text)
        b.setCheckable(True)
        b.setChecked(on)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(
            f'QPushButton{{border-radius:12px;padding:3px 12px;}}QPushButton:checked{{background:{ACCENT};color:white;border-color:{ACCENT};}}'
        )
        b.toggled.connect(lambda _: self.changed.emit())
        self._chips[text] = b
        self.flow.addWidget(b)
        self.flow.items.insert(len(self._chips) - 1, self.flow.items.pop())  # before the entry

    def _add_typed(self) -> None:
        text = self.entry.text().strip()
        if text:
            self._chip(text, True)
            self.entry.clear()
            self.changed.emit()

    def offer(self, suggestions: list[str], known: list[str] = ()) -> None:
        """Starts again with these chips, none picked. ``known`` is what typing completes to."""
        for b in self._chips.values():
            self.flow.removeWidget(b)
            b.deleteLater()
        self._chips = {}
        for s in suggestions:
            self._chip(s, False)
        done = QCompleter(list(known or suggestions), self)
        done.setCaseSensitivity(Qt.CaseInsensitive)
        done.setFilterMode(Qt.MatchContains)
        self.entry.setCompleter(done)

    def set_values(self, values: list[str]) -> None:
        self.blockSignals(True)
        for b in self._chips.values():
            b.setChecked(False)
        for v in values or []:
            self._chip(str(v), True)
        self.blockSignals(False)

    def values(self) -> list[str]:
        return [t for t, b in self._chips.items() if b.isChecked()]


class ImagePicker(QWidget):
    """An image path within site/static, with a thumbnail and a Choose button.

    Choosing a file outside the site copies it into site/static/images/<sub>/.
    """

    changed = Signal()

    def __init__(self, static_dir: Path, subfolder: str = '', size: int = 72):
        super().__init__()
        self.static_dir = static_dir
        self.subfolder = subfolder
        self.thumb = QLabel()
        self.thumb.setFixedSize(size, size)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setStyleSheet(f'border:1px dashed {style.SCROLL};border-radius:8px;background:{style.WELL};color:{style.PLACEHOLDER};')
        self.path = QLineEdit()
        self.path.setPlaceholderText('/images/…')
        self.path.textChanged.connect(self._refresh)
        self.path.textChanged.connect(lambda _: self.changed.emit())
        pick = button('Choose…', 'image', on_click=self._choose)
        clear = button('', 'close', 'tool', 'Remove', on_click=lambda: self.path.setText(''))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.thumb)
        col = QVBoxLayout()
        col.addWidget(self.path)
        col.addLayout(hbox(pick, clear, None))
        lay.addLayout(col, 1)
        self._refresh()

    def value(self) -> str:
        return self.path.text().strip()

    def set_value(self, v: str) -> None:
        self.path.setText(v or '')

    def _refresh(self) -> None:
        p = self.static_dir / self.value().lstrip('/')
        if self.value() and p.is_file():
            pm = QPixmap(str(p))
            if not pm.isNull():
                self.thumb.setPixmap(pm.scaled(self.thumb.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return
        self.thumb.setPixmap(QPixmap())
        self.thumb.setText('No image' if not self.value() else 'Not found')

    def _choose(self) -> None:
        start = str(self.static_dir / 'images')
        name, _ = QFileDialog.getOpenFileName(self, 'Choose an image', start, 'Images (*.png *.jpg *.jpeg *.webp *.svg *.gif)')
        if name:
            self.path.setText(import_image(Path(name), self.static_dir, self.subfolder))


def import_image(src: Path, static_dir: Path, subfolder: str = '') -> str:
    """The site URL for an image, copying it into site/static/images/ when needed."""
    src = src.resolve()
    try:
        rel = src.relative_to(static_dir.resolve())
        return '/' + rel.as_posix()
    except ValueError:
        pass
    dest_dir = static_dir / 'images' / subfolder if subfolder else static_dir / 'images'
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[^\w.\-]+', '-', src.name.lower())
    dest = dest_dir / name
    n = 2
    while dest.exists() and dest.read_bytes() != src.read_bytes():
        dest = dest_dir / f'{Path(name).stem}-{n}{Path(name).suffix}'
        n += 1
    if not dest.exists():
        shutil.copy2(src, dest)
    return '/' + dest.relative_to(static_dir).as_posix()


class MarkdownEditor(QWidget):
    """Write with a formatting toolbar; flip to a formatted preview."""

    changed = Signal()

    def __init__(self, static_dir: Optional[Path] = None, image_subfolder: str = ''):
        super().__init__()
        self.static_dir = static_dir
        self.image_subfolder = image_subfolder
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText('Write here. Use the buttons above for headings, bold, links and pictures.')
        f = QFont('monospace')
        f.setStyleHint(QFont.TypeWriter)
        f.setPointSizeF(10.5)
        self.edit.setFont(f)
        self.edit.textChanged.connect(self.changed.emit)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.edit)
        self.stack.addWidget(self.view)

        bar = QHBoxLayout()
        bar.setSpacing(2)
        tools = [
            ('heading', 'Heading', lambda: self._line_prefix('## ')),
            ('bold', 'Bold (Ctrl+B)', lambda: self._wrap('**')),
            ('italic', 'Italic (Ctrl+I)', lambda: self._wrap('*')),
            ('link', 'Link (Ctrl+K)', self._link),
            ('list', 'Bulleted list', lambda: self._line_prefix('- ')),
            ('quote', 'Quote', lambda: self._line_prefix('> ')),
            ('image', 'Picture', self._image),
        ]
        self._tool_buttons = []
        for glyph, tip, fn in tools:
            b = button('', glyph, 'tool', tip, on_click=fn)
            self._tool_buttons.append(b)
            bar.addWidget(b)
        bar.addStretch(1)
        self.toggle = button('Preview', 'eye', tip='See it formatted', on_click=self._toggle)
        bar.addWidget(self.toggle)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addLayout(bar)
        lay.addWidget(self.stack, 1)
        QShortcut(QKeySequence('Ctrl+B'), self.edit, activated=lambda: self._wrap('**'))
        QShortcut(QKeySequence('Ctrl+I'), self.edit, activated=lambda: self._wrap('*'))
        QShortcut(QKeySequence('Ctrl+K'), self.edit, activated=self._link)

    def text(self) -> str:
        return self.edit.toPlainText()

    def set_text(self, text: str) -> None:
        self.edit.blockSignals(True)
        self.edit.setPlainText(text or '')
        self.edit.blockSignals(False)
        if self.stack.currentIndex() == 1:
            self._render()

    def _wrap(self, mark: str) -> None:
        c = self.edit.textCursor()
        sel = c.selectedText()
        c.insertText(f'{mark}{sel or "text"}{mark}')
        if not sel:
            c.movePosition(QTextCursor.Left, QTextCursor.MoveAnchor, len(mark))
            c.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor, 4)
            self.edit.setTextCursor(c)
        self.edit.setFocus()

    def _line_prefix(self, prefix: str) -> None:
        c = self.edit.textCursor()
        c.movePosition(QTextCursor.StartOfBlock)
        c.insertText(prefix)
        self.edit.setFocus()

    def _link(self) -> None:
        c = self.edit.textCursor()
        sel = c.selectedText() or 'link text'
        c.insertText(f'[{sel}](https://)')
        c.movePosition(QTextCursor.Left, QTextCursor.MoveAnchor, 1)
        c.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor, 8)
        self.edit.setTextCursor(c)
        self.edit.setFocus()

    def _image(self) -> None:
        if self.static_dir is None:
            return
        name, _ = QFileDialog.getOpenFileName(self, 'Add a picture', str(Path.home()), 'Images (*.png *.jpg *.jpeg *.webp *.gif *.svg)')
        if not name:
            return
        url = import_image(Path(name), self.static_dir, self.image_subfolder)
        self.edit.textCursor().insertText(f'\n{{{{< shot src="{url}" caption="" >}}}}\n')
        self.edit.setFocus()

    def _render(self) -> None:
        from ..markdown import render

        text = re.sub(
            r'\{\{<\s*shot\s+src="([^"]+)"(?:\s+caption="([^"]*)")?[^>]*>\}\}',
            lambda m: (
                f'<p><img src="{(self.static_dir / m.group(1).lstrip("/")).as_uri() if self.static_dir else m.group(1)}" width="420"><br><i>{m.group(2) or ""}</i></p>'
            ),
            self.text(),
        )
        text = re.sub(r'\{\{[<%].*?[>%]\}\}', '', text, flags=re.S)
        self.view.setHtml("<div style='font-size:11pt;line-height:1.5'>" + render(text) + '</div>')

    def _toggle(self) -> None:
        if self.stack.currentIndex() == 0:
            self._render()
            self.stack.setCurrentIndex(1)
            self.toggle.setText('Edit')
            self.toggle.setIcon(icon('edit', style.INK, 18))
            for b in self._tool_buttons:
                b.setEnabled(False)
        else:
            self.stack.setCurrentIndex(0)
            self.toggle.setText('Preview')
            self.toggle.setIcon(icon('eye', style.INK, 18))
            for b in self._tool_buttons:
                b.setEnabled(True)


def discard(path: Path) -> bool:
    """Puts a file or folder in the desktop's wastebasket; False where there is none."""
    done = QFile.moveToTrash(str(path))
    return done[0] if isinstance(done, tuple) else bool(done)


class Header(QWidget):
    """A panel's title row: title, subtitle and action buttons on the right."""

    def __init__(self, title: str, subtitle: str = '', *actions: QWidget):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(title, 'title'))
        if subtitle:
            self.sub = label(subtitle, 'subtitle', wrap=True)
            col.addWidget(self.sub)
        lay.addLayout(col, 1)
        for a in actions:
            lay.addWidget(a, 0, Qt.AlignBottom)


class LongText(QPlainTextEdit):
    """Several lines of text, with a line edit's text() and setText()."""

    def __init__(self, height: int = 80, placeholder: str = ''):
        super().__init__()
        self.setFixedHeight(height)
        self.setPlaceholderText(placeholder)
        self.setTabChangesFocus(True)

    def text(self) -> str:
        return self.toPlainText()

    def setText(self, text: str) -> None:  # noqa: N802
        self.setPlainText(text)


def ask_text(parent, title: str, question: str, placeholder: str = '', secret: bool = False, value: str = '') -> Optional[str]:
    """One line of text, or None when cancelled."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(440)
    entry = QLineEdit(value)
    entry.setPlaceholderText(placeholder)
    if secret:
        entry.setEchoMode(QLineEdit.Password)
    entry.returnPressed.connect(dlg.accept)
    lay = QVBoxLayout(dlg)
    lay.addWidget(label(question, wrap=True))
    lay.addWidget(entry)
    lay.addLayout(hbox(None, button('Cancel', on_click=dlg.reject), button('OK', 'check', 'primary', on_click=dlg.accept)))
    got = entry.text().strip() if dlg.exec() else None
    if secret:
        from .. import debuglog

        debuglog.secret(got)
    return got


class LogDialog(QDialog):
    """The lines a job prints, kept open until it has finished."""

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(680, 380)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.head = label('Working…', 'section')
        self.close_btn = button('Close', role='primary', on_click=self.accept)
        self.close_btn.setEnabled(False)
        lay = QVBoxLayout(self)
        lay.addWidget(self.head)
        lay.addWidget(self.text)
        lay.addLayout(hbox(None, self.close_btn))

    def add(self, line: str) -> None:
        self.text.appendPlainText(line)

    def finish(self, text: str = 'Done') -> None:
        self.head.setText(text)
        self.close_btn.setEnabled(True)

    def reject(self) -> None:
        if self.close_btn.isEnabled():
            super().reject()


def empty(layout) -> None:
    """Takes everything out of a layout."""
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            empty(item.layout())
