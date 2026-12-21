# Brand marks

Brand logos belong to their owners. Do not draw them; take each one from the
owner's official press or brand kit, which is also where the terms for using it
(usually: linking to that service) are set out.

Per mark, take the single-colour (monochrome) symbol from the kit and run:

```sh
pressroom glyphs brand ko-fi ~/downloads/kofi_symbol.svg --kit https://more.ko-fi.com/brand-assets
```

It keeps only the shapes, drops colours, classes and styles, writes
`site/glyphs/brands/ko-fi.svg`, and notes the kit and date in
`site/glyphs/brands/SOURCES.txt`. A file with transforms is refused: in Inkscape,
use Path > Object to Path, then save as plain SVG and run it again. Names are
lower case with hyphens.

Pages then use it like any glyph: `{{</* glyph "ko-fi" */>}}`.

The list of kits for the common platforms is in
`src/pressroom/assets/glyphs/brands/SOURCES.txt` under "Wanted".

Brand marks are filled with `currentColor`. Use each brand's own colour where
its guidelines require it.
