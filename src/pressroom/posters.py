"""The picture a video site shows for a video, linked rather than copied, so a page follows it when it changes there.

YouTube's is a fixed address: maxresdefault when the video has one, else hqdefault.
Vimeo's comes from its oEmbed answer. Twitch, TikTok and Instagram give none without an account.
Answers are kept in the build cache for a day. PRESSROOM_OFFLINE=1 asks nothing.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from . import embeds

KEEP = 86400
#: where each service's pictures come from, for a Content-Security-Policy
ORIGINS = {'youtube': ('https://i.ytimg.com', 'https://img.youtube.com'), 'vimeo': ('https://i.vimeocdn.com',)}
AGENT = {'User-Agent': 'pressroom'}


def fallback(e: embeds.Embed) -> str:
    return f'https://i.ytimg.com/vi/{e.id}/hqdefault.jpg' if e.service == 'youtube' else ''


def offline() -> bool:
    return os.environ.get('PRESSROOM_OFFLINE', '').strip() not in ('', '0')


def ask(e: embeds.Embed, link: str, timeout: float = 5) -> Optional[str]:
    """The service's picture now; None when it couldn't be asked."""
    if offline():
        return None
    try:
        if e.service == 'youtube':
            best = f'https://i.ytimg.com/vi/{e.id}/maxresdefault.jpg'
            try:
                with urllib.request.urlopen(urllib.request.Request(best, method='HEAD', headers=AGENT), timeout=timeout):
                    return best
            except urllib.error.HTTPError as exc:
                return fallback(e) if exc.code == 404 else None
        if e.service == 'vimeo':
            q = urllib.parse.urlencode({'url': link, 'width': 1280})
            with urllib.request.urlopen(urllib.request.Request(f'https://vimeo.com/api/oembed.json?{q}', headers=AGENT), timeout=timeout) as r:
                return str(json.load(r).get('thumbnail_url') or '')
    except (OSError, ValueError):
        return None
    return ''


class Posters:
    def __init__(self, cache_dir: Path):
        self.file = Path(cache_dir) / 'posters.json'
        try:
            self.known: dict = json.loads(self.file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            self.known = {}

    def of(self, link) -> str:
        """The picture for a video link; '' for a service that has none, or for anything else."""
        e = embeds.find(link)
        if not e:
            return ''
        key = f'{e.service}:{e.id}'
        hit = self.known.get(key)
        if hit and time.time() - hit.get('at', 0) < KEEP:
            return hit['url']
        url = ask(e, str(link))
        if url is None:
            return hit['url'] if hit else fallback(e)
        self.known[key] = {'url': url, 'at': time.time()}
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps(self.known, indent=1), encoding='utf-8')
        except OSError:
            pass
        return url
