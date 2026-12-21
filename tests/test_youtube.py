import pytest

from pressroom import youtube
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
    assert data['panels'] == [{'src': LINK, 'alt': '', 'poster': 'a-still.png'}] and data['thumb'] == 'a-still.png'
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
    assert any('have no picture' in p for p in ops.check())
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
