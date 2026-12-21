"""Publishing over SFTP: no rsync, no shell on the server. Works the same on every platform.

    [deploy]
    target = "sftp://user@host:22/var/www/example.com"

The server keeps .pressroom.json, a list of what was sent and its digests. The next push sends
only what changed and deletes only what it had sent before; nothing else there is touched.
Pages go last, so a visitor never gets a page whose files are missing.
"""

from __future__ import annotations

import hashlib
import json
import os
import posixpath
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import unquote, urlsplit

from .identity import ENV_PREFIX

LIST = '.pressroom.json'
#: ask(question, secret) -> answer, or None to give up.
Ask = Callable[[str, bool], Optional[str]]


class SftpError(RuntimeError):
    pass


@dataclass
class Target:
    host: str
    folder: str
    user: str = ''
    port: int = 22

    @classmethod
    def parse(cls, text: str) -> 'Target':
        u = urlsplit(text)
        folder = unquote(u.path).rstrip('/')
        if u.scheme != 'sftp' or not u.hostname or not folder:
            raise SftpError(f'{text!r} is not sftp://user@host/folder')
        if u.password:
            raise SftpError(f'leave the password out of site.toml; it is asked for, or read from ${ENV_PREFIX}_SFTP_PASSWORD')
        # /~/site is below the home folder
        return cls(u.hostname, folder.removeprefix('/~/') if folder.startswith('/~/') else folder, unquote(u.username or ''), u.port or 22)


def digests(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob('*')) if p.is_file()}


def connect(target: Target, ask: Optional[Ask] = None):
    import paramiko

    class Known(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            said = ask(f'{hostname} is new here. Its key is {key.get_name()} {key.fingerprint}. Trust it? (yes/no)', False) if ask else None
            if str(said or '').strip().lower() not in ('y', 'yes'):
                raise SftpError(f'{hostname} is not in known_hosts: connect once with ssh, or answer yes when asked')
            client.get_host_keys().add(hostname, key.get_name(), key)
            path = Path.home() / '.ssh' / 'known_hosts'
            path.parent.mkdir(mode=0o700, exist_ok=True)
            with path.open('a', encoding='utf-8') as f:
                f.write(f'{hostname} {key.get_name()} {key.get_base64()}\n')

    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(Known())
    host, user, port, keys = target.host, target.user, target.port, None
    config = Path.home() / '.ssh' / 'config'
    if config.is_file():
        found = paramiko.SSHConfig.from_path(str(config)).lookup(host)
        host, user, port = found.get('hostname', host), user or found.get('user', ''), port if port != 22 else int(found.get('port', 22))
        keys = [k for k in found.get('identityfile', []) if Path(k).is_file()] or None
    args = {'hostname': host, 'port': port, 'username': user or None, 'key_filename': keys, 'timeout': 20}
    try:
        try:
            from indevlin.appkit import debuglog

            debuglog.secret(os.environ.get(f'{ENV_PREFIX}_SFTP_PASSWORD'))
            client.connect(**args, password=os.environ.get(f'{ENV_PREFIX}_SFTP_PASSWORD'))
        except (paramiko.AuthenticationException, paramiko.SSHException) as exc:
            if isinstance(exc, paramiko.BadHostKeyException):
                raise SftpError(f'{host} answered with a different key than before. Stop until you know why') from exc
            password = ask(f'Password for {user or "you"} at {host}', True) if ask else None
            if not password:
                raise SftpError(f'{host} did not accept your keys, and no password was given') from exc
            client.connect(**args, password=password, allow_agent=False, look_for_keys=False)
    except paramiko.AuthenticationException as exc:
        raise SftpError(f'{host} did not accept that password') from exc
    except (OSError, paramiko.SSHException) as exc:
        raise SftpError(f'{host}: {exc}') from exc
    return client


def send(folder: Path, target: Target, log: Callable[[str], None] = print, dry_run: bool = False, ask: Optional[Ask] = None, client=None) -> tuple[int, int]:
    """Makes the server's copy match ``folder``. Returns how many files were sent and deleted."""
    own = client is None
    client = client or connect(target, ask)
    sftp = None
    try:
        sftp = client.open_sftp()
        here = digests(folder)
        try:
            with sftp.open(posixpath.join(target.folder, LIST)) as f:
                there = json.loads(f.read().decode('utf-8'))['files']
        except (OSError, ValueError, KeyError):
            there = {}
        changed = sorted((n for n, d in here.items() if there.get(n) != d), key=lambda n: (n.endswith(('.html', '.xml', '.json')), n))
        gone = sorted(n for n in there if n not in here and not n.startswith(('/', '..')) and '/../' not in n)
        log(f'{len(changed)} to send, {len(gone)} to delete, {len(here) - len(changed)} unchanged')
        if dry_run:
            for n in changed:
                log(f'  send    {n}')
            for n in gone:
                log(f'  delete  {n}')
            return len(changed), len(gone)
        made: set[str] = set()

        def folder_for(path: str) -> None:
            parent = posixpath.dirname(path)
            if not parent or parent in made or parent == '/':
                return
            try:
                if stat.S_ISDIR(sftp.stat(parent).st_mode):
                    made.add(parent)
                    return
            except OSError:
                pass
            folder_for(parent)
            sftp.mkdir(parent)
            made.add(parent)

        def put(data: bytes, path: str) -> None:
            folder_for(path)
            part = f'{path}.part'
            with sftp.open(part, 'wb') as f:
                f.set_pipelined(True)
                f.write(data)
            try:
                sftp.posix_rename(part, path)
            except OSError:
                try:
                    sftp.remove(path)
                except OSError:
                    pass
                sftp.rename(part, path)

        for n, name in enumerate(changed, 1):
            put((folder / name).read_bytes(), posixpath.join(target.folder, name))
            if n % 25 == 0 or n == len(changed):
                log(f'  {n}/{len(changed)}')
        for name in gone:
            try:
                sftp.remove(posixpath.join(target.folder, name))
            except OSError:
                continue
            parent = posixpath.dirname(name)
            while parent:
                try:
                    sftp.rmdir(posixpath.join(target.folder, parent))
                except OSError:
                    break
                parent = posixpath.dirname(parent)
        put(json.dumps({'format': 1, 'files': here}).encode(), posixpath.join(target.folder, LIST))
        return len(changed), len(gone)
    except OSError as exc:
        raise SftpError(f'{target.host}: {exc}') from exc
    finally:
        if sftp:
            sftp.close()
        if own:
            client.close()
