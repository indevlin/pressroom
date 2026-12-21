# Films from Cutaway

[Cutaway](https://github.com/indevlin/cutaway) makes films from still pictures, and writes down what it made: films, poster, transcript, cast and the
addresses the films were uploaded to. Pressroom turns that into pages.

```sh
pressroom cutaway ~/films/strip                        # a whole project
pressroom cutaway ~/films/strip/scenes/low-tide        # one scene
pressroom cutaway ~/films/strip --channel https://www.youtube.com/@example
pressroom cutaway ~/films/strip/scenes/low-tide --url https://youtu.be/aBcDeFgHiJk
```

In Cutaway, **Export to Pressroom site…** does the same for the project or scene
you have open: it asks which site, and runs this command there. Cutaway writes the
files when it renders, and `cutaway export` writes them again.

## What each scene becomes

A page in its own folder, with the scene's title, number, description, tags,
cast and transcript. The film is, in this order:

1. the address given here, with `--url` or typed in the table
2. the address Cutaway knows (`cutaway link`)
3. a video with the scene's title on the project's channel or playlist
4. with `--film`, the film itself, copied into the page
5. nothing yet: the page is made, and says so when you check it

Stills, for a scene with no film, are copied in as pictures. The scene's poster
is copied in for a film file or a Twitch, TikTok or Instagram video; YouTube and
Vimeo videos show the picture those sites have, which follows any change made there.

Import again at any time: the page is found again and updated. What you wrote
in it stays, and only empty fields are filled. `--refresh` takes the title,
description, cast, tags and transcript from Cutaway again.

A project's cast gets pages too, if the site has a type for people. `--no-cast`
leaves them.

## Looking on a channel

YouTube lists the newest 15 public videos of a channel or a playlist, so an older
film needs its address given. The titles must match; two that do are left to you.
A video that's still private isn't listed. `--offline` looks nothing up.

## Settings

```toml
[cutaway]
type = "comic"                  # the content type scenes become
channel = "https://www.youtube.com/playlist?list=PLxxxxxxxx"
target = "youtube"              # which version, when a scene has several
character = "character"         # the content type for the cast

[cutaway.fields]                # where each thing goes, if the names differ
transcript = "transcript"
cast = "characters"
number = "episode"
project = "storyline"
```

With no `type`, the first kind that has its own folder, a number and media is
used: `comic` in the webcomic theme.

The files are plain JSON, described in Cutaway's documentation, so another
program can write them too.
