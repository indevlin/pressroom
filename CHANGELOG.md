# pressroom CHANGELOG

Last updated: 20261216

---

## Unreleased

### Fixed: old styles after a push
- Pages load styles, scripts and images with a version that changes when the file does, so no cache serves an old copy.

### Fixed
- `.htaccess` and `.well-known/` in `static/` are published. They were left out of the build, and `push` removed them from the server.

## Released in 20261216

### Added: a window
- `pressroom gui`: pages and every content type, catalog, brand, icons, schedule, publishing and settings, with a Help menu.
- A preview, publishing and the import of films run beside it without blocking it.

### Added: catalog and brand
- Both are parts of Pressroom now, turned on with `plugins = ["brand", "catalog"]`. `brand` in site.toml points a site at a brand folder it shares with another application.
- Fields Pressroom doesn't know, such as costs, are kept in a catalog item and never published.

### Added: icons in full
- The icons are drawn from their sources when they're used. `pressroom glyphs` lists them, and `glyphs add` puts one in the site as a file.
- A site can have its own in `site/glyphs/`.

### Added: films from Cutaway
- `pressroom cutaway PATH` makes pages from a scene or a whole project, with poster, transcript, cast and the film's address. Addresses can be looked up on a YouTube channel or playlist by title.

### Added: videos from Twitch, TikTok, Instagram and Vimeo
- Beside YouTube, in media fields and with the `video` shortcode. Upright videos get an upright frame, and a YouTube link's start time is kept.

### Added: publishing by SFTP
- `target = "sftp://user@host/folder"` publishes to any web host, with no rsync or ssh installed. Only changed files are sent.

### Added: documentation
- docs/index.md, in the window's Help menu, under `?` in the terminal interface, and as `pressroom help`.
- The terminal interface also has settings, icons, the import from Cutaway and switching between sites.

### Added: an interface for other applications
- `pressroom.api` lists the panels, actions, settings, commands and help an application shows for its own projects, with a version it can check.

### Changed
- Built sites no longer name the program that made them.
- `push` to a plain folder asks first, as it does for a server. `--yes` skips it.
- `publish` is another name for `push`, and `serve` for `preview`.
- The build scripts use the active Python environment, and there is one for Windows.
- `init` accepts a title with a colon in it.

---

## Released in 20261215

### Added: a walkthrough
- docs/workflow.md takes a site from `init` to a scheduled episode. Tests run it and check every command in the documentation.

### Added: YouTube panels
- A panel's `src` can be a YouTube link, which plays in the page. `new --media` and `add` take links, and `--poster` gives the video its picture and the page its thumbnail.
- `check` reports a video with no picture, and a `csp` that would block the player.

### Added: the site engine
- Markdown with shortcodes, taxonomies, feeds, sitemap, responsive images and a live preview, as a package of its own.
- Themes can build on a parent theme and carry their own content types. `standard` and `webcomic` are built in.
- Pages can be folders (`index.md`) with their files beside them.
- Sections have an order, and their pages know the first, previous, next and last. A section with a `sequence` key also gets `pages.json`.
- Feed items can have a template, and their links are absolute.
- The preview answers range requests, so video can be scrubbed.

### Added: scheduled publishing
- `publish` and `expire` in front matter, in the site's timezone. A page that isn't live is left out of the build completely, with its files.
- `[sections.NAME] cadence` and the `queue` command, which fills the next free times in sequence order.
- `push` uploads a copy of the site for each publish time; `pressroom-host` on the server switches between them, keeps earlier pushes and rolls back.

### Added: the client
- Commands for creating, scheduling, checking, previewing and pushing content, and a full-screen interface.
- `server setup` installs the server script and its cron entry; `server vhost` prints Apache configuration.
- `scripts/build.sh` builds a single binary.
