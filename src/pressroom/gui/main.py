"""Pressroom's window."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from .. import __version__, starter
from ..admin.config import Config, ConfigError
from ..build import BuildError, available_themes, theme_dir, theme_info
from ..identity import NAME
from ..plugin import BUILT_IN, built_in
from ..project import Project, ProjectError
from .shell import Shell
from ..legal import DISCLAIMER
from .style import start
from .widgets import Field, button, card, empty, hbox, label, warn


class NewSite(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('New site')
        self.setMinimumWidth(600)
        self.made: Optional[Project] = None
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        self.title = QLineEdit()
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://www.example.com/')
        self.theme = QComboBox()
        for name in available_themes():
            self.theme.addItem(f'{name.capitalize()}: {theme_info(theme_dir(name)).get("description", "")}', name)
        self.theme.setCurrentIndex(max(0, self.theme.findData('standard')))
        self.folder = QLineEdit(str(Path.home()))
        lay.addWidget(Field('Name', self.title))
        lay.addWidget(Field('Web address', self.url, 'It can be filled in later'))
        lay.addWidget(Field('Theme', self.theme))
        lay.addWidget(Field('Folder', self.folder, 'Made if it is not there'))
        lay.addLayout(hbox(button('Choose a folder…', 'folder-open', on_click=self.choose), None))
        self.parts = {}
        for name in BUILT_IN:
            p = built_in(name)
            self.parts[name] = QCheckBox(f'{p.name}: {p.summary}')
            self.parts[name].setChecked(name == 'brand')
            lay.addWidget(self.parts[name])
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Make it', 'check', 'primary', on_click=self.make)))

    def choose(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, 'Folder for the site', self.folder.text())
        if folder:
            self.folder.setText(folder)

    def make(self) -> None:
        if not self.title.text().strip():
            warn(self, 'A name is needed', 'Give the site a name.')
            return
        root = Path(self.folder.text()).expanduser()
        if root.is_dir() and any(p for p in root.iterdir() if p.name not in ('.git', '.gitignore', 'README.md')):
            root = root / (''.join(c if c.isalnum() else '-' for c in self.title.text().lower()).strip('-') or 'site')
        try:
            self.made = starter.create(
                root, self.title.text().strip(), self.url.text().strip(), self.theme.currentData(), '', [n for n, b in self.parts.items() if b.isChecked()]
            )
        except (ProjectError, BuildError, OSError) as exc:
            warn(self, 'Not made', str(exc))
            return
        self.accept()


class MainWindow(Shell):
    NAME = NAME
    ABOUT = 'Websites, written in Markdown and published on a schedule.\nIndevlin, LLC · indevlin.com'
    VERSION = __version__
    DISCLAIMER = DISCLAIMER

    def __init__(self):
        self.config = Config.load()
        super().__init__()

    def welcome(self) -> QWidget:
        page = QWidget()
        page.setObjectName('page')
        outer = QVBoxLayout(page)
        outer.setContentsMargins(60, 50, 60, 40)
        outer.addWidget(label(NAME, 'title'))
        outer.addSpacing(16)
        row = QHBoxLayout()
        for title, text, glyph, fn in (
            ('New site', 'A folder with a theme, a front page and an About page to start from.', 'plus', self.new_site),
            ('Open a site', 'A folder that has a site/site.toml or a site.toml in it.', 'folder-open', self.open_dialog),
        ):
            box = card()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(20, 16, 20, 18)
            lay.addWidget(label(title, 'section'))
            lay.addWidget(label(text, 'hint', wrap=True))
            lay.addStretch(1)
            lay.addWidget(button(title, glyph, 'primary', on_click=lambda _=False, f=fn: f()), 0, Qt.AlignLeft)
            box.setMinimumHeight(140)
            row.addWidget(box)
        outer.addLayout(row)
        outer.addSpacing(20)
        self.known = QVBoxLayout()
        outer.addLayout(self.known)
        outer.addStretch(1)
        self.list_sites()
        return page

    def list_sites(self) -> None:
        empty(self.known)
        there = {n: f for n, f in self.config.sites.items() if Project.locate(Path(f))}
        if there:
            self.known.addWidget(label('Your sites', 'section'))
        for name, folder in there.items():
            self.known.addWidget(button(f'{name}   {folder}', 'globe', 'link', on_click=lambda _=False, f=folder: self.open_folder(Path(f))), 0, Qt.AlignLeft)

    def file_menu(self) -> list:
        return [('New site…', 'Ctrl+N', self.new_site), ('Open a site…', 'Ctrl+O', self.open_dialog), ('Show its folder', '', self.show_folder)]

    def switch_menu(self, menu) -> None:
        for name, folder in self.config.sites.items():
            if Path(folder) != self.host.root and Project.locate(Path(folder)):
                menu.addAction(name, lambda f=folder: self.open_folder(Path(f)))
        if menu.actions():
            menu.addSeparator()
        menu.addAction('Open a site…', self.open_dialog)
        menu.addAction('New site…', self.new_site)

    def new_site(self) -> None:
        dlg = NewSite(self)
        if dlg.exec() and dlg.made:
            self.open_folder(dlg.made.root)

    def open_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, 'Open a site', str(Path.home()))
        if folder:
            self.open_folder(Path(folder))

    def open_folder(self, folder: Path) -> bool:
        if not self.ready_to_leave():
            return False
        try:
            project = Project.open(folder)
            project.config()
            project.plugins()
        except (ProjectError, OSError, ValueError) as exc:
            warn(self, 'It cannot be opened', str(exc))
            return False
        name = next((n for n, f in self.config.sites.items() if Path(f) == project.root), '')
        if not name:
            name, n = project.root.name, 2
            while name in self.config.sites:
                name, n = f'{project.root.name}-{n}', n + 1
            self.config.add(name, project.root)
        self.config.last = name
        self.config.save()
        self.open_host(project)
        return True


def run(site: str = '') -> int:
    app = start(sys.argv[:1], NAME)
    window = MainWindow()
    try:
        _, project = window.config.open(site)
        window.open_folder(project.root)
    except (ConfigError, ProjectError, OSError, ValueError) as exc:
        if site:
            print(exc, file=sys.stderr)
            return 1
    window.show()
    return app.exec()
