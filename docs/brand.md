# Brand

One folder holds a name, colours, fonts and logos. The website reads it, and so
does any other application that makes things for the same business.

![The Brand panel](images/brand.png)

```
brand/
  brand.toml      the only file to change
  brand.css       written from it
  logo/           mark.svg, lockup.svg …
  fonts/          font files, served by the site itself
```

```toml
name = "Larkfield"

[colors]
color1 = "#f7f7f5"      # page background
color2 = "#1b1d1f"      # text
color3 = "#d9dbdd"      # borders and panels
color4 = "#2d5f8a"      # headings and links
accent = "#4f8fc0"      # highlights
paper = "#ececea"       # inset surfaces
muted = "#5d6166"       # quiet text; left out, one readable on the page is worked out
on-accent = "#ffffff"   # text on accent buttons; left out, white or near-black, whichever reads better

[colors.dark]           # used when the reader's device is dark
enabled = true
color1 = "#16181a"
color2 = "#e8e9ea"

[fonts]
primary = "Lexend, system-ui, sans-serif"
mono = "ui-monospace, monospace"

[logo]
mark = "mark.svg"
lockup = "lockup.svg"
```

Any other name in `[colors]` is kept and can be used in templates and CSS as
`var(--name)`.

```sh
pressroom brand show
pressroom brand check     # text that is hard to read on its background
pressroom brand css       # writes brand.css again
```

## Logos

Two logos, chosen in the Brand panel or under `[logo]`:

| | Where it shows |
|---|---|
| `mark`, the square mark | the browser tab's icon on every page of the site; on documents, when there is no other logo |
| `lockup`, the mark with the name | the site's header, in place of its name, with **Show the brand's logo with name in the header** (`header_logo = true` in `site.toml`); quotes, invoices and receipts made by [Proprietor](https://github.com/indevlin/proprietor) |

SVG is best for both; PNG works too. A site's own `static/images/favicon.png`
or `static/images/banner.svg` comes first, where there is one.

## One brand, more than one application

There's one `brand.toml`, and every application opens that file. Nothing is
copied between them, so nothing has to be kept in step: a colour changed in one
is the colour in the other.

When the website sits in the same folder as the business, they already share
`brand/`. When it's somewhere else, point it there: **Share another folder's
brand…**, or in `site.toml`:

```toml
brand = "../shop/brand"
```

With both open, the Brand panel reads the file again when the other saves it. If
you have changes of your own by then, yours stay on screen, and Save asks before
writing over theirs.
