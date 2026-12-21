"""Videos from elsewhere, glyphs, and SFTP against a server in this process."""

from __future__ import annotations

import os
import socket
import threading

import pytest

from pressroom import embeds, glyphs
from pressroom.build import Builder
from pressroom.deploy import publish

LINKS = {
    'https://youtu.be/aBcDeFgHiJk?t=1m30s': ('youtube', 'https://www.youtube-nocookie.com/embed/aBcDeFgHiJk?rel=0&start=90', False),
    'https://www.youtube.com/shorts/aBcDeFgHiJk': ('youtube', 'https://www.youtube-nocookie.com/embed/aBcDeFgHiJk?rel=0', True),
    'https://www.twitch.tv/videos/123456': ('twitch', 'https://player.twitch.tv/?video=123456&parent=t.example&parent=www.t.example&parent=localhost&autoplay=false', False),
    'https://clips.twitch.tv/BraveOwl-x1': ('twitch', 'https://clips.twitch.tv/embed?clip=BraveOwl-x1&parent=t.example&parent=www.t.example&parent=localhost&autoplay=false', False),
    'https://www.tiktok.com/@example/video/7300000000000000000': ('tiktok', 'https://www.tiktok.com/player/v1/7300000000000000000', True),
    'https://www.instagram.com/example/reel/AbC_1-2/': ('instagram', 'https://www.instagram.com/reel/AbC_1-2/embed/', True),
    'https://vimeo.com/76979871': ('vimeo', 'https://player.vimeo.com/video/76979871', False),
}


@pytest.mark.parametrize('link', LINKS)
def test_players(link):
    found = embeds.find(link, 'https://t.example/')
    assert (found.service, found.src, found.tall) == LINKS[link]


@pytest.mark.parametrize('link', ['', None, 'javascript:alert(1)', 'https://youtube.com.evil.example/watch?v=aBcDeFgHiJk', 'https://tiktok.com/@a/video/1"><script>', 'film.mp4', 'http://[bad'])
def test_anything_else_is_left_alone(link):
    assert embeds.find(link) is None


def test_channels_and_playlists():
    assert embeds.playlist('https://www.youtube.com/playlist?list=PL0123456789').endswith('playlist_id=PL0123456789')
    assert embeds.playlist('https://www.youtube.com/channel/UC' + 'a' * 22).endswith('channel_id=UC' + 'a' * 22)
    assert embeds.playlist('https://example.com/playlist?list=PL0123456789') == ''


def test_a_sites_own_glyph_is_drawn_and_checked(make):
    project, put = make('standard')
    put('glyphs/kettle.svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/></svg>')
    put('glyphs/bad.svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><script>x</script></svg>')
    put('content/about.md', '---\ntitle: A\n---\n{{< glyph "kettle" >}}\n')
    own = glyphs.for_site(project.site_dir)
    assert 'kettle' in own.names() and 'bad' in own.check()[0]
    Builder(project).build()
    assert '<circle' in (project.dist_dir / 'site/about/index.html').read_text()
    assert glyphs.place(project.site_dir, 'kettle', '#2d5f8a', 48) == '/images/glyphs/kettle-2d5f8a.svg'
    text = (project.site_dir / 'static/images/glyphs/kettle-2d5f8a.svg').read_text()
    assert 'stroke="#2d5f8a"' in text and 'width="48"' in text and 'currentColor' not in text
    for name, colour in (('../x', ''), ('kettle', 'red;}'), ('nothing', '')):
        with pytest.raises(glyphs.GlyphError):
            glyphs.place(project.site_dir, name, colour)


def test_every_built_in_glyph_passes_its_own_check():
    assert glyphs.Glyphs().check() == [] and len(glyphs.Glyphs().names()) > 180


