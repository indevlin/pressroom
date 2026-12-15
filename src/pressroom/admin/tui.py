"""Full-screen interface. Same operations as the command line."""

from __future__ import annotations

import datetime as dt
from typing import Callable, Optional

from rich.markup import escape
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import DataTable, Footer, Header, Input, Label, OptionList, RichLog, Static, TabbedContent, TabPane

from .. import NAME
from ..build import BuildError
from ..deploy import DeployError, Status, size
from ..schedule import ScheduleError, human, stamp
from .ops import Item, OpError, Ops

ERRORS = (OpError, DeployError, BuildError, ScheduleError, OSError, ValueError)
MARK = {
    'live': '[green]live[/]',
    'scheduled': '[cyan]scheduled[/]',
    'waiting': '[yellow]waiting[/]',
    'draft': '[dim]draft[/]',
    'expired': '[dim]expired[/]',
}


class Confirm(ModalScreen[bool]):
    BINDINGS = [Binding('y', 'yes', 'Yes'), Binding('n,escape', 'no', 'No')]

    def __init__(self, title: str, body: str = ''):
        super().__init__()
        self.heading, self.body = title, body

    def compose(self) -> ComposeResult:
        with Vertical(id='dialog'):
            yield Label(f'[b]{escape(self.heading)}[/b]')
            yield Static(escape(self.body), id='dialog-body')
            yield Label('[b]y[/b] yes   [b]n[/b] no', classes='hint')

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)


class Ask(ModalScreen[Optional[str]]):
    BINDINGS = [Binding('escape', 'cancel', 'Cancel')]

    def __init__(self, title: str, value: str = '', placeholder: str = ''):
        super().__init__()
        self.heading, self.value, self.placeholder = title, value, placeholder

    def compose(self) -> ComposeResult:
        with Vertical(id='dialog'):
            yield Label(f'[b]{escape(self.heading)}[/b]')
            yield Input(value=self.value, placeholder=self.placeholder)
            yield Label('[b]enter[/b] ok   [b]esc[/b] cancel', classes='hint')

    def on_input_submitted(self, e: Input.Submitted) -> None:
        self.dismiss(e.value.strip())

    def action_cancel(self) -> None:
        self.dismiss(None)


class Pick(ModalScreen[Optional[str]]):
    BINDINGS = [Binding('escape', 'cancel', 'Cancel')]

    def __init__(self, title: str, choices: list[tuple[str, str]]):
        super().__init__()
        self.heading, self.choices = title, choices

    def compose(self) -> ComposeResult:
        with Vertical(id='dialog'):
            yield Label(f'[b]{escape(self.heading)}[/b]')
            yield OptionList(*(label for _, label in self.choices))

    def on_option_list_option_selected(self, e: OptionList.OptionSelected) -> None:
        self.dismiss(self.choices[e.option_index][0])

    def action_cancel(self) -> None:
        self.dismiss(None)


