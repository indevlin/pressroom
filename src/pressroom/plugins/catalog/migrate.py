"""Move records/software and records/products into the catalog.

    records/software/<path>.md  -> records/catalog/software/<path>.md
                                   category "Software/<first of categories>"
    records/products/<path>.md  -> records/catalog/catalog/<path>.md
                                   category "Catalog/<listing.category>"

"Software" (kind software) and "Catalog" (kind made-to-order) become
top-level categories, so /software/<name>/ and /catalog/<name>/ keep their
URLs. Each software subcategory takes its old /categories/<name>/ term URL
as an alias. A product's listing.blurb becomes its description, and a
product that was not listed becomes a draft. business.toml swaps the
software feature for the catalog; site.toml drops category filters, which
the subcategories now provide.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from ...docfile import DocFile
from ...content import urlize
from .model import Categories, join, split

SOFTWARE = 'Software'
GOODS = 'Catalog'


def _category_order(ws) -> list[str]:
    """Software categories in the order site.toml's filters list them."""
    from ...config import SITE_FILE, SiteConfig

    path = ws.site_dir / SITE_FILE
    if not path.is_file():
        return []
    cfg = SiteConfig.load(path)
    filters = (cfg.params.get('software') or {}).get('filters') or []
    return [str(f.get('term')) for f in filters if isinstance(f, dict) and f.get('taxonomy') == 'categories']


def migrate(ws, dry_run: bool = False) -> list[str]:
    report: list[str] = []
    cats = Categories.load(ws)
    dest_root = ws.records('catalog')
    moves: list[tuple[Path, Path, dict]] = []

    sw_root = ws.records('software')
    sw_files = sorted(p for p in sw_root.rglob('*.md')) if sw_root.is_dir() else []
    if sw_files:
        top = cats.get(SOFTWARE) or cats.ensure(SOFTWARE, 'software')
        if not top.kind:
            top.kind = 'software'
        for name in _category_order(ws):
            c = cats.ensure(f'{SOFTWARE}/{name}')
            alias = f'/categories/{urlize(name)}/'
            if alias not in c.aliases:
                c.aliases.append(alias)
        top_slug = cats.url(SOFTWARE).strip('/')
        for path in sw_files:
            doc = DocFile.read(path)
            if doc.data.get('kind') not in (None, 'software'):
                continue
            first = (doc.data.get('categories') or [None])[0]
            category = join([SOFTWARE, *split(str(first))]) if first else SOFTWARE
            c = cats.ensure(category)
            if first:
                alias = f'/categories/{urlize(str(first))}/'
                if alias not in c.aliases:
                    c.aliases.append(alias)
            changes = {'kind': 'item', 'category': category, '-categories': None}
            moves.append((path, dest_root / top_slug / path.relative_to(sw_root), changes))

    pr_root = ws.records('products')
    pr_files = sorted(p for p in pr_root.rglob('*.md')) if pr_root.is_dir() else []
    if pr_files:
        top = cats.get(GOODS) or cats.ensure(GOODS, 'made-to-order')
        if not top.kind:
            top.kind = 'made-to-order'
        top_slug = cats.url(GOODS).strip('/')
        subs = set()
        for path in pr_files:
            listing = DocFile.read(path).data.get('listing')
            if isinstance(listing, dict) and listing.get('category'):
                subs.add(str(listing['category']))
        for sub in sorted(subs, key=str.lower):
            cats.ensure(join([GOODS, *split(sub)]))
        for path in pr_files:
            doc = DocFile.read(path)
            if doc.data.get('kind') not in (None, 'product'):
                continue
            listing = doc.data.get('listing') if isinstance(doc.data.get('listing'), dict) else {}
            sub = listing.get('category')
            category = join([GOODS, *split(str(sub))]) if sub else GOODS
            cats.ensure(category)
            changes = {'kind': 'item', 'category': category, '-listing.category': None}
            if listing.get('blurb') and not doc.data.get('description'):
                changes['description'] = listing['blurb']
                changes['-listing.blurb'] = None
            if not listing:
                changes['draft'] = True
            moves.append((path, dest_root / top_slug / path.relative_to(pr_root), changes))

    if not moves:
        return ['nothing to move: no records/software or records/products']

    for src, dest, changes in moves:
        cat = changes['category']
        note = ' (draft: it was not listed)' if changes.get('draft') else ''
        report.append(f'  {src.relative_to(ws.root)} -> {dest.relative_to(ws.root)}  [{cat}]{note}')
        if dest.exists():
            report.append(f'    ! {dest.relative_to(ws.root)} exists; left {src.name} where it is')
            continue
        if dry_run:
            continue
        doc = DocFile.read(src)
        data: dict = {}
        if 'format' not in doc.data:
            data['format'] = 1
        for k, v in doc.data.items():
            if k in ('kind', 'category'):
                continue
            data[k] = v
            if k == 'format':
                data['kind'] = 'item'
                data['category'] = cat
        data.setdefault('kind', 'item')
        data.setdefault('category', cat)
        for key, value in changes.items():
            if key.startswith('-'):
                parts = key[1:].split('.')
                node = data
                for part in parts[:-1]:
                    node = node.get(part) if isinstance(node, dict) else None
                if isinstance(node, dict):
                    node.pop(parts[-1], None)
            elif key not in ('kind', 'category'):
                data[key] = value
        doc.data = data
        dest.parent.mkdir(parents=True, exist_ok=True)
        doc.path = dest
        doc.write()
        src.unlink()

    report.insert(0, f'catalog: {len(moves)} record(s)' + (' (dry run)' if dry_run else ''))
    report.append('  categories: ' + ', '.join(f'{c.path} {cats.url(c.path)}' for c in cats.all()))
    if dry_run:
        return report

    cats.save()
    for root in (sw_root, pr_root):
        if root.is_dir() and not any(p.is_file() for p in root.rglob('*')):
            shutil.rmtree(root)

    if 'software' in ws.profile.plugins or 'catalog' not in ws.profile.plugins:
        ws.profile.plugins = list(dict.fromkeys('catalog' if p == 'software' else p for p in ws.profile.plugins + ['catalog']))
    ws.save()
    report.append('  business.toml: features ' + ', '.join(ws.profile.plugins))

    from ...config import SITE_FILE, SiteConfig

    sp = ws.site_dir / SITE_FILE
    if sp.is_file():
        cfg = SiteConfig.load(sp)
        sw = cfg.params.get('software') or {}
        filters = sw.get('filters') or []
        kept = [f for f in filters if not (isinstance(f, dict) and f.get('taxonomy') == 'categories')]
        if len(kept) != len(filters):
            sw['filters'] = kept
            cfg.params['software'] = sw
            cfg.save()
            report.append(f'  site.toml: {len(filters) - len(kept)} category filter(s) dropped (subcategories list them)')
    return report
