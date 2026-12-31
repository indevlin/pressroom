import pytest

from pressroom import csp, youtube
from pressroom.admin.cli import main
from pressroom.admin.config import Config
from pressroom.admin.ops import OpError, Ops
from pressroom.build import Builder
from pressroom.docfile import DocFile

ID = 'aB3_-xyz789'
LINK = f'https://youtu.be/{ID}?si=abc'


@pytest.mark.parametrize('link', [LINK, f'https://www.youtube.com/watch?v={ID}&t=4', f'https://m.youtube.com/shorts/{ID}', f'https://youtube.com/live/{ID}/', f'https://www.youtube-nocookie.com/embed/{ID}'])
def test_every_kind_of_link(link):
    assert youtube.video_id(link) == ID and youtube.player(link) == f'https://www.youtube-nocookie.com/embed/{ID}?rel=0' + ('&start=4' if 't=4' in link else '')


@pytest.mark.parametrize('link', ['', None, 'p.png', ID, 'https://www.youtube.com/@example', 'https://youtu.be/short', f'https://evil.example/watch?v={ID}', f'https://youtube.com.evil.example/watch?v={ID}', 'https://www.youtube.com/watch?v="><script>', 'https://[bad'])
def test_anything_else_is_not_a_video(link):
    assert youtube.player(link) == ''


@pytest.fixture
def ops(make):
    project, _ = make(toml='[deploy]\nname = "t"\ncsp = "default-src \'self\'"\n')
    return Ops('t', project, Config())


def test_an_episode_from_a_link(ops, tmp_path):
    still = tmp_path / 'a still.png'
    still.write_bytes(b'png')
    path = ops.new('comic', 'Film', media=(LINK,), publish='2026-01-01', poster=str(still))
    data = DocFile.read(path).data
    assert data['panels'] == [{'src': LINK, 'alt': '', 'poster': 'a-still.png'}] and 'thumb' not in data
    out = tmp_path / 'out'
    Builder(ops.project, out=out).build()
    page = (out / 'comic' / path.parent.name / 'index.html').read_text()
    assert f'<iframe src="https://www.youtube-nocookie.com/embed/{ID}?rel=0" title="Film"' in page and '<video' not in page
    assert f'https://t.example/comic/{path.parent.name}/a-still.png' in page
    assert 'a-still.png' in (out / 'comic' / 'index.html').read_text()
    feed = (out / 'comic' / 'index.xml').read_text()
    assert 'Watch the episode' in feed and 'youtu' not in feed
    problems = '\n'.join(ops.check())
    assert 'csp blocks https://www.youtube-nocookie.com' in problems and 'has no picture' not in problems and 'no alt text' in problems


def test_adding_a_link_to_a_page(ops):
    path = ops.new('comic', 'Film', publish='2026-01-01')
    ops.add_media(path, [LINK])
    ops.add_media(path, [LINK])
    assert DocFile.read(path).data['panels'] == [{'src': LINK, 'alt': ''}]
    assert not any('no picture' in p for p in ops.check()), 'YouTube has its own'
    ops.add_media(path, ['https://www.tiktok.com/@someone/video/7234567890123456789'])
    assert any('TikTok gives no picture' in p for p in ops.check())
    for bad in ('https://www.youtube.com/@example', 'https://example.com/a.mp4'):
        with pytest.raises(OpError, match='not a link to a video on YouTube'):
            ops.add_media(path, [bad])
    with pytest.raises(OpError, match='a poster is an image'):
        ops.add_media(path, [LINK], 'film.mp4')


def test_commands(make, tmp_path, monkeypatch):
    project, _ = make()
    monkeypatch.chdir(project.root)
    still = tmp_path / 's.png'
    still.write_bytes(b'png')
    assert main(['new', 'comic', 'Film', '--media', LINK, '--poster', str(still), '--no-edit']) == 0
    assert main(['new', 'comic', 'Film two', '--no-edit']) == 0
    assert main(['add', '2', LINK, '--poster', str(still)]) == 0
    assert main(['new', 'comic', 'Bad', '--media', 'https://example.com/x', '--no-edit']) != 0
    assert len(list((project.site_dir / 'content' / 'comic').glob('*/s.png'))) == 2


def test_a_video_without_a_poster_shows_the_sites_own(ops, tmp_path, monkeypatch):
    from pressroom import posters

    path = ops.new('comic', 'Film', media=(LINK,), publish='2026-01-01')
    out = tmp_path / 'out'
    Builder(ops.project, out=out).build()
    hq = f'https://i.ytimg.com/vi/{ID}/hqdefault.jpg'
    assert hq in (out / 'comic' / 'index.html').read_text(), 'offline, the picture YouTube always has'
    assert f'<meta property="og:image" content="{hq}">' in (out / 'comic' / path.parent.name / 'index.html').read_text()
    asked = []
    monkeypatch.setattr(posters, 'ask', lambda e, link: asked.append(e.id) or f'https://i.ytimg.com/vi/{e.id}/maxresdefault.jpg')
    cache = tmp_path / 'cache'
    assert posters.Posters(cache).of(LINK).endswith('/maxresdefault.jpg')
    assert posters.Posters(cache).of(LINK).endswith('/maxresdefault.jpg') and asked == [ID], 'kept for a day'
    doc = DocFile.read(path)
    doc.data['thumb'] = 'mine.png'
    doc.write()
    (path.parent / 'mine.png').write_bytes(b'png')
    Builder(ops.project, out=out).build()
    assert 'mine.png' in (out / 'comic' / 'index.html').read_text() and hq not in (out / 'comic' / 'index.html').read_text()
    assert csp.allows(csp.parse(csp.auto(ops.needs())), 'img-src', hq)
