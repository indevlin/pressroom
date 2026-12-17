# Pressroom

Builds static websites from Markdown, and publishes them on a schedule. One
program does both jobs: the site engine, and a client for running sites, as a
window, a terminal interface and commands.

- Themes, with inheritance and per-site overrides. Two are built in:
  `standard` (pages, news, lists) and `webcomic`.
- Categories, tags and any other taxonomy; feeds, sitemap, responsive images.
- Publish and expiry times in front matter. Sections can also publish to a
  cadence ("Mondays and Thursdays at 09:00") in sequence order.
- Content types: each kind of page has its own front matter fields.
- A catalog, one brand shared with other applications, and a set of icons.
- Videos from YouTube, Twitch, TikTok, Instagram and Vimeo; pages from Cutaway.
- Publishing to any web host by SFTP, or to your own server on a schedule.
- Upload ahead of time. A page that isn't due leaves no trace on the public
  site: no page, no images, no mention in feeds or lists.

## Quick start

```sh
scripts/build.sh --deps --install      # one binary: in dist/, and as ~/.local/bin/pressroom
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/ --timezone America/Chicago
cd ~/sites/strip
pressroom new comic 'First page' --media ~/art/page-1.png
pressroom queue                        # give it the next free time
pressroom preview                      # http://127.0.0.1:1313/
pressroom push
pressroom gui                          # the same in a window; tui for the terminal
```

From a checkout without building: `python3 run.py COMMAND` with the packages
in pyproject.toml installed, extras included.

## Building

```sh
scripts/build.sh                       # dist/Pressroom-VERSION-linux or -macos, an archive of it, and checksums
scripts/build.sh --install             # and puts the command in ~/.local/bin
```

`--deps` installs the Python packages it needs, `--check` runs the tests first, and
`--clean` empties `build/` and `dist/`. On Windows, `scripts\build.ps1` takes `-Deps`,
`-Check`, `-Clean` and `-Install`.

## Documentation

Start at [docs/index.md](docs/index.md). The same pages are in the window's Help
menu, under `?` in the terminal interface, and in `pressroom help`.

## Tests

```sh
python3 -m pytest
```

The push tests run the server script locally in a temporary folder and need
`rsync`.
