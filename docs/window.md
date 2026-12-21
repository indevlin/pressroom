# The window

`pressroom` by itself opens it, and `pressroom gui SITE` opens it at a site. The site's name at the top of the
sidebar changes to another site. **Preview** opens the site in your browser and
follows every save. **Publish** puts it online.

![The window, with a page open](images/pages.png)

## Content

**Pages** is everything on the site, in its folders. Each kind of content the site
has gets a panel as well, with its own pages newest first: **News** in every site, **Episodes**
and **Cast** with the webcomic theme, and any [content type](sites.md#content-types)
of your own.

- Drag a page or a folder to move it. Right-click for a new page or folder there, renaming,
  copying and deleting: [Folders, categories and tags](organising.md).
- The right of each row has its date or state, or how many pages a folder holds. The search
  looks in the text too.
- The line under the title says whether it's published, when, or that it's a
  draft. A section that publishes to a rhythm also has **Waiting for the next
  free time**.
- The fields are the ones its content type has. A star means `check` expects it.
- **Add files…** copies pictures and films into the page's own folder. **Add a
  video address…** takes a link to a [video elsewhere](videos.md). Write what each picture
  shows beside it: screen readers read it out.
- The buttons over the text add Markdown. **Preview** beside them shows it
  formatted; **View on site** shows the page itself.

![An episode of a comic](images/episode.png)

**Categories and tags** makes, renames, nests and joins them, and files pages under them.

**Catalog** is in [its own page](catalog.md).

## Look

**Brand** changes the colours, fonts and logos: [Brand](brand.md). **Icons**
shows every icon: [Icons](glyphs.md).

![The Brand panel](images/brand.png)

## Publishing

**Schedule** lists what's coming, what's waiting and what's live. Double-click a
row to open it. **Fill the queue** gives each waiting page the next free time, and
shows you the times first.

![The Schedule panel](images/schedule.png)

**Publish** runs the checks, says whether files are uncommitted, and with your
own server shows what it is serving and what comes next. **Roll back…** goes to
the publish before.

**Site settings** has the name, the menu, the front page, the theme and where the
site goes. It also has the footer, and whether the footer says the site is built with
Pressroom. Under **Parts**, the brand and the catalog are turned on and off.
Turning one off hides it and deletes nothing.

![Site settings](images/settings.png)

## Light and dark

**View → Colours** picks **Light**, **Dark**, or **Same as the desktop**, which is where
it starts. When the desktop doesn't say, it's light. The choice is kept, and used from
the next time Pressroom opens. `PRESSROOM_THEME=light` or `dark` in the environment wins over it
for that run. The dark colours are the same in Cutaway, Pressroom and Proprietor.

## Menus

| | |
|---|---|
| Ctrl+N, Ctrl+O | new site, open a site |
| Ctrl+S | save |
| F2, Delete | move or rename, delete what is picked in the tree |
| Ctrl+Shift+P | preview |
| Ctrl+Shift+U | publish |
| F1, Ctrl+Shift+H | help, search the help |

[Films](cutaway.md) come from Cutaway: its **Export to Pressroom site…** makes their pages here.

## Working beside other programs

Panels read their files again when you come back to them. If a file changed while
you were editing it here, Save asks before writing over it in **Site settings** and **Brand**.
Saving Site settings writes `site.toml` again without the comments in it.
