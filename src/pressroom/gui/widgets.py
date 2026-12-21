"""Pressroom's own building blocks, with the shared ones."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Optional

from indevlin.appkit.gui import style
from indevlin.appkit.gui.style import icon
from indevlin.appkit.gui.widgets import (
    ChipEditor,
    Field,
    Flow,
    Header,
    LogDialog,
    LongText,
    ask,
    ask_text,
    button,
    card,
    confirm,
    discard,
    empty,
    field,
    hbox,
    label,
    mono,
    scroll,
    warn,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QKeySequence, QPixmap, QShortcut, QTextCursor
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget

__all__ = [
    'ChipEditor', 'Field', 'Flow', 'Header', 'ImagePicker', 'LogDialog', 'LongText', 'MarkdownEditor', 'ask', 'ask_text', 'button', 'card',
    'confirm', 'discard', 'empty', 'field', 'hbox', 'import_image', 'label', 'mono', 'scroll', 'warn',
]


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
