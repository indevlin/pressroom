"""Catalog: everything you make, sell or publish, filed in a tree of categories.

Categories live in records/catalog.toml and items in records/catalog/ (see
model.py for both formats). Each top-level category declares a kind that
decides which fields its items have and how their pages look:

    software        titles you publish: platforms, where to get it, screenshots
    made-to-order   goods with a recipe (materials and time) for quoting
    general         goods with a price and a picture

An item may override its category's kind with ``type:``.

On the website each category is a page at its path (/software/,
/software/applications/), listing the items below it; each item is a page
under its top-level category (/software/edld/). Only fields the templates
name reach a page; recipe costs never do.
"""

from __future__ import annotations

from datetime import datetime

from ...content import Page
from ...plugin import HomeBlock, SitePlugin
from .model import KINDS, Categories, Item, items  # noqa: F401

LISTING_KEYS = (
    'featured',
    'sku',
    'blurb',
    'price',
    'price_from',
    'price_note',
    'stock',
    'sold_out',
    'lead_time',
    'dimensions',
    'finish',
    'weight',
    'shipping',
    'images',
    'order_url',
)
DROP = ('format', 'kind', 'mdocket', 'type', 'category', 'materials', 'lines', 'listing', 'id', 'updated', 'summary')


def to_number(value):
    if value in (None, ''):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace('$', '').replace(',', '').strip()
    try:
        return float(text)
    except ValueError:
        return None


def default_home(ws) -> list[str]:
    """The home blocks a site gets until site.toml lists its own."""
    if ws.enabled('catalog'):
        if PLUGIN.has_software(ws):
            return ['hero', 'new_releases', 'news', 'software', 'software_filters']
        return ['intro', 'catalog_featured', 'news']
    return ['intro', 'news']


def item_page(it: Item, cats: Categories, host=None) -> Page:
    kind = it.kind(cats)
    data = it.data
    params = {k: v for k, v in data.items() if k not in DROP}
    params['title'] = it.title
    params['catalog'] = {'kind': kind, 'category': it.category, 'id': it.id}
    if kind == 'software':
        layout = 'catalog/software'
    else:
        layout = 'catalog/product'
        src = data.get('listing') if isinstance(data.get('listing'), dict) else {}
        listing = {k: src[k] for k in LISTING_KEYS if k in src}
        for key in ('price', 'price_from'):
            if key in listing:
                listing[key] = to_number(listing[key])
        if not listing.get('blurb') and (data.get('description') or data.get('summary')):
            listing['blurb'] = data.get('description') or data.get('summary')
        params['listing'] = listing
        params['product'] = {'materials': [str(m) for m in src.get('materials') or []]}
        if 'date' not in params and data.get('updated'):
            u = data['updated']
            params['date'] = datetime(u.year, u.month, u.day) if hasattr(u, 'year') else u
    extra = getattr(host, 'catalog_params', None)
    if extra:
        params.update(extra(data, kind))
    params.setdefault('layout', layout)
    top = cats.slug_parts(it.category)[:1] or ['catalog']
    return Page(kind='page', path=it.url(cats), params=params, body=it.doc.body, source=it.path, section=top[0], origin='catalog')


def category_page(c, cats: Categories) -> Page:
    params = {'title': c.name, 'layout': 'catalog/category'}
    if c.description:
        params['description'] = c.description
    if c.aliases:
        params['aliases'] = list(c.aliases)
    return Page(kind='section', path=cats.url(c.path), params=params, section=cats.slug_parts(c.path)[0], origin='catalog')


