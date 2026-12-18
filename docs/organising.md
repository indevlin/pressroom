# Folders, categories and tags

A page has one place and any number of labels. Its folder is its place, and gives it its
address. Categories and tags are labels, and each has a page that lists what has it.

## Folders

**Pages** shows everything in `content/` as a tree. Each kind of content with a panel of its
own, such as **News**, shows its folder the same way.

| To | |
|---|---|
| make a folder | **New folder**, or right-click where it should go |
| make a page in a folder | pick the folder, then **New page** |
| move something | drag it onto a folder, or use **Move or rename…**, which is also the link at the right of the form |
| rename a file or folder | F2, or **Move or rename…** |
| start from a page you have | right-click, **Make a copy**: a draft beside it |
| delete | Delete, or right-click. It goes to the wastebasket if the computer has one |

**A published page that moves keeps working at its old address.** The address is added to its
`aliases`, and the site sends visitors on. Moving a folder does this for every page in it.

A folder's own page is its `_index.md`, or the page of the same name beside it: `projects.md`
is the page of `projects/`. The tree shows the two as one. A folder with neither says so in
its form, and Save writes one.

The folders of a [content type](sites.md#content-types) (`news`, `comic`) keep their name and
place, because the theme looks for them there. Pages and folders inside them move freely.

## Categories and tags

Every page's form has both. Click a chip to put it on or take it off. Type in the box to find
one or make a new one.

**Categories and tags** in the sidebar is where they're looked after:

![Categories inside one another](images/categories.png)

- **New category** makes one before anything uses it. It isn't on the site until a page is
  filed under it.
- **File pages under it…** picks pages from a list.
- A new name changes it on every page that has it, and its old address redirects.
- **Join it with another…** puts everything from one in the other: `Wood` and `Woodwork`, say.
- **Description** and the text are for its own page.
- **Delete** takes it off its pages. The pages stay.

## Categories inside others

Drag one category onto another, choose **Inside**, or write the whole name:

```yaml
categories: [Projects/Garden]
```

This page is listed at `/categories/projects/garden/` and at `/categories/projects/`.
Tags don't nest. `nested` in `site.toml` says what does:

```toml
nested = ["categories"]
```

## In files

A category's name, description and text are in `content/categories/projects/garden/_index.md`.
It's only needed for one with a description, or with nothing in it yet.

Other sets of labels are added in `site.toml`, and get a tab in the panel:

```toml
[taxonomies]
category = "categories"
tag = "tags"
material = "materials"
```

## Commands

```sh
pressroom tree
pressroom folder projects/garden
pressroom new page 'Pond' --folder projects/garden
pressroom move pond projects
pressroom rename projects/garden yard
pressroom labels
pressroom labels categories add 'Projects/Garden' 'What grows there'
pressroom labels categories file 'Projects/Garden' pond plants
pressroom labels tags rename wood timber
```
