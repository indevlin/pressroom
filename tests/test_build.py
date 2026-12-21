import datetime as dt
import json
import re

import pytest

from pressroom import settings
from pressroom.build import Builder, BuildError, rebase
from pressroom.shortcodes import parse_args

UTC = dt.timezone.utc
NOW = dt.datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
COMIC = '[sections.comic]\nsequence = "episode"\ncadence = { days = ["mon", "thu"], time = "09:00" }\n'


def episode(put, n, publish, extra=''):
    when = f'publish: {publish}\n' if publish else ''
    put(
        f'content/comic/{n:04}-e/index.md',
        f'---\ntitle: Episode {n}\nepisode: {n}\n{when}{extra}panels:\n  - {{src: p{n}.png, alt: a}}\n---\nNote {n}.\n',
    )
    put(f'content/comic/{n:04}-e/p{n}.png', b'png')


def test_pages_lists_and_feeds(make):
    project, put = make('standard')
    put('content/_index.md', '---\ntitle: Home\n---\nHi.\n')
    put('content/news/hello.md', '---\ntitle: Hello\ndate: 2026-01-02\ntags: [Shop]\n---\n\nIt\'s "open".\n')
    out = Builder(project).build().out
    assert 'It’s “open”.' in (out / 'news/hello/index.html').read_text()
    for name in ('index.html', 'index.xml', 'news/index.xml', 'tags/shop/index.html', 'sitemap.xml', 'robots.txt', '404.html'):
        assert (out / name).is_file(), name


def test_shortcodes(make):
    assert parse_args('src="/a b.png" caption="It \\"x\\"" wide=true "pos"') == (['pos'], {'src': '/a b.png', 'caption': 'It "x"', 'wide': 'true'})
    project, put = make('standard')
    put('content/about.md', '---\ntitle: A\n---\n\n{{< shots >}}\n{{< shot src="/x.png" caption="Cap" >}}\n{{< /shots >}}\n\n{{</* shot */>}}\n')
    html = (Builder(project).build().out / 'about/index.html').read_text()
    assert '<div class="shots">' in html and '<figcaption>Cap</figcaption>' in html and '{{&lt; shot &gt;}}' in html


def test_nothing_of_a_scheduled_page_is_published(make):
    project, put = make(toml=COMIC + '[taxonomies]\ncharacter = "characters"\n')
    episode(put, 1, '2027-01-04 09:00')
    episode(put, 2, '2027-01-07 09:00', 'characters: [Secret Person]\n')
    out = Builder(project, now=NOW).build().out
    everything = [p for p in out.rglob('*') if p.is_file()]
    assert not [p for p in everything if '0002' in str(p) or 'p2' in p.name or 'secret' in str(p)]
    assert not [p for p in everything if b'Episode 2' in p.read_bytes() or b'0002-e' in p.read_bytes()]
    later = Builder(project, now=NOW + dt.timedelta(days=3)).build().out
    assert (later / 'comic/0002-e/p2.png').is_file() and (later / 'characters/secret-person/index.html').is_file()


def test_publish_time_uses_the_site_timezone(make):
    project, put = make()
    put('content/comic/a/index.md', '---\ntitle: A\npublish: 2027-01-07 09:00\n---\n')
    assert Builder(project, now=NOW).change_points() == [dt.datetime(2027, 1, 7, 15, 0, tzinfo=UTC)]
    assert not (Builder(project, now=dt.datetime(2027, 1, 7, 14, 59, tzinfo=UTC)).build().out / 'comic/a').exists()
    assert (Builder(project, now=dt.datetime(2027, 1, 7, 15, 0, tzinfo=UTC)).build().out / 'comic/a/index.html').is_file()


