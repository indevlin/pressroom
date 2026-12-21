# Icons

About a hundred line icons, and marks for places people share links to. In a
page:

![The Icons panel](images/icons.png)

```
{{</* glyph "mail" */>}} Write to me
```

It takes the size and colour of the words around it. In a template:
`{{ glyph('mail') }}`.

```sh
pressroom glyphs                             # every name
pressroom glyphs list arrow                  # names with a word in them
pressroom glyphs add mail --colour '#2d5f8a' --size 48   # --color works too
pressroom glyphs brand ko-fi kofi.svg --kit URL         # a mark from its owner's kit
```

`add`, or **Put it in the site** in the Icons panel, draws one as a file:
`site/static/images/glyphs/mail-2d5f8a.svg`, for anywhere that needs a picture.
Pages that use the tag need no file.

## Your own

Put SVG files in `site/glyphs/`, named in lower case with hyphens, or use
**Add your own…**. One with the name of a built-in icon replaces it on this
site.

Draw on a 24 x 24 grid with plain shapes: `path`, `circle`, `ellipse`, `rect`,
`line`, `polyline`, `polygon`. The line width, caps and colour are added, so the
file has geometry only. `pressroom glyphs check` says what is wrong with one.

[Brand marks](brand-marks.md) are filled shapes and keep their own proportions.
