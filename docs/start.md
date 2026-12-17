# Getting started

## Installing

Linux and macOS, from the source folder:

```sh
python3 -m pip install '.[gui,tui,sftp]'
```

Windows:

```
py -m pip install ".[gui,tui,sftp]"
```

Leave out a part you don't want: `gui` is the window, `tui` the terminal
interface, `sftp` publishing to a web host by SFTP. `scripts/build.sh` makes one
file with everything in it instead, in `dist/`; with `--install` it's put in
`~/.local/bin` too.

| | Linux | macOS | Windows |
|---|---|---|---|
| Writing, preview, building | yes | yes | yes |
| Publishing to a web host (`sftp://`) | yes | yes | yes |
| Publishing to your own server, on a schedule | with ssh and rsync | with ssh and rsync | from WSL |

Pressroom is tested on Linux. Nothing in it is particular to Linux, but the
other two have not been tried yet.

## A first site

In the window: **New site**, then a name, a theme and a folder. Or:

```sh
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/
pressroom -s strip preview
```

The folder holds everything the site is made of. Keep it in git if you can.

```
strip/
  site/site.toml      the settings
  site/content/       your pages, in Markdown
  site/static/        files copied as they are
  brand/  records/    when the brand or the catalog is in use
  build/  dist/       made by Pressroom; not worth keeping
```

## Three interfaces

```sh
pressroom gui
pressroom tui
pressroom list
```

They work on the same files, so you can change between them at any time, and
edit the files yourself. A site opens by its name from anywhere, or by being in
its folder.

## Help

Every page here is in the window's Help menu, under `?` in the terminal
interface, and in `help`:

```sh
pressroom help
pressroom help publishing
pressroom help time zone
```

A page name shows that page; other words search. With
[glow](https://github.com/charmbracelet/glow) installed, `help` shows pages in it.
