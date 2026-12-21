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
srcset, rebase, urlquery, embed (a video link's player: `.src`, `.name`, `.tall`, or nothing). Global: glyph(name), and pressroom (`.name`, `.url`).

A theme with a footer of its own can end it the way the built-in ones do, with
the copyright from `footer` and "Built with Pressroom" after it on one line:

```html
{% include "partials/footer_line.html" %}
```

A section with a `sequence` also gets `/<section>/pages.json`, its addresses in
order.

## Choosing one

`pressroom init PATH TITLE --theme NAME` starts a site with a theme's sample
pages, menu and front page, ready to build; `pressroom themes` lists them. Replace
the sample text and pictures with your own. Every theme except `webcomic` is
built on `standard`, so its blocks, catalog, brand and settings all work too.

| Theme | For |
|---|---|
| `standard` | Pages, news, lists and a catalog |
| `blog` | Posts by date, with authors, tags and covers |
| `docs` | Documentation in chapters |
| `portfolio` | Projects shown as pictures |
| `event` | A conference, festival or meetup |
| `landing` | One product or service on one page |
| `restaurant` | A restaurant, café or bar |
| `workshop` | A maker or small shop: pieces, prices, commissions |
| `webcomic` | A comic, episode by episode |

## Accessible and responsive

Every built-in theme works on phones, tablets and desktops, and with a keyboard
and a screen reader:

- Layouts reflow from one column to several; nothing scrolls sideways. Menus
  fold into a button on narrow screens.
- A "Skip to content" link, landmarks, one main heading per page and headings
  in order.
- Every control can be reached and used with a keyboard, with a visible focus
  ring. Code blocks that scroll can be focused and scrolled with the keys.
- Text meets WCAG AA contrast. From a brand's colours, Pressroom picks the text
  colour on buttons and the quiet text colour so they stay readable; set
  `on-accent` or `muted` in brand.toml to choose them yourself.
- Pictures need a description: each picture field has one beside it, and
  `check` reports a page with a picture and no description.
- Motion stops when the system asks for less of it.

Each theme is tested with automated accessibility checks at phone, tablet and
desktop widths. Your own text, pictures and colours count too: describe every
picture, and keep headings in order.

## Adding to a theme

theme.toml can also have:

```toml
css = ["res/extra.css"]   # linked after the parent's styles
home = ["intro", "latest_posts"]   # the front page's blocks when the site hasn't chosen
[blocks]
latest_posts = ["Latest posts", "What the block shows, for the front page's settings."]
[starter]
home = ["intro", "latest_posts"]   # written to the new site's front page
tagline = "A line under the title"
[starter.params]                  # written to the new site's site.toml
```

A theme's `starter/` folder is copied into every new site made with it,
`{title}` replaced by the site's title. Blocks are templates in
`templates/blocks/NAME.html`.

Templates also have the filters `toc` (a page's h2 and h3 headings as links)
and `ics_date` (a date for a calendar file).

## standard

Pages, news, lists, and the catalog, in the brand's colours and fonts.

![A site with the standard theme](images/site-shop.png)

## blog

![The blog theme on a desktop and a phone](images/theme-blog.png)

Posts in `content/posts/`, newest first on the front page and by year at
`/posts/`. Each post shows its author, date, reading time, tags and cover, with
links to the older and newer post. Fields: `description` (the summary in lists),
`author`, `cover` and `cover_alt`, `tags`.

## docs

![The docs theme on a desktop and a phone](images/theme-docs.png)

Chapters are folders in `content/docs/`, each with an `_index.md`; pages are in
`weight` order, then by title. Every page has the contents in a sidebar (folded
away on phones), "On this page" from its headings, and Previous and Next in
reading order. The front page's `doc_start` block lists every chapter.

## portfolio

![The portfolio theme on a desktop and a phone](images/theme-portfolio.png)

Projects in `content/work/`, shown as a grid of covers on the front page and at
`/work/`, where they can be filtered by kind of work (the `disciplines`
taxonomy). A project has `cover` and `cover_alt` (both required), `year`,
`client`, `role`, `link`, and `gallery`, more pictures shown under its text.
`weight` puts projects in your order; with none, newest first. `contact.md` is
a page for how to reach you.

## event

![The event theme on a desktop and a phone](images/theme-event.png)

The event's facts are in site.toml:

```toml
[params.event]
starts = "2027-05-14T09:00:00"
ends = "2027-05-15T17:00:00"
timezone = "America/Chicago"
venue = "Riverside Hall"
address = "100 River Street, Springfield"
map = "https://www.openstreetmap.org/…"   # a link to a map
tickets = "https://example.com/tickets"
tickets_label = "Get tickets"
price = "From $40"
getting_there = "How to get there, step-free access."
```

The front page shows them with **Get tickets** and **Add to calendar** (a
calendar file of every session), then the schedule, speakers and venue.
Sessions are in `content/schedule/` with `starts`, `ends`, `room`, `kind`
(Talk, Workshop, Panel, Break or Social) and `speakers`, the titles of speaker
pages. Speakers are in `content/speakers/` with `role`, `photo` and `photo_alt`;
with no photo they show their initials. Each speaker's page lists their
sessions.

## landing

![The landing theme on a desktop and a phone](images/theme-landing.png)

One page about one thing, set in the front matter of `content/_index.md`:

| Key | What it is |
|---|---|
| `hero` | `headline`, `lead`, `primary` and `secondary` buttons (`label`, `url`), `note`, `image`, `image_alt` |
| `features` | A list of `glyph`, `title`, `text` |
| `shots` | A list of `src`, `alt`, `caption` |
| `plans` | A list of `name`, `price`, `per`, `blurb`, `includes` (a list), `url`, `label`, `featured` |
| `faq` | A list of `q` and `a`; each question opens to its answer |
| `cta` | `title`, `text`, `label`, `url` |

A part with nothing in it is left out. The page's own text appears between the
screenshots and the pricing. The menu links to `#features`, `#pricing` and
`#questions` on the page.

## restaurant

![The restaurant theme on a desktop and a phone](images/theme-restaurant.png)

The place's facts are in site.toml:

```toml
[params.place]
image = "/images/hero.webp"
image_alt = "What the picture shows"
booking = "https://example.com/book"
booking_label = "Book a table"
phone = "+1 555 0100"
email = "hello@example.com"
address = "12 Market Street, Springfield"
map = "https://www.openstreetmap.org/…"
currency = "$"
note = "A line under the menu, such as about allergies."
hours = [
  { days = "Monday", times = "Closed" },
  { days = "Tuesday to Sunday", times = "12:00–22:00" },
]
[params.place.marks]       # the letters used beside dishes, and what they mean
V = "Vegetarian"
GF = "Gluten free"
```

The menu is in `content/menu/`, a page for each section (Starters, Mains…) in
`weight` order, with `served` and its dishes in front matter:

```yaml
dishes:
  - { name: "Soup of the day", description: "With bread.", price: "8", marks: [V] }
```

`/menu/` shows every section with links to each and a key to the marks. The
front page has the first dishes of each section, opening hours, and where to
find you; the phone number can be tapped to call.

## workshop

![The workshop theme on a desktop and a phone](images/theme-workshop.png)

For a maker or a small shop. The pieces are in `content/work/`, each in its own
folder with its photos:

```yaml
title: Walnut bowl
description: A turned bowl, wide and shallow.
photos:
  - { src: photo.webp, alt: "The bowl from above" }
price: 120
status: Available        # Available, Made to order or Sold
materials: [Black walnut, Oil finish]
size: 30 cm across
featured: true           # first on the front page
```

`/work/` shows them in a grid, sold ones last. A piece's page has its photos,
price, materials and size, and a button that writes to `email` about it. The
front page has a picture, three pieces (featured first), how the work is made,
and commissions, all from site.toml:

```toml
[params.shop]
image = "/images/workshop.webp"
image_alt = "What the picture shows"
email = "hello@example.com"
currency = "$"
process = [
  { title = "Choosing the wood", text = "…" },
  { title = "Shaping by hand", text = "…" },
]
[params.shop.commission]
text = "What to ask for, and what happens next."
label = "Ask about a commission"
url = ""                 # else an email to `email`
```

With the catalog on, the front page shows the catalog's featured items instead
of `work/`'s.

## webcomic

![A site with the webcomic theme](images/site-comic.png)

The front page is the latest episode. Every episode has First, Previous,
Random, Next and Latest above and below it; the left and right arrow keys work
too. There's an archive grouped by storyline, cast pages with each person's
episodes, and feeds that carry the panels.

- **Panels**: `panels` in front matter, images, films or links to videos elsewhere, top to
  bottom. Each has `src`, `alt`, and optionally `title`, and for video `poster`
  and `captions` (WebVTT). A YouTube video plays in the page, with the picture
  YouTube has for it; `poster` is for lists. A site with a hand-written `csp` needs `frame-src https://www.youtube-nocookie.com` in it; `csp = "auto"` adds it.
- **Facts beside the episode**: `[params] facts`, a list of `{ key, label }`.
  Any front matter key works. One that's also a taxonomy links to its pages.
- **Transcript**: `transcript` in front matter, Markdown.
- **Cast**: pages in `content/cast/`, matched to the `characters` taxonomy by
  title. `portrait` is their picture, best upright, and `role` a line under the
  name.
- **Thumbnails**: the page's picture, as in [Videos](videos.md#the-pages-picture).
  It's also the picture for shared links, else `[params] image`.

To restyle it, add `static/res/site.css` and set the variables at the top of
webcomic.css (`--ground`, `--stage`, `--ink`, `--muted`, `--line`, `--accent`,
`--font-text`, `--font-head`). Fonts go in `static/res/fonts.css`. Replace
`templates/partials/masthead.html` for your own header. `images/favicon.png`
and `images/apple-touch-icon.png` are used when they exist.
