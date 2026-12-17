"""Folders, moves, categories and tags."""

import pytest

from pressroom.admin import files
from pressroom.admin.cli import main
from pressroom.admin.config import Config
from pressroom.admin.labels import Labels, offered
from pressroom.admin.ops import OpError, Ops
from pressroom.build import Builder
from pressroom.docfile import DocFile, put_key


@pytest.fixture
def site(make):
    project, put = make('standard')
    put('content/_index.md', '---\ntitle: Home\n---\n')
    put('content/about.md', '---\ntitle: About  # a note\ncategories:\n - Pages\n---\n\nHi.\n')
    put('content/projects.md', '---\ntitle: Projects\n---\n\nAll of them.\n')
    put('content/projects/garden/_index.md', '---\ntitle: Garden\n---\n')
    put('content/projects/garden/plants.md', '---\ntitle: Plants\ncategories: [Projects/Garden]\ntags: [green]\n---\n')
    put('content/projects/shed/index.md', '---\ntitle: Shed\ncategory: Projects\n---\n')
    put('content/projects/shed/shed.png', b'png')
    put('content/news/one.md', '---\ntitle: One\ndate: 2026-01-01\ntags: [Green, site]\n---\n')
    put('content/news/two.md', '---\ntitle: Two\ndate: 2026-02-01\n---\n')
    put('content/idea.md', '---\ntitle: Idea\ndraft: true\n---\n')
    return Ops('t', project, Config()), project, put


def names(nodes):
    return [(n.title, names(n.children)) if n.folder else n.title for n in nodes]


def out(project, path):
    r = Builder(project).build()
    assert not r.warnings, r.warnings
    return (r.out / path).read_text()


def test_the_tree(site):
    ops, project, put = site
    put('content/tags/green/_index.md', '---\ntitle: green\n---\n')
    assert names(files.tree(ops)) == ['Front page', ('News', ['Two', 'One']), ('Projects', [('Garden', ['Plants']), 'Shed']), 'About', 'Idea']
    top = {n.title: n for n in files.tree(ops)}
    assert top['Projects'].item.path.name == 'projects.md' and not top['News'].written and top['News'].item.path.name == '_index.md'
    assert names(files.tree(ops, 'projects/garden')) == ['Garden: top of the list', 'Plants']
    assert [n for n, _ in files.folders(ops)] == ['The top', 'News', 'Projects', 'Projects / Garden']


def test_a_moved_page_keeps_its_address(site):
    ops, project, _ = site
    now = files.move(ops, ops.content / 'projects/shed/index.md', ops.content / 'projects/garden')
    assert now == ops.content / 'projects/garden/shed/index.md' and (now.parent / 'shed.png').is_file()
    assert DocFile.read(now).data['aliases'] == ['/projects/shed/']
    assert '/projects/garden/shed/' in out(project, 'projects/shed/index.html')
    assert DocFile.read(files.move(ops, now, ops.content / 'projects')).data['aliases'] == ['/projects/garden/shed/']
    draft = files.move(ops, ops.content / 'idea.md', ops.content / 'projects')
    assert 'aliases' not in DocFile.read(draft).data


def test_a_folder_moves_with_its_own_page_and_everything_in_it(site):
    ops, project, _ = site
    now = files.rename(ops, ops.content / 'projects', 'Work!')
    assert now == ops.content / 'work' and (ops.content / 'work.md').is_file() and not (ops.content / 'projects.md').exists()
    assert '/work/garden/plants/' in out(project, 'projects/garden/plants/index.html') and '/work/' in out(project, 'projects/index.html')
    assert '/work/garden/' in out(project, 'projects/garden/index.html')


def test_what_cannot_move(site):
    ops, _, put = site
    for path, to in (('news', 'projects'), ('_index.md', 'projects'), ('projects', 'projects/garden'), ('about.md', 'tags')):
        with pytest.raises(OpError):
            files.move(ops, ops.content / path, ops.content / to)
    put('content/projects/about.md', '---\ntitle: Another\n---\n')
    with pytest.raises(OpError, match='taken'):
        files.move(ops, ops.content / 'about.md', ops.content / 'projects')
    assert (ops.content / 'about.md').is_file()


def test_folders_copies_and_removal(site):
    ops, project, _ = site
    made = files.new_folder(ops, ops.content / 'projects', 'The Pond')
    assert made.name == 'the-pond' and DocFile.read(made / '_index.md').data == {'title': 'The Pond'}
    copy = files.copy(ops, ops.content / 'projects/shed/index.md')
    assert copy.parent.name == 'shed-2' and DocFile.read(copy).data['draft'] is True and (copy.parent / 'shed.png').is_file()
    assert ops.new('post', 'Deep', folder='news/old').parent == ops.content / 'news/old'
    with pytest.raises(OpError):
        ops.new('post', 'Lost', folder='projects')
    files.remove(ops, ops.content / 'projects')
    assert not (ops.content / 'projects').exists() and not (ops.content / 'projects.md').exists()


