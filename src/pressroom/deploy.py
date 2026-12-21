"""Putting a site on its server.

Scheduled ([deploy] host): one complete copy of the site is built per publish time and all
of them are uploaded; pressroom-host on the server serves the one that is due. Copies share
unchanged files as hard links, here and there.

Direct ([deploy] target): the site as it is now goes to a folder with rsync.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from . import identity
from .build import Builder, Result
from .config import SITE_FILE, SiteConfig
from .paths import bundled

ROOT = '/srv/pressroom'
MAX_COPIES = 60


class DeployError(RuntimeError):
    def __init__(self, message: str, output: str = ''):
        super().__init__(message)
        self.output = output


@dataclass
class Copy:
    name: str
    when: dt.datetime
    result: Result


@dataclass
class Status:
    time: int = 0
    current: str = ''
    live: str = ''
    slots: list[tuple[int, str]] = field(default_factory=list)
    pushes: list[str] = field(default_factory=list)
    cron: bool = False
    free_kb: int = 0

    @property
    def upcoming(self) -> list[tuple[int, str]]:
        return [s for s in self.slots if s[0] > self.time]


class Server:
    """pressroom-host over ssh, using the keys and settings ssh already has."""

    def __init__(self, deploy: dict, fallback_name: str):
        self.host = str(deploy.get('host', ''))
        self.ssh = [str(x) for x in deploy.get('ssh', ['ssh'])]
        self.name = str(deploy.get('name') or fallback_name)
        self.root = str(deploy.get('root', ROOT)).rstrip('/')
        self.keep = int(deploy.get('keep', 5))
        self.helper = str(deploy.get('helper', '/usr/local/sbin/pressroom-host'))
        self.sites = str(deploy.get('sites', '/etc/apache2/sites-available')).rstrip('/')
        self.test_cmd = str(deploy.get('apache_test', 'apache2ctl configtest'))
        self.reload_cmd = str(deploy.get('apache_reload', 'systemctl reload apache2'))
        if not re.fullmatch(r'[a-z0-9][a-z0-9.-]*', self.name):
            raise DeployError(f'[deploy] name {self.name!r} may hold lower-case letters, digits, dots and hyphens')

    def argv(self, command: str) -> list[str]:
        ssh = list(self.ssh)
        if os.path.basename(ssh[0]) == 'ssh' and not any('BatchMode' in x for x in ssh):
            ssh[1:1] = ['-o', 'BatchMode=yes']
        return [*ssh, *([self.host] if self.host else []), command]

    def shell(self, command: str, stdin: Optional[bytes] = None) -> str:
        p = subprocess.run(self.argv(command), input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL, capture_output=True)
        out, err = p.stdout.decode(errors='replace'), p.stderr.decode(errors='replace').strip()
        if p.returncode in (126, 127) and self.helper in err:
            raise DeployError(f'the scheduler is not installed there yet: {identity.COMMAND} server setup', out + err)
        if p.returncode:
            raise DeployError(err.splitlines()[-1] if err else f'{self.host}: exit {p.returncode}', out + err)
        return out

    def call(self, *args: str) -> str:
        env = f'PRESSROOM_ROOT={shlex.quote(self.root)} PRESSROOM_KEEP={self.keep}'
        return self.shell(f'{env} {shlex.quote(self.helper)} ' + ' '.join(shlex.quote(a) for a in args))

    def status(self) -> Status:
        s = Status()
        for line in self.call('status', self.name).splitlines():
            key, _, value = line.partition('=')
            if key == 'slot':
                when, copy = value.split()
                s.slots.append((int(when), copy))
            elif key == 'push':
                s.pushes.append(value)
            elif key == 'cron':
                s.cron = value == 'yes'
            elif key in ('time', 'free_kb'):
                setattr(s, key, int(value or 0))
            elif key in ('current', 'live'):
                setattr(s, key, value)
        return s

    def upload(self, folder: Path, log: Callable[[str], None]) -> str:
        ident, _, previous = self.call('begin', self.name).strip().partition(' ')
        base = f'{self.root}/{self.name}/pushes'
        dest = f'{base}/.{ident}/'
        cmd = ['rsync', '-rltH', '--checksum', '--stats']
        if previous:
            cmd.append(f'--link-dest={base}/{previous}')
        if self.local:
            cmd += [f'{folder}/', dest]
        else:
            shell = self.argv('')[:-2]
            cmd += ['-e', ' '.join(shlex.quote(x) for x in shell), f'{folder}/', f'{self.host}:{dest}']
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode:
            raise DeployError('upload failed: ' + (p.stderr.strip().splitlines() or ['rsync gave no reason'])[-1], p.stderr)
        sent = re.search(r'Total transferred file size: ([\d,.]+)', p.stdout)
        log(f'uploaded {size(int(re.sub(r"[,.]", "", sent.group(1))) if sent else 0)} of new files')
        return self.call('commit', self.name, ident).strip()

    @property
    def local(self) -> bool:
        """True when the transport is a shell on this machine (tests)."""
        return os.path.basename(self.ssh[0]) != 'ssh'

    @property
    def config_file(self) -> str:
        """The site's Apache configuration on the server."""
        return f'{self.sites}/{self.name}.conf'

    def current_config(self) -> Optional[str]:
        """The configuration the server has now; None when it has none."""
        out = self.shell(f'cat {shlex.quote(self.config_file)} 2>/dev/null || echo __none__')
        return None if out == '__none__\n' else out

    def write_file(self, path: str, text: str, then: str = '') -> None:
        q = shlex.quote(path)
        self.shell(f'cat > {q}.new && mv {q}.new {q}' + (f' && {then}' if then else ''), text.encode())

    def apply_config(self, text: str) -> str:
        """Writes the site's configuration, checks Apache accepts it, and reloads; puts the old one back if not."""
        f = shlex.quote(self.config_file)
        site = shlex.quote(self.name)
        script = f"""set -e
had=0
if [ -f {f} ]; then cp -p {f} {f}.pressroom-old; had=1; fi
cat > {f}.new
mv {f}.new {f}
command -v a2ensite >/dev/null && a2ensite -q {site} >/dev/null 2>&1 || true
if ! out=$({self.test_cmd} 2>&1); then
  if [ $had = 1 ]; then mv {f}.pressroom-old {f}; else rm -f {f}; command -v a2dissite >/dev/null && a2dissite -q {site} >/dev/null 2>&1 || true; fi
  printf '%s\\n' "$out" >&2
  echo 'Apache did not accept it, so the server keeps what it had' >&2
  exit 1
fi
rm -f {f}.pressroom-old
{self.reload_cmd}
"""
        self.shell(script, text.encode())
        return f'wrote {self.config_file} on {self.host or "this machine"} and reloaded Apache'

    def setup(self) -> str:
        """Installs or updates the helper and its cron entry."""
        script = bundled('host', 'pressroom-host').read_bytes()
        helper = shlex.quote(self.helper)
        self.shell(f'cat > {helper}.new && chmod 755 {helper}.new && mv {helper}.new {helper}', script)
        cron = f'# Switches scheduled sites to the copy that is due.\n* * * * * root PRESSROOM_ROOT={self.root} {self.helper} tick >/dev/null 2>&1\n'
        self.shell('cat > /etc/cron.d/pressroom && chmod 644 /etc/cron.d/pressroom', cron.encode())
        return f'installed {self.helper} and /etc/cron.d/pressroom on {self.host}'


