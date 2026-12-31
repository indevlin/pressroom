# pressroom CHANGELOG

Last updated: 20261231

---

## Released in 20261231

### Changed: tests
- The CSP tests ask a policy whether it allows each address, instead of looking for the address in its text. A look-alike host no longer passes, and CodeQL's incomplete URL substring alerts are gone.

## Released in 20261221

### Changed: the Sponsor button
- It comes from the indevlin organisation's defaults; this repository's `.github/FUNDING.yml` is gone.

### Removed: macOS
- No macOS build any more: releases are for Linux and Windows. Pressroom may still run on macOS from the source, but nothing is done for it there.
- The macOS application bundle, its settings folder under `~/Library/Application Support` and its documentation are gone. Settings are where Linux keeps them.

### Changed: workflows
- Tests run on Linux and Windows on every push to dev, and no longer on macOS or again on main, which only ever gets what dev has. Nothing is built for them.
- Release builds only from a tag on a commit main has. A run on a branch, or on a tag main doesn't have, stops before building.

### Changed: built on
- indevlin-appkit 20261221
- indevlin-conduits 20261221

### Changed: formats defined in indevlin-conduits
- site.toml, front matter, page addresses, the catalog, the brand and Cutaway's manifests are defined in [indevlin-conduits](https://github.com/indevlin/indevlin-conduits), a submodule in `vendor/indevlin-conduits`, which Proprietor, Cutaway and Indevlin Game Studio use too. The catalog and the brand are Proprietor's formats; Pressroom shows them on the website and edits them.
- site.toml, catalog.toml and brand.toml start with `format = 1`, and catalog items keep `format: 1`. A file stamped with a newer format is still read, and is not written over: saving says the program needs updating. Files without a stamp are format 1.
- A catalog item's page names the materials of its recipe, by label, when it has one; the listing's otherwise. Proprietor used to add that itself.
- The terminal interface's questions and Help come from indevlin-appkit.

