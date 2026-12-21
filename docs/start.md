# Getting started

## Installing

1. Get the archive for your system from the
   [releases page](https://github.com/indevlin/pressroom/releases) and unpack it.
2. Open it:

| | |
|---|---|
| Linux | `./install.sh` puts the `pressroom` command in `~/.local/bin` and an entry in the menu. Or run `./pressroom` where it is |
| Windows | double-click `pressroom.exe`. If SmartScreen stops it, **More info**, then **Run anyway** |

The programs aren't signed with a Windows certificate, which is why Windows asks.
[How to check a download](building.md#checking-a-download).

To run it from the source instead, or build it yourself: [Building it](building.md).

| | Linux | Windows |
|---|---|---|
| Writing, preview, building | yes | yes |
| Publishing to a web host (`sftp://`) | yes | yes |
| Publishing to your own server, on a schedule | with ssh and rsync | from WSL |

Pressroom is made and used on Linux. Each release is built, started and given
a few commands on both before it's published, but hasn't been used for long on Windows.

## A first site

In the window: **New site**, then a name, a theme and a folder. Or:

```sh
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/
pressroom -s strip preview
```

`--theme` is one of `standard`, `blog`, `docs`, `portfolio`, `event`, `landing`,
`restaurant` or `webcomic`; each starts with sample pages. See [Themes](themes.md).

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
pressroom              # the window
pressroom tui          # full screen in a terminal
pressroom list         # commands
```

With no desktop to open a window on, as over SSH, `pressroom` lists its commands.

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
