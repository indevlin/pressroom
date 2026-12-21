"""The Brand page: colours with a live sample, fonts, logos, and checks.

Every application that uses the folder opens the same brand.toml, so it is read again when it
changes on disk, and is never saved over a change made elsewhere without asking.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QCheckBox, QColorDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ..plugins.brand.model import BRAND_FILE, CORE_COLORS, DEFAULTS, Brand, problems
from indevlin.appkit.gui import style
from .widgets import Field, Header, button, confirm, empty, hbox, label, scroll, warn

LOGOS = {'mark': 'Mark (icons)', 'lockup': 'Logo with name'}


class Swatch(QPushButton):
    def __init__(self, value: str, on_change):
        super().__init__()
        self.setFixedSize(46, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.on_change = on_change
        self.value = value
        self.clicked.connect(self._pick)
        self._paint()

    def _paint(self):
        self.setStyleSheet(f'background:{self.value};border:1px solid {style.FRAME};border-radius:6px;')

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.value), self, 'Choose a colour')
        if c.isValid():
            self.set(c.name())
            self.on_change()

    def set(self, value: str):
        self.value = value
        self._paint()


class BrandPanel(QWidget):
    def __init__(self, host, window):
        super().__init__()
        self.host, self.window = host, window
        self.file = host.brand_dir / BRAND_FILE
        self.dirty = self.loading = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        self.status = label('', 'hint')
        self.save_btn = button('Save', 'save', 'primary', on_click=self.save)
        outer.addWidget(Header('Brand', 'Colours, type and logos. Everything made from this folder uses them.', self.status, self.save_btn))
        self.body = QVBoxLayout()
        outer.addLayout(self.body, 1)
        row = [label(f'Kept in {self.file.parent}', 'hint', wrap=False), None]
        if hasattr(host, 'plugin_names'):
            row.append(button('Share another folder’s brand…', 'share', on_click=self.share))
            if host.brand:
                row.append(button('Use its own', 'undo', on_click=lambda: self.point_at('')))
        outer.addLayout(hbox(*row))
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(lambda _: QTimer.singleShot(150, self, self.changed_on_disk))
        self.load()

    # ── the file ─────────────────────────────────────────────────────────────────────────

    def stamp(self) -> float:
        return self.file.stat().st_mtime if self.file.is_file() else 0

    def load(self) -> None:
        self.brand = Brand.load(self.file) if self.file.is_file() else Brand(name=self.host.profile.name, colors=dict(DEFAULTS), path=self.file)
        self.read_at = self.stamp()
        if self.file.is_file() and str(self.file) not in self.watcher.files():
            self.watcher.addPath(str(self.file))
        self.build()
        self.dirty = False
        self.status.setText('')

    def changed_on_disk(self) -> None:
        """Another application saved it."""
        if self.stamp() == self.read_at:
            return
        if self.dirty:
            self.status.setText('Changed in another application since you opened it')
            return
        self.load()
        self.status.setText('Read again: another application saved it')

    def refresh(self) -> None:
        self.changed_on_disk()

    def save(self) -> bool:
        if self.stamp() != self.read_at and not confirm(
            self, 'Changed elsewhere', 'The brand was saved by another application since you opened it. Save yours over it?', 'Save mine'
        ):
            return False
        b = self.collect()
        b.save(self.file)
        b.write_css()
        self.read_at = self.stamp()
        self.dirty = False
        if str(self.file) not in self.watcher.files():
            self.watcher.addPath(str(self.file))
        self.status.setText('Saved')
        return True

    def leave(self) -> bool:
        if self.dirty and confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
            self.load()
        return not self.dirty

    def share(self) -> None:
        """Points the site at another brand folder, which both then read and write."""
        folder = QFileDialog.getExistingDirectory(self, 'A folder with a brand, or a business with one', str(self.host.root.parent))
        if not folder:
            return
        found = next((p for p in (Path(folder), Path(folder) / 'brand') if (p / BRAND_FILE).is_file()), None)
        if found is None:
            warn(self, 'No brand there', f'There is no {BRAND_FILE} in that folder.')
            return
        self.point_at('' if found.resolve() == (self.host.root / 'brand').resolve() else Path(os.path.relpath(found, self.host.root)).as_posix() if found.drive == self.host.root.drive else str(found))

    def point_at(self, where: str) -> None:
        if not self.leave():
            return
        cfg = self.host.config()
        cfg.brand = where
        cfg.save()
        self.host.brand = where
        QTimer.singleShot(0, self.window, lambda: self.window.refresh('brand'))

    # ── the form ─────────────────────────────────────────────────────────────────────────

    def build(self) -> None:
        self.loading = True
        empty(self.body)
        body = QWidget()
        lay = QHBoxLayout(body)
        lay.setSpacing(24)
        left, right = QVBoxLayout(), QVBoxLayout()
        lay.addLayout(left, 3)
        lay.addLayout(right, 2)
        self.swatches: dict[str, Swatch] = {}
        self.hexes: dict[str, QLineEdit] = {}
        left.addWidget(label('Colours', 'section'))
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setColumnStretch(2, 1)
        for row, key in enumerate(list(CORE_COLORS) + [k for k in self.brand.colors if k not in CORE_COLORS]):
            value = self.brand.colors.get(key) or DEFAULTS.get(key, '#000000')
            sw = Swatch(value, self.edited)
            hx = QLineEdit(value)
            hx.setMaximumWidth(110)
            hx.editingFinished.connect(lambda k=key: self.typed(k))
            self.swatches[key], self.hexes[key] = sw, hx
            grid.addWidget(sw, row, 0)
            grid.addWidget(hx, row, 1)
            grid.addWidget(label(CORE_COLORS.get(key, key.replace('-', ' ').capitalize())), row, 2)
        left.addLayout(grid)
        self.dark = QCheckBox("Dark colours when the visitor's device is in dark mode")
        self.dark.setChecked(self.brand.dark_enabled)
        self.dark.setEnabled(bool(self.brand.dark))
        if not self.brand.dark:
            self.dark.setToolTip('No dark palette yet: add [colors.dark] to brand.toml')
        self.dark.toggled.connect(self.edited)
        left.addWidget(self.dark)
        left.addWidget(label('Type', 'section'))
        self.f_primary = QLineEdit(self.brand.fonts.get('primary', ''))
        self.f_mono = QLineEdit(self.brand.fonts.get('mono', ''))
        for w in (self.f_primary, self.f_mono):
            w.setCursorPosition(0)
            w.textChanged.connect(self.edited)
        left.addWidget(Field('Text and headings', self.f_primary, 'A font list, first choice first'))
        left.addWidget(Field('Numbers and code', self.f_mono))
        faces = ', '.join(sorted({f.family for f in self.brand.faces})) or 'none, so system fonts are used'
        left.addWidget(label(f'Font files included: {faces}', 'hint', wrap=True))
        left.addStretch(1)

        right.addWidget(label('Sample', 'section'))
        self.sample = QFrame()
        self.sample.setObjectName('sample')
        sl = QVBoxLayout(self.sample)
        sl.setContentsMargins(16, 16, 16, 16)
        sl.setSpacing(10)
        self.s_head = QLabel(self.brand.name or self.host.profile.name or 'Your name here')
        self.s_head.setAlignment(Qt.AlignCenter)
        self.s_body = QLabel()
        self.s_body.setWordWrap(True)
        self.s_body.setTextFormat(Qt.RichText)
        self.s_button, self.s_badge = QLabel('Button'), QLabel('New release')
        sl.addWidget(self.s_head)
        sl.addWidget(self.s_body)
        sl.addLayout(hbox(self.s_button, self.s_badge, None))
        right.addWidget(self.sample)
        right.addWidget(label('Logos', 'section'))
        logos = QHBoxLayout()
        self.logos: dict[str, QLabel] = {}
        for role, title in LOGOS.items():
            col = QVBoxLayout()
            img = QLabel()
            img.setFixedSize(150, 90)
            img.setAlignment(Qt.AlignCenter)
            img.setStyleSheet(f'background:#fff;border:1px solid {style.LINE};border-radius:8px;')
            self.logos[role] = img
            self.show_logo(role)
            col.addWidget(img)
            col.addWidget(label(title, 'hint'))
            col.addWidget(button('Choose…', 'image', on_click=lambda _=False, x=role: self.choose_logo(x)))
            logos.addLayout(col)
        logos.addStretch(1)
        right.addLayout(logos)
        right.addWidget(label('Checks', 'section'))
        self.checks = label('', 'hint', wrap=True)
        right.addWidget(self.checks)
        right.addStretch(1)
        self.body.addWidget(scroll(body))
        self.paint()
        self.loading = False

    def show_logo(self, role: str) -> None:
        p = self.brand.logo_path(role)
        pm = QPixmap(str(p)) if p else QPixmap()
        if pm.isNull():
            self.logos[role].setText('None yet')
        else:
            self.logos[role].setPixmap(pm.scaled(140, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def choose_logo(self, role: str) -> None:
        folder = self.file.parent / 'logo'
        name, _ = QFileDialog.getOpenFileName(self, LOGOS[role], str(folder if folder.is_dir() else Path.home()), 'Pictures (*.svg *.png *.webp *.jpg)')
        if not name:
            return
        src = Path(name)
        folder.mkdir(parents=True, exist_ok=True)
        if src.resolve().parent != folder.resolve():
            shutil.copy2(src, folder / src.name)
        self.brand.logo[role] = src.name
        self.show_logo(role)
        self.edited()

    def typed(self, key: str) -> None:
        v = self.hexes[key].text().strip()
        if QColor(v).isValid() and QColor(v).name() != self.swatches[key].value:
            self.swatches[key].set(QColor(v).name())
            self.edited()
        self.hexes[key].setText(self.swatches[key].value)

    def collect(self) -> Brand:
        b = self.brand
        for k, sw in self.swatches.items():
            b.colors[k] = sw.value
        b.dark_enabled = self.dark.isChecked()
        for key, w in (('primary', self.f_primary), ('mono', self.f_mono)):
            if w.text().strip():
                b.fonts[key] = w.text().strip()
            else:
                b.fonts.pop(key, None)
        return b

    def edited(self, *_) -> None:
        if not self.loading:
            self.dirty = True
            self.status.setText('Unsaved changes')
            self.paint()

    def paint(self) -> None:
        for k, sw in self.swatches.items():
            self.hexes[k].setText(sw.value)
        c = {k: sw.value for k, sw in self.swatches.items()}
        font = self.f_primary.text().replace('"', "'") or 'sans-serif'
        self.sample.setStyleSheet(
            f'QFrame#sample{{background:{c["color1"]};border:1px solid {c["color3"]};border-radius:10px;}}'
            f'QFrame#sample QLabel{{font-family:{font};color:{c["color2"]};background:transparent;}}'
        )
        self.s_head.setStyleSheet(f'background:{c["paper"]};color:{c["color4"]};font-size:15pt;padding:8px;border-radius:6px;font-family:{font};')
        self.s_body.setText(
            f"Body text reads like this, with <a style='color:{c['color4']}' href='#'>a link</a> "
            f"and <span style='color:{c['muted']}'>quieter notes</span>."
        )
        self.s_button.setStyleSheet(f'background:{c["color4"]};color:{c["color1"]};padding:6px 12px;border-radius:6px;font-weight:600;font-family:{font};')
        self.s_badge.setStyleSheet(
            f'background:{c["accent"]};color:{c.get("on-accent", c["color2"])};padding:3px 9px;border-radius:5px;font-size:9pt;font-family:{font};'
        )
        issues = problems(self.collect())
        self.checks.setText('All readable.' if not issues else '•  ' + '\n•  '.join(issues))
