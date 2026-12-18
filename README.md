# Pressroom

[![Release](https://img.shields.io/github/v/release/indevlin/pressroom?style=flat-square)](https://github.com/indevlin/pressroom/releases)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-blue?style=flat-square)](docs/start.md)
[![License](https://img.shields.io/github/license/indevlin/pressroom?style=flat-square)](LICENSE)
[![Discord](https://img.shields.io/badge/Discord-Indevlin-5865F2?style=flat-square)](https://discord.indevlin.com)

Builds static websites from Markdown, and publishes them on a schedule. One
program does both jobs: the site engine, and a client for running sites, as a
window, a terminal interface and commands.

![Pages in their folders, with a page's form](docs/images/pages.png)

- Accessible and responsive by default: every built-in theme works on phones,
  tablets and desktops, with a keyboard and with a screen reader, and keeps
  text readable in the brand's colours. See [Themes](docs/themes.md#accessible-and-responsive).
- Eight themes built in, each starting a site with sample pages: `standard`
  (pages, news, lists, catalog), `blog`, `docs`, `portfolio`, `event`,
  `landing`, `restaurant` and `webcomic`. Themes inherit from each other, and
  a site can override any part.
- Folders, nested categories, tags and any other taxonomy; feeds, sitemap,
  responsive images.
- Publish and expiry times in front matter. Sections can also publish to a
  cadence ("Mondays and Thursdays at 09:00") in sequence order.
- Content types: each kind of page has its own front matter fields.
- A catalog, one brand shared with other applications, and a set of icons.
- Videos from YouTube, Twitch, TikTok, Instagram and Vimeo; pages from
  [Cutaway](https://github.com/indevlin/cutaway).
- Publishing to any web host by SFTP, or to your own server on a schedule.
- Upload ahead of time. A page that isn't due leaves no trace on the public
  site: no page, no images, no mention in feeds or lists.

| | |
|---|---|
| ![A site with the webcomic theme](docs/images/site-comic.png) | ![A site with the standard theme and a catalog](docs/images/site-shop.png) |
| ![Categories inside one another](docs/images/categories.png) | ![What goes live when](docs/images/schedule.png) |

## Built with Pressroom

- [indevlin.com](https://www.indevlin.com): software, with a catalog and the `standard` theme
- [kumocrew.org](https://kumocrew.org): a comic, with the `webcomic` theme and films from Cutaway

## Install

Download the archive for Linux, Windows or macOS from the
[releases page](https://github.com/indevlin/pressroom/releases), unpack it, and run
`pressroom`. With nothing after it, it opens the window.
[Getting started](docs/start.md) has the details for each system.

## Quick start

In the window: **New site**. Or:

```sh
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/ --timezone America/Chicago
cd ~/sites/strip
pressroom new comic 'First page' --media ~/art/page-1.png
pressroom queue                        # give it the next free time
pressroom preview                      # http://127.0.0.1:1313/
pressroom push
```

## Documentation

Start at [docs/index.md](docs/index.md). The same pages are in the window's Help
menu, under `?` in the terminal interface, in `pressroom help`, and on the
[wiki](https://github.com/indevlin/pressroom/wiki).

Pressroom can also be part of another application:
[docs/plugins.md](docs/plugins.md#embedding).
[Proprietor](https://github.com/indevlin/proprietor) is one.

## Building and testing

```sh
git clone https://github.com/indevlin/pressroom.git
cd pressroom
scripts/build.sh --deps                # one binary, in dist/
python3 -m pytest
```

On Windows, `scripts\build.ps1 -Deps`. The options, and how releases are made, are in
[docs/building.md](docs/building.md). The push tests run the server script in a temporary
folder and need `rsync`.

## Questions and bugs

Run it with `--debug` to get a log to attach: it leaves out passwords, tokens and keys.
See [docs/problems.md](docs/problems.md).


Questions, bug reports and ideas are welcome on the Indevlin Discord,
**[discord.indevlin.com](https://discord.indevlin.com)**, or by email to
support@indevlin.com.

## License

Pressroom is open source, under the [MIT License](LICENSE). What it's built on keeps its own
licenses, listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Disclaimer

Pressroom is provided "as is", without warranty of any kind, express or implied, including the warranties of merchantability, fitness for a particular purpose and non-infringement. In no event shall Indevlin, LLC or the authors be liable for any claim, damages or other liability, including loss of data, work or income, arising from the use of or inability to use Pressroom, whether in an action of contract, tort or otherwise. You are responsible for what you publish, for the servers and accounts you publish to, and for keeping copies of your sites.
