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

The poster is what lists and shared links show. YouTube is asked through
`youtube-nocookie.com`. Upright videos get an upright frame.

Twitch plays only on the address in `base_url` and on `localhost`, so open the
preview as `http://localhost:1313/` to see it.

If the site sends a `csp` written by hand, the player's address has to be in it,
and for YouTube posters, `https://img.youtube.com https://i.ytimg.com` in
`img-src`. `check` says which is missing. `csp = "auto"` works them out.
