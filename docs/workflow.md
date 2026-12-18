# From nothing to a published site

A worked example: a weekly comic called My Strip, at `example.com`. Steps 1 to 4
are done once. Every later episode is [step 5](#5-add-an-episode).

## 1. Start the site

```sh
pressroom init ~/sites/strip 'My Strip' --theme webcomic --url https://example.com/ --timezone America/Chicago
cd ~/sites/strip
pressroom preview
```

Leave the preview running in another terminal: it opens the site in a browser
and rebuilds as you save, with drafts and scheduled pages showing.

Everything the site is made of is in `site/`: `site.toml`, `content/`, `static/`
and `templates/`. Commands find the site from the folder you're in. From anywhere else, use
`pressroom -s strip COMMAND`.

## 2. Make it yours

In `site/site.toml`, set `description` and `footer`, and change when episodes
come out:

```toml
[sections.comic.cadence]
days = ["thu"]
time = "09:00"
```

To change the front matter a new episode starts with, give the type its fields;
they replace the theme's:

```toml
[types.comic]
fields = [
  { key = "episode", kind = "sequence" },
  { key = "description", required = true },
  { key = "characters", kind = "list" },
  { key = "panels", kind = "media", required = true },
  { key = "transcript" },
]
```

Colours and fonts go in `site/static/res/site.css`, and a header of your own in
`site/templates/partials/masthead.html`: [Themes](themes.md#webcomic). Write
`site/content/about.md`.

## 3. Add the cast

```sh
pressroom new character 'Hana' --media ~/art/hana.webp --set 'role=Harbour clerk'
```

Her page lists every episode that has her in `characters`, spelled the same way.
An upright picture fits best.

## 4. Set up the server

Once for each site. It needs root SSH with a key, and `rsync`, cron and Apache
on the server. Add to `site/site.toml`:

```toml
[deploy]
host = "root@server.example"
name = "strip"
redirects = ["www.example.com"]
tls = "letsencrypt"
```

Before going on, the domain must point at the server and its certificate must
exist: from certbot, or with `tls = "cloudflare"`, an origin certificate saved
on the server as `/etc/ssl/cloudflare/example.com.pem` and `.key`, a pair for
each domain.

```sh
pressroom server setup                # installs the scheduler
pressroom push                        # the first copy of the site
pressroom server vhost > strip.conf   # the Apache configuration
scp strip.conf root@server.example:/etc/apache2/sites-available/
ssh root@server.example 'a2enmod ssl headers http2 && a2ensite strip && apache2ctl configtest && systemctl reload apache2'
pressroom doctor
```

If `a2enmod` says it enabled something new, restart Apache once:
`systemctl restart apache2`. A warning about the server's fully qualified domain
name is harmless.

## 5. Add an episode

Panels:

```sh
pressroom new comic 'The night shift' --media ~/art/panel-1.png ~/art/panel-2.png \
    --set 'description=Hana finds a cat with no paperwork.' --set 'characters=Hana,Otto'
```

Or a video on YouTube, with a still to show in lists and shared links:

```sh
pressroom new comic 'Low tide' --media https://youtu.be/aBcDeFgHiJk --poster ~/art/low-tide.jpg \
    --set 'description=The tide goes out. So does Otto.' --set 'characters=Hana,Otto' \
    --set "transcript=$(cat ~/art/low-tide.md)"
```

`new` numbers the episode, copies the files in beside it and opens the page in
your editor. Write each picture's alt text there.

A site whose `csp` is set needs `frame-src https://www.youtube-nocookie.com` in
it for the video. `csp` is part of the Apache configuration, so after changing
it, do the last four commands of step 4 again.

## 6. Schedule it

```sh
pressroom queue --dry-run             # the next free times
pressroom queue
```

Or pick the time yourself:

```sh
pressroom schedule 'Low tide' 2027-01-07 09:00
```

Make a YouTube video public at the same time or earlier. The player on the page
can't show one that's still private.

The finished page, with the `webcomic` theme:

![An episode on the site](images/site-comic.png)

## 7. Check and publish

```sh
pressroom check                       # missing fields, files and alt text
pressroom push
pressroom status                      # what's live, and what's next
```

Push once, whenever the episode is ready. The server puts it live at its time,
and until then nothing about it is on the public site.

## Changing your mind

```sh
pressroom list                        # every page and its state
pressroom edit 'Low tide'
pressroom hold 'Low tide'             # back to a draft
pressroom push                        # nothing changes on the server until this
pressroom rollback                    # the previous push, at once
```

Pages are files in `site/content/`, so keep the site in git. `build/` and `dist/`
needn't be.

## After updating Pressroom

```sh
pressroom server setup                # replaces the script on the server
pressroom push
```

## Next time

```sh
pressroom new comic 'TITLE' --media https://youtu.be/aBcDeFgHiJk --poster ~/art/still.jpg
pressroom queue
pressroom check
pressroom push
```
