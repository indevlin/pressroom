import datetime as dt
import os
import sys
import time
from pathlib import Path

import pytest

from pressroom import deploy, schedule
from pressroom.admin import vhost
from pressroom.admin.cli import main
from pressroom.admin.config import Config
from pressroom.admin.ops import OpError, Ops
from pressroom.docfile import DocFile

posix = pytest.mark.skipif(sys.platform == 'win32', reason='the server side runs in bash')
HELPER = Path(deploy.__file__).resolve().parent / 'host' / 'pressroom-host'
COMIC = '[sections.comic]\nsequence = "episode"\ncadence = { days = ["mon", "thu"], time = "09:00" }\n'
TZ = schedule.zone('America/Chicago')


@pytest.fixture
def ops(make, tmp_path):
    (tmp_path / 'srv').mkdir()
    server = f'[deploy]\nssh = ["bash", "-c"]\nname = "t"\nroot = "{tmp_path.as_posix()}/srv"\nhelper = "{HELPER.as_posix()}"\nkeep = 2\n'
    project, _ = make(toml=COMIC + server)
    return Ops('t', project, Config())


def art(tmp_path, name='panel one.png'):
    p = tmp_path / name
    p.write_bytes(b'png' + name.encode())
    return p


def test_new_numbers_names_and_copies(ops, tmp_path):
    first = ops.new('comic', "Who's there?", {'characters': 'A, B'}, (art(tmp_path),), '2027-01-04 09:00')
    assert first.parent.name == '0001-whos-there' and (first.parent / 'panel-one.png').is_file()
    data = DocFile.read(first).data
    assert data['episode'] == 1 and data['characters'] == ['A', 'B'] and data['panels'] == [{'src': 'panel-one.png', 'alt': ''}]
    assert ops.new('comic', 'Second').parent.name == '0002-second'
    assert ops.find('2').title == 'Second' and ops.find('second').order == 2


def test_failed_new_leaves_nothing(ops, tmp_path):
    with pytest.raises(OpError):
        ops.new('comic', 'X', media=(tmp_path / 'missing.png',))
    assert not list(ops.content.glob('comic/*'))


@posix
def test_queue_fills_free_slots_in_order(ops):
    start = ops.now() + dt.timedelta(days=30)
    ops.new('comic', 'One', publish=schedule.stamp(start.astimezone(TZ)))
    ops.new('comic', 'Two')
    ops.new('comic', 'Three')
    plan = ops.queue_plan()
    assert [i.title for i, _ in plan] == ['Two', 'Three']
    assert start < plan[0][1] < plan[1][1]
    assert all(w.weekday() in (0, 3) and (w.hour, w.minute) == (9, 0) for _, w in plan)
    for item, when in plan:
        ops.schedule(item, when)
    assert not ops.queue_plan() and [i.state for i in ops.items('comic')] == ['scheduled'] * 3


def test_slots_keep_the_hour_across_a_clock_change():
    free = schedule.slots({'days': ['sun'], 'time': '09:00'}, dt.datetime(2027, 3, 8, tzinfo=TZ), TZ)
    a, b = next(free), next(free)
    assert (a.hour, b.hour) == (9, 9) and a.utcoffset() == b.utcoffset()
    before = next(schedule.slots({'days': ['sun'], 'time': '09:00'}, dt.datetime(2027, 3, 1, tzinfo=TZ), TZ))
    assert before.hour == 9 and before.utcoffset() != a.utcoffset()


def test_set_key_leaves_the_rest_alone(ops):
    p = ops.content / 'x.md'
    p.write_text('---\n# mine\ntitle: X   # note\npublish: 2027-01-01\n---\nBody\n---\npublish: no\n')
    ops.set_key(p, 'publish', '2027-02-02 10:00')
    assert p.read_text() == '---\n# mine\ntitle: X   # note\npublish: 2027-02-02 10:00\n---\nBody\n---\npublish: no\n'
    ops.set_key(p, 'draft', True)
    assert ops.find('x').state == 'draft'
    ops.set_key(p, 'draft', None)
    assert 'draft' not in p.read_text()


def test_check_finds_what_is_missing(ops, tmp_path):
    ops.new('comic', 'One', media=(art(tmp_path),), publish='2030-01-01')
    (ops.project.site_dir / 'static').mkdir()
    (ops.project.site_dir / 'static' / 'spoiler.png').write_bytes(b'x')
    item = ops.find('1')
    item.path.write_text(item.path.read_text() + '\n![s](/spoiler.png)\n')
    (item.path.parent / 'panel-one.png').unlink()
    found = '\n'.join(ops.check())
    assert 'no alt text' in found and 'not in its folder' in found and 'spoiler.png is in static/' in found


def inode(p):
    return os.stat(p).st_ino


