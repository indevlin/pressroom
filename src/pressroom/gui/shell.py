"""Pressroom's frame on the shared one: panels from the site's plugins, the Website menu, the preview and publishing.

A host application subclasses Shell and adds its own groups and menus.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from indevlin.appkit import App
from indevlin.appkit.gui import shell, threads
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMenu, QWidget

from .. import api
from ..deploy import publish, push
from ..preview import Preview
from .widgets import button, confirm, warn

#: Pressroom's groups, in order: api.Panel.group -> heading. 'sell' goes with the first
GROUPS = (('write', 'Content'), ('look', 'Look'), ('publish', 'Publishing'))


class Shell(shell.Shell):
    APP = App('Pressroom')

    def __init__(self):
        self.server: Optional[Preview] = None
        super().__init__()

    # ── for the application to supply ────────────────────────────────────────────────────

    def groups(self, host) -> list[tuple[str, list[api.Panel]]]:
        offered = api.panels(host)
        return [(title, [p for p in offered if (p.group if p.group != 'sell' else GROUPS[0][0]) == key]) for key, title in GROUPS]

    def books(self) -> list:
        return [api.book()]

    def title(self, host) -> str:
        return host.config().title or host.root.name

    def switch_menu(self, menu: QMenu) -> None:
        """Fills the menu under the name at the top of the sidebar."""

    def has_site(self) -> bool:
        return self.host is not None

    def host_menus(self) -> list[tuple[str, list]]:
        host = self.host
        return [('&Website', [(a.title, a.shortcut, lambda a=a: a.run(host, self)) for a in api.actions(host)])] if self.has_site() else []

    def sidebar_foot(self, host) -> list[QWidget]:
        if not self.has_site():
            return []
        return [button('Preview', 'eye', on_click=self.preview), button('Publish', 'upload', 'primary', on_click=self.publish)]

    # ── opening ──────────────────────────────────────────────────────────────────────────

    def open_host(self, host, panel: str = '') -> None:
        self.stop_preview()
        super().open_host(host, panel)

    # ── api.Window ───────────────────────────────────────────────────────────────────────

    def preview(self, path: str = '', theme: Optional[str] = None) -> None:
        """Opens the preview; with theme, the site as that theme would show it, without saving anything."""
        url = lambda s: s.url.rstrip('/') + '/' + path.lstrip('/')  # noqa: E731
        if self.server is not None:
            if theme is not None and theme != self.server.theme:
                self.statusBar().showMessage(f'Trying {theme}…')
                threads.start(
                    self,
                    lambda job: self.server.try_theme(theme),
                    on_done=lambda _r: self.statusBar().showMessage(f'The preview shows the {theme} theme; save to keep it', 6000),
                )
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

    def show_folder(self, folder: Optional[Path] = None) -> None:
        if self.host:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder or self.host.root)))

    def closing(self) -> None:
        self.stop_preview()


__all__ = ['GROUPS', 'Shell']
