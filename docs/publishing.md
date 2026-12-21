# Publishing

Two ways, set in **Site settings** or under `[deploy]` in `site.toml`. `push`, or
**Publish**, does whichever is set.

| | A web host | Your own server |
|---|---|---|
| Needs | a folder you can reach by SFTP | root SSH with a key, rsync, cron, a web server |
| Scheduled pages | go out with the first publish after their time | go live by themselves, to the minute |
| Going back | no | `rollback` |
| Set | `target` | `host` |

## A web host

```toml
[deploy]
target = "sftp://me@example.com/var/www/site"
```

`sftp://USER@HOST:PORT/FOLDER`. A folder starting `/~/` is inside your home
folder there. Only files that changed are sent. Files Pressroom sent before and no
longer needs are deleted; anything else in the folder is left alone. What it sent is kept there in
`.pressroom.json`.

It uses your SSH keys, agent and `~/.ssh/config`, and asks for a password if they
aren't accepted. Passwords are never saved and can't be written in the address.
Where nobody can be asked, set `PRESSROOM_SFTP_PASSWORD`. The first time, it shows the
host's key and asks whether to trust it; a key that changes later stops it.

```sh
pressroom settings deploy.target sftp://me@example.com/var/www/site
pressroom push --dry-run
pressroom push
```

With rsync on both ends, `target = "me@example.com:/var/www/site/"` works too.
That form deletes everything else in the folder, so give it one of its own.

Without `sftp` or rsync: `pressroom build` leaves the finished site in
`dist/site`, to be uploaded however you like.

## Your own server

`push` builds one complete copy of the site for now and one for each later publish
time, and uploads them all. A script on the server, run by cron each minute, points
the web root at the copy that is due. The web root is only ever one finished copy, so a
scheduled page can't be found early by guessing its address.

Files that don't change between copies are stored once.

### Setting it up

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
ssh root@server.example 'a2enmod ssl headers http2'
pressroom server apply             # the Apache configuration, checked and loaded
pressroom doctor
```

Push before `server apply`, so the site's folder exists. The
certificates must exist too. If `a2enmod` enabled something new, restart Apache
once.

Run `server setup` again after updating Pressroom; it replaces the script.

### Changing the server's settings

The Content-Security-Policy, the names, the certificates and the proxy are part of
the virtual host, not of the pages, so a push doesn't change them. After changing
them in `site.toml`:

```sh
pressroom server apply
```

It shows what changes in `/etc/apache2/sites-available/NAME.conf`, writes it, has
Apache check it and reloads. If Apache doesn't accept it, the server keeps what it
had. In the window it is **Publish > Re-deploy server settings…**. After each push,
and in `pressroom doctor`, Pressroom says when the server's file is no longer what
`site.toml` asks for.

### Content-Security-Policy

A policy tells browsers which other sites a page may load from. Set
`csp = "auto"` and Pressroom works it out from the site: only its own files, plus
the players of the videos it shows, YouTube's poster pictures when there are YouTube
videos, pictures linked from other sites, and analytics:

```toml
[deploy]
csp = "auto"
analytics = "cloudflare"   # Cloudflare Web Analytics; leave it out for none
```

`pressroom server vhost` prints the policy it works out. Run `server apply` after
adding a page that uses a new site, or when the push says the settings differ.

A policy written out by hand is sent as it is; `check` names anything on the site
that it blocks, and which directive to add it to. With no `csp`, no policy is sent.

### Cloudflare

With `tls = "cloudflare"`, each virtual host includes
`/etc/apache2/pressroom-cloudflare.conf`, which `server apply` writes: Apache's
`remoteip` module, told Cloudflare's addresses as Cloudflare publishes them, so logs and
access rules see the visitor rather than Cloudflare. `proxy_include` names a file
of your own instead.

Other `[deploy]` keys: `ssh` (the command, as a list), `root`
(`/srv/pressroom`), `proxy_include` (a file included in each virtual host, for
a proxy's addresses), `sites` (`/etc/apache2/sites-available`),
`apache_test` and `apache_reload` (the commands `server apply` runs),
`tls_cert` and `tls_key` (paths, with `{zone}`), `require_commit` (refuse to push with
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

## Caches

Pages load each stylesheet, script and image with a version made from its contents,
as in `/res/site.css?v=1a2b3c4d`. When a file changes so does its address, and
browsers and services such as Cloudflare fetch the new one. Pages themselves have no
version: don't have a service cache HTML, or clear it after a push.
