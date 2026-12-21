# Commands and settings

In the order they're used: [a comic, start to finish](workflow.md).

`pressroom -s SITE COMMAND`, or `pressroom --site SITE COMMAND`. SITE is a registered name or a folder. Without
`-s` it's the site you are in, else the last one used. Every command takes `-h`.

## Commands

| Command | What it does |
|---|---|
| `init FOLDER TITLE [--theme T] [--url U] [--timezone Z] [--plugins brand,catalog]` | starts a site |
| `sites [list \| add FOLDER \| remove NAME]` | the sites this computer knows |
| `themes`, `types` | what this site can use |
| `theme [NAME] [--no-samples]` | lists themes, or switches to one and adds its sample pages and settings where the site has none; `--no-samples` only switches |
| `new TYPE TITLE [--set KEY=VALUE]… [--media FILE…] [--poster IMAGE] [--publish WHEN] [--folder FOLDER] [--draft] [--no-edit]` | writes a page, numbers it, copies its files in, opens the editor. A FILE can be a link to a [video](videos.md) |
| `tree` | the site's folders and pages |
| `folder PATH [TITLE]` | makes a [folder](organising.md) |
| `move PAGE FOLDER`, `rename PAGE NAME` | a page, or a folder by its path. The old address redirects |
| `labels [TAXONOMY]` | categories, tags and how many pages have each |
| `labels TAXONOMY add NAME [DESCRIPTION] \| rename OLD NEW \| remove NAME \| file NAME PAGE… \| unfile NAME PAGE…` | changes them; `rename` to one that exists joins the two |
| `add PAGE FILE… [--poster IMAGE]` | copies images or video into a page and lists them in its front matter; a FILE can be a link to a [video](videos.md) |
| `list [SECTION] [--state S]` | pages with their state and time |
| `edit PAGE` | opens it in `$VISUAL`, `$EDITOR` or `vi` |
| `schedule PAGE WHEN` | `now`, `2027-01-07` or `2027-01-07 09:00` |
| `queue [SECTION] [--after WHEN] [--dry-run] [--yes]` | gives waiting pages the cadence's next free times |
| `hold PAGE [--off]` | makes it a draft, or lets it go |
| `cutaway PATH [--url URL] [--channel URL] [--film] [--refresh]` | makes or updates pages from [Cutaway](cutaway.md) |
| `settings [KEY [VALUE]]` | shows or changes [settings](#site-settings) |
| `glyphs [list WORDS \| add NAME… \| check]` | the [icons](glyphs.md) |
| `glyphs brands [NAME…] [--force]` | puts the social and other platforms' marks in the site; `glyphs brand NAME FILE --kit URL` adds one from its owner's kit ([Brand marks](brand-marks.md)) |
| `catalog [list \| migrate]` | the [catalog](catalog.md) |
| `brand [show \| check \| css]` | the [brand](brand.md) |
| `check` | missing fields, files and alt text; build warnings |
| `preview`, `serve` `[--port N] [--no-open] [--theme T]` | rebuilds as you save; shows drafts and scheduled pages; `--theme` tries a theme without saving it |
| `build [--local] [--at WHEN]` | into dist/site; `--at` builds the site as it will be then |
| `push`, `publish` `[--dry-run] [--yes]` | publishes, scheduled pages included |
| `status`, `log`, `rollback` | what the server is serving, its record, the previous push |
| `server setup`, `server vhost`, `server apply` | installs the scheduler; prints the Apache configuration; re-deploys it to the server and reloads Apache |
| `doctor` | checks the tools, the site and the server |
| nothing, or `gui [SITE]` | [the window](window.md) |
| `tui` | [the terminal interface](terminal.md) |
| `help [PAGE or WORDS]` | this documentation |

PAGE is a file or folder name, a sequence number, a title, or any part of a
name that matches one page.

Page states: **live**, **scheduled** (has a later time), **waiting** (no time
yet, in a section with a cadence), **draft**, **expired**.

## Site settings

`pressroom settings` lists them, `settings KEY` shows one, and `settings KEY VALUE`
changes it after checking it. An empty value takes it out.

```sh
pressroom settings
pressroom settings timezone Europe/London
pressroom settings credit false            # no "Built with Pressroom" in the footer
pressroom settings cutaway.channel https://www.youtube.com/@example
```

`[menu]`, `[sections]` and `[types]` are edited in the file:
[Sites and pages](sites.md).

## The program's own settings

`config.toml`, with `editor`, `browser` and the `[sites]` list, is in:

| | |
|---|---|
| Linux | `~/.config/pressroom/` |
| macOS | `~/Library/Application Support/Pressroom/` |
| Windows | `%APPDATA%\Pressroom\` |

`PRESSROOM_CONFIG_DIR` moves it.