class CatalogPlugin(SitePlugin):
    id = 'catalog'
    name = 'Catalog'
    summary = 'Everything you make, sell or publish, in categories, each with its own page on your website.'
    glyph = 'store'

    def default_home(self, host) -> list[str]:
        return default_home(host)

    def initialise(self, ws) -> None:
        ws.records('catalog').mkdir(parents=True, exist_ok=True)
        cats = Categories.load(ws)
        if not cats.tops():
            cats.ensure('Catalog', 'made-to-order')
            cats.save()

    def has_software(self, ws) -> bool:
        cats = Categories.load(ws)
        return any(cats.kind_of(c.path) == 'software' for c in cats.tops()) or any(it.override == 'software' for it in items(ws))

    def taxonomies(self, ws=None) -> dict[str, str]:
        return {'platform': 'platforms'} if ws is not None and self.has_software(ws) else {}

    def site_pages(self, ws, site) -> list:
        cats = Categories.load(ws)
        out = []
        for it in items(ws):
            if not it.category:
                continue
            cats.ensure(it.category)
            out.append(item_page(it, cats, ws))
        content = ws.site_dir / 'content'
        for c in cats.all():
            url = cats.url(c.path)
            if (content / url.strip('/') / '_index.md').is_file():
                continue
            out.append(category_page(c, cats))
        site._catalog = cats
        return out

    def site_ready(self, builder) -> None:
        """Category pages own their items: breadcrumbs and lists follow the tree."""
        from ...build import by_weight

        cats: Categories = getattr(builder, '_catalog', None) or Categories.load(builder.ws)
        sections = {}
        for c in cats.all():
            page = builder.by_path.get(cats.url(c.path))
            if page is None or page.kind != 'section':
                continue
            page.params.setdefault('layout', 'catalog/category')
            page.params['catalog'] = {'category': c.path, 'kind': cats.kind_of(c.path)}
            if c.description and not page.params.get('description'):
                page.params['description'] = c.description
            if c.aliases and not page.params.get('aliases'):
                page.params['aliases'] = list(c.aliases)
            sections[c.path] = page
        for p in builder.pages:
            if p.origin != 'catalog' or p.kind != 'page':
                continue
            target = sections.get((p.params.get('catalog') or {}).get('category'))
            if target is None or target is p.parent:
                continue
            if p.parent is not None and p in p.parent.pages:
                p.parent.pages.remove(p)
            p.parent = target
            if p.listed:
                target.pages.append(p)
        for s in sections.values():
            s.pages = by_weight(s.pages)

    def static_dir(self):
        return None

    def write_assets(self, ws, builder) -> None:
        if self.has_software(ws):
            src = self.folder() / 'static' / 'res' / 'software.css'
            builder.write('res/software.css', src.read_text(encoding='utf-8'))

    def site_css(self, ws, site) -> list[str]:
        return ['/res/software.css'] if self.has_software(ws) else []

    def site_helpers(self, builder) -> dict:
        from ...build import by_date, by_weight

        def cats() -> Categories:
            c = getattr(builder, '_catalog', None)
            if c is None:
                c = builder._catalog = Categories.load(builder.ws)
            return c

        def all_items() -> list[Page]:
            return [p for p in builder.pages if p.origin == 'catalog' and p.kind == 'page' and p.listed]

        def category_of(page) -> str:
            return ((page.params.get('catalog') or {}).get('category') or '') if page is not None else ''

        def catalog_items(page_or_path=None, recursive: bool = True) -> list[Page]:
            path = page_or_path if isinstance(page_or_path, str) else category_of(page_or_path)
            if not path:
                return by_weight(all_items())
            inside = set(cats().subtree(path)) if recursive else {path}
            return by_weight([p for p in all_items() if category_of(p) in inside])

        def catalog_children(page) -> list[Page]:
            out = []
            for c in cats().children(category_of(page)):
                pg = builder.by_path.get(cats().url(c.path))
                if pg is not None:
                    out.append(pg)
            return out

        def catalog_top(page):
            parts = category_of(page).split('/')
            return builder.by_path.get(cats().url(parts[0])) if parts and parts[0] else None

        def catalog_tops(kind=None) -> list[Page]:
            out = []
            for c in cats().tops():
                if kind and cats().kind_of(c.path) != kind:
                    continue
                pg = builder.by_path.get(cats().url(c.path))
                if pg is not None:
                    out.append(pg)
            return out

        def catalog_of_kind(kind: str) -> list[Page]:
            return [p for p in by_weight(all_items()) if catalog_kind(p) == kind]

        def catalog_goods() -> list[Page]:
            return [p for p in catalog_tops() if catalog_kind(p) != 'software']

        def catalog_kind(page) -> str:
            return (page.params.get('catalog') or {}).get('kind') or 'general'

        def catalog_item(name: str):
            for p in all_items():
                if (p.params.get('catalog') or {}).get('id') == name or p.path.rstrip('/').endswith('/' + name):
                    return p
            return None

        def catalog_groups(page) -> list:
            """(name, items) per child category, then items filed directly here."""
            out = []
            for child in catalog_children(page):
                found = catalog_items(child)
                if found:
                    out.append((child.title, found))
            direct = catalog_items(page, recursive=False)
            if direct:
                out.append(('Other' if out else '', direct))
            return out

        def featured(pages):
            pages = [p for p in pages if p.kind == 'page']
            f = [p for p in pages if (p.params.get('listing') or {}).get('featured')]
            return (f or pages)[:3]

        def sorted_titles(pages):
            tag = (builder.config.params.get('software') or {}).get('newReleaseTag', 'New Releases')
            pages = [p for p in pages if p.kind == 'page']
            new = [p for p in by_date(pages) if tag in (p.params.get('tags') or [])]
            rest = [p for p in by_weight(pages) if tag not in (p.params.get('tags') or [])]
            return {'new': new, 'rest': rest}

        def price_text(page) -> str:
            sale = page.params.get('sale') or {}
            s = page.params.get('software') or {}
            if isinstance(sale, dict) and sale.get('price') not in (None, ''):
                try:
                    amount = f'{float(sale["price"]):.2f}'
                except (TypeError, ValueError):
                    amount = str(sale['price'])
                text = f'{sale.get("currency", "$")}{amount}'
                if sale.get('note'):
                    text += f' ({sale["note"]})'
                return text
            return str(s.get('price') or '')

        return {
            'catalog_items': catalog_items,
            'catalog_children': catalog_children,
            'catalog_top': catalog_top,
            'catalog_tops': catalog_tops,
            'catalog_goods': catalog_goods,
            'catalog_of_kind': catalog_of_kind,
            'catalog_kind': catalog_kind,
            'catalog_item': catalog_item,
            'catalog_groups': catalog_groups,
            'catalog_featured': featured,
            'software_sorted': sorted_titles,
            'software_price': price_text,
        }

    def home_blocks(self) -> list[HomeBlock]:
        return [
            HomeBlock('catalog_featured', 'Featured', 'Catalog buttons and three featured items.'),
            HomeBlock('new_releases', 'New releases', 'Software tagged New Releases, as large cards.'),
            HomeBlock('software', 'Software', 'Six more software titles, as cards.'),
            HomeBlock('software_filters', 'Software filters', 'The category and tag chips.'),
        ]

    def checks(self, ws) -> list[str]:
        out = []
        cats = Categories.load(ws)
        static = ws.site_dir / 'static'
        for it in items(ws):
            name = it.path.relative_to(ws.records('catalog')).as_posix()
            if not it.category:
                out.append(f'{name}: no category, so it is not on the website')
                continue
            if it.category not in cats:
                out.append(f'{name}: category {it.category!r} is not in catalog.toml')
            if it.kind(cats) == 'software':
                icon = (it.data.get('software') or {}).get('icon')
                if icon and not (static / str(icon).lstrip('/')).is_file():
                    out.append(f'{name}: icon {icon} not found in site/static')
            elif not it.draft:
                l = it.data.get('listing') or {}
                if not (l.get('price') or l.get('price_from')):
                    out.append(f"{name}: listed without a price (shows 'Price on request')")
        legacy = [d for d in ('software', 'products') if ws.records(d).is_dir() and any(ws.records(d).rglob('*.md'))]
        if legacy:
            out.append(f"records/{' and records/'.join(legacy)} not yet moved: run 'catalog migrate'")
        return out


PLUGIN = CatalogPlugin()
