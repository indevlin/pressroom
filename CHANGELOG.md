# pressroom CHANGELOG

Last updated: 20261215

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
