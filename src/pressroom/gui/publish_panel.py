"""Checks before publishing, and what the server holds."""

from __future__ import annotations

import datetime as dt

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..admin.ops import Ops
from ..deploy import size
from ..schedule import human
from indevlin.appkit.gui import threads
from .widgets import Header, button, card, confirm, hbox, label, scroll


class PublishPanel(QWidget):
    def __init__(self, host, window):
        super().__init__()
        self.host, self.window = host, window
        self.ops = Ops(host.root.name, host)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(
            Header(
                'Publish',
                self.ops.site.base_url,
                button('Preview', 'eye', on_click=lambda: window.preview()),
                button('Publish…', 'upload', 'primary', on_click=lambda: window.publish()),
            )
        )
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 10, 0)
        lay.setSpacing(14)
        self.checks = self.part(lay, 'Checks', button('Check again', 'refresh', on_click=self.check))
        self.git = self.part(lay, 'Files')
        self.server = None
        deploy = self.ops.site.deploy
        self.own_server = bool(deploy.get('host') or deploy.get('ssh'))
        if self.own_server:
            self.server = self.part(
                lay,
                'Server',
                button('Ask again', 'refresh', on_click=self.ask_server),
                button('Roll back…', 'undo', on_click=self.roll_back),
                button('Set up the scheduler…', 'settings', on_click=self.set_up),
                button('Re-deploy server settings…', 'upload', tip='Write the Apache configuration again from site.toml (CSP, names, certificates) and reload', on_click=self.redeploy),
            )
        else:
            where = self.part(lay, 'Where it goes')
            where.setText(str(deploy.get('target') or 'Nowhere yet: fill it in under Site settings, Publishing.'))
        lay.addStretch(1)
        outer.addWidget(scroll(body), 1)
        self.refresh()

    def part(self, lay, title: str, *buttons):
        box = card()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(18, 12, 18, 14)
        bl.addLayout(hbox(label(title, 'section'), None, *buttons))
        text = label('', 'hint', wrap=True)
        bl.addWidget(text)
        lay.addWidget(box)
        return text

    def refresh(self) -> None:
        self.check()
        if self.own_server:
            self.ask_server()
        changes = self.ops.git_changes()
        self.git.setText('Not in a git repository.' if changes is None else f'{changes} uncommitted file(s).' if changes else 'Everything is committed.')

    def check(self) -> None:
        self.checks.setText('Looking…')

        def show(found) -> None:
            if isinstance(found, BaseException):
                self.checks.setText(f'The site cannot be built: {found}')
            else:
                self.checks.setText('\n'.join(f'•  {p}' for p in found) or 'Nothing wrong.')

        def work(_job):
            self.ops.reload()
            return self.ops.check()

        threads.start(self, work, on_done=show)

    def ask_server(self) -> None:
        self.server.setText('Asking the server…')

        def show(s) -> None:
            if isinstance(s, BaseException):
                self.server.setText(str(s))
                return
            lines = [f'Last publish: {s.current or "never"}', f'Serving: {s.live.rsplit("/", 1)[-1] or "nothing"}']
            lines += [f'Next change: {human(dt.datetime.fromtimestamp(w, dt.timezone.utc), self.ops.tz)}' for w, _ in s.upcoming[:6]]
            if s.free_kb:
                lines.append(f'Disk free: {size(s.free_kb * 1024)}')
            if not s.cron:
                lines.append('The scheduler is not installed, so scheduled pages will not go live by themselves.')
            if getattr(s, 'drift', None):
                lines.append(f'Settings: {s.drift}. Re-deploy server settings writes them again.')
            self.server.setText('\n'.join(lines))

        def work(_job):
            s = self.ops.status()
            try:
                s.drift = self.ops.server_drift()
            except Exception as exc:  # shown, not fatal
                s.drift = f'could not read its settings: {exc}'
            return s

        threads.start(self, work, on_done=show)

    def roll_back(self) -> None:
        if confirm(self, 'Roll back', 'Serve the site as it was before the last publish?', 'Roll back'):
            server = self.ops.server
            self.window.job('Roll back', lambda say, ask: say(server.call('rollback', server.name).strip()), lambda _: self.ask_server())

    def set_up(self) -> None:
        if confirm(self, 'Set up the scheduler', f'Install the scheduler and its cron entry on {self.ops.server.host}?', 'Install'):
            self.window.job('Set up the scheduler', lambda say, ask: say(self.ops.server.setup()), lambda _: self.ask_server())


    def redeploy(self) -> None:
        import difflib

        try:
            have, want = self.ops.server.current_config() or '', self.ops.server_config()
        except Exception as exc:  # shown to the user
            confirm(self, 'Re-deploy server settings', f'The settings could not be worked out: {exc}', 'Close')
            return
        changed = sum(1 for line in difflib.unified_diff(have.splitlines(), want.splitlines(), lineterm='') if line[:1] in '+-' and line[:3] not in ('+++', '---'))
        what = f'{changed} line(s) of {self.ops.server.config_file} change.' if changed else 'The configuration on the server is already this; it is written again anyway.'
        if confirm(self, 'Re-deploy server settings', f'Write the Apache configuration from site.toml to {self.ops.server.host} and reload Apache?\n\n{what}\nIf Apache does not accept it, the server keeps what it had.', 'Re-deploy'):
            self.window.job('Re-deploy server settings', lambda say, ask: say(self.ops.apply_server(say)), lambda _: self.ask_server())


__all__ = ['PublishPanel']
