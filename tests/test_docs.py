'''The documentation's commands are real, and the walkthrough works.'''

import re
import shlex
import sys
import tomllib
from pathlib import Path

import pytest
from PIL import Image

from pressroom import deploy
from pressroom.admin.cli import main, parser
from pressroom.admin.config import Config
from pressroom.admin.ops import Ops
from pressroom.project import Project

ROOT = Path(__file__).resolve().parent.parent
PAGES = [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]
WORKFLOW = (ROOT / 'docs' / 'workflow.md').read_text(encoding='utf-8')
posix = pytest.mark.skipif(sys.platform == 'win32', reason='the server side runs in bash')
HELPER = Path(deploy.__file__).resolve().parent / 'host' / 'pressroom-host'


def blocks(text, kind):
    return re.findall(rf'^```{kind}\n(.*?)^```', text, re.M | re.S)


def commands(text):
    for block in blocks(text, 'sh'):
        for line in block.replace('\\\n', ' ').splitlines():
            if line.startswith('pressroom '):
                words = shlex.split(line, comments=True)[1:]
                yield words[: words.index('>')] if '>' in words else words


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.name)
def test_every_command_parses(page):
    for words in commands(page.read_text(encoding='utf-8')):
        try:
            parser().parse_args(words)
        except SystemExit:
            pytest.fail(f'{page.name}: pressroom {shlex.join(words)}')


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.name)
def test_every_link_leads_somewhere(page):
    text = re.sub(r'```.*?```', '', page.read_text(encoding='utf-8'), flags=re.S)
    for link in re.findall(r'\]\(([^)#:]+)(?:#[^)]*)?\)', text):
        assert (page.parent / link).exists(), link


@posix
def test_the_walkthrough(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('HOME', str(tmp_path))
    (tmp_path / 'art').mkdir()
    (tmp_path / 'srv').mkdir()
    for name in ('hana.webp', 'panel-1.png', 'panel-2.png', 'low-tide.jpg'):
        Image.new('RGB', (600, 400), 'teal').save(tmp_path / 'art' / name)
    steps = [[w.replace('~', str(tmp_path)) for w in words] for words in commands(WORKFLOW)]
    assert main(steps[0]) == 0
    monkeypatch.chdir(tmp_path / 'sites' / 'strip')
    toml = Path('site/site.toml')
    section, kinds, server = blocks(WORKFLOW, 'toml')
    was = '[sections.comic.cadence]\ndays = ["mon", "thu"]\ntime = "09:00"\n'
    assert was in toml.read_text()
    text = toml.read_text().replace(was, section)
    local = server.replace('host = "root@server.example"', f'ssh = ["bash", "-c"]\nroot = "{tmp_path.as_posix()}/srv"\nhelper = "{HELPER.as_posix()}"')
    toml.write_text(f'{text}\n{kinds}\n{local}')
    data = tomllib.loads(toml.read_text())
    assert data['sections']['comic']['cadence'] == tomllib.loads(section)['sections']['comic']['cadence'] and data['deploy']['tls'] == 'letsencrypt'
    for words in (s for s in steps if s[0] == 'new' and 'TITLE' not in s):
        assert main([*words, '--no-edit']) == 0, ''.join(capsys.readouterr())
    assert main(['queue', '--yes']) == 0
    ops = Ops('strip', Project.find(Path.cwd()), Config())
    tide = ops.find('Low tide')
    assert [i.state for i in ops.items('comic')] == ['scheduled', 'scheduled'] and tide.publish.astimezone(ops.tz).weekday() == 3
    assert tide.page.params['panels'][0]['poster'] == 'low-tide.jpg' and 'thumb' not in tide.page.params and tide.page.params['characters'] == ['Hana', 'Otto']
    assert main(next(s for s in steps if s[0] == 'schedule')) == 0
    problems = [p for p in ops.check() if 'alt text' not in p]
    assert problems == []
    assert main(['push', '--yes']) == 0 and main(['status']) == 0
    live = tmp_path / 'srv' / 'strip' / 'live'
    assert (live / 'cast' / 'hana' / 'index.html').is_file() and not (live / 'comic' / '0002-low-tide').exists()
    assert 'Low tide' not in (live / 'index.html').read_text()
    capsys.readouterr()
    assert main(['server', 'vhost']) == 0 and f'{tmp_path.as_posix()}/srv/strip/live' in capsys.readouterr().out
    for words in (['hold', 'Low tide'], ['list']):
        assert main(words) == 0
    assert 'draft' in capsys.readouterr().out


def test_the_wiki_gets_every_page(tmp_path):
    import subprocess
    import sys

    subprocess.run([sys.executable, ROOT / 'scripts' / 'sync_wiki.py', ROOT, tmp_path], check=True)
    home, side = ((tmp_path / f'{n}.md').read_text(encoding='utf-8') for n in ('Home', '_Sidebar'))
    assert 'https://raw.githubusercontent.com/indevlin/' in home and '](Getting-started)' in home and '[Release notes](Release-Notes)' in side
    assert len(list(tmp_path.glob('*.md'))) == len(list((ROOT / 'docs').glob('*.md'))) + 3


def test_every_command_and_option_is_documented():
    import argparse

    text = '\n'.join(p.read_text(encoding='utf-8') for p in PAGES)

    def walk(ap, path=()):
        yield path, [s for a in ap._actions for s in a.option_strings if s.startswith('--') and s not in ('--help', '--version')]
        for a in ap._actions:
            if isinstance(a, argparse._SubParsersAction):
                for name, sub in a.choices.items():
                    yield from walk(sub, (*path, name))

    missing = []
    for path, options in walk(parser()):
        if path and ' '.join(path) not in text:
            missing.append(' '.join(path))
        missing += [f'{" ".join(path)} {o}'.strip() for o in options if o not in text]
    assert missing == []