def size(n: float) -> str:
    for unit in ('B', 'KB', 'MB'):
        if n < 1000:
            return f'{n:.0f} {unit}' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1000
    return f'{n:.1f} GB'


def settings(host) -> SiteConfig:
    return SiteConfig.load(host.site_dir / SITE_FILE)


def server_for(host) -> Server:
    cfg = settings(host)
    if not cfg.deploy.get('host') and not cfg.deploy.get('ssh'):
        raise DeployError('site.toml has no [deploy] host')
    return Server(cfg.deploy, re.sub(r'[^a-z0-9.-]', '', host.root.name.lower()) or 'site')


def build_copies(host, log: Callable[[str], None] = lambda s: None, now: Optional[dt.datetime] = None) -> tuple[Path, list[Copy]]:
    """dist/push/: r0 as of now, then one copy per later publish time, and the schedule."""
    now = now or dt.datetime.now(dt.timezone.utc)
    final, fresh = host.dist_dir / 'push', host.dist_dir / 'push.new'
    if fresh.exists():
        shutil.rmtree(fresh)
    first = Builder(host, now=now)
    points, tz = first.change_points(), first.tz
    if len(points) > MAX_COPIES - 1:
        log(f'{len(points)} publish times are queued; this push carries the first {MAX_COPIES - 1}')
        points = points[: MAX_COPIES - 1]
    copies, before = [], final / 'r0' if (final / 'r0').is_dir() else None
    for n, when in enumerate([now, *points]):
        out = fresh / f'r{n}'
        result = Builder(host, now=when, out=out, link_from=before).build()
        copies.append(Copy(f'r{n}', when, result))
        before = out
        for w in result.warnings if n == 0 else []:
            log(f'  ! {w}')
        log(f'built r{n}: {result.pages} pages, ' + ('live now' if n == 0 else f'live at {when.astimezone(tz):%a %d %b %H:%M}'))
    (fresh / 'schedule').write_text(''.join(f'{int(c.when.timestamp())} {c.name}\n' for c in copies), encoding='utf-8')
    if final.exists():
        shutil.rmtree(final)
    fresh.rename(final)
    return final, copies


