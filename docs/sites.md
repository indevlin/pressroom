# Sites and pages

```
site/
  site.toml
  content/        pages
  static/         copied as it is
  templates/      overrides of the theme's
  themes/         themes of the site's own
  glyphs/         icons of your own
brand/            colours, fonts, logos
records/          the catalog
build/  dist/     written by Pressroom; keep them out of git
```

`site.toml` may also sit at the top, with `content/` beside it.

## site.toml

```toml
title = "My Strip"
base_url = "https://example.com/"
theme = "webcomic"
language = "en-us"
timezone = "America/Chicago"       # for publish times; empty uses this computer's
description = "One sentence for search engines."
footer = "&copy; {Year} Me"        # Markdown
notice = ""                        # small print under the footer
credit = true                      # "Built with Pressroom" after the footer, on its line; false leaves it out
search = false                     # true: a search page at /search/
plugins = ["brand"]                # brand, catalog, and installed add-ons by name

[[menu]]
name = "Archive"
url = "/comic/"

[taxonomies]                       # singular = plural
category = "categories"
tag = "tags"
character = "characters"

[sections.comic]
sequence = "episode"               # front matter key that orders the section
cadence = { days = ["mon", "thu"], time = "09:00" }    # or { every = 14, time = "09:00" }

[params]                           # free-form; templates read site.params

[owner]                            # for the business shortcode
name = "Me"
email = "me@example.com"

[mounts]                           # files outside the site, for the policy shortcode
"policies/app.md" = "../../app/PRIVACY.md"

[deploy]                           # see Publishing
```

`init` writes the cadence as a table of its own, `[sections.comic.cadence]`, with
`days` and `time` under it. Use one form or the other.

## Search

`search = true` (**A search page** in **Settings**) builds `/search/`, which finds
the pages holding every word typed: titles, text, descriptions and transcripts.
Titles that match come first, then the newest, each with the line where the word
is. It runs in the visitor's browser from a file the build writes, so it works
on any host and opened from disk, with nothing sent anywhere. Add it to the menu:

```toml
[[menu]]
name = "Search"
url = "/search/"
```

A page can be found at `/search/?q=words`.

## Content

`content/about.md` is `/about/`. A folder is a section, titled by its
`_index.md`; `content/_index.md` is the front page.

A page with files of its own is a folder holding `index.md`:

```
content/comic/0007-paperwork/
  index.md                         /comic/0007-paperwork/
  panel-1.png                      refer to it as panel-1.png
```

Keep a scheduled page's images beside it. They're published when the page is;
anything in `static/` is public from the next push. `check` points out a
scheduled page that uses a static file.

Of the names in `static/` that start with a dot, only `.htaccess` and
`.well-known/` are published.

Front matter the engine reads: `title`, `linkTitle`, `description`, `date`,
`publish`, `expire`, `draft`, `weight`, `slug`, `url`, `aliases`, `layout`,
`build` (`render`/`list`: never), `sitemap` (`disable`), and each taxonomy by
either name ([Folders, categories and tags](organising.md)). Every other key is yours and reaches templates as `page.params`.

## Publishing times

- A page is live from `publish`, or from `date` if it has no `publish`, until
  `expire`.
- `2027-01-07` means midnight; `2027-01-07 09:00` is in the site's timezone,
  daylight saving included.
- In a section with a cadence, a page with neither is **waiting**. It's held
  back until `queue` gives it a time.
- `queue` works in sequence order and starts after the last time already taken
  in the section, so adding pages never moves ones you've scheduled.
- A page that isn't live is left out everywhere: its files, lists, feeds,
  taxonomies, neighbours' links and the sitemap.

## Content types

`new TYPE TITLE` starts a page from a type. Themes bring types; a site adds
its own or overrides a theme's, key by key:

```toml
[types.comic]
section = "comic"
bundle = true                      # a folder with index.md
name = "{episode:04}-{slug}"       # built from the front matter and {slug}
fields = [
  { key = "episode", kind = "sequence" },
  { key = "system", label = "System", required = true },
  { key = "galactic_date", kind = "date", default = "{date+1286y}" },
  { key = "mood", choices = ["calm", "loud"] },
  { key = "panels", kind = "media", required = true },
]
```

Kinds: `text`, `number`, `date`, `list`, `flag`, `media` (a list of
`{src, alt}`, where `src` can be a link to a video), and `sequence` (one more than the section's highest).
`{today}`, `{date}` (the publish day) and `+Ny` (years later) work in defaults.
A default that needs the publish day is filled when the page gets one.

## Markdown and shortcodes

Tables, footnotes, definition lists, heading anchors, smart quotes and raw
HTML. Shortcodes are `{{< name arg key="value" >}}`:

| Shortcode | Prints |
|---|---|
| `shot src= caption= alt= wide=` | an image with a caption |
| `shots` … `/shots` | a row of them |
| `business` | the owner's contact details |
| `glyph "mail"` | an [icon](glyphs.md) |
| `video "https://…"` | a [video](videos.md) from elsewhere |
| `policy "app" ["https://…/docs/"]` | a mounted document, word for word |

`{{</* name */>}}` prints a shortcode without running it.
