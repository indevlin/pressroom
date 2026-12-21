"""Every glyph the site can use. Picking one copies its tag, or puts it in the site as a file."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit, QListView, QListWidget, QListWidgetItem, QSpinBox, QVBoxLayout, QWidget

from .. import glyphs
from .brand_panel import Swatch
from indevlin.appkit.gui.style import INK, svg_icon
from indevlin.appkit.gui import style
from .widgets import Header, button, card, hbox, label, warn


class GlyphsPanel(QWidget):
    def __init__(self, host, window):
        super().__init__()
        self.host, self.window = host, window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(
            Header('Icons', 'Use one in a page by its tag, or put it in the site as a picture.', button('Add your own…', 'plus', on_click=self.add))
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search…')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill)
        outer.addWidget(self.search)
        self.list = QListWidget()
        self.list.setViewMode(QListView.IconMode)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setMovement(QListView.Static)
        self.list.setIconSize(QSize(30, 30))
        self.list.setGridSize(QSize(128, 84))
        self.list.currentItemChanged.connect(lambda item, _: self.picked(item))
        outer.addWidget(self.list, 1)
        self.box = card()
        bl = QVBoxLayout(self.box)
        bl.setContentsMargins(16, 12, 16, 14)
        self.name = label('', 'section')
        self.colour = Swatch(style.INK, lambda: None)
        self.size = QSpinBox()
        self.size.setRange(0, 2000)
        self.size.setSpecialValueText('as drawn')
        self.size.setSuffix(' px')
        bl.addWidget(self.name)
        self.said = label('', 'hint', wrap=True)
        bl.addLayout(
            hbox(
                button('Copy the tag', 'copy', on_click=self.copy),
                24,
                label('Colour'),
                self.colour,
                label('Size'),
                self.size,
                button('Put it in the site', 'image', 'primary', on_click=self.place),
                None,
            )
        )
        bl.addWidget(self.said)
        outer.addWidget(self.box)
        self.fill()

    def fill(self, *_) -> None:
        own = glyphs.for_site(self.host.site_dir)
        words = self.search.text().lower().split()
        self.list.blockSignals(True)
        self.list.clear()
        for name in own.names():
            if all(w in name for w in words):
                item = QListWidgetItem(svg_icon(own.svg(name), INK, 30), name)
                item.setTextAlignment(Qt.AlignHCenter | Qt.AlignBottom)
                item.setToolTip(name)
                self.list.addItem(item)
        self.list.blockSignals(False)
        self.box.setEnabled(bool(self.list.count()))
        if self.list.count():
            self.list.setCurrentRow(0)

    refresh = fill

    def picked(self, item) -> None:
        if item:
            self.name.setText(item.text())
            self.said.setText(f'{{{{< glyph "{item.text()}" >}}}} in a page: it takes the colour and size of the words around it.')

    def copy(self) -> None:
        item = self.list.currentItem()
        if item:
            QApplication.clipboard().setText(f'{{{{< glyph "{item.text()}" >}}}}')
            self.said.setText('Copied. Paste it into a page.')

    def place(self) -> None:
        item = self.list.currentItem()
        if not item:
            return
        try:
            path = glyphs.place(self.host.site_dir, item.text(), self.colour.value, self.size.value())
        except (glyphs.GlyphError, OSError) as exc:
            warn(self, 'Could not place it', str(exc))
            return
        QApplication.clipboard().setText(path)
        self.said.setText(f'Written: {path}. The address is copied.')

    def add(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, 'Add your own', str(Path.home()), 'SVG (*.svg)')
        folder = self.host.site_dir / 'glyphs'
        for f in files:
            src = Path(f)
            name = src.stem.lower().replace(' ', '-').replace('_', '-')
            if not glyphs.NAME.match(name):
                warn(self, 'Not added', f'{src.name}: a glyph\'s name is lower-case letters, digits and hyphens.')
                continue
            try:
                glyphs.draw(src)
            except glyphs.GlyphError as exc:
                warn(self, 'Not added', f'{src.name}: {exc}')
                continue
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, folder / f'{name}.svg')
        if files:
            self.fill()
