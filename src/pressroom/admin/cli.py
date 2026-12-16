"""The command line. See docs/usage.md."""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys
import time
from pathlib import Path

from .. import NAME, SLUG, __version__
from ..build import BuildError, Builder, available_themes, theme_info, theme_dir
from ..config import MenuItem, SiteConfig
from ..deploy import DeployError, build_copies, publish, size
from ..project import Project, ProjectError
from ..schedule import ScheduleError, human
from . import vhost
from .config import Config, ConfigError
from .ops import OpError, Ops

TTY = sys.stdout.isatty()
COLOURS = {'live': '32', 'scheduled': '36', 'waiting': '33', 'draft': '2', 'expired': '2'}
ERRORS = (ConfigError, ProjectError, OpError, DeployError, BuildError, ScheduleError, ValueError, OSError)


def c(code: str, s: str) -> str:
    return f'\033[{code}m{s}\033[0m' if TTY else s


def ok(s: str) -> None:
    print(c('32', '✓ ') + s)


def warn(s: str) -> None:
    print(c('33', '! ') + s, file=sys.stderr)


def fail(s: str) -> None:
    print(c('31', '✗ ') + s, file=sys.stderr)


def ask(q: str, yes: bool = False) -> bool:
    if yes:
        return True
    if not sys.stdin.isatty():
        fail(f'{q} needs confirmation: run in a terminal or pass --yes')
        return False
    return input(f'{q} [y/N] ').strip().lower() in ('y', 'yes')


def rel(ops: Ops, path: Path) -> str:
    return str(path.relative_to(ops.project.root))


# ── sites ──────────────────────────────────────────────────────────────────────────────────


def cmd_init(a, cfg: Config) -> int:
    root = Path(a.folder).expanduser().resolve()
    if Project.locate(root):
        fail(f'{root} already holds a site')
        return 1
    theme_dir(a.theme, root / 'site')
    site = root / 'site'
    for d in ('content', 'static/images', 'templates'):
        (site / d).mkdir(parents=True, exist_ok=True)
    info = theme_info(theme_dir(a.theme, site)).get('starter', {})
    menu = [MenuItem(m['name'], m['url']) for m in info.get('menu', [])] or [MenuItem('Home', '/'), MenuItem('About', '/about/')]
    conf = SiteConfig(title=a.title, base_url=a.url, theme=a.theme, menu=menu, timezone=a.timezone or '')
    conf.sections = info.get('sections', {})
    conf.taxonomies = {**conf.taxonomies, **info.get('taxonomies', {})}
    conf.save(site / 'site.toml')
    (site / 'content' / '_index.md').write_text(f'---\ntitle: {a.title}\n---\n', encoding='utf-8')
    for item in info.get('menu', []):
        name = item['url'].strip('/')
        if name and name != 'about':
            (site / 'content' / name).mkdir(exist_ok=True)
            (site / 'content' / name / '_index.md').write_text(f'---\ntitle: {item["name"]}\n---\n', encoding='utf-8')
    (site / 'content' / 'about.md').write_text('---\ntitle: About\n---\n\nSay who you are.\n', encoding='utf-8')
    if not (root / '.gitignore').exists():
        (root / '.gitignore').write_text('/build/\n/dist/\n', encoding='utf-8')
    cfg.add(a.name or root.name, root)
    ok(f'made {root} with the {a.theme} theme')
    return 0


def cmd_sites(a, cfg: Config) -> int:
    if a.action == 'add':
        project = Project.open(Path(a.folder or '.'))
        cfg.add(a.name or project.root.name, project.root)
        ok(f'{a.name or project.root.name} is {project.root}')
    elif a.action == 'remove':
        if cfg.sites.pop(a.folder or '', None) is None:
            fail(f'no site named {a.folder!r}')
            return 1
        cfg.last = next(iter(cfg.sites), '') if cfg.last == a.folder else cfg.last
        cfg.save()
        ok(f'forgot {a.folder}; its files are untouched')
    else:
        for name, folder in cfg.sites.items():
            print(f'{"*" if name == cfg.last else " "} {name:20} {folder}')
        if not cfg.sites:
            print(f'no sites yet: {SLUG} sites add FOLDER')
    return 0


