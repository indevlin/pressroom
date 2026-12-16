"""The full-screen interface, run without a terminal."""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip('textual')

from textual.widgets import Input, OptionList  # noqa: E402

from pressroom import starter  # noqa: E402
from pressroom.admin.config import Config  # noqa: E402
from pressroom.admin.ops import Ops  # noqa: E402
from pressroom.admin.tui import AdminApp, HelpScreen  # noqa: E402


@pytest.fixture
def ops(tmp_path, monkeypatch):
    monkeypatch.setenv('PRESSROOM_CONFIG_DIR', str(tmp_path / 'config'))
    project = starter.create(tmp_path / 'site', 'Strip', 'https://strip.example', 'webcomic', 'UTC')
    starter.create(tmp_path / 'other', 'Other', timezone='UTC')
    cfg = Config()
    cfg.add('strip', project.root)
    cfg.add('other', tmp_path / 'other')
    found = Ops('strip', project, cfg)
    found.new('comic', 'Kettle')
    return found


def drive(ops, steps):
    async def go():
        app = AdminApp(ops)
        async with app.run_test(size=(140, 44)) as pilot:
            await pilot.pause()
            await steps(app, pilot)

    asyncio.run(go())


def test_a_page_is_scheduled_and_the_queue_filled(ops):
    async def steps(app, pilot):
        assert [r.title for r in app.rows if r.state == 'waiting'] == ['Kettle']
        app.query_one('#pages').move_cursor(row=[r.title for r in app.rows].index('Kettle'))
        await pilot.press('f')
        await pilot.press('y')
        await pilot.pause()
        assert [r.state for r in app.rows if r.title == 'Kettle'] == ['scheduled']

    drive(ops, steps)


def test_help_is_searched(ops):
    async def steps(app, pilot):
        await pilot.press('question_mark')
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen) and len(screen.rows) > 10
        screen.query_one('#words', Input).value = 'cadence'
        await pilot.pause()
        assert 0 < len(screen.rows) < 12
        screen.query_one('#pages-list', OptionList).focus()
        await pilot.press('down', 'enter')
        await pilot.press('escape')
        await pilot.pause()
        assert not isinstance(app.screen, HelpScreen)

    drive(ops, steps)


def test_a_setting_is_changed(ops):
    async def steps(app, pilot):
        await pilot.press('t')
        await pilot.pause()
        await pilot.press('enter')
        await pilot.pause()
        app.screen.query_one(Input).value = 'The Strip'
        await pilot.press('enter')
        await pilot.pause()
        assert ops.project.config().title == 'The Strip'

    drive(ops, steps)


def test_another_site_and_an_icon(ops):
    async def steps(app, pilot):
        await pilot.press('g')
        await pilot.press('m', 'a', 'i', 'l', 'enter')
        await pilot.pause()
        await pilot.press('enter')
        await pilot.pause()
        assert (ops.project.site_dir / 'static/images/glyphs/mail.svg').is_file()
        await pilot.press('o')
        await pilot.pause()
        await pilot.press('down', 'enter')
        await pilot.pause()
        assert app.ops.name == 'other'

    drive(ops, steps)
