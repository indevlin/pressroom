'''YouTube links: finding the video in one, and its player's address.'''

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

HOSTS = ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtube-nocookie.com', 'www.youtube-nocookie.com')
PLAYER = 'https://www.youtube-nocookie.com'


def video_id(link) -> str:
    '''The id in a watch, share, Shorts, live or embed link; empty for anything else.'''
    try:
        u = urlsplit(str(link or '').strip())
    except ValueError:
        return ''
    if u.scheme not in ('http', 'https'):
        return ''
    parts = [p for p in u.path.split('/') if p]
    found = ''
    if u.hostname == 'youtu.be':
        found = parts[0] if parts else ''
    elif u.hostname in HOSTS:
        if parts[:1] == ['watch']:
            found = parse_qs(u.query).get('v', [''])[0]
        elif len(parts) > 1 and parts[0] in ('shorts', 'live', 'embed'):
            found = parts[1]
    return found if re.fullmatch(r'[\w-]{11}', found) else ''


def player(link) -> str:
    '''The address for an iframe, or empty when the link isn't a video.'''
    found = video_id(link)
    return f'{PLAYER}/embed/{found}?rel=0' if found else ''