@posix
def test_push_serves_the_due_copy_then_switches(ops, tmp_path):
    ops.new('comic', 'Now', media=(art(tmp_path, 'a.png'),), publish='now')
    soon = ops.new('comic', 'Soon', media=(art(tmp_path, 'b.png'),), publish='2030-01-01')
    at = dt.datetime.now(TZ) + dt.timedelta(seconds=4)
    ops.set_key(soon, 'publish', at.strftime('%Y-%m-%dT%H:%M:%S'))
    log = []
    assert len(ops.push(log.append)) == 2
    live = tmp_path / 'srv/t/live'
    assert (live / 'comic/0001-now/a.png').is_file() and not (live / 'comic/0002-soon').exists()
    assert ops.status().live.endswith('/r0') and len(ops.status().upcoming) == 1
    push = tmp_path / 'srv/t/pushes' / ops.status().current
    assert inode(push / 'r0/comic/0001-now/a.png') == inode(push / 'r1/comic/0001-now/a.png')
    time.sleep(5)
    ops.server.call('tick')
    assert (live / 'comic/0002-soon/b.png').is_file() and 'Soon' in (live / 'index.html').read_text()


@posix
def test_later_pushes_share_files_prune_and_roll_back(ops, tmp_path):
    ops.new('comic', 'One', media=(art(tmp_path, 'a.png'),), publish='now')
    ops.push(lambda s: None)
    first = ops.status().current
    seen = [first]
    for title in ('Two', 'Three'):
        time.sleep(1.1)
        ops.new('comic', title, publish='now')
        ops.push(lambda s: None)
        seen.append(ops.status().current)
    s = ops.status()
    assert s.pushes == seen[-2:]
    base = tmp_path / 'srv/t/pushes'
    assert inode(base / seen[1] / 'r0/comic/0001-one/a.png') == inode(base / seen[2] / 'r0/comic/0001-one/a.png')
    ops.server.call('rollback', 't')
    assert ops.status().current == seen[1] and 'Three' not in (tmp_path / 'srv/t/live/index.html').read_text()
    with pytest.raises(deploy.DeployError, match='no earlier push'):
        ops.server.call('rollback', 't')


@posix
def test_a_bad_upload_changes_nothing(ops, tmp_path):
    ops.new('comic', 'One', publish='now')
    ops.push(lambda s: None)
    before = ops.status().live
    ident = ops.server.call('begin', 't').split()[0]
    with pytest.raises(deploy.DeployError, match='no schedule'):
        ops.server.call('commit', 't', ident)
    for bad in ('../x', 'A', ''):
        with pytest.raises(deploy.DeployError, match='bad site name'):
            ops.server.call('status', bad)
    assert ops.status().live == before


@posix
def test_status_before_the_first_push(ops):
    s = ops.status()
    assert (s.current, s.live, s.pushes) == ('', '', [])
    ops.server.call('begin', 't')
    assert ops.status().pushes == []


def test_vhost():
    text = vhost.render('https://a.org/', {'redirects': ['www.a.org', 'a.com'], 'tls': 'cloudflare'}, '/srv/pressroom', 'a')
    assert text.count('<VirtualHost') == 4 == text.count('</VirtualHost>')
    assert 'DocumentRoot /srv/pressroom/a/live' in text and '/etc/ssl/cloudflare/a.com.pem' in text


def test_command_line(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(['init', 'strip', 'My Strip', '--theme', 'webcomic', '--timezone', 'America/Chicago']) == 0
    assert main(['-s', 'strip', 'new', 'comic', 'Hello', '--publish', 'now', '--no-edit']) == 0
    assert main(['-s', 'strip', 'hold', 'hello']) == 0
    assert main(['-s', 'strip', 'list', '--state', 'draft']) == 0
    assert 'Hello' in capsys.readouterr().out
    assert main(['-s', 'strip', 'schedule', '1', '2030-01-07', '09:00']) == 0
    assert main(['-s', 'strip', 'build']) == 0
    assert main(['-s', 'strip', 'edit', 'nope']) == 1
    assert main(['-s', 'elsewhere', 'list']) == 1


@posix
def test_full_screen(ops, tmp_path):
    pytest.importorskip('textual')
    import asyncio

    from pressroom.admin.tui import AdminApp

    ops.new('comic', 'One', publish='now')
    ops.new('comic', 'Two')

    async def drive():
        app = AdminApp(ops)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.5)
            assert [r.state for r in app.rows] == ['live', 'waiting']
            await pilot.press('f')
            await pilot.press('y')
            await pilot.pause(0.2)
            assert [r.state for r in app.rows] == ['live', 'scheduled']
            await pilot.press('h')
            await pilot.pause(0.2)
            assert app.rows[0].state == 'draft' or app.rows[1].state == 'draft'
            await pilot.press('h')
            await pilot.press('p')
            await pilot.press('y')
            for _ in range(40):
                await pilot.pause(0.25)
                if ops.status().current:
                    break
            assert ops.status().current

    asyncio.run(drive())
