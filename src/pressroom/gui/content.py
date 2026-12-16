"""Pages, and each kind of content the site has: the form is drawn from the type's fields."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QHeaderView, QLineEdit, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from .. import schedule
from ..admin.ops import IMAGE, VIDEO, Item, OpError, Ops
from ..admin.types import ContentType, convert
from ..docfile import DocFile
from .records import ListEditor
from .widgets import ChipEditor, Field, MarkdownEditor, ask_text, button, confirm, hbox, label, warn

STATES = {'draft': 'draft', 'waiting': 'waiting for a time', 'scheduled': 'scheduled', 'expired': 'taken down'}
WHEN = (('live', 'Published'), ('waiting', 'Waiting for the next free time'), ('draft', 'Draft, not published'))


class MediaList(QWidget):
    """Pictures, films and links to videos, in order, with what each shows."""

    changed = Signal()

    def __init__(self, add_files):
        super().__init__()
        self.add_files = add_files
        self.entries: list[dict] = []
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['File or address', 'What it shows (alt text)', 'Poster'])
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


class ContentPanel(ListEditor):
    def __init__(self, host, window, type_id: str):
        self.ops = Ops(host.root.name, host)
        self.type: ContentType = self.ops.types[type_id]
        self.content_dir = host.site_dir / 'content'
        self.queued = bool(self.ops.site.sections.get(self.type.section, {}).get('cadence'))
        self.TITLE = self.type.plural if self.type.section else 'Pages'
        self.SUBTITLE = '' if self.type.section else 'Home, about, contact and anything else.'
        self.NEW_LABEL = f'New {self.type.label.lower()}'
        self.EMPTY = 'Nothing here yet.'
        self.inputs: dict[str, QWidget] = {}
        super().__init__(host, window)

    # ── the list ─────────────────────────────────────────────────────────────────────────

    def items(self) -> list:
        self.ops.reload()
        out: list = []
        typed = {t.section for t in self.ops.types.values() if t.section}
        try:
            for i in self.ops.items():
                if i.section == self.type.section if self.type.section else i.section not in typed:
                    out.append(i)
        except (OpError, ValueError) as exc:
            self.EMPTY = str(exc)
            return []
        floor = dt.datetime.min.replace(tzinfo=dt.timezone.utc)
        if self.type.section:
            number = self.type.sequence
            out.sort(key=lambda i: (i.state != 'waiting', i.order if number and isinstance(i.order, (int, float)) else 0, i.publish or floor), reverse=True)
        else:
            out.sort(key=lambda i: i.title.lower())
        return out + self.indexes() if self.type.section else self.indexes() + out

    def indexes(self) -> list:
        """The front page and the pages that head a folder."""
        from ..content import load_content

        folder = self.type.section
        found = [p for p in load_content(self.content_dir)[0] if p.source and p.source.name == '_index.md']
        typed = {t.section for t in self.ops.types.values() if t.section}
        kept = [p for p in found if (p.section == folder and p.kind != 'home' if folder else p.kind == 'home' or p.section not in typed)]
        out = []
        for p in sorted(kept, key=lambda p: (p.kind != 'home', p.path)):
            title = 'Front page' if p.kind == 'home' else f'{p.title or p.path}: top of the list' if folder else f'{p.title or p.path} (folder)'
            out.append(Item(p, '_index', p.section, title, 'draft' if p.draft else 'live', None))
        return out

    def key_of(self, it) -> str:
        return str(it.path)

    def title_of(self, it) -> str:
        head = f'{it.order}. {it.title}' if it.order is not None else it.title
        if not self.type.section or it.slug == '_index':
            return head + (' · draft' if it.state == 'draft' else '')
        when = f'{it.publish.astimezone(self.ops.tz):%d %b %Y %H:%M}' if it.publish else ''
        return f'{head}\n' + ' · '.join(x for x in (STATES.get(it.state, ''), when) if x)

    def searched(self, it) -> str:
        return f'{it.title} {it.page.body}' if hasattr(it.page, 'body') else it.title

    def dim(self, it) -> bool:
        return it.state in ('draft', 'expired')

    # ── the form ─────────────────────────────────────────────────────────────────────────

    def build_form(self, lay) -> None:
        self.title = QLineEdit()
        self.title.setPlaceholderText('Title')
        self.title.setStyleSheet('font-size: 15pt; font-weight: 600; padding: 8px;')
        lay.addWidget(self.title)
        self.when = QComboBox()
        for key, text in WHEN:
            if key != 'waiting' or self.queued:
                self.when.addItem(text, key)
        self.at = QDateTimeEdit()
        self.at.setCalendarPopup(True)
        self.at.setDisplayFormat('d MMM yyyy  HH:mm')
        self.when.currentIndexChanged.connect(lambda _: self.at.setEnabled(self.when.currentData() == 'live'))
        self.place = label('', 'hint')
        self.place.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.place.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.when_row = QWidget()
        row = hbox(self.when, self.at)
        row.addWidget(self.place, 1)
        self.when_row.setLayout(row)
        lay.addWidget(self.when_row)
        self.at.setVisible(bool(self.type.section))
        self.extra = QWidget()
        el = QVBoxLayout(self.extra)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(10)
        fields = [f for f in self.type.fields if f.key != 'description']
        short: list[Field] = []
        for f in fields:
            w = self._input(f)
            self.inputs[f.key] = w
            named = Field((f.label or f.key.replace('_', ' ').capitalize()) + (' *' if f.required else ''), w)
            if isinstance(w, (QLineEdit, QComboBox)):
                short.append(named)
                continue
            self._row(el, short)
            el.addWidget(named)
        self._row(el, short)
        lay.addWidget(self.extra)
        self.description = QLineEdit()
        self.description.setPlaceholderText('One sentence for search engines and shared links')
        lay.addWidget(Field('Description', self.description))
        self.body = MarkdownEditor(self.host.site_dir / 'static', self.type.section)
        self.body.setMinimumHeight(300)
        lay.addWidget(self.body, 1)
        self.watch(self.title, self.when, self.at, self.description, self.body, *self.inputs.values())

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
            for i in self.ops.items(self.type.section):
                for v in i.page.params.get(key) or []:
                    counts[str(v)] = counts.get(str(v), 0) + 1
        except (OpError, TypeError, ValueError):
            return []
        return sorted(counts, key=lambda v: (-counts[v], v))[:10]

    def _add_files(self, files: list[str]) -> list[str]:
        """Copies files beside the page; the list itself is written on Save."""
        before = DocFile.read(self.current.path)
        names = self.ops.add_media(self.current.path, files)
        before.write()
        return names

    def load_form(self, it) -> None:
        d = DocFile.read(it.path)
        self.doc = d
        index = it.path.name == '_index.md'
        self.title.setText(str(d.data.get('title') or ''))
        self.description.setText(str(d.data.get('description') or ''))
        state = 'draft' if it.page.draft else 'waiting' if it.state == 'waiting' else 'live'
        self.when.setCurrentIndex(max(0, self.when.findData(state)))
        when = (it.publish or self.ops.now()).astimezone(self.ops.tz)
        self.at.setDateTime(QDateTime(when.year, when.month, when.day, when.hour, when.minute, 0))
        self.at.setEnabled(state == 'live')
        self.was_at = self.at.dateTime()
        self.when_row.setVisible(not index)
        self.extra.setVisible(not index)
        self.place.setText((it.path.parent if it.path.stem == 'index' else it.path).relative_to(self.content_dir).as_posix())
        self.place.setToolTip(str(it.path))
        for f in self.type.fields:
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
        self.delete_btn.setEnabled(not index)

    def save_form(self, it) -> None:
        index = it.path.name == '_index.md'
        values = {}
        for f in self.type.fields if not index else []:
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
        d.data['title'] = self.title.text().strip() or d.data.get('title', '')
        for key, value in values.items():
            if value not in ('', [], None) or key in d.data:
                if value is False and key not in d.data:
                    continue
                d.data[key] = value
        d.set('description', self.description.text().strip())
        if not index:
            state = self.when.currentData()
            d.data.pop('draft', None)
            if state == 'draft':
                d.data['draft'] = True
            elif state == 'waiting':
                for key in ('publish', 'publishDate', 'publishdate', 'date'):
                    d.data.pop(key, None)
            elif self.type.section and (self.at.dateTime() != self.was_at or it.publish is None):
                q = self.at.dateTime().toPython()
                key = 'date' if 'publish' not in d.data and 'date' in d.data else 'publish'
                d.data[key] = schedule.stamp(q) if key == 'publish' else self._date(d.data['date'], q)
        d.body = self.body.text()
        d.write()
        if not index and self.when.currentData() == 'live' and self.type.section:
            self.ops.fill_dates(d.path, self.at.dateTime().toPython())

    @staticmethod
    def _date(was, now: dt.datetime):
        return now.date() if isinstance(was, dt.date) and not isinstance(was, dt.datetime) and now.time() == dt.time(0, 0) else schedule.stamp(now)

    def create(self):
        title = ask_text(self, self.NEW_LABEL, 'Title', '')
        if not title:
            return None
        path = self.ops.new(self.type.id, title, draft=not self.queued)
        self.ops.reload()
        return next(i for i in self.ops.items() if i.path == path)

    def remove(self, it) -> None:
        import shutil

        if it.path.stem == 'index':
            shutil.rmtree(it.path.parent)
        else:
            it.path.unlink()

    def delete(self) -> None:
        it = self.current
        if it is not None and it.path.stem == 'index':
            files = [p.name for p in it.path.parent.iterdir() if p.name != 'index.md']
            if files and not confirm(self, 'Delete', f'Its folder goes with it: {", ".join(files[:6])}{"…" if len(files) > 6 else ""}.'):
                return
        super().delete()

    def extra_buttons(self) -> list:
        return [button('View on site', 'external-link', on_click=self.view)]

    def view(self) -> None:
        if self.current is not None:
            self.window.preview(self.current.page.path)


__all__ = ['ContentPanel', 'MediaList']