def test_categories_hold_others(site):
    ops, project, put = site
    page = out(project, 'categories/projects/index.html')
    assert 'Plants' in page and 'Shed' in page and '/categories/projects/garden/' in page
    assert 'Shed' not in out(project, 'categories/projects/garden/index.html')
    put('content/categories/projects/_index.md', '---\ntitle: Things I make\n---\n\nAbout them.\n')
    put('content/categories/nobody/_index.md', '---\ntitle: Nobody\n---\n')
    page = out(project, 'categories/projects/index.html')
    assert 'Things I make' in page and 'About them.' in page
    assert 'Nobody' not in out(project, 'categories/index.html') and not (project.dist_dir / 'site/categories/nobody').exists()


def test_labels_are_read(site):
    ops, _, put = site
    put('content/categories/empty/_index.md', '---\ntitle: Empty\n---\n')
    assert [(x.name, len(x.files), x.total) for x in Labels(ops, 'categories').all()] == [('Empty', 0, 0), ('Pages', 1, 1), ('Projects', 1, 2), ('Projects/Garden', 1, 1)]
    assert [(x.name, x.total) for x in Labels(ops, 'tag').all()] == [('green', 2), ('site', 1)] or [x.total for x in Labels(ops, 'tag').all()] == [2, 1]
    assert [x.plural for x in offered(ops)] == ['categories', 'tags']


def test_a_category_is_renamed_everywhere(site):
    ops, project, _ = site
    cats = Labels(ops, 'categories')
    assert cats.rename('Projects', 'Work/Making') == 2
    assert DocFile.read(ops.content / 'projects/garden/plants.md').data['categories'] == ['Work/Making/Garden']
    assert DocFile.read(ops.content / 'projects/shed/index.md').data['category'] == 'Work/Making'
    assert '/categories/work/making/garden/' in out(project, 'categories/projects/garden/index.html')
    assert '/categories/work/making/' in out(project, 'categories/projects/index.html')
    with pytest.raises(OpError):
        cats.rename('Work', 'Work/Other')
    assert cats.rename('Work/Making', 'Pages') == 2
    assert [x.name for x in cats.all()] == ['Pages', 'Pages/Garden'] and cats.find('Pages').total == 3
    assert '/categories/pages/' in out(project, 'categories/projects/index.html')


def test_making_filing_and_removing(site):
    ops, _, _ = site
    cats = Labels(ops, 'categories')
    cats.add('Projects/Pond', 'Water')
    with pytest.raises(OpError):
        cats.add('projects/pond')
    about = ops.content / 'about.md'
    assert cats.file('projects/pond', [about]) == 1 and cats.file('Projects/Pond', [about]) == 0
    assert 'title: About  # a note\n' in about.read_text() and DocFile.read(about).data['categories'] == ['Pages', 'Projects/Pond']
    assert cats.remove('Projects') == 3 and DocFile.read(about).data['categories'] == ['Pages']
    assert not (ops.content / 'categories').exists() and 'category' not in DocFile.read(ops.content / 'projects/shed/index.md').data


def test_the_catalogs_own_tags_are_kept(make):
    project, put = make('standard', 'plugins = ["catalog"]\n')
    put('../records/catalog/box.md', '---\nkind: item\ntitle: Box\ntags: [New Releases, Walnut]\n---\n')
    ops = Ops('t', project, Config())
    tags = Labels(ops, 'tags')
    assert tags.rename('Walnut', 'Wood') == 1 and 'Wood' in (project.root / 'records/catalog/box.md').read_text()
    with pytest.raises(OpError):
        tags.rename('New Releases', 'New')


def test_one_key_is_changed(tmp_path):
    p = tmp_path / 'a.md'
    p.write_text('---\ntitle: A  # kept\ntags:\n- one\n- two\nlast: 1\n---\n\nText: here\n')
    put_key(p, 'tags', ['three'])
    assert p.read_text() == '---\ntitle: A  # kept\ntags: [three]\nlast: 1\n---\n\nText: here\n'
    put_key(p, 'tags', None)
    put_key(p, 'new', 'x: y')
    assert p.read_text() == '---\ntitle: A  # kept\nlast: 1\nnew: "x: y"\n---\n\nText: here\n'


def test_commands(site, capsys, monkeypatch):
    ops, project, _ = site
    run = lambda *a: main(['-s', str(project.root), *a])  # noqa: E731
    assert run('tree') == 0 and 'Garden' in capsys.readouterr().out
    assert run('folder', 'projects/pond', 'The pond') == 0 and run('move', 'about', 'projects/pond') == 0 and (ops.content / 'projects/pond/about.md').is_file()
    assert run('rename', 'projects/pond', 'water') == 0 and run('move', 'projects/water', '/') == 0 and (ops.content / 'water/about.md').is_file()
    assert run('labels', 'categories', 'add', 'Outdoors') == 0 and run('labels', 'categories', 'file', 'Outdoors', 'plants', 'shed') == 0
    assert run('labels', 'categories', 'rename', 'Outdoors', 'Outside') == 0 and run('labels', 'categories', 'remove', 'Outside', '-y') == 0
    assert run('labels') == 0 and 'tags' in capsys.readouterr().out and run('labels', 'moods') == 1
    assert run('new', 'post', 'Tagged', '--set', 'tags=one', '--no-edit') == 0 and DocFile.read(ops.content / 'news/tagged.md').data['tags'] == ['one']
