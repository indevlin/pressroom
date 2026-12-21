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


def _fill(into: dict, defaults: dict) -> list[str]:
    """Keys of defaults that into lacks, added in place, nested tables included."""
    added = []
    for k, v in defaults.items():
        if k not in into:
            into[k] = v
            added.append(k)
        elif isinstance(v, dict) and isinstance(into[k], dict):
            added += [f'{k}.{x}' for x in _fill(into[k], v)]
    return added


def trial(cfg: SiteConfig, theme: str, site: Path) -> SiteConfig:
    """cfg as it would be with another theme, its starter settings filling what cfg lacks. Nothing is written."""
    info = theme_info(theme_dir(theme, site)).get('starter', {})
    cfg.theme, cfg.home = theme, []
    _fill(cfg.params, info.get('params', {}))
    _fill(cfg.taxonomies, info.get('taxonomies', {}))
    _fill(cfg.sections, info.get('sections', {}))
    cfg.tagline = cfg.tagline or info.get('tagline', '')
    return cfg


def adopt(project: Project, theme: str) -> list[str]:
    """Switches a site to a theme, and adds the theme's sample settings and pages that the site doesn't have.

    Nothing the site has is changed: settings, pages and pictures it already holds stay as they are.
    Returns what was added.
    """
    site = project.site_dir
    cfg = SiteConfig.load(site / 'site.toml')
    info = theme_info(theme_dir(theme, site)).get('starter', {})
    done = []
    if cfg.theme != theme:
        cfg.theme = theme
        cfg.home = []
        done.append(f'theme: {theme}')
    done += [f'setting: params.{k}' for k in _fill(cfg.params, info.get('params', {}))]
    done += [f'setting: taxonomies.{k}' for k in _fill(cfg.taxonomies, info.get('taxonomies', {}))]
    done += [f'setting: sections.{k}' for k in _fill(cfg.sections, info.get('sections', {}))]
    if info.get('tagline') and not cfg.tagline:
        cfg.tagline = info['tagline']
        done.append('setting: tagline')
    cfg.save()
    source = theme_dir(theme, site) / 'starter'
    for f in sorted(source.rglob('*')) if source.is_dir() else []:
        if not f.is_file():
            continue
        rel = f.relative_to(source)
        target = site / rel
        if rel.as_posix() == 'content/_index.md' and target.is_file():
            have, theirs = DocFile.read(target), DocFile.read(f)
            added = [k for k in theirs.data if k not in have.data and k != 'title']
            if added:
                for k in added:
                    have.data[k] = theirs.data[k]
                have.write()
                done.append(f'front page: {", ".join(added)}')
            continue
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix in ('.md', '.toml', '.txt'):
            target.write_text(f.read_text(encoding='utf-8').replace('{title}', cfg.title), encoding='utf-8')
        else:
            target.write_bytes(f.read_bytes())
        done.append(f'file: {rel.as_posix()}')
    return done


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
