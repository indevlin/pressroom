"""A new site's folder, from a theme's [starter] table."""

from __future__ import annotations

from pathlib import Path

from .build import theme_dir, theme_info
from .config import MenuItem, SiteConfig
from .docfile import DocFile
from .plugin import BUILT_IN, built_in
from .project import Project, ProjectError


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
    conf.save(site / 'site.toml')
    content = site / 'content'
    DocFile(content / '_index.md', {'title': title}).write()
    for item in info.get('menu', []):
        name = item['url'].strip('/')
        if name and name != 'about':
            DocFile(content / name / '_index.md', {'title': item['name']}).write()
    DocFile(content / 'about.md', {'title': 'About'}, 'Say who you are.').write()
    project = Project.open(root)
    for x in plugins:
        built_in(x).initialise(project)
    if not (root / '.gitignore').exists():
        (root / '.gitignore').write_text('/build/\n/dist/\n', encoding='utf-8')
    return project
