"""Pages in their folders, and each kind of content the site has: the form is drawn from the type's fields."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDateTimeEdit, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import schedule
from ..admin import files
from ..admin.labels import offered
from ..admin.ops import IMAGE, VIDEO, OpError, Ops
from ..admin.types import ContentType, convert
from ..docfile import DocFile
from indevlin.appkit.gui.records import ListEditor
from indevlin.appkit.gui.tree import Row, Tree
from .widgets import ChipEditor, Field, MarkdownEditor, ask_text, button, confirm, discard, empty, hbox, label, warn

WHEN = (('live', 'Published'), ('waiting', 'Waiting for the next free time'), ('draft', 'Draft, not published'))


class MediaList(QWidget):
    """Pictures, films and links to videos, in order, with what each shows."""

    changed = Signal()

    def __init__(self, add_files):
        super().__init__()
        self.add_files = add_files
        self.entries: list[dict] = []
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['File or address', 'What it shows (alt text)', 'Poster (blank: YouTube’s or Vimeo’s own)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setMinimumHeight(150)
        self.table.itemChanged.connect(self._edited)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.table)
        lay.addLayout(
            hbox(
                button('Add files…', 'image', on_click=self._files),
                button('Add a video address…', 'link', on_click=self._link),
                button('', 'arrow-up', 'tool', 'Move up', on_click=lambda: self._move(-1)),
                button('', 'arrow-down', 'tool', 'Move down', on_click=lambda: self._move(1)),
                button('', 'trash', 'tool', 'Take out of the list', on_click=self._remove),
                None,
            )
        )

    def set_value(self, value) -> None:
        items = value if isinstance(value, list) else [value] if value else []
        self.entries = [dict(m) if isinstance(m, dict) else {'src': str(m), 'alt': ''} for m in items]
        self._fill()

    def value(self) -> list[dict]:
        return [m for m in self.entries if m.get('src')]

    def _fill(self, row: int = 0) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.entries))
        for r, m in enumerate(self.entries):
            for c, key in enumerate(('src', 'alt', 'poster')):
                self.table.setItem(r, c, QTableWidgetItem(str(m.get(key) or '')))
        self.table.blockSignals(False)
        if self.entries:
            self.table.setCurrentCell(min(row, len(self.entries) - 1), 0)

    def _edited(self, cell) -> None:
        key, text = ('src', 'alt', 'poster')[cell.column()], cell.text().strip()
        if text or key != 'poster':
            self.entries[cell.row()][key] = text
        else:
            self.entries[cell.row()].pop(key, None)
        self.changed.emit()

    def _bring(self, files: list[str]) -> None:
        try:
            names = self.add_files(files)
        except (OpError, OSError) as exc:
            warn(self, 'Could not add it', str(exc))
            return
        have = {m.get('src') for m in self.entries}
        self.entries += [{'src': n, 'alt': ''} for n in names if n not in have]
        self._fill(len(self.entries))
        self.changed.emit()

    def _files(self) -> None:
        kinds = ' '.join(f'*{e}' for e in IMAGE + VIDEO)
        names, _ = QFileDialog.getOpenFileNames(self, 'Add files', str(Path.home()), f'Pictures and films ({kinds})')
        if names:
            self._bring(names)

    def _link(self) -> None:
        url = ask_text(self, 'Add a video', 'The address of the video', 'https://www.youtube.com/watch?v=…')
        if url:
            self._bring([url])

    def _move(self, by: int) -> None:
        r = self.table.currentRow()
        if 0 <= r < len(self.entries) and 0 <= r + by < len(self.entries):
            self.entries[r], self.entries[r + by] = self.entries[r + by], self.entries[r]
            self._fill(r + by)
            self.changed.emit()

    def _remove(self) -> None:
        r = self.table.currentRow()
        if 0 <= r < len(self.entries):
            del self.entries[r]
            self._fill(r)
            self.changed.emit()


class PictureField(QWidget):
    """A page's own picture: blank follows its first video's poster, or the video site's."""

    textChanged = Signal(str)

    def __init__(self, bring):
        super().__init__()
        self.bring = bring
        self.line = QLineEdit()
        self.line.setPlaceholderText("Blank: the first video's poster, or the video site's own picture")
        self.line.textChanged.connect(self.textChanged.emit)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.line, 1)
        lay.addWidget(button('Choose…', 'image', on_click=self._choose))
        lay.addWidget(button('', 'close', 'tool', 'Clear: follow the poster', on_click=lambda: self.line.setText('')))

    def text(self) -> str:
        return self.line.text()

    def setText(self, value: str) -> None:
        self.line.setText(value)

    def _choose(self) -> None:
        kinds = ' '.join(f'*{e}' for e in IMAGE)
        name, _ = QFileDialog.getOpenFileName(self, 'Choose a picture', str(Path.home()), f'Pictures ({kinds})')
        if name:
            try:
                self.line.setText(self.bring(name))
            except (OpError, OSError) as exc:
                warn(self, 'Could not add it', str(exc))


