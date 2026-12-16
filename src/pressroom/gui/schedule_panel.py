"""What goes live when, and giving times to what is waiting."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from ..admin.ops import OpError, Ops
from ..schedule import ScheduleError, human, stamp
from .widgets import Header, ask_text, button, confirm, hbox, label, warn

NAMES = {'live': 'Published', 'scheduled': 'Scheduled', 'waiting': 'Waiting for a time', 'draft': 'Draft', 'expired': 'Taken down'}
ORDER = ('scheduled', 'waiting', 'draft', 'live', 'expired')


class SchedulePanel(QWidget):
    def __init__(self, host, window):
        super().__init__()
        self.host, self.window = host, window
        self.ops = Ops(host.root.name, host)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        self.fill_btn = button('Fill the queue', 'calendar', 'primary', 'Gives each waiting page the next free time', on_click=self.queue)
        self.head = Header('Schedule', 'Publish once; scheduled pages follow by themselves when the site is on your own server.', self.fill_btn)
        outer.addWidget(self.head)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['', 'Goes live', 'In', 'Title'])
        head = self.table.horizontalHeader()
        for c in range(3):
            head.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        head.setSectionResizeMode(3, QHeaderView.Stretch)
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.cellDoubleClicked.connect(lambda *_: self.open())
        self.table.itemSelectionChanged.connect(self.picked)
        outer.addWidget(self.table, 1)
        self.when_btn = button('Set a time…', 'clock', on_click=self.set_time)
        self.hold_btn = button('Hold back', 'pause', on_click=self.hold)
        self.open_btn = button('Open', 'edit', on_click=self.open)
        self.zone = label('', 'hint')
        outer.addLayout(hbox(self.when_btn, self.hold_btn, self.open_btn, None, self.zone))
        self.refresh()

    def refresh(self) -> None:
        try:
            self.ops.reload()
            rows = [i for i in self.ops.items() if i.section or i.state != 'live']
        except (OpError, ScheduleError) as exc:
            warn(self, 'The schedule cannot be read', str(exc))
            rows = []
        rows.sort(key=lambda i: (ORDER.index(i.state), -(i.publish.timestamp()) if i.publish and i.state in ('live', 'expired') else i.publish.timestamp() if i.publish else 0, i.order or 0))
        self.rows = rows
        self.table.setRowCount(len(rows))
        for r, i in enumerate(rows):
            number = f'{i.order}. ' if i.order is not None else ''
            for c, text in enumerate((NAMES[i.state], human(i.publish, self.ops.tz), i.section, number + i.title)):
                cell = QTableWidgetItem(text)
                if i.state in ('draft', 'expired', 'live'):
                    cell.setForeground(Qt.darkGray)
                self.table.setItem(r, c, cell)
        self.fill_btn.setVisible(any(i.state == 'waiting' for i in rows))
        self.zone.setText(f'Times are in {self.ops.site.timezone or "this computer’s time zone"}')
        if rows:
            self.table.selectRow(0)
        self.picked()

    def item(self):
        r = self.table.currentRow()
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def picked(self) -> None:
        i = self.item()
        for b in (self.when_btn, self.hold_btn, self.open_btn):
            b.setEnabled(i is not None)
        self.hold_btn.setText('Release' if i and i.page.draft else 'Hold back')

    def set_time(self) -> None:
        i = self.item()
        if not i:
            return
        start = stamp((i.publish or self.ops.now()).astimezone(self.ops.tz))
        text = ask_text(self, i.title, 'Goes live at (or: now)', '2027-01-07 09:00', value=start)
        if text:
            try:
                self.ops.schedule(i, self.ops.parse_when(text))
            except (OpError, OSError) as exc:
                warn(self, 'Not set', str(exc))
            self.refresh()

    def hold(self) -> None:
        i = self.item()
        if i:
            self.ops.hold(i, not i.page.draft)
            self.refresh()

    def queue(self) -> None:
        try:
            plan = self.ops.queue_plan()
        except OpError as exc:
            warn(self, 'No times to give', str(exc))
            return
        if plan and confirm(self, 'Fill the queue', '\n'.join(f'{human(w, self.ops.tz)}   {i.title}' for i, w in plan), 'Set these times'):
            for i, when in plan:
                self.ops.schedule(i, when)
            self.refresh()

    def open(self) -> None:
        i = self.item()
        if i:
            panel = i.section if i.section in self.window.panels else 'pages'
            self.window.go(panel, f'open:{i.path}')