def push(host, log: Callable[[str], None] = print) -> list[Copy]:
    server = server_for(host)
    if not shutil.which('rsync'):
        raise DeployError('rsync is not installed')
    folder, copies = build_copies(host, log)
    log(server.upload(folder, log))
    return copies


def publish(host, dry_run: bool = False, log: Callable[[str], None] = print, ask=None) -> int:
    """Publishes by whichever method site.toml sets. Returns an exit code."""
    cfg = settings(host)
    if cfg.deploy.get('host') or cfg.deploy.get('ssh'):
        try:
            if dry_run:
                build_copies(host, log)
            else:
                push(host, log)
        except DeployError as exc:
            log(f'{exc}')
            return 1
        return 0
    target = cfg.deploy.get('target')
    if not target:
        log('Nothing to publish to: set [deploy] host or target in site.toml.')
        return 1
    builder = Builder(host)
    waiting = builder.change_points()
    result = builder.build()
    for w in result.warnings:
        log(f'  ! {w}')
    if waiting:
        log(f'  ! {len(waiting)} scheduled change(s) are left out; publish again when they are due, or use [deploy] host')
    if str(target).startswith('sftp://'):
        from . import sftp

        try:
            sent, deleted = sftp.send(result.out, sftp.Target.parse(str(target)), log, dry_run, ask)
        except sftp.SftpError as exc:
            log(f'{exc}')
            return 1
        if not dry_run:
            log(f'{cfg.base_url} is up to date: {sent} sent, {deleted} deleted')
        return 0
    rsync = shutil.which('rsync')
    if not rsync:
        log(f'rsync is not installed; the finished site is in {result.out}. A target starting sftp:// works without it')
        return 1
    cmd = [rsync, *cfg.deploy.get('options', ['-az', '--delete'])]
    if cfg.deploy.get('chown'):
        cmd.append(f'--chown={cfg.deploy["chown"]}')
    if dry_run:
        cmd += ['--dry-run', '--itemize-changes']
    cmd += [str(result.out) + '/', target]
    log(' '.join(cmd))
    return subprocess.call(cmd)