class MoveDialog(QDialog):
    """Where a page or a folder is, and what its file is called."""

    def __init__(self, parent, ops: Ops, path: Path, title: str):
        super().__init__(parent)
        self.ops, self.path = ops, path
        self.thing = path.parent if path.name == 'index.md' else path
        self.setWindowTitle(f'Move or rename “{title}”')
        self.resize(480, 520)
        self.tree = Tree()
        rows = [Row('.', 'The top', glyph='home', item=ops.content)]

        def add(nodes: list, above: str) -> None:
            for n in nodes:
                if n.folder and n.path != self.thing:
                    key = files.label_of(ops, n.path)
                    rows.append(Row(key, n.title, glyph='folder', parent=above, item=n.path, folder=True, open=True))
                    add(n.children, key)

        add(files.tree(ops), '')
        self.rows = {r.key: r for r in rows}
        here = files.label_of(ops, self.thing.parent)
        self.tree.fill(rows, '.' if here == 'content' else here)
        self.name = QLineEdit(self.thing.name if self.thing.is_dir() else self.thing.stem)
        self.new = label('', 'hint', wrap=True)
        self.tree.picked.connect(lambda _: self.say())
        self.name.textChanged.connect(lambda _: self.say())
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(label('Inside', 'section'))
        lay.addWidget(self.tree, 1)
        lay.addWidget(Field('Its name in the address', self.name))
        lay.addWidget(self.new)
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Move it', 'check', 'primary', on_click=self.accept)))
        self.say()

    def folder(self) -> Path:
        row = self.tree.row()
        return row.item if row else self.thing.parent

    def say(self) -> None:
        rel = files.label_of(self.ops, self.folder())
        self.new.setText(f'/{"" if rel == "content" else rel + "/"}{self.name.text().strip()}/   Links to its old address go on working.')


