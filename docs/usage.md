# Usage

In the order they're used: [workflow.md](workflow.md).

`pressroom -s SITE COMMAND`. SITE is a registered name or a folder. Without
`-s` it's the site you are in, else the last one used. Every command takes `-h`.

## Commands

| Command | What it does |
|---|---|
| `init FOLDER TITLE [--theme T] [--url U] [--timezone Z]` | starts a site |
| `sites [list \| add FOLDER \| remove NAME]` | the sites this computer knows |
| `themes`, `types` | what this site can use |
| `new TYPE TITLE [--set KEY=VALUE]… [--media FILE…] [--poster IMAGE] [--publish WHEN] [--draft] [--no-edit]` | writes a page, numbers it, copies its files in, opens the editor. A FILE can be a YouTube link |
| `add PAGE FILE… [--poster IMAGE]` | copies images or video into a page and lists them in its front matter; a FILE can be a YouTube link |
| `list [SECTION] [--state S]` | pages with their state and time |
| `edit PAGE` | opens it in `$VISUAL`, `$EDITOR` or `vi` |
| `schedule PAGE WHEN` | `now`, `2027-01-07` or `2027-01-07 09:00` |
| `queue [SECTION] [--after WHEN] [--dry-run] [--yes]` | gives waiting pages the cadence's next free times |
| `hold PAGE [--off]` | makes it a draft, or lets it go |
| `check` | missing fields, files and alt text; build warnings |
| `preview [--port N] [--no-open]` | rebuilds as you save; shows drafts and scheduled pages |
| `build [--local] [--at WHEN]` | into dist/site; `--at` builds the site as it will be then |
| `push [--dry-run] [--yes]` | publishes, scheduled pages included |
| `status`, `log`, `rollback` | what the server is serving, its record, the previous push |
| `server setup`, `server vhost` | installs the scheduler; prints Apache configuration |
| `doctor` | checks the tools, the site and the server |
| `tui` | full screen |

PAGE is a file or folder name, a sequence number, a title, or any part of a
name that matches one page.

Page states: **live**, **scheduled** (has a later time), **waiting** (no time
yet, in a section with a cadence), **draft**, **expired**.

Settings are in `~/.config/pressroom/config.toml`: `editor`, `browser`, and
the `[sites]` list.

## Setting up a server

Needs root SSH login with a key, and `rsync` and cron on the server.

```toml
# site.toml
[deploy]
host = "root@server.example"       # anything ssh accepts
name = "strip"                     # the folder under /srv/pressroom
redirects = ["www.example.com"]    # names that redirect to base_url
tls = "letsencrypt"                # or "cloudflare": certificates in /etc/ssl/cloudflare/ZONE.pem and .key
keep = 5                           # pushes kept for rollback
```

```sh
pressroom server setup             # /usr/local/sbin/pressroom-host and /etc/cron.d/pressroom
pressroom push
pressroom server vhost > strip.conf
scp strip.conf root@server.example:/etc/apache2/sites-available/
ssh root@server.example 'a2enmod ssl headers http2 && a2ensite strip && apache2ctl configtest && systemctl reload apache2'
pressroom doctor
```

Push before enabling the virtual host, so its document root exists. The
certificates must exist too. If `a2enmod` enabled something new, restart Apache
once.

`csp` and the names are part of the virtual host: after changing them, run
`server vhost` again and replace the file on the server.

Run `server setup` again after updating Pressroom; it replaces the script.

Other `[deploy]` keys: `ssh` (the command, as a list), `root`
(`/srv/pressroom`), `proxy_include` (a file included in each virtual host, for
a proxy's addresses), `csp` (Content-Security-Policy), `tls_cert` and
`tls_key` (paths, with `{zone}`), `require_commit` (refuse to push with
uncommitted files).

On the server:

```
/srv/pressroom/strip/
  live -> pushes/20270105-180000/r1      the web root
  pushes/20270105-180000/
    schedule                             publish times and the copy for each
    r0/ r1/ r2/                          complete copies of the site
  log
```

## Publishing to a plain folder

With `target = "user@host:/var/www/example.com/"` instead of `host`, `push`
sends the site as it is now with rsync. Nothing runs on the server, so a
scheduled page goes out with the first push after its time.

## Troubleshooting

- **`Permission denied (publickey)`**: run `ssh HOST true`. Pressroom uses the
  same keys and never asks for a password.
- **A page didn't appear on time**: `pressroom status` shows what's being
  served and what's next; `pressroom log` shows each switch. A page scheduled
  after the last push isn't on the server: push again.
- **`the scheduler is not installed there yet`**: `pressroom server setup`.
- **60 publish times or more are queued**: a push carries the first 59. Push
  again before they run out.
