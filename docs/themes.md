# Themes

A theme is a folder with `templates/` (Jinja) and optionally `static/` and
`theme.toml`:

```toml
description = "Shown by `pressroom themes`."
parent = "webcomic"       # templates and files not found here come from this theme
[types.comic]             # content types; see sites.md
[starter]                 # menu, sections and taxonomies `init` writes
```

A site's own themes go in `site/themes/NAME/`. A template in `site/templates/`
replaces the theme's file of the same name, which is enough for most changes.

## Which template a page uses

First found wins: the site, the theme, its parents, then plugins.

| Page | Templates |
|---|---|
| front page | home.html, list.html |
| section | `<layout>.html`, `<section>/list.html`, list.html |
| page | `<section>/<layout>.html`, `<layout>.html`, `<section>/single.html`, single.html |
| term | `<taxonomy>/taxonomy.html`, taxonomy.html |
| taxonomy | `<taxonomy>/terms.html`, terms.html |
| in a feed | `<section>/feed.html`, feed.html, else the summary |

## What templates see

`page`: title, link_title, description, date, params, content, summary, url,
path, pages, regular_pages, ancestors, children (the terms inside a term), get_terms(taxonomy), asset(name),
number, first, prev, next, last, scheduled (previews only).

`site`: title, config, params, menu, business, social, pages, year, now,
preview, regular_pages(section), ordered(section), next_in(section),
get_page(path), has(section), file_exists(path), taxonomies, plural(name).

Filters: rel_url, abs_url, markdown, markdownify, plainify, date_long,
iso_date, truncate_text, urlize, humanize, by_date, by_weight, groupby_run,
srcset, rebase, urlquery, embed (a video link's player: `.src`, `.name`, `.tall`, or nothing). Global: glyph(name).

A section with a `sequence` also gets `/<section>/pages.json`, its addresses in
order.

## webcomic

The front page is the latest episode. Every episode has First, Previous,
Random, Next and Latest above and below it; the left and right arrow keys work
too. There's an archive grouped by storyline, cast pages with each person's
episodes, and feeds that carry the panels.

- **Panels**: `panels` in front matter, images, films or links to videos elsewhere, top to
  bottom. Each has `src`, `alt`, and optionally `title`, and for video `poster`
  and `captions` (WebVTT). A YouTube video plays in the page, with the picture
  YouTube has for it; `poster` is for lists. A site with a `csp` needs `frame-src https://www.youtube-nocookie.com` in it.
- **Facts beside the episode**: `[params] facts`, a list of `{ key, label }`.
  Any front matter key works. One that's also a taxonomy links to its pages.
- **Transcript**: `transcript` in front matter, Markdown.
- **Cast**: pages in `content/cast/`, matched to the `characters` taxonomy by
  title. `portrait` is their picture, best upright, and `role` a line under the
  name.
- **Thumbnails**: `thumb`, else the first panel or its poster. `thumb` is also
  the picture for shared links, else `[params] image`.

To restyle it, add `static/res/site.css` and set the variables at the top of
webcomic.css (`--ground`, `--stage`, `--ink`, `--muted`, `--line`, `--accent`,
`--font-text`, `--font-head`). Fonts go in `static/res/fonts.css`. Replace
`templates/partials/masthead.html` for your own header. `images/favicon.png`
and `images/apple-touch-icon.png` are used when they exist.
