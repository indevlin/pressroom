"""The settings of a site, as a list: the window, the command line and a host application are drawn from it.

A key is a place in site.toml; dots go into tables. Add a Setting here and it appears everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from . import schedule
from .build import BuildError, available_themes, theme_dir
from .config import SiteConfig

#: group id: (title, what it is about)
GROUPS = {
    'site': ('Name and address', ''),
    'look': ('Look', 'Colours and fonts come from the brand.'),
    'footer': ('Footer', ''),
    'publish': ('Publishing to a folder', 'For any web host. The site as it is now is copied there.'),
    'server': ('Publishing to your own server', 'Scheduled pages go live by themselves. Needs SSH, rsync and cron.'),
    'cutaway': ('Films from Cutaway', 'Used when a scene is imported.'),
}


@dataclass
class Setting:
    key: str
    label: str
    group: str = 'site'
    kind: str = 'text'  # text | flag | number | choice
    hint: str = ''
    example: str = ''
    choices: Optional[Callable[[Any], list[str]]] = None
    check: Optional[Callable[[Any, Any], None]] = None


def _zone(_host, value) -> None:
    schedule.zone(value)


def _theme(host, value) -> None:
    theme_dir(value, host.site_dir)


def _target(_host, value) -> None:
    if str(value).startswith('sftp://'):
        from .sftp import SftpError, Target

        try:
            Target.parse(value)
        except SftpError as exc:
            raise ValueError(str(exc)) from exc


ALL = [
    Setting('title', 'Site name'),
    Setting('base_url', 'Web address', example='https://www.example.com/'),
    Setting('tagline', 'Tagline', hint='A line above the front page text, on layouts that show it'),
    Setting('description', 'Description', hint='One sentence, for search engines'),
    Setting('author', 'Author'),
    Setting('timezone', 'Time zone', hint='For publish times. Empty uses this computer\'s', example='America/Chicago', check=_zone),
    Setting('language', 'Language', example='en-us'),
    Setting('theme', 'Theme', 'look', 'choice', choices=lambda host: available_themes(host.site_dir), check=_theme),
    Setting('robots', 'Let search engines list the site', 'look', 'flag'),
    Setting('search', 'A search page', 'look', 'flag', hint='At /search/, over every page and transcript. Add it to the menu'),
    Setting('header_logo', "Show the brand's logo with name in the header", 'look', 'flag', hint='In place of the site name. The mark is always the browser icon'),
    Setting('footer', 'Footer', 'footer', hint='Markdown. {Year} becomes the current year'),
    Setting('notice', 'Small print', 'footer', hint='Shown under the footer'),
    Setting('credit', 'Say the site is built with Pressroom', 'footer', 'flag', hint='A small line at the end of the footer'),
    Setting('deploy.target', 'Where it goes', 'publish', hint='sftp:// works everywhere. user@host:/folder uses rsync', example='sftp://me@example.com/var/www/site', check=_target),
    Setting('deploy.chown', 'File owner on the server', 'publish', hint='rsync only', example='www-data:www-data'),
    Setting('deploy.host', 'Server', 'server', hint='Anything ssh accepts. When set, it is used instead of the folder above', example='root@server.example'),
    Setting('deploy.name', 'Folder name there', 'server', hint='Empty uses this site\'s folder name'),
    Setting('deploy.keep', 'Pushes to keep', 'server', 'number', hint='For going back; 5 when empty'),
    Setting('deploy.require_commit', 'Refuse to publish with uncommitted files', 'server', 'flag'),
    Setting('deploy.csp', 'Content-Security-Policy', 'server', hint='auto works it out from the site. Empty sends none. Re-deploy server settings after changing it', example='auto'),
    Setting('deploy.analytics', 'Analytics', 'server', 'choice', hint='Lets Cloudflare Web Analytics through the policy', choices=lambda host: ['', 'cloudflare']),
    Setting('cutaway.channel', 'Channel or playlist', 'cutaway', hint='A film with no address yet is looked up here by its title', example='https://www.youtube.com/playlist?list=…'),
    Setting('cutaway.target', 'Which version to show', 'cutaway', hint='A Cutaway target, when a scene has several', example='youtube'),
]


def find(key: str) -> Setting:
    found = next((s for s in ALL if s.key == key), None)
    if found is None:
        raise ValueError(f'no setting called {key!r}; there is {", ".join(s.key for s in ALL)}')
    return found


def get(cfg: SiteConfig, key: str) -> Any:
    head, *rest = key.split('.')
    node: Any = getattr(cfg, head)
    for part in rest:
        node = node.get(part, '') if isinstance(node, dict) else ''
    return node


def put(host, cfg: SiteConfig, key: str, value: Any) -> None:
    """Checks a value and sets it. Empty text takes the setting out."""
    s = find(key)
    if s.kind == 'flag':
        value = value if isinstance(value, bool) else str(value).strip().lower() in ('true', 'yes', '1', 'on')
    elif s.kind == 'number' and str(value).strip():
        value = int(value)
    else:
        value = str(value).strip()
    if value not in ('', False) and s.check:
        try:
            s.check(host, value)
        except (schedule.ScheduleError, BuildError) as exc:
            raise ValueError(f'{s.label}: {exc}') from exc
    if key == 'base_url':
        value = (value or '/').rstrip('/') + '/'
    head, *rest = key.split('.')
    if not rest:
        setattr(cfg, head, value)
        return
    table = getattr(cfg, head)
    for part in rest[:-1]:
        table = table.setdefault(part, {})
    if value in ('', False):
        table.pop(rest[-1], None)
    else:
        table[rest[-1]] = value


__all__ = ['ALL', 'GROUPS', 'Setting', 'find', 'get', 'put']
