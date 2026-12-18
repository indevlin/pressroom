"""A new site's folder, from a theme's [starter] table."""

from __future__ import annotations

from pathlib import Path

from .build import theme_dir, theme_info
from .config import MenuItem, SiteConfig
from .docfile import DocFile
from .plugin import BUILT_IN, built_in
from .project import Project, ProjectError


def _copy_starter(source: Path, site: Path, title: str) -> None:
    """A theme's example pages and pictures, from its starter/ folder: content/ and static/. {title} in a page becomes the site's title."""
    import shutil

    for f in sorted(source.rglob('*')):
        if not f.is_file():
            continue
        target = site / f.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix in ('.md', '.toml', '.txt'):
            target.write_text(f.read_text(encoding='utf-8').replace('{title}', title), encoding='utf-8')
        else:
            shutil.copy2(f, target)


def create(root: Path, title: str, url: str = '/', theme: str = 'standard', timezone: str = '', plugins: list[str] = ()) -> Project:
    root = Path(root).expanduser().resolve()
    if Project.locate(root):
        raise ProjectError(f'{root} already holds a site')
    for x in plugins:
        if x not in BUILT_IN:
            raise ProjectError(f'no plugin called {x!r}; there is {", ".join(BUILT_IN)}')
    site = root / 'site'
    info = theme_info(theme_dir(theme, site)).get('starter', {})
    for d in ('content', 'static/images', 'templates'):
        (site / d).mkdir(parents=True, exist_ok=True)
    menu = [MenuItem(m['name'], m['url']) for m in info.get('menu', [])] or [MenuItem('Home', '/'), MenuItem('About', '/about/')]
    conf = SiteConfig(title=title, base_url=(url or '/').rstrip('/') + '/', theme=theme, menu=menu, timezone=timezone, plugins=list(plugins))
    conf.sections = info.get('sections', {})
    conf.taxonomies = {**conf.taxonomies, **info.get('taxonomies', {})}
    conf.params = {**conf.params, **info.get('params', {})}
    if info.get('home'):
        conf.home = list(info['home'])
    if info.get('tagline'):
        conf.tagline = info['tagline']
    conf.save(site / 'site.toml')
    content = site / 'content'
    pages = theme_dir(theme, site) / 'starter'
    if pages.is_dir():
        _copy_starter(pages, site, title)
    if not (content / '_index.md').exists():
        DocFile(content / '_index.md', {'title': title}).write()
    for item in info.get('menu', []):
        name = item['url'].strip('/')
        if name and name != 'about' and '//' not in item['url'] and '#' not in item['url'] and not (content / name).exists() and not (content / f'{name}.md').exists():
            DocFile(content / name / '_index.md', {'title': item['name']}).write()
    if not (content / 'about.md').exists() and not (content / 'about').exists():
        DocFile(content / 'about.md', {'title': 'About'}, 'Say who you are.').write()
    project = Project.open(root)
    for x in plugins:
        built_in(x).initialise(project)
    if not (root / '.gitignore').exists():
        (root / '.gitignore').write_text('/build/\n/dist/\n', encoding='utf-8')
    return project