class ContentPanel(ListEditor):
    def __init__(self, host, window, type_id: str):
        self.ops = Ops(host.root.name, host)
        self.type: ContentType = self.ops.types[type_id]  # the panel's, and what New makes
        self.shown: ContentType = self.type  # the open page's
        self.content_dir = host.site_dir / 'content'
        self.TITLE = self.type.plural if self.type.section else 'Pages'
        self.SUBTITLE = '' if self.type.section else 'Everything on the site, in its folders. Drag to move; right-click for more.'
        self.NEW_LABEL = f'New {self.type.label.lower()}'
        self.EMPTY = 'Nothing here yet.'
        self.inputs: dict[str, QWidget] = {}
        self.nodes: dict[str, files.Node] = {}
        super().__init__(host, window)

    def header_buttons(self) -> list:
        return [button('New folder', 'folder', on_click=self.new_folder)]

    # ── the tree ─────────────────────────────────────────────────────────────────────────

    def rows(self) -> list[Row]:
        self.ops.reload()
        self.nodes = {}
        out: list[Row] = []
        glyphs = {t.section: t.glyph for t in self.ops.types.values() if t.section}

        def add(nodes: list, above: str) -> None:
            for n in nodes:
                key = str(n.path)
                self.nodes[key] = n
                kind = 'home' if n.home else 'folder' if n.folder else 'list' if n.path.name == files.INDEX else glyphs.get(n.item.section, 'file-text')
                out.append(Row(
                    key, self.title_of(n.item) if n.item.order is not None else n.title, note=self.note(n), glyph=kind, parent=above, item=n, folder=n.folder,
                    dim=not n.folder and n.item.state in ('draft', 'expired'),
                    moves=not files.fixed(self.ops, n.thing), tip=files.label_of(self.ops, n.thing),
                ))
                add(n.children, key)

        try:
            add(files.tree(self.ops, self.type.section), '')
        except (OpError, ValueError) as exc:
            self.EMPTY = str(exc)
            return []
        return out

    def note(self, n) -> str:
        i = n.item
        if n.folder:
            return str(sum(not c.folder for x in n.children for c in x.walk()) or '')
        state = {'waiting': 'waiting', 'expired': 'taken down'}.get(i.state, i.state)
        when = i.publish.astimezone(self.ops.tz) if i.publish else None
        if i.state == 'scheduled':
            return f'{when.day} {when:%b %H:%M}'
        return state if i.state != 'live' else f'{when.day} {when:%b %Y}' if when and i.section in {t.section for t in self.ops.types.values() if t.section} else ''

    def key_of(self, n) -> str:
        return str(n.path)

    def title_of(self, n) -> str:
        it = getattr(n, 'item', n)
        return f'{it.order}. {it.title}' if it.order is not None else getattr(n, 'title', it.title)

    def searched(self, n) -> str:
        return f'{n.title} {n.thing.name} {n.item.page.body}'

    def here(self) -> Path:
        """The folder new things go in: the one picked, or the one the picked page is in."""
        n = self.nodes.get(self.tree.key(self.tree.currentItem()))
        base = self.content_dir / self.type.section if self.type.section else self.content_dir
        if n is None or n.home:
            return base
        return n.path if n.folder else n.thing.parent

    def menu_for(self, key: str) -> list:
        n = self.nodes.get(key)
        fixed = n is not None and bool(files.fixed(self.ops, n.thing))
        out = [(self.NEW_LABEL + ('…' if n is None else ' here…'), 'plus', self.new), ('New folder here…' if n else 'New folder…', 'folder', self.new_folder)]
        if n is None:
            return out
        out += [None, ('Move or rename…', 'move', self.rename, fixed)]
        if not n.folder and n.path.name != files.INDEX and not n.home:
            out.append(('Make a copy', 'copy', self.copy))
        return [
            *out, None, ('View on site', 'external-link', self.view), ('Show the file', 'folder-open', self.show_file), None,
            ('Delete…', 'trash', self.delete, n.home or fixed and n.folder),
        ]

    def can_drop(self, what: str, where: str) -> bool:
        n = self.nodes.get(what)
        if n is None or files.fixed(self.ops, n.thing):
            return False
        to = self.drop_folder(where)
        return to != n.thing.parent and to != n.thing and n.thing not in to.parents

    def drop_folder(self, where: str) -> Path:
        n = self.nodes.get(where)
        if n is None or n.home:
            return self.content_dir / self.type.section if self.type.section else self.content_dir
        return n.path if n.folder else n.thing.parent

    def drop(self, what: str, where: str) -> None:
        self.put(what, lambda path: files.move(self.ops, path, self.drop_folder(where)))

    def rename(self) -> None:
        n = self.nodes.get(self.tree.key(self.tree.currentItem()))
        if n is None:
            return
        if why := files.fixed(self.ops, n.thing):
            warn(self, 'It stays where it is', why)
            return
        dlg = MoveDialog(self, self.ops, n.path, n.title)
        if not dlg.exec():
            return

        def go(path: Path) -> Path:
            thing = path.parent if path.name == 'index.md' else path
            if dlg.name.text().strip() != (thing.name if thing.is_dir() else thing.stem):
                path = files.rename(self.ops, path, dlg.name.text())
            return files.move(self.ops, path, dlg.folder())

        self.put(str(n.path), go)

    def put(self, key: str, fn) -> None:
        """Moves something, and goes on showing it."""
        if self.dirty and not self.leave():
            return
        n = self.nodes[key]
        try:
            now = fn(n.path)
        except (OpError, OSError) as exc:
            warn(self, 'Not moved', str(exc))
            self.reload()
            return
        self.show_path(now)

    def show_path(self, path: Path) -> None:
        self.current, self.dirty = None, False
        self.search.clear()
        self.reload()
        if not self.tree.select(str(path)):
            self.reload()

    def new_folder(self) -> None:
        above = self.here()
        where = files.label_of(self.ops, above)
        title = ask_text(self, 'New folder', 'Its title' + ('' if where == 'content' else f', inside {where}'), 'Garden')
        if not title or (self.dirty and not self.leave()):
            return
        try:
            path = files.new_folder(self.ops, above, title)
        except (OpError, OSError) as exc:
            warn(self, 'Not made', str(exc))
            return
        self.show_path(path)

    def copy(self) -> None:
        if self.current is not None and (not self.dirty or self.leave()):
            self.show_path(files.copy(self.ops, self.current.path))

    def show_file(self) -> None:
        n = self.current
        if n is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(n.path if n.folder else n.path.parent)))

    # ── the form ─────────────────────────────────────────────────────────────────────────

    def build_form(self, lay) -> None:
        self.title = QLineEdit()
        self.title.setPlaceholderText('Title')
        self.title.setStyleSheet('font-size: 15pt; font-weight: 600; padding: 8px;')
        lay.addWidget(self.title)
        self.when = QComboBox()
        self.at = QDateTimeEdit()
        self.at.setCalendarPopup(True)
        self.at.setDisplayFormat('d MMM yyyy  HH:mm')
        self.when.currentIndexChanged.connect(lambda _: self.at.setEnabled(self.when.currentData() == 'live'))
        self.place = button('', 'folder', 'link', on_click=self.rename)
        self.when_row = QWidget()
        self.when_row.setLayout(hbox(self.when, self.at, None, self.place))
        lay.addWidget(self.when_row)
        self.extra = QWidget()
        self.extra_lay = QVBoxLayout(self.extra)
        self.extra_lay.setContentsMargins(0, 0, 0, 0)
        self.extra_lay.setSpacing(10)
        lay.addWidget(self.extra)
        self.description = QLineEdit()
        self.description.setPlaceholderText('One sentence for search engines and shared links')
        lay.addWidget(Field('Description', self.description))
        self.filed = QWidget()
        filed = QVBoxLayout(self.filed)
        filed.setContentsMargins(0, 0, 0, 0)
        filed.setSpacing(8)
        self.labels: dict[str, ChipEditor] = {}
        for x in offered(self.ops):
            self.labels[x.plural] = ChipEditor(placeholder=f'Add a {x.singular}…')
            self.labels[x.plural].setToolTip('Type a new one, or Projects/Garden for one inside another' if x.nests else 'Type a new one to add it')
            filed.addWidget(Field(x.plural.capitalize(), self.labels[x.plural]))
        lay.addWidget(self.filed)
        self.body = MarkdownEditor(self.host.site_dir / 'static', self.type.section)
        self.body.setMinimumHeight(300)
        lay.addWidget(self.body, 1)
        self.watch(self.title, self.when, self.at, self.description, self.body, *self.labels.values())
        self.build_fields(self.type)

    @property
    def queued(self) -> bool:
        return bool(self.ops.site.sections.get(self.shown.section, {}).get('cadence'))

    def build_fields(self, kind: ContentType) -> None:
        """The fields of a content type."""
        self.shown = kind
        empty(self.extra_lay)
        self.inputs = {}
        short: list[Field] = []
        for f in (f for f in kind.fields if f.key != 'description'):
            w = self._input(f)
            self.inputs[f.key] = w
            named = Field((f.label or f.key.replace('_', ' ').capitalize()) + (' *' if f.required else ''), w)
            if isinstance(w, (QLineEdit, QComboBox)):
                short.append(named)
                continue
            self._row(self.extra_lay, short)
            self.extra_lay.addWidget(named)
        self._row(self.extra_lay, short)
        self.when.blockSignals(True)
        self.when.clear()
        for key, text in WHEN:
            if key != 'waiting' or self.queued:
                self.when.addItem(text, key)
        self.when.blockSignals(False)
        self.at.setVisible(bool(kind.section))
        self.body.image_subfolder = kind.section
        self.watch(*self.inputs.values())

    @staticmethod
    def _row(lay, short: list) -> None:
        for n in range(0, len(short), 3):
            lay.addLayout(hbox(*short[n : n + 3]))
        short.clear()

    def _input(self, f) -> QWidget:
        if f.choices:
            w = QComboBox()
            w.addItems(['', *(str(c) for c in f.choices)])
            return w
        if f.kind == 'list':
            return ChipEditor(self._used(f.key), f'Add {(f.label or f.key).lower()}…')
        if f.kind == 'flag':
            return QCheckBox('Yes')
        if f.kind == 'media':
            return MediaList(self._add_files)
        if f.kind == 'picture':
            return PictureField(lambda file: self.ops.bring_picture(self.current.path, file))
        if f.key in ('transcript', 'summary', 'notes'):
            from .widgets import LongText

            return LongText(90)
        w = QLineEdit()
        if f.kind == 'date':
            w.setPlaceholderText('2027-01-31')
        return w

    def _used(self, key: str) -> list[str]:
        """The values other pages of this kind have, most used first."""
        counts: dict[str, int] = {}
        try:
            for i in self.ops.items(self.shown.section):
                for v in i.page.params.get(key) or []:
                    counts[str(v)] = counts.get(str(v), 0) + 1
        except (OpError, TypeError, ValueError):
            return []
        return sorted(counts, key=lambda v: (-counts[v], v))[:10]

    def _add_files(self, paths: list[str]) -> list[str]:
        """Copies files beside the page; the list itself is written on Save."""
        before = DocFile.read(self.current.path)
        names = self.ops.add_media(self.current.path, paths)
        before.write()
        return names

    def load_form(self, n) -> None:
        it = n.item
        kind = self.ops.type_of(it.page) or self.ops.types['page']
        if kind.id != self.shown.id or not self.when.count():
            self.build_fields(kind)
        d = DocFile.read(it.path) if n.written else DocFile(it.path)
        self.doc = d
        index = it.path.name == files.INDEX
        self.title.setText(str(d.data.get('title') or ''))
        self.title.setPlaceholderText('Title' if n.written else f'{n.title} (it has no page of its own; Save gives it one)')
        self.description.setText(str(d.data.get('description') or ''))
        state = 'draft' if it.page.draft else 'waiting' if it.state == 'waiting' else 'live'
        self.when.setCurrentIndex(max(0, self.when.findData(state)))
        when = (it.publish or self.ops.now()).astimezone(self.ops.tz)
        self.at.setDateTime(QDateTime(when.year, when.month, when.day, when.hour, when.minute, 0))
        self.at.setEnabled(state == 'live')
        self.was_at = self.at.dateTime()
        self.when.setVisible(not index)
        self.at.setVisible(not index and bool(kind.section))
        self.when_row.setVisible(not n.home)
        self.extra.setVisible(not index)
        self.filed.setVisible(not index)
        where = files.label_of(self.ops, n.thing)
        why = files.fixed(self.ops, n.thing)
        self.place.setText(where)
        self.place.setEnabled(not why)
        self.place.setToolTip(why or 'Move or rename…')
        for x in offered(self.ops):
            chips = self.labels.get(x.plural)
            if chips is not None:
                known = x.all()
                chips.offer([k.name for k in sorted(known, key=lambda k: (-k.total, k.name.lower()))[:12]], [k.name for k in known])
                have = {x.key(k.name): k.name for k in known}
                chips.set_values([have.get(x.key(v), v) for v in x.values(d.data)[1]])
        for f in self.shown.fields:
            w = self.inputs.get(f.key)
            value = d.data.get(f.key)
            if w is None:
                continue
            if isinstance(w, ChipEditor):
                w.set_values([str(v) for v in value] if isinstance(value, list) else [str(value)] if value else [])
            elif isinstance(w, MediaList):
                w.setEnabled(it.path.stem == 'index')
                w.set_value(value)
            elif isinstance(w, QCheckBox):
                w.setChecked(str(value).lower() in ('true', 'yes', '1'))
            elif isinstance(w, QComboBox):
                w.setCurrentText(str(value or ''))
            else:
                w.setText('' if value is None else str(value))
        self.body.set_text(d.body)
        self.delete_btn.setEnabled(not n.home and not (why and n.folder))

    def save_form(self, n) -> None:
        it = n.item
        index = it.path.name == files.INDEX
        values = {}
        for f in self.shown.fields if not index else []:
            w = self.inputs.get(f.key)
            if w is None:
                continue
            if isinstance(w, ChipEditor):
                values[f.key] = w.values()
            elif isinstance(w, MediaList):
                value = w.value()
                was = self.doc.data.get(f.key)
                values[f.key] = value if isinstance(was, (list, type(None))) else (value[0]['src'] if value else '')
            elif isinstance(w, QCheckBox):
                values[f.key] = w.isChecked()
            else:
                text = (w.currentText() if isinstance(w, QComboBox) else w.text()).strip()
                try:
                    values[f.key] = convert(f, text) if text else ''
                except ValueError:
                    raise ValueError(f'{f.label or f.key}: {text!r} is not a {"number" if f.kind in ("number", "sequence") else f.kind}') from None
        d = self.doc
        d.data['title'] = self.title.text().strip() or d.data.get('title') or ('' if n.home else n.title)
        for key, value in values.items():
            if value == '' and isinstance(self.inputs.get(key), PictureField):
                d.data.pop(key, None)
                continue
            if value not in ('', [], None) or key in d.data:
                if value is False and key not in d.data:
                    continue
                d.data[key] = value
        d.set('description', self.description.text().strip())
        for x in offered(self.ops) if not index else []:
            chips = self.labels.get(x.plural)
            key, had = x.values(d.data)
            if chips is not None and {x.key(v) for v in had} != {x.key(v) for v in chips.values()}:
                want = [x.check(v) for v in chips.values()]
                single = isinstance(d.data.get(key), str) and len(want) == 1
                d.set(key, want[0] if single else [*(v for v in had if x.key(v) in {x.key(w) for w in want}), *(w for w in want if x.key(w) not in {x.key(v) for v in had})])
        if not index:
            state = self.when.currentData()
            d.data.pop('draft', None)
            if state == 'draft':
                d.data['draft'] = True
            elif state == 'waiting':
                for key in ('publish', 'publishDate', 'publishdate', 'date'):
                    d.data.pop(key, None)
            elif self.shown.section and (self.at.dateTime() != self.was_at or it.publish is None):
                q = self.at.dateTime().toPython()
                key = 'date' if 'publish' not in d.data and 'date' in d.data else 'publish'
                d.data[key] = schedule.stamp(q) if key == 'publish' else self._date(d.data['date'], q)
        d.body = self.body.text()
        d.write()
        if not index and self.when.currentData() == 'live' and self.shown.section:
            self.ops.fill_dates(d.path, self.at.dateTime().toPython())

    @staticmethod
    def _date(was, now: dt.datetime):
        return now.date() if isinstance(was, dt.date) and not isinstance(was, dt.datetime) and now.time() == dt.time(0, 0) else schedule.stamp(now)

    def create(self):
        folder = self.here()
        rel = '' if folder == self.content_dir else files.label_of(self.ops, folder)
        kind = next((t for t in self.ops.types.values() if t.section and rel.split('/')[0] == t.section), self.type)
        title = ask_text(self, f'New {kind.label.lower()}', 'Title' + (f', in {rel}' if rel and rel != kind.section else ''), '')
        if not title:
            return None
        waits = bool(self.ops.site.sections.get(kind.section, {}).get('cadence'))
        path = self.ops.new(kind.id, title, draft=not waits, folder=rel)
        self.search.clear()
        self.rows()
        return self.nodes[str(path)]

    def delete(self) -> None:
        n = self.current
        if n is None or n.home:
            return
        if n.folder and (why := files.fixed(self.ops, n.thing)):
            warn(self, 'It stays', why)
            return
        text = f'Delete “{n.title}”?'
        if n.folder:
            inside = files.inside(n.path)
            if inside:
                text = f'Delete “{n.title}” and the {len(inside)} page(s) in it? ' + ', '.join(str(p.relative_to(n.path)) for p in inside[:6]) + ('…' if len(inside) > 6 else '')
        elif n.path.name == 'index.md':
            beside = [p.name for p in n.path.parent.iterdir() if p.name != 'index.md']
            if beside:
                text += f' The files with it go too: {", ".join(beside[:6])}{"…" if len(beside) > 6 else ""}.'
        if confirm(self, 'Delete', text + '\nIt goes to the wastebasket if this computer has one.'):
            files.remove(self.ops, n.path, discard)
            self.current, self.dirty = None, False
            self.form.setEnabled(False)
            self.reload()

    def extra_buttons(self) -> list:
        return [button('View on site', 'external-link', on_click=self.view)]

    def view(self) -> None:
        if self.current is not None:
            self.window.preview(self.current.item.page.path)


__all__ = ['ContentPanel', 'MediaList', 'MoveDialog']
