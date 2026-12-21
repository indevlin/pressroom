"""Site settings: drawn from settings.ALL, with the menu, the front page and the parts in use."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import settings
from ..build import default_home, home_blocks
from ..config import MenuItem, SiteConfig
from ..plugin import BUILT_IN, built_in
from .widgets import Field, Header, button, confirm, hbox, label, scroll, warn


class SettingsPanel(QWidget):
    def __init__(self, host, window):
        super().__init__()
        self.host, self.window = host, window
        self.dirty = self.loading = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        self.status = label('', 'hint')
        self.save_btn = button('Save', 'save', 'primary', on_click=self.save)
        outer.addWidget(Header('Site settings', 'What the site is called, how it is laid out, and where it goes.', self.status, self.save_btn))
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 10, 0)
        lay.setSpacing(10)
        self.inputs: dict[str, QWidget] = {}
        for group, (title, about) in settings.GROUPS.items():
            lay.addWidget(label(title, 'section'))
            if about:
                lay.addWidget(label(about, 'hint', wrap=True))
            for s in settings.ALL:
                if s.group == group:
                    lay.addWidget(self.make(s))
            if group == 'site':
                self.build_menu(lay)
                self.build_home(lay)
        if hasattr(host, 'plugin_names'):
            self.build_parts(lay)
        lay.addStretch(1)
        outer.addWidget(scroll(body), 1)
        self.load()

    def make(self, s) -> QWidget:
        if s.kind == 'flag':
            w = QCheckBox(s.label)
            w.setToolTip(s.hint)
            w.toggled.connect(self.mark)
            self.inputs[s.key] = w
            return w
        if s.kind == 'choice':
            w = QComboBox()
            w.addItems(s.choices(self.host))
            w.currentTextChanged.connect(self.mark)
            if s.key == 'theme':
                w.currentTextChanged.connect(self.theme_changed)
                self.inputs[s.key] = w
                tryit = button('Try in preview', 'eye', tip='See the site with this theme, without saving it', on_click=lambda: self.window.preview(theme=w.currentText()))
                row = QWidget()
                row.setLayout(hbox(w, tryit))
                row.layout().setContentsMargins(0, 0, 0, 0)
                return Field(s.label, row, s.hint or 'Saving a new theme offers to add its sample pages and settings')
        else:
            w = QLineEdit()
            w.setPlaceholderText(f'e.g. {s.example}' if s.example else '')
            w.textChanged.connect(self.mark)
        self.inputs[s.key] = w
        return Field(s.label, w, s.hint)

    def build_menu(self, lay) -> None:
        lay.addWidget(label('Menu', 'section'))
        self.menu = QTableWidget(0, 2)
        self.menu.setHorizontalHeaderLabels(['Label', 'Goes to'])
        self.menu.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.menu.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.menu.verticalHeader().setVisible(False)
        self.menu.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.menu.setMinimumHeight(190)
        self.menu.itemChanged.connect(self.mark)
        lay.addWidget(self.menu)
        lay.addLayout(
            hbox(
                button('Add', 'plus', on_click=lambda: self.menu_row('New', '/')),
                button('', 'arrow-up', 'tool', 'Move up', on_click=lambda: self.move_row(-1)),
                button('', 'arrow-down', 'tool', 'Move down', on_click=lambda: self.move_row(1)),
                button('', 'trash', 'tool', 'Remove', on_click=self.remove_row),
                None,
            )
        )

    def build_home(self, lay) -> None:
        self.home_title = label('Front page', 'section')
        self.home_hint = label('Tick what it shows. Drag to change the order.', 'hint')
        self.blocks = QListWidget()
        self.blocks.setDragDropMode(QAbstractItemView.InternalMove)
        self.blocks.itemChanged.connect(self.mark)
        self.blocks.model().rowsMoved.connect(self.mark)
        for w in (self.home_title, self.home_hint, self.blocks):
            lay.addWidget(w)
        self.offer_blocks(self.host.config().theme)

    def offer_blocks(self, theme: str) -> None:
        """The blocks the theme's front page can have; a theme that lays out its own front page has none."""
        try:
            offered = home_blocks(self.host, theme)
        except Exception:  # an unknown theme: the save says so
            offered = []
        self.offered = {b.id: b for b in offered or []}
        self.blocks_theme = theme
        for w in (self.home_title, self.home_hint, self.blocks):
            w.setVisible(bool(self.offered))
        self.blocks.setFixedHeight(min(300, 14 + 38 * max(1, len(self.offered))))

    def fill_blocks(self, chosen: list[str]) -> None:
        self.blocks.blockSignals(True)
        self.blocks.clear()
        chosen = [b for b in chosen if b in self.offered] or self.default_home()
        for bid in chosen + [b for b in self.offered if b not in chosen]:
            b = self.offered.get(bid)
            if b is None:
                continue
            item = QListWidgetItem(f'{b.title}: {b.summary}')
            item.setData(Qt.UserRole, b.id)
            item.setFlags((item.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsDropEnabled)
            item.setCheckState(Qt.Checked if bid in chosen else Qt.Unchecked)
            self.blocks.addItem(item)
        self.blocks.blockSignals(False)

    def theme_changed(self, theme: str) -> None:
        """Another theme's front page has other blocks: offer those, with its own choice ticked."""
        if self.loading or not theme or theme == self.blocks_theme:
            return
        self.offer_blocks(theme)
        self.fill_blocks([])

    def build_parts(self, lay) -> None:
        lay.addWidget(label('Parts', 'section'))
        self.parts = {}
        for name in BUILT_IN:
            p = built_in(name)
            box = QCheckBox(f'{p.name}: {p.summary}')
            box.setChecked(self.host.enabled(name))
            box.clicked.connect(lambda on, n=name: self.toggle_part(n, on))
            self.parts[name] = box
            lay.addWidget(box)

    def toggle_part(self, name: str, on: bool) -> None:
        if not self.leave():
            self.parts[name].setChecked(not on)
            return
        cfg = self.host.config()
        cfg.plugins = [p for p in cfg.plugins if p != name] + ([name] if on else [])
        cfg.save()
        self.host.plugin_names = list(cfg.plugins)
        if on:
            built_in(name).initialise(self.host)
        QTimer.singleShot(0, self.window, lambda: self.window.reopen('settings'))

    # ── values ───────────────────────────────────────────────────────────────────────────

    def load(self) -> None:
        self.loading = True
        self.cfg = SiteConfig.load(self.host.site_dir / 'site.toml')
        self.read_at = self.cfg.path.stat().st_mtime
        for key, w in self.inputs.items():
            value = settings.get(self.cfg, key)
            if isinstance(w, QCheckBox):
                w.setChecked(bool(value))
            elif isinstance(w, QComboBox):
                w.setCurrentText(str(value or ''))
            else:
                w.setText(str('' if value is None else value))
                w.setCursorPosition(0)
        self.menu.setRowCount(0)
        for m in self.cfg.menu:
            self.menu_row(m.name, m.url)
        if self.blocks is not None:
            self.offer_blocks(self.cfg.theme)
            self.fill_blocks(self.cfg.home)
        self.loading = self.dirty = False
        self.status.setText('')

    def refresh(self) -> None:
        if not self.dirty and (self.host.site_dir / 'site.toml').stat().st_mtime != self.read_at:
            self.load()

    def default_home(self) -> list[str]:
        return [b for b in default_home(self.host, self.host.plugins(), self.blocks_theme) if b in self.offered]

    def mark(self, *_) -> None:
        if not self.loading:
            self.dirty = True
            self.status.setText('Unsaved changes')

    def menu_row(self, name: str, url: str) -> None:
        r = self.menu.rowCount()
        self.menu.insertRow(r)
        self.menu.setItem(r, 0, QTableWidgetItem(name))
        self.menu.setItem(r, 1, QTableWidgetItem(url))

    def move_row(self, by: int) -> None:
        r, t = self.menu.currentRow(), self.menu.currentRow() + by
        if r < 0 or not 0 <= t < self.menu.rowCount():
            return
        for c in range(2):
            a, b = self.menu.takeItem(r, c), self.menu.takeItem(t, c)
            self.menu.setItem(r, c, b)
            self.menu.setItem(t, c, a)
        self.menu.setCurrentCell(t, 0)

    def remove_row(self) -> None:
        if self.menu.currentRow() >= 0:
            self.menu.removeRow(self.menu.currentRow())
            self.mark()

    def save(self) -> bool:
        path = self.host.site_dir / 'site.toml'
        if path.stat().st_mtime != self.read_at and not confirm(
            self, 'Changed elsewhere', 'site.toml was changed outside this window. Save over that?', 'Save over it'
        ):
            return False
        cfg = SiteConfig.load(path)
        was = cfg.theme
        for s in settings.ALL:
            w = self.inputs[s.key]
            value = w.isChecked() if isinstance(w, QCheckBox) else w.currentText() if isinstance(w, QComboBox) else w.text()
            try:
                settings.put(self.host, cfg, s.key, value)
            except ValueError as exc:
                warn(self, 'Not saved', str(exc) if s.label in str(exc) else f'{s.label}: {exc}')
                w.setFocus()
                return False
        cfg.menu = []
        for r in range(self.menu.rowCount()):
            name, url = ((self.menu.item(r, c).text().strip() if self.menu.item(r, c) else '') for c in range(2))
            if name:
                cfg.menu.append(MenuItem(name, url or '/'))
        if self.blocks is not None and self.offered:
            rows = [self.blocks.item(i) for i in range(self.blocks.count())]
            chosen = [i.data(Qt.UserRole) for i in rows if i.checkState() == Qt.Checked]
            cfg.home = [] if chosen == self.default_home() else chosen
        elif cfg.theme != was:
            cfg.home = []
        cfg.save()
        if cfg.theme != was and confirm(
            self,
            'A new theme',
            f'Add the {cfg.theme} theme\'s sample pages and settings that this site doesn\'t have yet?\n\n'
            'Its front page, sections and settings are filled in where the site has nothing; pages and settings it already has are left as they are.',
            'Add them',
        ):
            from ..starter import adopt

            added = adopt(self.host, cfg.theme)
            self.status.setText(f'Saved; added {len(added)} thing(s) from the theme')
        self.window.try_theme(None)
        self.load()
        if not self.status.text().startswith('Saved;'):
            self.status.setText('Saved')
        return True

    def leave(self) -> bool:
        if self.dirty and confirm(self, 'Unsaved changes', 'Leave without saving your changes?', 'Leave'):
            self.load()
        if not self.dirty:
            self.window.try_theme(None)
        return not self.dirty