def test_a_brand_mark_is_tidied_from_its_owners_file(make, tmp_path):
    project, _ = make('standard')
    kit = tmp_path / 'kit.svg'
    kit.write_text('<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="24px" height="24px"><title>T</title>'
                   '<defs><style>.a{fill:red}</style></defs><g class="a"><path style="fill:red" fill-rule="evenodd" d="M2 2h20v20H2z"/></g></svg>')
    path = glyphs.add_brand(project.site_dir, 'demo', kit, 'https://example.org/kit')
    text = path.read_text()
    assert 'viewBox="0 0 24 24"' in text and 'style' not in text and 'class' not in text and 'fill-rule="evenodd"' in text
    assert 'https://example.org/kit' in (path.parent / 'SOURCES.txt').read_text()
    assert 'fill="currentColor"' in glyphs.for_site(project.site_dir).svg('demo')
    kit.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path transform="scale(2)" d="M0 0h1v1z"/></svg>')
    with pytest.raises(glyphs.GlyphError, match='transform'):
        glyphs.add_brand(project.site_dir, 'other', kit)


def test_nothing_built_names_its_maker_with_the_credit_off(make):
    project, put = make('webcomic')
    put('content/_index.md', '---\ntitle: T\n---\n')
    put('content/comic/a/index.md', '---\ntitle: A\ndate: 2026-01-01\nepisode: 1\n---\nhello\n')
    (cfg := project.config()).credit = False
    cfg.save()
    Builder(project).build()
    for f in (project.dist_dir / 'site').rglob('*'):
        if f.is_file():
            assert b'pressroom' not in f.read_bytes().lower(), f


@pytest.fixture
def sftp_server(tmp_path, monkeypatch):
    """An SSH server on this machine that takes one password and serves tmp_path/host."""
    paramiko = pytest.importorskip('paramiko')
    root = tmp_path / 'host'
    root.mkdir()
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.delenv('SSH_AUTH_SOCK', raising=False)

    class Handle(paramiko.SFTPHandle):
        def stat(self):
            return paramiko.SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))

    class Files(paramiko.SFTPServerInterface):
        def real(self, path):
            return str(root) + self.canonicalize(path)

        def guard(self, fn, *a):
            try:
                fn(*a)
            except OSError as exc:
                return paramiko.SFTPServer.convert_errno(exc.errno)
            return paramiko.SFTP_OK

        def stat(self, path):
            try:
                return paramiko.SFTPAttributes.from_stat(os.stat(self.real(path)))
            except OSError as exc:
                return paramiko.SFTPServer.convert_errno(exc.errno)

        lstat = stat

        def open(self, path, flags, attr):
            try:
                fd = os.open(self.real(path), flags, 0o644)
            except OSError as exc:
                return paramiko.SFTPServer.convert_errno(exc.errno)
            f = os.fdopen(fd, 'r+b' if flags & (os.O_WRONLY | os.O_RDWR) else 'rb') if flags & os.O_RDWR or not flags & os.O_WRONLY else os.fdopen(fd, 'wb')
            h = Handle(flags)
            h.readfile = h.writefile = f
            return h

        def remove(self, path):
            return self.guard(os.remove, self.real(path))

        def rename(self, a, b):
            return paramiko.SFTP_FAILURE if os.path.exists(self.real(b)) else self.guard(os.rename, self.real(a), self.real(b))

        def mkdir(self, path, attr):
            return self.guard(os.mkdir, self.real(path))

        def rmdir(self, path):
            return self.guard(os.rmdir, self.real(path))

    class Login(paramiko.ServerInterface):
        def check_auth_password(self, user, password):
            return paramiko.AUTH_SUCCESSFUL if (user, password) == ('me', 'kettle') else paramiko.AUTH_FAILED

        def get_allowed_auths(self, user):
            return 'password'

        def check_channel_request(self, kind, chanid):
            return paramiko.OPEN_SUCCEEDED

    key = paramiko.RSAKey.generate(2048)
    listener = socket.create_server(('127.0.0.1', 0))
    running = []

    def serve():
        while True:
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            t = paramiko.Transport(conn)
            t.add_server_key(key)
            t.set_subsystem_handler('sftp', paramiko.SFTPServer, Files)
            t.start_server(server=Login())
            running.append(t)

    threading.Thread(target=serve, daemon=True).start()
    yield root, listener.getsockname()[1]
    listener.close()
    for t in running:
        t.close()


