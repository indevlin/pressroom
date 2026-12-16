# Brand marks

Brand logos belong to their owners. Do not draw them; take each one from the
owner's official press or brand kit, which is also where the terms for using it
(usually: linking to that service) are set out.

Per mark:

1. Use the single-colour (monochrome) version from the kit.
2. Save it as `NAME.svg` in the site's `glyphs/` folder, lowercase with hyphens (`ko-fi.svg`).
3. Strip everything but geometry: `<svg viewBox>` with `<path>` (or the other
   plain shapes), optionally `fill-rule` / `clip-rule`. No `fill`, `style`,
   `class`, `transform`, `<defs>` or `<g>` attributes; `pressroom glyphs check` says
   what to remove.
4. Note the kit's address and the date somewhere beside it.

Brand marks are filled with `currentColor`. Use each brand's own colour where
its guidelines require it.
