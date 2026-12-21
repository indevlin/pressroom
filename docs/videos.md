# Videos from elsewhere

Give the address you'd share, and the page shows that service's player.

| Service | Addresses |
|---|---|
| YouTube | watch, youtu.be, Shorts, live; `t=` starts later |
| Twitch | videos and clips |
| TikTok | a video's page |
| Instagram | a reel or a post |
| Vimeo | a video's page |

```sh
pressroom new comic 'Low tide' --media https://youtu.be/aBcDeFgHiJk --poster ~/art/low-tide.jpg
pressroom add 'Low tide' https://www.tiktok.com/@example/video/7300000000000000000
```

In a page's text:

```
{{</* video "https://youtu.be/aBcDeFgHiJk" */>}}
```

YouTube is asked through `youtube-nocookie.com`. Upright videos get an upright
frame.

## The page's picture

Lists and shared links show one picture for a page, the first of:

1. `thumb` (**Thumbnail** in the window), `image` or `cover`, when set
2. the first video's `poster`
3. the picture YouTube or Vimeo shows for that video
4. the first picture in the page

So a video from YouTube or Vimeo needs no poster: the page links to the picture
the site shows, and when you change it there, the site follows at its next
build. For YouTube that's the full-size picture when the video has one, else the
smaller one every video has; Vimeo is asked for its own. The answers are kept
for a day; with `PRESSROOM_OFFLINE=1`, YouTube's smaller one is used and Vimeo
is not asked. Twitch, TikTok and Instagram give no picture without an account,
so give those a poster; `check` says when one is missing.

Leave `thumb` and `poster` blank unless the page should show something else.

Twitch plays only on the address in `base_url` and on `localhost`, so open the
preview as `http://localhost:1313/` to see it.

If the site sends a `csp` written by hand, the player's address has to be in it,
and for their pictures, `https://img.youtube.com https://i.ytimg.com` (YouTube)
or `https://i.vimeocdn.com` (Vimeo) in `img-src`. `check` says which is missing. `csp = "auto"` works them out.
