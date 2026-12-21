# Brand marks

Brand logos belong to their owners, who set the terms for using them, usually
for linking to that service.

## Included

Pressroom comes with the marks of these platforms, from
[Simple Icons](https://simpleicons.org), each traced from its owner's own:

App Store, Apple Music, Apple Podcasts, ArtStation, Audiomack, Bandcamp,
Battle.net, Behance, Bluesky, Buy Me a Coffee, Cash App, Codeberg, CurseForge,
Deezer, DEV, DeviantArt, Discord, Dribbble, Duolingo, eBay, Epic Games, Etsy,
Facebook, Flickr, GitHub, GitLab, Goodreads, Google Play, Gumroad, Hashnode, IMDb,
Instagram, itch.io, KakaoTalk, Keybase, Kick, Ko-fi, Letterboxd, Liberapay, LINE,
Mastodon, Matrix, Medium, Modrinth, Open Collective, Patreon, PayPal, PeerTube,
Pinterest, Pixelfed, pixiv, PlayStation, Quora, Reddit, Roblox, RSS, Shopify,
Signal, Snapchat, SoundCloud, Spotify, Stack Overflow, Steam, Strava, Substack,
Telegram, Threads, TIDAL, TikTok, Tumblr, Twitch, Venmo, Viber, Vimeo, VK, WeChat,
WhatsApp, X, XING, YouTube, YouTube Music and Zoom.

They're named in lower case with hyphens: `ko-fi`, `itch-io`, `buy-me-a-coffee`.
`src/pressroom/assets/glyphs/brands/SOURCES.txt` links each owner's guidelines.
`scripts/update-brands.py` makes them again from the newest Simple Icons.

## From an owner's kit

Amazon, LinkedIn, Nexus Mods, Slack, Xbox, Nintendo, Last.fm, Microsoft Teams
and Skype aren't in Simple Icons, at their owners' request, and Lemmy's is under
a licence of its own. Take the
single-colour symbol from the owner's brand kit, and:

```sh
pressroom glyphs brand linkedin ~/downloads/linkedin_symbol.svg --kit https://brand.linkedin.com/
```

It keeps only the shapes, drops colours, classes and styles, writes
`site/glyphs/brands/linkedin.svg`, and notes the kit and date in
`SOURCES.txt`. A file with transforms is refused: in Inkscape, use Path > Object
to Path, then save as plain SVG and run it again. Names are lower case with
hyphens. A site's own mark takes the place of the one that comes with Pressroom.

## Using them

Pages use a mark like any glyph: `{{</* glyph "ko-fi" */>}}`. The `business`
shortcode puts each social link's mark beside it.

Brand marks are filled with `currentColor`. Use each brand's own colour where
its guidelines require it.
