# Brand marks

Brand logos belong to their owners, who set the terms for using them, usually
for linking to that service.

## All at once

```sh
pressroom glyphs brands            # every platform below
pressroom glyphs brands ko-fi discord youtube
```

This fetches [Simple Icons](https://simpleicons.org) (CC0), whose marks are each
taken from the owner's own, and puts the platforms' marks in
`site/glyphs/brands/`. Each one's line in `site/glyphs/brands/SOURCES.txt`
has its owner's brand guidelines. Marks already in the site stay; `--force`
replaces them. A name that isn't listed below is looked up as Simple Icons'
own name, such as `mailchimp`.

The platforms: App Store, Apple Music, Apple Podcasts, ArtStation, Audiomack,
Bandcamp, Battle.net, Behance, Bluesky, Buy Me a Coffee, Cash App, Codeberg,
CurseForge, Deezer, DEV, DeviantArt, Discord, Dribbble, Duolingo, eBay, Epic
Games, Etsy, Facebook, Flickr, GitHub, GitLab, Goodreads, Google Play, Gumroad,
Hashnode, IMDb, Instagram, itch.io, KakaoTalk, Keybase, Kick, Ko-fi, Lemmy,
Letterboxd, Liberapay, LINE, Mastodon, Matrix, Medium, Modrinth, Open
Collective, Patreon, PayPal, PeerTube, Pinterest, Pixelfed, pixiv, PlayStation,
Quora, Reddit, Roblox, RSS, Shopify, Signal, Snapchat, SoundCloud, Spotify,
Stack Overflow, Steam, Strava, Substack, Telegram, Threads, TIDAL, TikTok,
Tumblr, Twitch, Venmo, Viber, Vimeo, VK, WeChat, WhatsApp, X, XING, YouTube,
YouTube Music and Zoom. They're named in lower case with hyphens: `ko-fi`,
`itch-io`, `buy-me-a-coffee`.

## From an owner's kit

Amazon, LinkedIn, Nexus Mods, Slack, Xbox, Nintendo, Last.fm, Microsoft Teams
and Skype aren't in Simple Icons, at their owners' request. Take the
single-colour symbol from the owner's brand kit, and:

```sh
pressroom glyphs brand linkedin ~/downloads/linkedin_symbol.svg --kit https://brand.linkedin.com/
```

It keeps only the shapes, drops colours, classes and styles, writes
`site/glyphs/brands/linkedin.svg`, and notes the kit and date in
`SOURCES.txt`. A file with transforms is refused: in Inkscape, use Path > Object
to Path, then save as plain SVG and run it again. Names are lower case with
hyphens. The same replaces any mark with the owner's own file.

## Using them

Pages use a mark like any glyph: `{{</* glyph "ko-fi" */>}}`. The `business`
shortcode puts each social link's mark beside it when the site has one.

Brand marks are filled with `currentColor`. Use each brand's own colour where
its guidelines require it.