### Changed: the window is built on indevlin-appkit
- The window, its look, Help, the `help` command and the debug log come from [indevlin-appkit](https://github.com/indevlin/indevlin-appkit), a submodule in `vendor/indevlin-appkit`, shared with Cutaway, Proprietor and Indevlin Game Studio. Clone with `--recurse-submodules`, or run `git submodule update --init` in a copy that has none.
- In dark colours the sidebar's icons are drawn light; they were drawn in the light colours' ink. Checkboxes are drawn in the palette's colours, and the drop-down arrow in its muted ink.
- For an application that hosts Pressroom, interface 3 (`api.require(3)`): colours, `icon` and `start` are in `indevlin.appkit.gui.style`, with Pressroom's palettes given by importing `pressroom.gui` and `pressroom.gui.look.start(argv)`; `debuglog`, `helpdocs` and `gui.threads`, `gui.tree` and `gui.help` moved to `indevlin.appkit`. `Shell` takes an `indevlin.appkit.App` as `APP` in place of `NAME`, `VERSION`, `ABOUT` and `DISCLAIMER`, and builds its menus from `host_menus()`, `view_entries()` and `help_entries()`.

### Added
- `[deploy] csp = "auto"` works out the Content-Security-Policy from what the pages use: YouTube players and posters, other sites' pictures, and `analytics = "cloudflare"`. `check` names each address a hand-written policy blocks and the directive it belongs in.
- `pressroom server apply`, and **Re-deploy server settings…** in **Publish**, write the server's site configuration again from site.toml, show what changes, test it with Apache and reload; Apache refusing it keeps the old one. `push` says when the server's settings are older than site.toml's.
- With `tls = "cloudflare"`, Pressroom writes its own Cloudflare file (`/etc/apache2/pressroom-cloudflare.conf`) so visitors' real addresses are logged; `proxy_include` is only needed for another file.
- Trying a theme: **Try in preview** beside the theme in **Settings**, or `pressroom preview --theme NAME`, shows it without saving. Saving a new theme offers its sample pages and settings, and `pressroom theme NAME` does the same from a terminal (`--no-samples` only switches).
- The brand's mark is the site's icon, and `header_logo = true` puts the logo with its name in the header. docs/brand.md lists where each is used.
- 81 more glyphs in the same style: media, travel, weather, food, tools, devices, money, nature and more.
- The marks of 82 social, creator, shop and gaming platforms come with Pressroom, from Simple Icons, each listed with its owner's guidelines; THIRD-PARTY-NOTICES.md credits them. `pressroom glyphs brand NAME FILE --kit URL` adds one from its owner's kit, for the few Simple Icons doesn't have.
- The `business` shortcode shows each social link's mark beside it.
- A page's picture, for lists and shared links, is worked out once: its thumbnail, else the first video's poster, else the picture YouTube or Vimeo shows for the video, linked so a change there comes through at the next build. Blog and portfolio cards and every theme's shared-link picture use it.
- **Thumbnail** in the page form, for pages with pictures or videos; blank follows the poster.
- `workshop` theme, for a maker or small shop: pieces with photos, prices and whether each is available, made to order or sold; how the work is made; commissions. With the catalog on, its featured items lead the front page.
- `search = true` builds a search page at `/search/` over every page's words and transcripts. It runs in the visitor's browser, from disk too, and sends nothing anywhere.
- Tests run on Linux, Windows and macOS on every push to dev and main.

### Changed
- The front page's Recent Articles lists pages inside a section, not the site's own pages at the top such as About and Contact.
- Recent News leaves out "Full Story" when the summary already holds the whole post.
- `thumb` is no longer copied from the poster, and Cutaway's import gives YouTube and Vimeo videos no poster of their own, so both follow the video site's picture. `check` asks for a poster only for Twitch, TikTok and Instagram videos.
- Every theme's page title sits in the same thin band, the date and author under it.
- Cutaway's import is gone from Pressroom's window and terminal screen: Cutaway's **Export to Pressroom site…** runs `pressroom cutaway` instead, which stays for scripts.

### Fixed
- Saving another theme in **Settings** cleared the old theme's front-page blocks, so the new one's front page shows.
- Projects page on sites using raw `<section>` blocks: a heading straight after the tag needs a blank line, as docs/troubleshooting.md now says.

## Released in 20261218

### Changed
- "Built with Pressroom" follows the copyright on the same line, in the same smaller size.

### Fixed
- `standard`: a page's date is under its title, so a long title no longer runs under the date.

**20261218: Initial Public Release.** Everything below is part of it.

### Added: six new themes
- `blog`, `docs`, `portfolio`, `event`, `landing` and `restaurant`, each starting a site with sample pages, pictures, a menu and a front page that builds as it is. See docs/themes.md.
- A theme can add styles (`css`), choose the front page's blocks (`home`), and give new sites pages, pictures and settings (`[starter]` and a `starter/` folder).
- Template filters `toc` and `ics_date`.

### Changed: accessible and responsive
- Every built-in theme is checked for accessibility at phone, tablet and desktop widths, and reflows without sideways scrolling.
- `standard`: one main heading per page, headings in order, a labelled menu button for screen readers, focus rings, less motion when the system asks, long words wrap.
- Code blocks that scroll can be reached with the keyboard.
- Text on accent buttons and quiet text are worked out from the brand's colours to stay readable, unless brand.toml sets `on-accent` or `muted`.

### Added: light and dark
- **View → Colours** chooses Light, Dark or the system's setting, in the window. `PRESSROOM_THEME` does the same for one run.
- The tree in **Pages** and the catalog has the same look and behaviour as Cutaway's.

### Added: a log to send with a problem
- `--debug` (or `PRESSROOM_DEBUG=1`) writes everything Pressroom does to a log file, and says where, leaving out passwords, keys, tokens and other secrets. See docs/problems.md.

### Added: disclaimer
- **Help → About** and the new DISCLAIMER file say Pressroom comes with no warranty and no liability.

### Fixed
- `check` read a media field holding one file name as a list of letters.

### Changed: the window is the default
- `pressroom` with nothing after it opens the window, from the source and as a binary. With no desktop, as over SSH, it lists the commands.

### Added: a credit in the footer
- Both themes end the footer with **Built with Pressroom**. `credit = false` in site.toml, or **Site settings**, leaves it out. Templates have `pressroom.name` and `pressroom.url`.

### Changed: open source
- Pressroom is under the MIT License.
- Releases for Linux, Windows and macOS are built on GitHub, with checksums.
- The documentation has pictures, in the Help window too, and is copied to the wiki.

### Changed: builds
- A build is kept only after it has run a few commands and opened its window.
- The macOS build is an application. On Windows a double-click shows no console, and commands in a terminal print as before.
- On Linux the binary uses the system's own font libraries, so a newer system's font settings work.
- Files and output are UTF-8 on every system.

## Released in 20261216

### Added: folders
- **Pages** shows everything in `content/` as a tree, posts included, with each page's own fields. Folders can be made, and pages and folders moved by dragging, renamed, copied and deleted.
- A published page that moves has its old address added to its `aliases`, and redirects. A folder does this for everything in it.
- A folder with no page of its own gets one on Save.
- Commands: `tree`, `folder`, `move`, `rename`, and `new --folder`. In the terminal interface, `x` moves a page.

### Added: categories and tags
- Every page's form has the site's categories and tags. Before, only posts had tags, and nothing had categories.
- **Categories and tags** in the sidebar makes, describes, renames, joins, nests and deletes them, and files pages under them. `labels` does the same as a command, and `l` sets a page's in the terminal interface.
- A category can be inside another: `Projects/Garden` is at `/categories/projects/garden/`, and counts under Projects too. `nested` in site.toml says which taxonomies do this; a `/` in a category's name now has this meaning.
- `content/categories/NAME/_index.md` gives a category a description and text.

### Changed
- The catalog is one tree with the items in their categories. Dragging moves an item, and its old address redirects.
- What is deleted in the window goes to the wastebasket if the computer has one.
- `scripts/build.sh` and `build.ps1` put the binary, an archive and its checksums in `dist/`, as `Pressroom-VERSION-PLATFORM`. It's only installed with `--install`; before, it always was. `--deps`, `--check`, `--clean` and `--no-archive` are the same on every platform.
- A page's old address never replaces another page that is there now; `check` says so.

### Fixed: old styles after a push
- Pages load styles, scripts and images with a version that changes when the file does, so no cache serves an old copy.

### Fixed
- `.htaccess` and `.well-known/` in `static/` are published. They were left out of the build, and `push` removed them from the server.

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
