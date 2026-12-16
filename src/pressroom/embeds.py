"""Links to videos on other sites, and the player each one gets in a page.

find(link, base_url) returns an Embed for YouTube, Twitch, TikTok, Instagram and Vimeo, or None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, quote, urlsplit

from . import youtube

NAMES = {'youtube': 'YouTube', 'twitch': 'Twitch', 'tiktok': 'TikTok', 'instagram': 'Instagram', 'vimeo': 'Vimeo'}


@dataclass
class Embed:
    service: str
    id: str
    src: str
    tall: bool = False

    @property
    def name(self) -> str:
        return NAMES[self.service]

    @property
    def origin(self) -> str:
        """What a Content-Security-Policy has to allow in frame-src."""
        return '/'.join(self.src.split('/')[:3])


def parents(base_url: str) -> str:
    """Twitch plays only on the domains its address names."""
    host = urlsplit(base_url).hostname or 'localhost'
    bare = host.removeprefix('www.')
    names = [host] if bare == 'localhost' or re.fullmatch(r'[\d.]+', bare) else [bare, f'www.{bare}']
    return ''.join(f'&parent={n}' for n in dict.fromkeys([*names, 'localhost']))


def find(link, base_url: str = '') -> Optional[Embed]:
    found = youtube.video_id(link)
    if found:
        return Embed('youtube', found, youtube.player(link), '/shorts/' in str(link))
    try:
        u = urlsplit(str(link or '').strip())
    except ValueError:
        return None
    if u.scheme not in ('http', 'https') or not u.hostname:
        return None
    host = re.sub(r'^(www|m)\.', '', u.hostname)
    parts = [quote(p, safe='') for p in u.path.split('/') if p]
    if host == 'twitch.tv' and len(parts) > 1 and parts[0] == 'videos' and parts[1].isdigit():
        return Embed('twitch', parts[1], f'https://player.twitch.tv/?video={parts[1]}{parents(base_url)}&autoplay=false')
    clip = parts[0] if host == 'clips.twitch.tv' and parts else parts[2] if host == 'twitch.tv' and len(parts) > 2 and parts[1] == 'clip' else ''
    if re.fullmatch(r'[\w-]+', clip) and clip != 'embed':
        return Embed('twitch', clip, f'https://clips.twitch.tv/embed?clip={clip}{parents(base_url)}&autoplay=false')
    if host == 'tiktok.com' and len(parts) > 2 and parts[1] == 'video' and parts[2].isdigit():
        return Embed('tiktok', parts[2], f'https://www.tiktok.com/player/v1/{parts[2]}', True)
    if host == 'instagram.com':
        at = next((n for n, p in enumerate(parts) if p in ('reel', 'reels', 'p', 'tv')), None)
        code = parts[at + 1] if at is not None and len(parts) > at + 1 else ''
        if re.fullmatch(r'[\w-]+', code):
            return Embed('instagram', code, f'https://www.instagram.com/{"p" if parts[at] == "p" else "reel"}/{code}/embed/', True)
    if host in ('vimeo.com', 'player.vimeo.com'):
        number = next((p for p in parts if p.isdigit()), '')
        key = parse_qs(u.query).get('h', [''])[0] or (parts[1] if host == 'vimeo.com' and len(parts) == 2 and parts[0] == number else '')
        if number:
            return Embed('vimeo', number, f'https://player.vimeo.com/video/{number}' + (f'?h={quote(key)}' if re.fullmatch(r'\w+', key) else ''))
    return None


def playlist(link) -> str:
    """A YouTube channel's or playlist's feed address; a @handle's is looked up by feed_for."""
    u = urlsplit(str(link or '').strip())
    if u.hostname not in youtube.HOSTS:
        return ''
    listed = parse_qs(u.query).get('list', [''])[0]
    if re.fullmatch(r'[\w-]{10,}', listed):
        return f'https://www.youtube.com/feeds/videos.xml?playlist_id={listed}'
    m = re.match(r'/channel/(UC[\w-]{22})', u.path)
    return f'https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}' if m else ''