def test_expiry_drafts_and_undated_pages(make):
    project, put = make(toml=COMIC)
    put('content/old.md', '---\ntitle: Old\nexpire: 2027-01-01\n---\n')
    put('content/wip.md', '---\ntitle: Wip\ndraft: true\n---\n')
    episode(put, 1, None)
    r = Builder(project, now=NOW).build()
    assert not (r.out / 'old').exists() and not (r.out / 'wip').exists() and not (r.out / 'comic/0001-e').exists()
    assert any('no publish time' in w for w in r.warnings)
    preview = Builder(project, now=NOW, preview=True).build().out
    assert (preview / 'wip/index.html').is_file() and (preview / 'comic/0001-e/index.html').is_file()


def test_bad_publish_time_names_the_file(make):
    project, put = make()
    put('content/comic/a/index.md', '---\ntitle: A\npublish: next week\n---\n')
    with pytest.raises(BuildError, match='next week'):
        Builder(project).build()


def test_a_hidden_section_hides_what_is_in_it(make):
    project, put = make('standard')
    put('content/secret/_index.md', '---\ntitle: S\npublish: 2030-01-01\n---\n')
    put('content/secret/plan.md', '---\ntitle: Plan\n---\n')
    assert not (Builder(project, now=NOW).build().out / 'secret').exists()


def test_sequence_neighbours_and_front_page(make):
    project, put = make(toml=COMIC)
    for n, day in ((10, 3), (2, 2), (1, 1)):
        episode(put, n, f'2027-01-0{day}')
    b = Builder(project, now=NOW)
    out = b.build().out
    order = b.ordered['comic']
    assert [p.params['episode'] for p in order] == [1, 2, 10]
    assert order[1].prev is order[0] and order[1].next is order[2] and order[0].last is order[2]
    assert json.loads((out / 'comic/pages.json').read_text()) == ['/comic/0001-e/', '/comic/0002-e/', '/comic/0010-e/']
    home = (out / 'index.html').read_text()
    assert 'Episode 10' in home and 'src="/comic/0010-e/p10.png?v=' in home
    middle = (out / 'comic/0002-e/index.html').read_text()
    assert 'href="/comic/0001-e/" rel="prev"' in middle and 'href="/comic/0010-e/" rel="next"' in middle
    assert 'https://t.example/comic/0010-e/p10.png' in (out / 'comic/index.xml').read_text()


def test_theme_inheritance_and_site_overrides(make):
    project, put = make('mine')
    put('themes/mine/theme.toml', 'parent = "webcomic"\n')
    put('themes/mine/templates/partials/masthead.html', 'MASTHEAD')
    put('templates/partials/foot_extra.html', 'FOOT')
    put('content/about.md', '---\ntitle: A\n---\n')
    out = Builder(project).build().out
    html = (out / 'about/index.html').read_text()
    assert 'MASTHEAD' in html and 'FOOT' in html and (out / 'res/webcomic.css').is_file()


def test_rebase():
    assert rebase('<img src="a.png"><a href="/b">', '/c/') == '<img src="/c/a.png"><a href="/b">'
    assert rebase('<a href="#n"><a href="https://x/y"><a href="mailto:a@b">', '/c/') == '<a href="#n"><a href="https://x/y"><a href="mailto:a@b">'


def test_local_build_opens_from_disk(make):
    project, put = make(toml=COMIC)
    episode(put, 1, '2027-01-01')
    html = (Builder(project, now=NOW, local=True).build().out / 'comic/0001-e/index.html').read_text()
    assert 'href="../../res/webcomic.css"' in html and 'src="p1.png"' in html


def test_dot_files_a_web_server_reads(make):
    project, put = make('standard')
    put('static/.htaccess', 'ErrorDocument 404 /404.html\n')
    put('static/.well-known/security.txt', 'Contact: mailto:a@example.com\n')
    put('static/.DS_Store', 'x')
    put('static/.git/config', 'x')
    out = Builder(project).build().out
    assert (out / '.htaccess').is_file() and (out / '.well-known/security.txt').is_file()
    assert not (out / '.DS_Store').exists() and not (out / '.git').exists()