class AdminApp(App):
    TITLE = NAME
    CSS = """
    #panes { height: 1fr; }
    #left { width: 42; border-right: solid $accent 40%; padding: 0 1; }
    #server, #site, #upcoming { padding: 0 0 1 0; }
    #dialog { width: 76; height: auto; max-height: 80%; padding: 1 2; border: thick $accent; background: $surface; }
    Confirm, Ask, Pick { align: center middle; }
    #dialog-body { margin: 1 0; height: auto; max-height: 20; overflow-y: auto; }
    .hint { color: $text-muted; }
    """
    BINDINGS = [
        Binding('n', 'new', 'New'),
        Binding('e', 'edit', 'Edit'),
        Binding('m', 'media', 'Add media'),
        Binding('s', 'schedule', 'Schedule'),
        Binding('h', 'hold', 'Hold'),
        Binding('f', 'queue', 'Fill queue'),
        Binding('v', 'preview', 'Preview'),
        Binding('c', 'check', 'Check'),
        Binding('p', 'push', 'Push'),
        Binding('b', 'rollback', 'Roll back'),
        Binding('r', 'refresh', 'Refresh'),
        Binding('q', 'quit', 'Quit'),
    ]

    def __init__(self, ops: Ops):
        super().__init__()
        self.ops = ops
        self.rows: list[Item] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id='panes'):
            with Vertical(id='left'):
                yield Static('', id='site')
                yield Static('asking the server…', id='server')
                yield Static('', id='upcoming')
            with TabbedContent(id='tabs'):
                with TabPane('Pages', id='tab-pages'):
                    yield DataTable(id='pages', cursor_type='row', zebra_stripes=True)
                with TabPane('Output', id='tab-output'):
                    yield RichLog(id='log', wrap=True, markup=False, highlight=False)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one('#pages', DataTable).add_columns('state', 'publish', 'no.', 'section', 'title')
        self.sub_title = self.ops.site.base_url
        self.action_refresh()
        self.query_one('#pages', DataTable).focus()

    # ── helpers ────────────────────────────────────────────────────────────────────────────

    def line(self, s: str) -> None:
        self.query_one('#log', RichLog).write(s)

    def selected(self) -> Optional[Item]:
        row = self.query_one('#pages', DataTable).cursor_row
        if 0 <= row < len(self.rows):
            return self.rows[row]
        self.notify('no page selected', severity='warning')
        return None

    def attempt(self, fn: Callable[[], Optional[str]]) -> bool:
        try:
            said = fn()
        except ERRORS as exc:
            self.notify(str(exc), severity='error', timeout=8)
            return False
        if said:
            self.notify(said)
        self.fill()
        return True

    @work(thread=True, exclusive=True, group='run')
    def stream(self, label: str, fn: Callable[[Callable[[str], None]], None]) -> None:
        self.call_from_thread(setattr, self.query_one('#tabs', TabbedContent), 'active', 'tab-output')
        self.call_from_thread(self.line, f'── {label}')
        try:
            fn(lambda s: self.call_from_thread(self.line, s))
            self.call_from_thread(self.line, f'── {label}: done')
        except ERRORS as exc:
            self.call_from_thread(self.line, f'── {label} failed: {exc}')
            self.call_from_thread(self.notify, f'{label} failed', severity='error')
        self.call_from_thread(self.action_refresh)

    # ── refresh ────────────────────────────────────────────────────────────────────────────

    def action_refresh(self) -> None:
        self.fill()
        self.ask_server()

    def fill(self) -> None:
        try:
            self.ops.reload()
            self.rows = self.ops.items()
        except ERRORS as exc:
            self.query_one('#site', Static).update(f'[red]{escape(str(exc))}[/red]')
            return
        t = self.query_one('#pages', DataTable)
        at = t.cursor_row
        t.clear()
        counts: dict[str, int] = {}
        for i in self.rows:
            counts[i.state] = counts.get(i.state, 0) + 1
            when = human(i.publish, self.ops.tz)
            t.add_row(MARK[i.state], when, '' if i.order is None else str(i.order), i.section or '-', escape(i.title))
        if self.rows:
            t.move_cursor(row=min(max(at, 0), len(self.rows) - 1))
        lines = [f'[b]{escape(self.ops.site.title)}[/b]', escape(str(self.ops.project.root))]
        lines += [f'{n:>4}  {MARK[s]}' for s, n in counts.items()]
        changes = self.ops.git_changes()
        if changes:
            lines.append(f'[yellow]{changes} uncommitted file(s)[/yellow]')
        self.query_one('#site', Static).update('\n'.join(lines))

    @work(thread=True, exclusive=True, group='server')
    def ask_server(self) -> None:
        try:
            s = self.ops.status()
        except ERRORS as exc:
            self.call_from_thread(self.query_one('#server', Static).update, f'[red]server: {escape(str(exc))}[/red]')
            return
        self.call_from_thread(self.show_server, s)

    def show_server(self, s: Status) -> None:
        lines = ['[b]server[/b]', f'last push  {s.current or "never"}', f'serving    {s.live.rsplit("/", 1)[-1] or "nothing"}']
        if s.free_kb:
            lines.append(f'disk free  {size(s.free_kb * 1024)}')
        if not s.cron:
            lines.append('[red]the scheduler is not installed[/red]')
        self.query_one('#server', Static).update('\n'.join(lines))
        up = [human(dt.datetime.fromtimestamp(w, dt.timezone.utc), self.ops.tz) for w, _ in s.upcoming[:10]]
        self.query_one('#upcoming', Static).update('[b]next changes[/b]\n' + '\n'.join(up) if up else '')

    # ── actions ────────────────────────────────────────────────────────────────────────────

    def edit_file(self, path) -> None:
        try:
            with self.suspend():
                self.ops.edit(path)
        except ERRORS as exc:
            self.notify(str(exc), severity='error')
        self.fill()

    def action_edit(self) -> None:
        if item := self.selected():
            self.edit_file(item.path)

    def action_new(self) -> None:
        def typed(kind: Optional[str]) -> None:
            if not kind:
                return

            def named(title: Optional[str]) -> None:
                if not title:
                    return
                made = []
                if self.attempt(lambda: made.append(self.ops.new(kind, title))):
                    self.edit_file(made[0])

            self.push_screen(Ask(f'New {self.ops.types[kind].label.lower()}: title'), named)

        self.push_screen(Pick('New page', [(t.id, t.label) for t in self.ops.types.values()]), typed)

    def action_media(self) -> None:
        if item := self.selected():

            def go(text: Optional[str]) -> None:
                if text:
                    import shlex

                    self.attempt(lambda: 'added ' + ', '.join(self.ops.add_media(item.path, shlex.split(text))))

            self.push_screen(Ask(f'Add to {item.title}: files', '', '~/pictures/panel-1.png ~/pictures/panel-2.png'), go)

    def action_schedule(self) -> None:
        if item := self.selected():

            def go(text: Optional[str]) -> None:
                if text:
                    when = None
                    try:
                        when = self.ops.parse_when(text)
                    except ERRORS as exc:
                        self.notify(str(exc), severity='error')
                        return
                    self.attempt(lambda: self.ops.schedule(item, when) or f'{item.title}: {human(when, self.ops.tz)}')

            now = stamp((item.publish or self.ops.now()).astimezone(self.ops.tz))
            self.push_screen(Ask(f'{item.title}: live at', now, 'now, or 2027-01-07 09:00'), go)

    def action_hold(self) -> None:
        if item := self.selected():
            on = not item.page.draft
            self.attempt(lambda: self.ops.hold(item, on) or f'{item.title}: ' + ('held as a draft' if on else 'no longer a draft'))

    def action_queue(self) -> None:
        try:
            plan = self.ops.queue_plan()
        except ERRORS as exc:
            self.notify(str(exc), severity='error')
            return
        if not plan:
            self.notify('nothing is waiting for a time')
            return

        def go(yes: Optional[bool]) -> None:
            if yes:
                self.attempt(lambda: [self.ops.schedule(i, w) for i, w in plan] and f'{len(plan)} page(s) scheduled')

        self.push_screen(Confirm('Schedule these?', '\n'.join(f'{human(w, self.ops.tz)}  {i.title}' for i, w in plan)), go)

    @work(thread=True, group='preview')
    def action_preview(self) -> None:
        try:
            url = self.ops.preview()
        except ERRORS as exc:
            self.call_from_thread(self.notify, str(exc), severity='error', timeout=8)
            return
        row = self.query_one('#pages', DataTable).cursor_row
        if 0 <= row < len(self.rows):
            url = url.rstrip('/') + self.rows[row].page.path
        self.ops.browse(url)
        self.call_from_thread(self.notify, f'preview: {url}')

    def action_check(self) -> None:
        def go(log) -> None:
            problems = self.ops.check()
            for p in problems or ['nothing wrong']:
                log(p)

        self.stream('check', go)

    def action_push(self) -> None:
        waiting = [i.title for i in self.rows if i.state == 'waiting']
        ahead = [f'{human(i.publish, self.ops.tz)}  {i.title}' for i in self.rows if i.state == 'scheduled']
        body = '\n'.join((['Scheduled:'] + ahead if ahead else []) + (['Left behind, no publish time:'] + waiting if waiting else []))
        if self.ops.site.deploy.get('require_commit') and self.ops.git_changes():
            self.notify('commit your changes first', severity='error')
            return

        def go(yes: Optional[bool]) -> None:
            if yes:
                self.stream('push', lambda log: self.ops.push(log))

        self.push_screen(Confirm(f'Push to {self.ops.site.base_url}?', body), go)

    def action_rollback(self) -> None:
        def go(yes: Optional[bool]) -> None:
            if yes:
                self.stream('roll back', lambda log: log(self.ops.server.call('rollback', self.ops.server.name).strip()))

        self.push_screen(Confirm('Go back to the push before this one?'), go)

    def on_unmount(self) -> None:
        self.ops.stop_preview()


def run(ops: Ops) -> int:
    AdminApp(ops).run()
    return 0
