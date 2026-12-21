"""The command line. See docs/usage.md."""

from __future__ import annotations

import argparse
import datetime as dt
import getpass
import os
import shutil
import sys
import time
from pathlib import Path

from .. import NAME, SLUG, __version__, cutaway, debuglog, glyphs, identity, starter
from ..paths import config_dir
from .. import settings as site_settings
from ..build import BuildError, Builder, available_themes, theme_info, theme_dir
from ..config import SiteConfig
from ..deploy import DeployError, build_copies, publish, size
from ..project import Project, ProjectError
from ..schedule import ScheduleError, human
from . import files, vhost
from .config import Config, ConfigError
from .labels import Labels
from .ops import OpError, Ops

TTY = sys.stdout.isatty()
COLOURS = {'live': '32', 'scheduled': '36', 'waiting': '33', 'draft': '2', 'expired': '2'}
ERRORS = (ConfigError, ProjectError, OpError, cutaway.CutawayError, DeployError, BuildError, ScheduleError, ValueError, OSError)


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


def answer(question: str, secret: bool) -> str | None:
    if not sys.stdin.isatty():
        return None
    if not secret:
        return input(f'{question} ')
    got = getpass.getpass(f'{question}: ')
    debuglog.secret(got)
    return got


def rel(ops: Ops, path: Path) -> str:
    return str(path.relative_to(ops.project.root))


# ── sites ──────────────────────────────────────────────────────────────────────────────────


def cmd_init(a, cfg: Config) -> int:
    plugins = [x.strip() for x in (a.plugins or '').split(',') if x.strip()]
    project = starter.create(Path(a.folder), a.title, a.url, a.theme, a.timezone or '', plugins)
    cfg.add(a.name or project.root.name, project.root)
    ok(f'made {project.root} with the {a.theme} theme')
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
    path = ops.new(a.type, a.title, values, tuple(a.media or ()), a.publish or '', a.draft, a.poster or '', a.folder or '')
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


# ── folders and categories ─────────────────────────────────────────────────────────────────


def place(ops: Ops, which: str) -> Path:
    """A folder of content/ by its path, or a page as find() takes it."""
    rel_ = which.strip().strip('/')
    path = ops.content / rel_
    if '..' not in Path(rel_).parts and path.is_dir() and not (path / 'index.md').is_file():
        return path
    return ops.find(which).path


def cmd_tree(_a, ops: Ops) -> int:
    def show(nodes, above: str = '') -> None:
        for n, node in enumerate(nodes):
            last = n == len(nodes) - 1
            state = node.item.state if node.item and node.item.state != 'live' else ''
            name = '' if node.home else f'  {node.thing.name}{"/" if node.folder else ""}'
            print(c('2', f'{above}{"└─ " if last else "├─ "}') + (c('1', node.title) if node.folder else node.title) + c('2', name + (f'  {state}' if state else '')))
            show(node.children, above + ('   ' if last else '│  '))

    show(files.tree(ops))
    return 0


def cmd_folder(a, ops: Ops) -> int:
    above, _, name = a.path.strip('/').rpartition('/')
    parent = ops.content / above
    if above and not parent.is_dir():
        fail(f'there is no content/{above}')
        return 1
    ok(f'made {rel(ops, files.new_folder(ops, parent, a.title or name, name))}')
    return 0


def cmd_move(a, ops: Ops) -> int:
    path = place(ops, a.page)
    to = ops.content / a.folder.strip('/')
    if not to.is_dir() or (to / 'index.md').is_file():
        fail(f'there is no folder content/{a.folder.strip("/")}: make it with folder')
        return 1
    ok(f'now {rel(ops, files.move(ops, path, to))}; its old address redirects')
    return 0


def cmd_rename(a, ops: Ops) -> int:
    ok(f'now {rel(ops, files.rename(ops, place(ops, a.page), a.name))}; its old address redirects')
    return 0