def cmd_themes(_a, ops: Ops) -> int:
    for name in available_themes(ops.project.site_dir):
        info = theme_info(theme_dir(name, ops.project.site_dir))
        print(f'{"*" if name == ops.site.theme else " "} {name:14} {info.get("description", "")}')
    return 0


# ── content ────────────────────────────────────────────────────────────────────────────────


def cmd_types(_a, ops: Ops) -> int:
    for t in ops.types.values():
        print(c('1', t.id) + f'  {t.label}, in content/{t.section or ""}')
        for f in t.fields:
            extra = ', required' if f.required else ''
            extra += f', one of {", ".join(str(x) for x in f.choices)}' if f.choices else ''
            print(f'    {f.key:18} {f.kind}{extra}')
    return 0


def cmd_new(a, ops: Ops) -> int:
    values = {}
    for pair in a.set or []:
        key, eq, value = pair.partition('=')
        if not eq:
            fail(f'--set takes KEY=VALUE, not {pair!r}')
            return 2
        values[key] = value
    path = ops.new(a.type, a.title, values, tuple(a.media or ()), a.publish or '', a.draft, a.poster or '')
    ok(f'wrote {rel(ops, path)}')
    if not a.no_edit and sys.stdin.isatty():
        ops.edit(path)
    return 0


def cmd_add(a, ops: Ops) -> int:
    item = ops.find(a.page)
    added = ops.add_media(item.path, a.files, a.poster or '')
    ok(f'{item.slug}: added {", ".join(added)}; write their alt text in {rel(ops, item.path)}')
    return 0


def cmd_list(a, ops: Ops) -> int:
    rows = [i for i in ops.items(a.section) if not a.state or i.state == a.state]
    for i in rows:
        order = '' if i.order is None else str(i.order)
        print(f'{c(COLOURS[i.state], f"{i.state:10}")} {human(i.publish, ops.tz):22} {order:>5}  {i.section or "-":10} {i.title}  {c("2", i.slug)}')
    if not rows:
        print('nothing to show')
    return 0


def cmd_edit(a, ops: Ops) -> int:
    item = ops.find(a.page)
    print(f'{item.slug}: ' + ('changed' if ops.edit(item.path) else 'no change'))
    return 0


# ── schedule ───────────────────────────────────────────────────────────────────────────────


def cmd_schedule(a, ops: Ops) -> int:
    item, when = ops.find(a.page), ops.parse_when(' '.join(a.when))
    ops.schedule(item, when)
    ok(f'{item.title}: {human(when, ops.tz)}' + (' (live at the next push)' if when <= ops.now() else ''))
    return 0


def cmd_hold(a, ops: Ops) -> int:
    item = ops.find(a.page)
    ops.hold(item, not a.off)
    ok(f'{item.title}: ' + ('no longer a draft' if a.off else 'held as a draft'))
    return 0


def cmd_queue(a, ops: Ops) -> int:
    plan = ops.queue_plan(a.section, ops.parse_when(a.after) if a.after else None)
    if not plan:
        print('nothing is waiting for a time')
        return 0
    for item, when in plan:
        print(f'{human(when, ops.tz)}  {item.title}')
    if a.dry_run or not ask('Write these times?', a.yes):
        return 0 if a.dry_run else 1
    for item, when in plan:
        ops.schedule(item, when)
    ok(f'{len(plan)} page(s) scheduled')
    return 0


# ── building ───────────────────────────────────────────────────────────────────────────────


def cmd_check(_a, ops: Ops) -> int:
    problems = ops.check()
    for p in problems:
        warn(p)
    if not problems:
        ok('nothing wrong')
    return 1 if problems else 0


def cmd_build(a, ops: Ops) -> int:
    now = ops.parse_when(a.at) if a.at else None
    r = Builder(ops.project, local=a.local, now=now).build()
    for w in r.warnings:
        warn(w)
    ok(f'{r.pages} pages, {r.files} files in {r.seconds:.2f} s: {r.out}')
    return 0