def test_changed_files_get_a_new_address(make):
    project, put = make('standard')
    put('static/res/site.css', 'a{}')
    put('static/images/x.png', b'one')
    put('content/a.md', '---\ntitle: A\n---\n\n![x](/images/x.png) [big](/images/x.png) ![y](https://example.com/y.png) ![z](/images/none.png)\n')
    page = lambda: (Builder(project).build().out / 'a/index.html').read_text()  # noqa: E731
    first = page()
    css, png = re.search(r'/res/default\.css\?v=\w{8}"', first), re.search(r'src="/images/x\.png\?v=(\w{8})"', first)
    assert css and png and 'href="/images/x.png"' in first
    assert 'src="https://example.com/y.png"' in first and 'src="/images/none.png"' in first
    put('static/images/x.png', b'two')
    assert f'x.png?v={png[1]}' not in page() and css[0] in page()
    local = (Builder(project, local=True).build().out / 'a/index.html').read_text()
    assert '?v=' not in local


@pytest.mark.parametrize('theme', ['standard', 'webcomic'])
def test_the_footer_says_what_built_it(make, theme):
    project, put = make(theme)
    put('content/_index.md', '---\ntitle: Home\n---\nHi.\n')
    assert 'Built with <a href="https://github.com/indevlin/pressroom">Pressroom</a>' in (Builder(project).build().out / 'index.html').read_text()
    settings.put(project, cfg := project.config(), 'credit', 'false')
    cfg.save()
    assert 'credit = false' in (project.site_dir / 'site.toml').read_text() and 'Built with' not in (Builder(project).build().out / 'index.html').read_text()
    settings.put(project, cfg, 'credit', 'true')
    assert 'credit' not in cfg.to_dict()


def test_the_front_page_lists_articles_and_hides_empty_full_story_links(make):
    project, put = make('standard', 'home = ["news_summaries", "recent"]\n')
    put('content/_index.md', '---\ntitle: Home\n---\n')
    put('content/about.md', '---\ntitle: About\ncategories: [Pages]\ndate: 2026-03-01\n---\nWho we are.\n')
    put('content/news/short.md', '---\ntitle: Short\ndate: 2026-02-02\n---\nAll of it.\n')
    put('content/news/long.md', '---\ntitle: Long\ndate: 2026-02-01\n---\nThe start.\n\n<!--more-->\n\nThe rest.\n')
    put('content/guides/glue.md', '---\ntitle: Glue\ndate: 2026-01-01\n---\nUse less.\n')
    home = (Builder(project).build().out / 'index.html').read_text()
    recent = home[home.index('Recent Articles'):]
    assert 'Glue' in recent and 'Short' in recent and 'About' not in recent
    news = home[home.index('Recent News'):home.index('Recent Articles')]
    assert news.count('Full Story') == 1 and news.index('Full Story') > news.index('The start')


@pytest.mark.parametrize('theme', ['standard', 'webcomic'])
def test_search_finds_words_in_pages_and_transcripts(make, theme):
    project, put = make(theme, 'search = true\n')
    put('content/_index.md', '---\ntitle: Home\n---\n')
    put('content/comic/0001-e/index.md', '---\ntitle: Salvage rights\nepisode: 1\npanels: [{src: p.png, alt: a}]\n'
        'transcript: "**Merrick:** Busting rocks, listening to GalNet."\n---\nNote.\n')
    put('content/comic/0001-e/p.png', b'png')
    out = Builder(project, now=NOW).build().out
    index = json.loads((out / 'res/search-index.js').read_text().split('=', 1)[1].rstrip(';\n'))
    found = next(i for i in index if i['t'] == 'Salvage rights')
    assert 'GalNet' in found['x'] and found['u'].startswith('comic/0001-e')
    page = (out / 'search/index.html').read_text()
    assert 'id="search-q"' in page and 'search.js' in page and (out / 'res/search.js').is_file()