def cmd_labels(a, ops: Ops) -> int:
    if not a.action:
        for plural in [Labels(ops, a.taxonomy).plural] if a.taxonomy else ops.site.taxonomies.values():
            print(c('1', plural))
            for x in Labels(ops, plural).all():
                print(f'  {"   " * x.name.count("/") if plural in ops.site.nested else ""}{x.last if plural in ops.site.nested else x.name}' + c('2', f'  {x.total or "nothing yet"}'))
        return 0
    labels, names = Labels(ops, a.taxonomy), a.names
    need = {'add': (1, 2), 'rename': (2, 2), 'remove': (1, 1), 'file': (2, 999), 'unfile': (2, 999)}[a.action]
    if not need[0] <= len(names) <= need[1]:
        fail({'add': 'add NAME [DESCRIPTION]', 'rename': 'rename OLD NEW', 'remove': 'remove NAME'}.get(a.action, f'{a.action} NAME PAGE…'))
        return 2
    if a.action == 'add':
        ok(f'made {labels.add(names[0], names[1] if len(names) > 1 else "")}')
    elif a.action == 'rename':
        ok(f'{labels.rename(*names)} page(s) changed')
    elif a.action == 'remove':
        x = labels.find(names[0])
        if x.total and not ask(f'Take {x.name} off {x.total} page(s)?', a.yes):
            return 1
        ok(f'{labels.remove(names[0])} page(s) changed')
    else:
        ok(f'{labels.file(names[0], [ops.find(p).path for p in names[1:]], a.action == "file")} page(s) changed')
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
    if a.theme:
        from ..build import theme_dir

        theme_dir(a.theme, ops.project.site_dir)
    url = ops.preview(a.port, a.theme)
    print(f'{url}  shows drafts and scheduled pages too; Ctrl-C stops it')
    if a.theme:
        print(f'  with the {a.theme} theme, as a trial: {identity.COMMAND} theme {a.theme} keeps it')
    if not a.no_open:
        ops.browse(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        ops.stop_preview()
    return 0


# ── the site's parts ───────────────────────────────────────────────────────────────────────


def cmd_theme(a, ops: Ops) -> int:
    from ..build import available_themes, theme_dir
    from ..starter import adopt

    if not a.name:
        for name in available_themes(ops.project.site_dir):
            print(('* ' if name == ops.site.theme else '  ') + name)
        return 0
    theme_dir(a.name, ops.project.site_dir)
    if a.no_samples:
        cfg = SiteConfig.load(ops.project.site_dir / 'site.toml')
        cfg.theme, cfg.home = a.name, []
        cfg.save()
        ok(f'theme: {a.name}')
        return 0
    for line in adopt(ops.project, a.name) or [f'theme: {a.name}, nothing to add']:
        ok(line)
    return 0


def cmd_settings(a, ops: Ops) -> int:
    cfg, site = SiteConfig.load(ops.site.path), ops.project
    if not a.key:
        for group, (title, _) in site_settings.GROUPS.items():
            print(c('1', title))
            for s in (x for x in site_settings.ALL if x.group == group):
                value = site_settings.get(cfg, s.key)
                print(f'    {s.key:24} {value if value not in ("", None) else c("2", "-")}')
        return 0
    site_settings.find(a.key)
    if a.value is None:
        print(site_settings.get(cfg, a.key))
        return 0
    site_settings.put(site, cfg, a.key, a.value)
    cfg.save()
    ok(f'{a.key} = {site_settings.get(cfg, a.key)!r}')
    return 0


def cmd_glyphs(a, ops: Ops) -> int:
    own = glyphs.for_site(ops.project.site_dir)
    if a.action == 'list':
        names = [n for n in own.names() if all(w in n for w in a.names)]
        width, per = max(map(len, names), default=0) + 2, max(1, shutil.get_terminal_size().columns // (max(map(len, names), default=0) + 2))
        for i in range(0, len(names), per):
            print(''.join(f'{n:{width}}' for n in names[i : i + per]).rstrip())
        if not names:
            print('none by that name')
        return 0
    if a.action == 'check':
        problems = own.check()
        for p in problems:
            warn(p)
        if not problems:
            ok(f'{len(own.names())} glyphs')
        return 1 if problems else 0
    if a.action == 'brands':
        try:
            added, kept, missing = glyphs.install_brands(ops.project.site_dir, a.names, a.force)
        except glyphs.GlyphError as exc:
            fail(str(exc))
            return 2
        except OSError as exc:
            fail(f'could not fetch the marks: {exc}')
            return 1
        if added:
            ok(f'added {len(added)}: {", ".join(added)}')
        if kept:
            print(f'already there, kept (--force replaces them): {", ".join(kept)}')
        for n in missing:
            warn(f'{n}: not in the package; take it from its owner\'s kit with: pressroom glyphs brand {n} FILE.svg --kit URL')
        return 0
    if a.action == 'brand':
        if len(a.names) != 2:
            fail('glyphs brand needs a name and the file from the owner\'s brand kit')
            return 2
        try:
            path = glyphs.add_brand(ops.project.site_dir, a.names[0], Path(a.names[1]).expanduser(), a.kit or '')
        except glyphs.GlyphError as exc:
            fail(f'{a.names[1]}: {exc}')
            return 1
        ok(f'{path}: use it as {{{{< glyph "{a.names[0]}" >}}}}')
        return 0
    if not a.names:
        fail('glyphs add needs a name')
        return 2
    for n in a.names:
        ok(glyphs.place(ops.project.site_dir, n, a.colour or '', a.size or 0))
    return 0


def needs(ops: Ops, plugin: str) -> bool:
    if ops.project.enabled(plugin):
        return True
    fail(f'this site does not use the {plugin} plugin: add it to plugins in site.toml')
    return False


def cmd_catalog(a, ops: Ops) -> int:
    from ..plugins.catalog.migrate import migrate
    from ..plugins.catalog.model import KINDS, Categories, items

    if not needs(ops, 'catalog'):
        return 1
    if a.action == 'migrate':
        for line in migrate(ops.project, dry_run=a.dry_run):
            print(line)
        return 0
    cats, found = Categories.load(ops.project), items(ops.project)
    for cat in cats.all():
        print(f'{"  " * cat.depth}{c("1", cat.name)}  {cats.url(cat.path)}' + (f'  [{KINDS.get(cats.kind_of(cat.path), "?")}]' if cat.depth == 0 else ''))
        for it in (i for i in found if i.category == cat.path):
            print(f'{"  " * (cat.depth + 1)}- {it.short}  {it.url(cats)}' + (f' [{KINDS[it.override]}]' if it.override else '') + (' (draft)' if it.draft else ''))
    for it in (i for i in found if not i.category):
        print(f'- {it.short}  (no category)')
    return 0


def cmd_brand(a, ops: Ops) -> int:
    from ..plugins.brand import load
    from ..plugins.brand.model import problems

    if not needs(ops, 'brand'):
        return 1
    brand = load(ops.project)
    if brand is None:
        fail(f'no brand.toml in {ops.project.brand_dir}')
        return 1
    if a.action == 'css':
        ok(f'wrote {brand.write_css()}')
        return 0
    if a.action == 'check':
        for p in (found := problems(brand)):
            warn(p)
        if not found:
            ok('every pair of colours is readable')
        return 1 if found else 0
    print(c('1', brand.name) + f'  {ops.project.brand_dir}')
    for k, v in {**brand.colors, **{f'font {k}': v for k, v in brand.fonts.items()}}.items():
        print(f'    {k:14} {v}')
    return 0


def cmd_cutaway(a, ops: Ops) -> int:
    found = cutaway.read(Path(a.path))
    if a.url and len(found.scenes) != 1:
        fail('--url is for one scene')
        return 2
    importer = cutaway.Importer(ops)
    if found.project and not a.no_cast:
        for path in importer.cast(found):
            ok(f'wrote {rel(ops, path)}')
    channel = a.channel or next((x.get('url', '') for x in found.project.get('channels') or [] if x.get('service') == 'youtube'), '')
    if a.offline:
        channel, importer.settings = '', {**importer.settings, 'channel': ''}
    for scene in found.scenes:
        b = importer.bring(scene, channel, a.url or '', a.film, a.refresh)
        ok(f'{"wrote" if b.new else "updated"} {rel(ops, b.path)}')
        for n in b.notes:
            warn(f'  {b.scene}: {n}')
    if not found.scenes:
        warn('that project has no scenes to bring in')
    return 0


# ── server ─────────────────────────────────────────────────────────────────────────────────


def cmd_push(a, ops: Ops) -> int:
    waiting = [i for i in ops.items() if i.state == 'waiting']
    if waiting:
        warn(f'{len(waiting)} page(s) have no publish time and stay behind ({identity.COMMAND} queue)')
    changes = ops.git_changes()
    if changes:
        (fail if ops.site.deploy.get('require_commit') else warn)(f'{changes} uncommitted file(s) in {ops.project.root}')
        if ops.site.deploy.get('require_commit'):
            return 1
    if not (ops.site.deploy.get('host') or ops.site.deploy.get('ssh')):
        if not a.dry_run and not ask(f'Publish {ops.name} to {ops.site.deploy.get("target") or "(nowhere yet)"}?', a.yes):
            return 1
        return publish(ops.project, dry_run=a.dry_run, ask=answer)
    if a.dry_run:
        folder, copies = build_copies(ops.project, print)
        ok(f'{len(copies)} copies in {folder}; nothing was uploaded')
        return 0
    if not ask(f'Push {ops.name} to {ops.site.base_url}?', a.yes):
        return 1
    copies = ops.push(print)
    ok(f'{ops.site.base_url} is up to date' + (f'; {len(copies) - 1} scheduled change(s) will follow' if len(copies) > 1 else ''))
    drift_warning(ops)
    return 0


def drift_warning(ops: Ops) -> None:
    try:
        drift = ops.server_drift()
    except (DeployError, ValueError) as exc:
        warn(f'could not compare the server settings: {exc}')
        return
    if drift:
        warn(f'{drift}: {identity.COMMAND} server apply re-deploys it (CSP, names, certificates)')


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
        warn(f'  the scheduler is not installed: {identity.COMMAND} server setup')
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
        print(ops.server_config())
        return 0
    if a.action == 'apply':
        import difflib

        have = ops.server.current_config() or ''
        want = ops.server_config()
        diff = list(difflib.unified_diff(have.splitlines(), want.splitlines(), ops.server.config_file + ' (now)', 'site.toml', lineterm=''))
        include = vhost.proxy_include(ops.site.deploy)
        if not diff and include != vhost.CLOUDFLARE_INCLUDE:
            ok(f'{ops.server.config_file} is already what site.toml asks for')
            return 0
        for line in diff:
            print(c('32', line) if line.startswith('+') else c('31', line) if line.startswith('-') else line)
        if not ask(f'Write this to {ops.server.host} and reload Apache?', a.yes):
            return 1
        ok(ops.apply_server(print))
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

        ok(f'textual    {textual.__version__} ({identity.COMMAND} tui)')
    except ImportError:
        warn('textual    not installed: the tui command needs it')
    try:
        s = ops.status()
        ok(f'server     {ops.server.host}, last push {s.current or "never"}')
        if not s.cron:
            fail(f'scheduler  not installed: {identity.COMMAND} server setup')
            good = False
        drift = ops.server_drift()
        (fail if drift else ok)(f'settings   {drift + ": " + identity.COMMAND + " server apply" if drift else "as site.toml asks"}')
        good &= not drift
    except DeployError as exc:
        fail(f'server     {exc}')
        good = False
    return 0 if good else 1


def cmd_help(a, _cfg) -> int:
    from ..helpdocs import Book, command
    from ..paths import docs

    return command(Book(docs(), NAME), a.words, identity.COMMAND)


def cmd_gui(a, cfg: Config) -> int:
    try:
        from ..gui import style

        style.start(sys.argv[:1], NAME, env=identity.ENV_PREFIX)  # colours first: the window's modules read them as they load
        from ..gui.main import run
    except ImportError as exc:
        fail(f'the window needs PySide6: pip install PySide6-Essentials ({exc})')
        return 1
    return run(a.which or a.site)


def cmd_tui(_a, ops: Ops) -> int:
    try:
        from .tui import run
    except ImportError:
        fail('the full-screen interface needs textual: pip install textual')
        return 1
    return run(ops)


# ── parser ─────────────────────────────────────────────────────────────────────────────────


#: Other names for commands.
ALIASES = {'preview': ['serve'], 'push': ['publish']}
#: Commands a host application has its own way of doing.
ALONE = ('init', 'sites', 'gui')


def parser(program: str = SLUG, hosted: bool = False) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=program, description=f'{NAME} {__version__}: build, schedule and publish static sites')
    ap.add_argument('-s', '--site', default='', help=argparse.SUPPRESS if hosted else 'a site name or folder (default: the one you are in, else the last used)')
    ap.add_argument('--version', action='version', version=f'{NAME} {__version__}')
    ap.add_argument('--debug', action='store_true', help='write everything it does to a log file to send with a bug report, credentials left out; --debug=FILE picks the file')
    sub = ap.add_subparsers(dest='command', metavar='COMMAND')

    def add(name: str, fn, text: str, needs_site: bool = True):
        p = sub.add_parser(name, help=text, description=text, aliases=ALIASES.get(name, []), add_help=name != 'help')
        p.set_defaults(fn=fn, needs_site=needs_site)
        return p

    p = add('init', cmd_init, 'start a new site in a folder', False)
    p.add_argument('folder')
    p.add_argument('title')
    p.add_argument('--theme', default='standard')
    p.add_argument('--url', default='https://example.com/')
    p.add_argument('--name', help='short name for -s (default: the folder name)')
    p.add_argument('--timezone', help='e.g. America/Chicago')
    p.add_argument('--plugins', help='comma-separated: brand (colours, fonts, logos), catalog (things you sell or publish)')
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
    p.add_argument('--poster', metavar='IMAGE', help="the videos' still picture; YouTube and Vimeo videos have their own without it")
    p.add_argument('--publish', metavar='WHEN', help='now, 2027-01-07 or "2027-01-07 09:00"')
    p.add_argument('--folder', metavar='FOLDER', help='where in content/, if not at its top or in the type\'s own folder')
    p.add_argument('--draft', action='store_true')
    p.add_argument('--no-edit', action='store_true', help='do not open the editor')
    p = add('add', cmd_add, 'copy images or video into a page, or list a YouTube link')
    p.add_argument('page')
    p.add_argument('files', nargs='+')
    p.add_argument('--poster', metavar='IMAGE', help="the videos' still picture; YouTube and Vimeo videos have their own without it")
    p = add('list', cmd_list, 'list pages with their state and publish time')
    p.add_argument('section', nargs='?')
    p.add_argument('--state', choices=list(COLOURS))
    p = add('edit', cmd_edit, 'open a page in your editor')
    p.add_argument('page')

    add('tree', cmd_tree, 'the folders and pages of the site')
    p = add('folder', cmd_folder, 'make a folder for pages')
    p.add_argument('path', help='such as projects/garden')
    p.add_argument('title', nargs='?', help='its title, if the name in the path will not do')
    p = add('move', cmd_move, 'move a page or a folder into another folder; its old address redirects')
    p.add_argument('page', help='a page, or a folder such as projects/garden')
    p.add_argument('folder', help='/ for the top')
    p = add('rename', cmd_rename, 'change the file name of a page or a folder; its old address redirects')
    p.add_argument('page')
    p.add_argument('name')
    p = add('labels', cmd_labels, 'categories, tags and other labels: list, make, rename, join and file pages under them')
    p.add_argument('taxonomy', nargs='?', help='categories, tags…')
    p.add_argument('action', nargs='?', choices=['add', 'rename', 'remove', 'file', 'unfile'])
    p.add_argument('names', nargs='*', help='add NAME [DESCRIPTION], rename OLD NEW, remove NAME, file NAME PAGE…; NAME can be Projects/Garden')
    p.add_argument('--yes', '-y', action='store_true')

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

    p = add('cutaway', cmd_cutaway, 'make or update pages from a Cutaway scene or project')
    p.add_argument('path', help="a project's folder, a scene's, or a .cutaway.json file")
    p.add_argument('--url', help="the film's address, for one scene")
    p.add_argument('--channel', metavar='URL', help='look for films with no address on this YouTube channel or playlist')
    p.add_argument('--film', action='store_true', help='with no address, put the film itself in the page')
    p.add_argument('--refresh', action='store_true', help='take the title, description, cast and transcript again')
    p.add_argument('--offline', action='store_true', help='do not look anything up')
    p.add_argument('--no-cast', action='store_true', help='no pages for the cast')

    p = add('settings', cmd_settings, "show or change the site's settings")
    p.add_argument('key', nargs='?')
    p.add_argument('value', nargs='?')
    p = add('glyphs', cmd_glyphs, 'the icons pages can use; add draws one as a file')
    p.add_argument('action', nargs='?', choices=['list', 'add', 'check', 'brand', 'brands'], default='list')
    p.add_argument('names', nargs='*', help='list: parts of a name; add: names; brand: a name and the SVG from its owner\'s brand kit; brands: platforms (default: all of them)')
    p.add_argument('--kit', metavar='URL', help="brand: the brand kit's address, noted beside the mark")
    p.add_argument('--force', action='store_true', help='brands: replace marks already in the site')
    p.add_argument('--colour', '--color', help='add: #rrggbb (default: the colour of the text around it)')
    p.add_argument('--size', type=int, help='add: pixels')
    p = add('catalog', cmd_catalog, 'the things you make, sell or publish')
    p.add_argument('action', nargs='?', choices=['list', 'migrate'], default='list', help='migrate: from records/software and records/products')
    p.add_argument('--dry-run', action='store_true')
    p = add('brand', cmd_brand, 'colours, fonts and logos')
    p.add_argument('action', nargs='?', choices=['show', 'check', 'css'], default='show')

    add('check', cmd_check, 'look for missing fields, files and links')
    p = add('build', cmd_build, 'build into dist/site')
    p.add_argument('--local', action='store_true', help='relative links, into dist/site-local, to open from disk')
    p.add_argument('--at', metavar='WHEN', help='as the site will be at this time')
    p = add('preview', cmd_preview, 'serve a preview that rebuilds as you edit')
    p.add_argument('--port', type=int, default=1313)
    p.add_argument('--no-open', action='store_true')
    p.add_argument('--theme', metavar='NAME', help='show the site with another theme, without changing it')
    p = add('theme', cmd_theme, "switch the site's theme, and add its sample pages and settings the site lacks")
    p.add_argument('name', nargs='?', help='a theme; without one, the themes there are')
    p.add_argument('--no-samples', action='store_true', help='only switch; add nothing')

    p = add('push', cmd_push, 'publish, scheduled pages included')
    p.add_argument('--dry-run', action='store_true', help='build the copies without uploading')
    p.add_argument('--yes', '-y', action='store_true')
    add('status', cmd_status, 'what the server is serving and what comes next')
    p = add('rollback', cmd_rollback, 'go back to the previous push')
    p.add_argument('--yes', '-y', action='store_true')
    p = add('log', cmd_log, "the server's record of pushes and switches")
    p.add_argument('-n', type=int, default=40)
    p = add('server', cmd_server, 'setup: install the scheduler; vhost: print the Apache configuration; apply: re-deploy it to the server')
    p.add_argument('action', choices=['setup', 'vhost', 'apply'])
    p.add_argument('--yes', '-y', action='store_true')
    add('doctor', cmd_doctor, 'check the tools, the site and the server')
    add('tui', cmd_tui, 'the full-screen interface')
    p = add('gui', cmd_gui, 'the window', False)
    p.add_argument('which', nargs='?', default='', metavar='SITE')
    p = add('help', cmd_help, 'read or search the documentation', False)
    p.add_argument('words', nargs='*', metavar='PAGE|WORDS')
    if hosted:
        for name in ALONE:
            sub.choices.pop(name)
        sub._choices_actions = [x for x in sub._choices_actions if x.dest not in ALONE]
    return ap


def shows_windows() -> bool:
    """Whether there is a desktop to open a window on."""
    return not sys.platform.startswith('linux') or any(os.environ.get(name) for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'QT_QPA_PLATFORM'))


def main(argv: list[str] | None = None, host=None, program: str = SLUG, name: str = '') -> int:
    """With no arguments, the window. ``host`` is another application's project; the commands then act on it."""
    identity.COMMAND = program
    ap = parser(program, host is not None)
    argv, wanted = debuglog.take(sys.argv[1:] if argv is None else argv, identity.ENV_PREFIX)
    if wanted is not None and not debuglog.active():
        debuglog.start(wanted, NAME, __version__, config_dir(), argv)
    if not argv and host is None and shows_windows():
        argv = ['gui']
    a = ap.parse_args(argv)
    if not a.command:
        ap.print_help()
        return 2
    try:
        cfg = Config.load()
        if not a.needs_site:
            return a.fn(a, cfg)
        ops = Ops(name or host.root.name, host, cfg) if host is not None else Ops(*cfg.open(a.site), cfg)
        ops.hosted = host is not None
        return a.fn(a, ops)
    except BrokenPipeError:
        sys.stderr.close()
        return 0
    except ERRORS as exc:
        fail(str(exc))
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
