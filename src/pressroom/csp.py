"""Content-Security-Policy: what a site needs from other sites, and whether a policy allows it.

needs = Needs(); needs.add('frame-src', 'https://www.youtube-nocookie.com', 'YouTube player')
auto(needs)                      the policy the site needs, as a string
blocked(policy, needs)           what a written policy leaves out
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

YOUTUBE_IMAGES = ('https://img.youtube.com', 'https://i.ytimg.com')
CLOUDFLARE = ('https://static.cloudflareinsights.com', 'https://cloudflareinsights.com')
ANALYTICS = {'cloudflare': CLOUDFLARE}
#: directives a missing one falls back to, in order
FALLBACK = {'frame-src': ('child-src', 'default-src')}
ORDER = ('default-src', 'img-src', 'media-src', 'style-src', 'script-src', 'connect-src', 'frame-src')


@dataclass
class Needs:
    """origin -> what wants it, for each directive."""

    by: dict[str, dict[str, str]] = field(default_factory=dict)

    def add(self, directive: str, origin: str, why: str) -> None:
        self.by.setdefault(directive, {}).setdefault(origin, why)

    def analytics(self, name: str) -> None:
        for origin in ANALYTICS.get(str(name).lower(), ()):
            self.add('script-src', origin, f'{name} analytics')
            self.add('connect-src', origin, f'{name} analytics')


def origin(url: str) -> str:
    """scheme://host[:port] of a link, or '' when it is not on another site."""
    u = urlsplit(str(url).strip())
    if u.scheme not in ('http', 'https') or not u.hostname:
        return ''
    return f'{u.scheme}://{u.hostname}' + (f':{u.port}' if u.port else '')


def parse(policy: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for part in str(policy).split(';'):
        words = part.split()
        if words:
            out.setdefault(words[0].lower(), words[1:])
    return out


def _matches(source: str, url: str) -> bool:
    u = urlsplit(url)
    s = source.strip()
    if s == '*':
        return u.scheme in ('http', 'https')
    if re.fullmatch(r'[a-z][a-z0-9+.-]*:', s, re.I):
        return u.scheme == s[:-1].lower()
    if s.startswith("'"):
        return False
    m = re.fullmatch(r'(?:([a-z][a-z0-9+.-]*)://)?(\*\.)?([^/:]+)(?::(\d+|\*))?(/.*)?', s, re.I)
    if not m:
        return False
    scheme, wild, host, port, _ = m.groups()
    if scheme and scheme.lower() != u.scheme and not (scheme.lower() == 'http' and u.scheme == 'https'):
        return False
    if not scheme and u.scheme not in ('http', 'https'):
        return False
    name = (u.hostname or '').lower()
    host = host.lower()
    if wild:
        if not name.endswith('.' + host):
            return False
    elif name != host:
        return False
    if port and port != '*' and int(port) != (u.port or (443 if u.scheme == 'https' else 80)):
        return False
    return True


def allows(policy: dict[str, list[str]], directive: str, url: str) -> bool:
    for name in (directive, *FALLBACK.get(directive, ('default-src',))):
        if name in policy:
            sources = policy[name]
            return "'none'" not in sources and any(_matches(s, url) for s in sources)
    return True


def blocked(policy: str, needs: Needs) -> list[tuple[str, str, str]]:
    """(directive, origin, why) for each need a written policy leaves out."""
    parsed = parse(policy)
    return [(d, o, why) for d, wants in needs.by.items() for o, why in wants.items() if not allows(parsed, d, o)]


def auto(needs: Needs) -> str:
    """Only the site's own files, and the few other sites it uses."""
    extra = {d: list(o) for d, o in needs.by.items()}
    parts = {
        'default-src': ["'self'"],
        'img-src': ["'self'", *extra.pop('img-src', []), 'data:'],
        'style-src': ["'self'"],
        'script-src': ["'self'", *extra.pop('script-src', [])],
    }
    for d in ('media-src', 'connect-src'):
        if d in extra:
            parts[d] = ["'self'", *extra.pop(d)]
    if 'frame-src' in extra:
        parts['frame-src'] = extra.pop('frame-src')
    for d, origins in extra.items():
        parts[d] = ["'self'", *origins]
    text = '; '.join(f'{d} {" ".join(dict.fromkeys(v))}' for d, v in parts.items())
    return text + "; frame-ancestors 'none'; base-uri 'self'"
