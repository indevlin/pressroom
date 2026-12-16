"""Import from Cutaway: pick a project or a scene, then which scenes, and where their films are."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QDialog, QFileDialog, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout

from .. import cutaway, embeds
from ..admin.ops import OpError, Ops
from .widgets import Field, button, hbox, label, warn


class CutawayDialog(QDialog):
    def __init__(self, host, window, found: cutaway.Found, folder: Path):
        super().__init__(window)
        self.ops = Ops(host.root.name, host)
        self.found = found
        self.known: dict[int, str] = {}
        self.importer = cutaway.Importer(self.ops)
        self.setWindowTitle('Import from Cutaway')
        self.resize(860, 560)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        name = (found.project.get('project') or {}).get('name') or folder.name
        lay.addWidget(label(str(name), 'section'))
        lay.addWidget(label(f'Each scene becomes a page of the kind “{self.importer.type.label}”. Importing it again updates that page and keeps what you wrote in it.', 'hint', wrap=True))
        self.table = QTableWidget(len(found.scenes), 4)
        self.table.setHorizontalHeaderLabels(['Scene', 'Title', 'Here already', 'Address of its film'])
        head = self.table.horizontalHeader()
        for c, mode in enumerate((QHeaderView.ResizeToContents, QHeaderView.ResizeToContents, QHeaderView.ResizeToContents, QHeaderView.Stretch)):
            head.setSectionResizeMode(c, mode)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for r, s in enumerate(found.scenes):
            there = self.importer.page_for(s)
            pick = QTableWidgetItem(s.id)
            pick.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            pick.setCheckState(Qt.Checked)
            self.table.setItem(r, 0, pick)
            for c, text in ((1, s.title), (2, there.title if there else 'no')):
                cell = QTableWidgetItem(text)
                cell.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, c, cell)
            known = self.importer.addresses(s, '', [])
            self.known[r] = known[0] if known else ''
            self.table.setItem(r, 3, QTableWidgetItem(self.known[r]))
        lay.addWidget(self.table, 1)
        listed = next((x.get('url', '') for x in found.project.get('channels') or [] if x.get('service') == 'youtube'), '')
        self.channel = QLineEdit(listed or str(self.importer.settings.get('channel') or ''))
        self.channel.setPlaceholderText('https://www.youtube.com/@… or a playlist')
        lay.addWidget(Field('YouTube channel or playlist', self.channel, 'Films with no address above are looked up here by their titles. Empty: not looked up.'))
        self.film = QCheckBox('Put the film itself in the site when it has no address')
        self.fresh = QCheckBox('Replace the title, description and transcript with what Cutaway has now')
        self.cast = QCheckBox('Add pages for people in the cast who have none')
        self.cast.setChecked(True)
        self.cast.setVisible(bool(found.project.get('cast')))
        for box in (self.film, self.fresh, self.cast):
            lay.addWidget(box)
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Import', 'download', 'primary', on_click=self.accept_checked)))

    def accept_checked(self) -> None:
        for r in range(self.table.rowCount()):
            url = self.table.item(r, 3).text().strip()
            if url and not embeds.find(url):
                warn(self, 'Not a video', f'{self.found.scenes[r].title}: {url} is not a video the site can show.')
                return
        self.accept()

    def work(self, say) -> int:
        channel = self.channel.text().strip()
        if not channel:
            self.importer.settings = {**self.importer.settings, 'channel': ''}
        made = 0
        if self.cast.isChecked() and self.found.project:
            for path in self.importer.cast(self.found):
                say(f'cast: {path.parent.name if path.stem == "index" else path.stem}')
        for scene, url, on in self.chosen:
            if not on:
                continue
            b = self.importer.bring(scene, channel, url, self.film.isChecked(), self.fresh.isChecked())
            say(f'{"new" if b.new else "updated"}: {scene.title}')
            for n in b.notes:
                say(f'    {n}')
            made += 1
        return made

    def choose(self) -> None:
        """Reads the table, so the job does not touch it. An address that was there already is the scene's own."""
        self.chosen = []
        for r, scene in enumerate(self.found.scenes):
            url = self.table.item(r, 3).text().strip()
            self.chosen.append((scene, url if url != self.known[r] else '', self.table.item(r, 0).checkState() == Qt.Checked))


def bring(host, window, folder: str = '') -> None:
    if not folder:
        folder = QFileDialog.getExistingDirectory(window, 'A Cutaway project, or one of its scenes', str(Path.home()))
    if not folder:
        return
    try:
        found = cutaway.read(Path(folder))
        if not found.scenes:
            raise cutaway.CutawayError('That project has no finished scenes. Render one, or run: cutaway export')
        dlg = CutawayDialog(host, window, found, Path(folder))
    except (cutaway.CutawayError, OpError, OSError) as exc:
        warn(window, 'Nothing to import', str(exc))
        return
    if not dlg.exec():
        return
    dlg.choose()
    window.job('Import from Cutaway', lambda say, ask: dlg.work(say), lambda _: window.refresh())
