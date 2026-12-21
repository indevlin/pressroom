"""Pages from what Cutaway publishes."""

from __future__ import annotations

import json

import pytest
from PIL import Image

from pressroom import cutaway
from pressroom.admin.cli import main
from pressroom.admin.config import Config
from pressroom.admin.ops import Ops
from pressroom.build import Builder
from pressroom.docfile import DocFile

FEED = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<entry><yt:videoId>aaaaaaaaaaa</yt:videoId><title>Low Tide | Strip #2</title><link rel="alternate" href="https://www.youtube.com/watch?v=aaaaaaaaaaa"/></entry>
<entry><yt:videoId>bbbbbbbbbbb</yt:videoId><title>Something else</title><link rel="alternate" href="https://www.youtube.com/watch?v=bbbbbbbbbbb"/></entry></feed>"""


def scene(folder, name, number, title, links=(), **more):
    render = folder / 'scenes' / name / 'render'
    render.mkdir(parents=True)
    Image.new('RGB', (64, 36), 'teal').save(render / f'{name}-poster.jpg')
    (render / f'{name}.mp4').write_bytes(b'film')
    (render / f'{name}.transcript.md').write_text('**Ada:** Hello.\n')
    data = {
        'format': 'cutaway-scene', 'version': 1, 'project': {'id': 'strip', 'name': 'Strip'},
        'scene': {'id': name, 'number': number, 'title': title, 'description': 'Water goes out.'}, 'tags': [], 'cast': [{'id': 'ada', 'name': 'Ada'}],
        'films': [{'target': 'youtube', 'file': f'{name}.mp4', 'captions': 'burned'}], 'links': list(links),
        'poster': {'file': f'{name}-poster.jpg'}, 'images': [], 'transcript': {'file': f'{name}.transcript.md'}, **more,
    }
    (render / f'{name}.cutaway.json').write_text(json.dumps(data))
    return f'scenes/{name}/render/{name}.cutaway.json'


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / 'films' / 'strip'
    files = [
        scene(folder, 'paperwork', 1, 'Paperwork', [{'target': 'youtube', 'service': 'youtube', 'url': 'https://youtu.be/ccccccccccc'}]),
        scene(folder, 'low-tide', 2, 'Low tide'),
    ]
    Image.new('RGB', (30, 40), 'red').save(folder / 'ada.png')
    (folder / 'cutaway.json').write_text(
        json.dumps({
            'format': 'cutaway-project', 'version': 1, 'project': {'id': 'strip', 'name': 'Strip'}, 'scenes': files,
            'channels': [{'service': 'youtube', 'url': 'https://www.youtube.com/@strip'}],
            'cast': [{'id': 'ada', 'name': 'Ada', 'role': 'pilot', 'about': 'Flies.', 'portrait': 'ada.png'}],
        })
    )
    return folder


def get(url):
    return f'<link href="https://www.youtube.com/feeds/videos.xml?channel_id=UC{"x" * 22}">' if url.endswith('@strip') else FEED


def test_a_project_becomes_pages(project, make):
    host, _ = make('webcomic')
    ops = Ops('t', host, Config())
    importer = cutaway.Importer(ops, get)
    found = cutaway.read(project)
    [cast] = importer.cast(found)
    assert DocFile.read(cast).data['role'] == 'pilot' and (cast.parent / 'ada.png').is_file()
    one, two = (importer.bring(s, 'https://www.youtube.com/@strip') for s in found.scenes)
    data = DocFile.read(one.path).data
    assert data['panels'] == [{'src': 'https://youtu.be/ccccccccccc', 'alt': 'Water goes out.'}] and not (one.path.parent / 'paperwork-poster.jpg').exists()
    assert data['episode'] == 1 and data['characters'] == ['Ada'] and data['transcript'].startswith('**Ada:**') and data['cutaway'] == 'strip/paperwork'
    assert DocFile.read(two.path).data['panels'][0]['src'] == 'https://www.youtube.com/watch?v=aaaaaaaaaaa'
    assert [p for p in ops.check() if 'no publish time' not in p] == []
    built = Builder(host, preview=True).build()
    assert 'youtube-nocookie.com/embed/aaaaaaaaaaa' in ''.join(p.read_text() for p in built.out.rglob('*.html'))


def test_importing_again_keeps_what_was_written(project, make):
    host, _ = make('webcomic')
    importer = cutaway.Importer(Ops('t', host, Config()), get)
    first = cutaway.read(project).scenes[0]
    path = importer.bring(first).path
    doc = DocFile.read(path)
    doc.data['title'], doc.data['description'], doc.body = 'My title', 'Mine', 'Notes.'
    doc.data['panels'].append({'src': 'extra.png', 'alt': 'x'})
    doc.write()
    again = importer.bring(first, url='https://youtu.be/ddddddddddd')
    doc = DocFile.read(again.path)
    assert not again.new and again.path == path and doc.body.strip() == 'Notes.'
    assert doc.data['title'] == 'My title' and [m['src'] for m in doc.data['panels']] == ['https://youtu.be/ddddddddddd', 'extra.png']
    importer.bring(first, refresh=True)
    assert DocFile.read(path).data['title'] == 'Paperwork'


def test_the_film_itself(project, make, capsys, monkeypatch):
    host, _ = make('webcomic')
    monkeypatch.chdir(host.root)
    assert main(['cutaway', str(project / 'scenes' / 'low-tide'), '--film', '--offline']) == 0
    [page] = (host.site_dir / 'content/comic').glob('*/index.md')
    assert (page.parent / 'low-tide.mp4').read_bytes() == b'film' and DocFile.read(page).data['panels'][0]['src'] == 'low-tide.mp4'


def test_files_outside_the_project_are_not_taken(project, make, tmp_path):
    (tmp_path / 'secret.jpg').write_bytes(b'x')
    p = project / 'scenes/low-tide/render/low-tide.cutaway.json'
    data = json.loads(p.read_text())
    data['poster'] = {'file': '../../../../../secret.jpg'}
    p.write_text(json.dumps(data))
    assert cutaway.read(p).scenes[0].file('../../../../../secret.jpg') is None


def test_a_newer_version_says_so(project):
    p = project / 'cutaway.json'
    p.write_text(p.read_text().replace('"version": 1', '"version": 9'))
    with pytest.raises(cutaway.CutawayError, match='newer'):
        cutaway.read(project)
    with pytest.raises(cutaway.CutawayError, match='cutaway export'):
        cutaway.read(project.parent)
