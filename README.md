# Pressroom

Builds static websites from Markdown, and publishes them on a schedule. One
program does both jobs: the site engine, and a client for running sites
(command line and full screen).

- Themes, with inheritance and per-site overrides. Two are built in:
  `standard` (pages, news, lists) and `webcomic`.
- Categories, tags and any other taxonomy; feeds, sitemap, responsive images.
- Publish and expiry times in front matter. Sections can also publish to a
  cadence ("Mondays and Thursdays at 09:00") in sequence order.
- Content types: each kind of page has its own front matter fields.
- Upload ahead of time. A page that isn't due leaves no trace on the public
  site: no page, no images, no mention in feeds or lists.

## Quick start

```sh
scripts/build.sh                       # one binary, installed to ~/.local/bin/pressroom
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/ --timezone America/Chicago
cd ~/sites/strip
pressroom new comic 'First page' --media ~/art/page-1.png
pressroom queue                        # give it the next free time
pressroom preview                      # http://127.0.0.1:1313/
pressroom push
pressroom tui                          # the same, full screen
```

From a checkout without building: `python3 run.py COMMAND` with the packages
in pyproject.toml installed. The client needs `rsync` and `ssh`. The server
needs `rsync`, cron and a web server; nothing else runs there.

## How scheduled publishing works

`push` builds one complete copy of the site for now and one for each later
publish time, and uploads them all. On the server a script run by cron each
minute points the web root at the copy that is due. Files that don't change
between copies are stored once.

The web root is only ever one finished copy, so a scheduled page can't be
found early by guessing its address.

## Documentation

- [docs/workflow.md](docs/workflow.md): a site and its episodes, from start to finish
- [docs/usage.md](docs/usage.md): every command, server setup, troubleshooting
- [docs/sites.md](docs/sites.md): site.toml, content, scheduling, content types
- [docs/themes.md](docs/themes.md): templates and the webcomic theme
- [docs/plugins.md](docs/plugins.md): add-ons, and embedding the engine
- [docs/todo.md](docs/todo.md)

## Tests

```sh
python3 -m pytest
```

The push tests run the server script locally in a temporary folder and need
`rsync`.