def test_publishing_by_sftp(make, sftp_server):
    root, port = sftp_server
    project, put = make('standard', f'[deploy]\ntarget = "sftp://me@127.0.0.1:{port}/www/site"\n')
    put('content/_index.md', '---\ntitle: T\n---\nhello\n')
    page = put('content/about.md', '---\ntitle: About\n---\nfirst\n')
    (root / 'www').mkdir()
    said, asked = [], []

    def ask(question, secret):
        asked.append(secret)
        return 'kettle' if secret else 'yes'

    assert publish(project, dry_run=True, log=said.append, ask=ask) == 0 and not (root / 'www/site').exists()
    assert asked == [False, True]
    assert publish(project, log=said.append, ask=ask) == 0, said
    assert asked == [False, True, True]  # the host is known now
    site = root / 'www/site'
    built = {p.relative_to(project.dist_dir / 'site') for p in (project.dist_dir / 'site').rglob('*') if p.is_file()}
    assert {p.relative_to(site) for p in site.rglob('*') if p.is_file()} - {(site / '.pressroom.json').relative_to(site)} == built
    (site / 'theirs.txt').write_text('mine')
    page.unlink()
    put('content/_index.md', '---\ntitle: T\n---\nchanged\n')
    said.clear()
    assert publish(project, log=said.append, ask=ask) == 0
    assert not (site / 'about').exists() and (site / 'theirs.txt').is_file() and 'changed' in (site / 'index.html').read_text()
    assert any('unchanged' in s for s in said)


def test_sftp_stops_without_an_answer(make, sftp_server):
    _, port = sftp_server
    project, put = make('standard', f'[deploy]\ntarget = "sftp://me@127.0.0.1:{port}/www"\n')
    put('content/_index.md', '---\ntitle: T\n---\n')
    said = []
    assert publish(project, log=said.append) == 1 and 'known_hosts' in said[-1]
    said.clear()
    assert publish(project, log=said.append, ask=lambda q, secret: 'wrong' if secret else 'yes') == 1 and 'password' in said[-1]


def test_the_brand_marks_are_made_from_the_package(tmp_path):
    import io
    import json
    import tarfile

    box = io.BytesIO()
    with tarfile.open(fileobj=box, mode='w:gz') as tar:
        def put(name, text):
            data = text.encode()
            info = tarfile.TarInfo(f'package/{name}')
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        put('data/simple-icons.json', json.dumps([{'slug': 'kofi', 'title': 'Ko-fi', 'guidelines': 'https://more.ko-fi.com/brand-assets'},
                                                   {'slug': 'discord', 'title': 'Discord', 'source': 'https://discord.com/branding', 'license': {'type': 'custom'}}]))
        for slug in ('kofi', 'discord'):
            put(f'icons/{slug}.svg', '<svg role="img" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><title>T</title><path d="M2 2h20v20H2z"/></svg>')
    version, drawn, left = glyphs.bundle_brands(tmp_path, fetch=lambda: ('1.0', box.getvalue()))
    assert version == '1.0' and drawn == ['ko-fi'] and 'discord' in left and 'linkedin' in left
    assert '| ko-fi | Ko-fi | https://more.ko-fi.com/brand-assets | CC0-1.0 |' in (tmp_path / 'SOURCES.txt').read_text()
    assert 'title' not in (tmp_path / 'ko-fi.svg').read_text()


def test_the_platform_marks_come_with_it(make):
    names = glyphs.Glyphs().names()
    assert {'ko-fi', 'discord', 'youtube', 'github', 'x', 'bluesky'} <= set(names) and 'linkedin' not in names
    project, put = make('standard', '[owner]\nname = "I"\nsocial = { kofi = "https://ko-fi.com/indevlin" }\n')
    put('content/_index.md', '---\ntitle: Home\n---\n{{< business >}}\n')
    from pressroom.build import Builder

    home = (Builder(project).build().out / 'index.html').read_text()
    assert '<dt><svg class="glyph"' in home and 'Ko-fi</dt>' in home
