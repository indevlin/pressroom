"""The main window's frame: a sidebar of grouped panels, the preview, publishing and Help.

A host application subclasses Shell and adds its own groups and menus.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from .. import api
from ..deploy import publish, push
from ..preview import Preview
from . import threads
from .style import INK, icon
from .widgets import LogDialog, ask_text, button, confirm, label, scroll, warn

#: Pressroom's groups, in order: api.Panel.group -> heading. 'sell' goes with the first
GROUPS = (('write', 'Content'), ('look', 'Look'), ('publish', 'Publishing'))


class Shell(QMainWindow):
    NAME = ''
    ABOUT = ''  # a line or two under the name and version
    VERSION = ''
    DISCLAIMER = ''
    ORG = 'Indevlin'
    ENV = ''  # $<ENV>_THEME

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.NAME)
        self.resize(1260, 840)
        self.setMinimumSize(980, 640)
        self.host = None
        self.server: Optional[Preview] = None
        self.panels: dict[str, api.Panel] = {}
        self.made: dict[str, QWidget] = {}
        self.buttons: dict[str, QPushButton] = {}
        self.help_window = None
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.start_page = self.welcome()
        self.stack.addWidget(self.start_page)
        self.build_menus()

    # ── for the application to supply ────────────────────────────────────────────────────

    def welcome(self) -> QWidget:
        """Shown when nothing is open."""
        return QWidget()

    def groups(self, host) -> list[tuple[str, list[api.Panel]]]:
        """(heading, panels). An empty heading shows none."""
        offered = api.panels(host)
        return [(title, [p for p in offered if (p.group if p.group != 'sell' else GROUPS[0][0]) == key]) for key, title in GROUPS]

    def file_menu(self) -> list:
        """(text, shortcut, function), or None for a line."""
        return []

    def books(self) -> list:
        return [api.book()]

    def title(self, host) -> str:
        return host.config().title or host.root.name

    def switch_menu(self, menu: QMenu) -> None:
        """Fills the menu under the name at the top of the sidebar."""

    def has_site(self) -> bool:
        return self.host is not None

    # ── menus ────────────────────────────────────────────────────────────────────────────

    def menu(self, title: str, entries: list) -> QMenu:
        menu = QMenu(title, self)
        self.menuBar().addMenu(menu)
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            text, key, fn = entry
            action = QAction(text, self)
            if key:
                action.setShortcut(QKeySequence(key))
            action.triggered.connect(lambda _=False, f=fn: f())
            menu.addAction(action)
        return menu

    def build_menus(self) -> None:
        self.menuBar().clear()
        self.menu('&File', [*self.file_menu(), None, ('Quit', QKeySequence.Quit, self.close)])
        if self.has_site():
            host = self.host
            self.menu('&Website', [(a.title, a.shortcut, lambda a=a: a.run(host, self)) for a in api.actions(host)])
        for title, entries in self.more_menus():
            self.menu(title, entries)
        books = self.books()
        entries = [('Contents', QKeySequence.HelpContents, self.help), ('Search…', 'Ctrl+Shift+H', lambda: self.help(search=True)), None]
        for n, book in enumerate(books):
            entries += [(p.title, '', lambda p=p, n=n: self.help(p.name, n)) for p in book.pages()[1:]] if n == 0 else [(f'{book.title}: contents', '', lambda n=n: self.help('index', n))]
        self.colours_menu()
        self.menu('&Help', [*entries, None, (f'About {self.NAME}', '', self.about)])

    def colours_menu(self) -> None:
        from PySide6.QtGui import QActionGroup

        from . import style

        sub = self.menuBar().addMenu('&View').addMenu('Colours')
        group = QActionGroup(self)
        now = style.chosen(self.ORG, self.NAME, self.ENV or self.NAME.upper())
        for value, text in (('system', 'Same as the desktop'), ('light', 'Light'), ('dark', 'Dark')):
            action = QAction(text, self, checkable=True)
            action.setChecked(value == now)
            action.triggered.connect(lambda _=False, v=value: self.set_colours(v))
            group.addAction(action)
            sub.addAction(action)

    def set_colours(self, choice: str) -> None:
        from . import style

        style.remember(self.ORG, self.NAME, choice)
        if style.resolve(choice) != style.SCHEME:
            QMessageBox.information(self, self.NAME, f'{self.NAME} uses these colours from the next time it opens.')

    def about(self) -> None:
        import html

        text = f'<b>{html.escape(self.NAME)} {html.escape(self.VERSION)}</b><p>{html.escape(self.ABOUT).replace(chr(10), "<br>")}</p><p>MIT License.</p>'
        if self.DISCLAIMER:
            text += f'<p style="font-size:small">{html.escape(self.DISCLAIMER)}</p>'
        QMessageBox.about(self, f'About {self.NAME}', text)

    def more_menus(self) -> list[tuple[str, list]]:
        return []

    def help(self, page: str = '', book: int = 0, search: bool = False) -> None:
        from .help import HelpWindow

        if self.help_window is None:
            self.help_window = HelpWindow(self.books(), self, f'{self.NAME} help')
        if page:
            self.help_window.open(page, book)
        self.help_window.show()
        self.help_window.raise_()
        if search:
            self.help_window.search.setFocus()

    # ── opening ──────────────────────────────────────────────────────────────────────────

    def open_host(self, host, panel: str = '') -> None:
        self.stop_preview()
        self.host = host
        self.setWindowTitle(f'{self.title(host)} — {self.NAME}')
        while self.stack.count() > 1:
            old = self.stack.widget(1)
            self.stack.removeWidget(old)
            old.deleteLater()
        self.panels, self.made, self.buttons = {}, {}, {}
        frame = QWidget()
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.sidebar(host))
        self.pages = QStackedWidget()
        self.pages.setObjectName('page')
        lay.addWidget(self.pages, 1)
        self.stack.addWidget(frame)
        self.stack.setCurrentWidget(frame)
        self.build_menus()
        self.go(panel if panel in self.panels else next(iter(self.panels)))

    def sidebar(self, host) -> QWidget:
        side = QWidget()
        side.setObjectName('sidebar')
        side.setFixedWidth(224)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(1)
        name = QPushButton(f'{self.title(host)}')
        name.setProperty('role', 'nav')
        name.setStyleSheet('font-weight: 600; font-size: 12pt;')
        menu = QMenu(name)
        self.switch_menu(menu)
        if menu.actions():
            name.setMenu(menu)
        lay.addWidget(name)
        nav = QWidget()
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(1)
        group = QButtonGroup(side)
        group.setExclusive(True)
        for heading, panels in self.groups(host):
            if not panels:
                continue
            if heading:
                nl.addWidget(label(heading, 'group'))
            for p in panels:
                self.panels[p.id] = p
                b = QPushButton(p.title)
                b.setProperty('role', 'nav')
                b.setCheckable(True)
                b.setIcon(icon(p.glyph, INK, 18))
                b.setIconSize(QSize(18, 18))
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(p.summary)
                b.clicked.connect(lambda _=False, i=p.id: self.go(i))
                group.addButton(b)
                nl.addWidget(b)
                self.buttons[p.id] = b
        nl.addStretch(1)
        lay.addWidget(scroll(nav), 1)
        if self.has_site():
            lay.addWidget(button('Preview', 'eye', on_click=lambda: self.preview()))
            lay.addSpacing(5)
            lay.addWidget(button('Publish', 'upload', 'primary', on_click=lambda: self.publish()))
        return side

    # ── api.Window ───────────────────────────────────────────────────────────────────────

    def go(self, panel: str, action: str = '') -> None:
        if panel not in self.panels:
            return
        now = self.pages.currentWidget()
        if now is not None and now is not self.made.get(panel) and hasattr(now, 'leave') and not now.leave():
            for key, w in self.made.items():
                if w is now:
                    self.buttons[key].setChecked(True)
            return
        if panel not in self.made:
            try:
                widget = self.panels[panel].factory(self.host, self)
            except (OSError, ValueError, KeyError) as exc:
                widget = label(f'This cannot be shown: {exc}', 'subtitle', wrap=True)
                widget.setMargin(32)
            self.made[panel] = widget
            self.pages.addWidget(widget)
        elif hasattr(self.made[panel], 'refresh'):
            self.made[panel].refresh()
        self.pages.setCurrentWidget(self.made[panel])
        self.buttons[panel].setChecked(True)
        if action and hasattr(self.made[panel], 'do'):
            self.made[panel].do(action)

    def refresh(self, panel: str = '') -> None:
        """Drops panels, so that they are made again from the files. The one on show is made again at once."""
        now = next((k for k, w in self.made.items() if w is self.pages.currentWidget()), '')
        for key in [panel] if panel else list(self.made):
            w = self.made.pop(key, None)
            if w is not None:
                self.pages.removeWidget(w)
                w.deleteLater()
        if now and now not in self.made:
            self.go(now)

    def reopen(self, panel: str = '') -> None:
        """Reads the site again, when its menu of panels may have changed."""
        self.open_host(self.host, panel)

    def preview(self, path: str = '', theme: Optional[str] = None) -> None:
        """Opens the preview; with theme, the site as that theme would show it, without saving anything."""
        url = lambda s: s.url.rstrip('/') + '/' + path.lstrip('/')  # noqa: E731
        if self.server is not None:
            if theme is not None and theme != self.server.theme:
                self.statusBar().showMessage(f'Trying {theme}…')
                threads.start(self, lambda job: self.server.try_theme(theme), on_done=lambda _r: self.statusBar().showMessage(f'The preview shows the {theme} theme; save to keep it', 6000))
            QDesktopServices.openUrl(QUrl(url(self.server)))
            return
        self.statusBar().showMessage('Starting the preview…')
        server = Preview(self.host)
        server.theme = theme

        def ready(result) -> None:
            self.statusBar().clearMessage()
            if isinstance(result, Exception) or server.last_error:
                warn(self, 'The site could not be built', str(server.last_error or result))
                if not isinstance(result, Exception):
                    server.stop()
                return
            self.server = server
            QDesktopServices.openUrl(QUrl(url(server)))

        threads.start(self, lambda job: server.start(), on_done=ready)

    def try_theme(self, theme: Optional[str]) -> None:
        """Puts a running preview on another theme, or back on the site's own with None."""
        if self.server is not None and self.server.theme != theme:
            server = self.server
            threads.start(self, lambda job: server.try_theme(theme))

    def stop_preview(self) -> None:
        if self.server is not None:
            server, self.server = self.server, None
            server.stop()

    def job(self, title: str, fn: Callable, done: Optional[Callable] = None) -> None:
        """Runs ``fn(say, ask)`` with its lines shown in a window."""
        log = LogDialog(self, title)

        def finished(result) -> None:
            failed = isinstance(result, BaseException)
            if failed:
                log.add(f'{result}')
            log.finish('It did not work' if failed else 'Done')
            if done and not failed:
                done(result)

        def ask(question: str, secret: bool):
            if secret:
                return ask_text(log, title, question, secret=True)
            return 'yes' if confirm(log, title, question, 'Yes') else 'no'

        def work(job):
            return fn(job.line.emit, job.ask_with(ask))

        threads.start(self, work, log.add, finished)
        log.exec()

    def publish(self) -> None:
        if not self.ready_to_leave():
            return
        deploy = self.host.config().deploy
        if not (deploy.get('host') or deploy.get('ssh') or deploy.get('target')):
            warn(self, 'Nowhere to publish to yet', 'Fill in where the site goes in Site settings, under Publishing.')
            self.go('settings')
            return
        where = deploy.get('host') or deploy.get('ssh') or deploy.get('target')
        address = self.host.config().base_url
        if not confirm(self, 'Publish', f'Put the site as it is now on {where}?\nIt is served at {address}', 'Publish'):
            return
        host = self.host
        if deploy.get('host') or deploy.get('ssh'):
            self.job('Publish', lambda say, ask: push(host, say), lambda _: self.refresh('publish'))
        else:

            def work(say, ask):
                if publish(host, log=say, ask=ask):
                    raise RuntimeError('The site was not published; the lines above say why.')

            self.job('Publish', work, lambda _: self.refresh('publish'))

    def ready_to_leave(self) -> bool:
        w = self.pages.currentWidget() if self.host else None
        return not hasattr(w, 'leave') or w.leave()

    def show_folder(self, folder: Optional[Path] = None) -> None:
        if self.host:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder or self.host.root)))

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self.ready_to_leave():
            event.ignore()
            return
        self.stop_preview()
        event.accept()


__all__ = ['GROUPS', 'Shell']