def cmd_preview(a, ops: Ops) -> int:
    url = ops.preview(a.port)
    print(f'{url}  shows drafts and scheduled pages too; Ctrl-C stops it')
    if not a.no_open:
        ops.browse(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        ops.stop_preview()
    return 0


# ── server ─────────────────────────────────────────────────────────────────────────────────


def cmd_push(a, ops: Ops) -> int:
    waiting = [i for i in ops.items() if i.state == 'waiting']
    if waiting:
        warn(f'{len(waiting)} page(s) have no publish time and stay behind ({SLUG} queue)')
    changes = ops.git_changes()
    if changes:
        (fail if ops.site.deploy.get('require_commit') else warn)(f'{changes} uncommitted file(s) in {ops.project.root}')
        if ops.site.deploy.get('require_commit'):
            return 1
    if not (ops.site.deploy.get('host') or ops.site.deploy.get('ssh')):
        return publish(ops.project, dry_run=a.dry_run)
    if a.dry_run:
        folder, copies = build_copies(ops.project, print)
        ok(f'{len(copies)} copies in {folder}; nothing was uploaded')
        return 0
    if not ask(f'Push {ops.name} to {ops.site.base_url}?', a.yes):
        return 1
    copies = ops.push(print)
    ok(f'{ops.site.base_url} is up to date' + (f'; {len(copies) - 1} scheduled change(s) will follow' if len(copies) > 1 else ''))
    return 0


def cmd_status(_a, ops: Ops) -> int:
    print(c('1', ops.site.base_url))
    counts: dict[str, int] = {}
    for i in ops.items():
        counts[i.state] = counts.get(i.state, 0) + 1
    print('  here       ' + (', '.join(f'{n} {s}' for s, n in counts.items()) or 'no pages'))
    s = ops.status()
    print(f'  last push  {s.current or "never"}')
    print(f'  serving    {s.live or "nothing"}')
    if not s.cron:
        warn(f'  the scheduler is not installed: {SLUG} server setup')
    for when, copy in s.upcoming[:8]:
        print(f'  next       {human(dt.datetime.fromtimestamp(when, dt.timezone.utc), ops.tz)}  {copy}')
    if s.free_kb:
        print(f'  disk free  {size(s.free_kb * 1024)}')
    return 0


def cmd_rollback(a, ops: Ops) -> int:
    if not ask(f'Put {ops.site.base_url} back to the push before this one?', a.yes):
        return 1
    ok(ops.server.call('rollback', ops.server.name).strip())
    return 0


def cmd_log(a, ops: Ops) -> int:
    print(ops.server.call('log', ops.server.name, str(a.n)).rstrip())
    return 0


def cmd_server(a, ops: Ops) -> int:
    if a.action == 'vhost':
        print(vhost.render(ops.site.base_url, ops.site.deploy, ops.server.root, ops.server.name))
        return 0
    if not ask(f'Install the scheduler on {ops.server.host}?', a.yes):
        return 1
    ok(ops.server.setup())
    return 0


def cmd_doctor(_a, ops: Ops) -> int:
    good = True
    ok(f'site       {ops.project.root} ({ops.site.theme} theme)')
    print(f'  timezone   {ops.site.timezone or "this computer"}; now {human(ops.now(), ops.tz)}')
    for tool in ('rsync', 'ssh', 'git'):
        found = shutil.which(tool)
        (ok if found else fail)(f'{tool:10} {found or "not found"}')
        good &= bool(found)
    try:
        import textual

        ok(f'textual    {textual.__version__} ({SLUG} tui)')
    except ImportError:
        warn('textual    not installed: the tui command needs it')
    try:
        s = ops.status()
        ok(f'server     {ops.server.host}, last push {s.current or "never"}')
        if not s.cron:
            fail(f'scheduler  not installed: {SLUG} server setup')
            good = False
    except DeployError as exc:
        fail(f'server     {exc}')
        good = False
    return 0 if good else 1


def cmd_tui(_a, ops: Ops) -> int:
    try:
        from .tui import run
    except ImportError:
        fail('the full-screen interface needs textual: pip install textual')
        return 1
    return run(ops)


# ── parser ─────────────────────────────────────────────────────────────────────────────────


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=SLUG, description=f'{NAME} {__version__}: build, schedule and publish static sites')
    ap.add_argument('-s', '--site', default='', help='a site name or folder (default: the one you are in, else the last used)')
    ap.add_argument('--version', action='version', version=f'{NAME} {__version__}')
    sub = ap.add_subparsers(dest='command', metavar='COMMAND')

    def add(name: str, fn, text: str, needs_site: bool = True):
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(fn=fn, needs_site=needs_site)
        return p

    p = add('init', cmd_init, 'start a new site in a folder', False)
    p.add_argument('folder')
    p.add_argument('title')
    p.add_argument('--theme', default='standard')
    p.add_argument('--url', default='https://example.com/')
    p.add_argument('--name', help='short name for -s (default: the folder name)')
    p.add_argument('--timezone', help='e.g. America/Chicago')
    p = add('sites', cmd_sites, 'list, add or forget sites', False)
    p.add_argument('action', nargs='?', choices=['list', 'add', 'remove'], default='list')
    p.add_argument('folder', nargs='?', help='add: the folder; remove: the name')
    p.add_argument('--name')
    add('themes', cmd_themes, 'list the themes this site can use')
    add('types', cmd_types, 'list content types and their fields')

    p = add('new', cmd_new, 'write a new page')
    p.add_argument('type')
    p.add_argument('title')
    p.add_argument('--set', action='append', metavar='KEY=VALUE', help='a front matter field; repeatable')
    p.add_argument('--media', nargs='+', metavar='FILE', help='images or video to copy in, or YouTube links')
    p.add_argument('--poster', metavar='IMAGE', help="the video's still picture, and the thumbnail")
    p.add_argument('--publish', metavar='WHEN', help='now, 2027-01-07 or "2027-01-07 09:00"')
    p.add_argument('--draft', action='store_true')
    p.add_argument('--no-edit', action='store_true', help='do not open the editor')
    p = add('add', cmd_add, 'copy images or video into a page, or list a YouTube link')
    p.add_argument('page')
    p.add_argument('files', nargs='+')
    p.add_argument('--poster', metavar='IMAGE', help="the video's still picture, and the thumbnail")
    p = add('list', cmd_list, 'list pages with their state and publish time')
    p.add_argument('section', nargs='?')
    p.add_argument('--state', choices=list(COLOURS))
    p = add('edit', cmd_edit, 'open a page in your editor')
    p.add_argument('page')

    p = add('schedule', cmd_schedule, 'set when a page goes live')
    p.add_argument('page', help='name, number or title')
    p.add_argument('when', nargs='+', help='now, 2027-01-07 or 2027-01-07 09:00')
    p = add('hold', cmd_hold, 'keep a page back as a draft')
    p.add_argument('page')
    p.add_argument('--off', action='store_true', help='let it go again')
    p = add('queue', cmd_queue, "give waiting pages the cadence's next free times")
    p.add_argument('section', nargs='?')
    p.add_argument('--after', metavar='WHEN')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--yes', '-y', action='store_true')

    add('check', cmd_check, 'look for missing fields, files and links')
    p = add('build', cmd_build, 'build into dist/site')
    p.add_argument('--local', action='store_true', help='relative links, into dist/site-local, to open from disk')
    p.add_argument('--at', metavar='WHEN', help='as the site will be at this time')
    p = add('preview', cmd_preview, 'serve a preview that rebuilds as you edit')
    p.add_argument('--port', type=int, default=1313)
    p.add_argument('--no-open', action='store_true')

    p = add('push', cmd_push, 'publish, scheduled pages included')
    p.add_argument('--dry-run', action='store_true', help='build the copies without uploading')
    p.add_argument('--yes', '-y', action='store_true')
    add('status', cmd_status, 'what the server is serving and what comes next')
    p = add('rollback', cmd_rollback, 'go back to the previous push')
    p.add_argument('--yes', '-y', action='store_true')
    p = add('log', cmd_log, "the server's record of pushes and switches")
    p.add_argument('-n', type=int, default=40)
    p = add('server', cmd_server, 'setup: install the scheduler; vhost: print the Apache configuration')
    p.add_argument('action', choices=['setup', 'vhost'])
    p.add_argument('--yes', '-y', action='store_true')
    add('doctor', cmd_doctor, 'check the tools, the site and the server')
    add('tui', cmd_tui, 'the full-screen interface')
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = parser()
    a = ap.parse_args(argv)
    if not a.command:
        ap.print_help()
        return 2
    try:
        cfg = Config.load()
        if not a.needs_site:
            return a.fn(a, cfg)
        return a.fn(a, Ops(*cfg.open(a.site), cfg))
    except ERRORS as exc:
        fail(str(exc))
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
