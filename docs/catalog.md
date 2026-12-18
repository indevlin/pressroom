# Catalog

The things you make, sell or publish. Each item gets a page, filed under its
category. Turn it on in **Site settings > Parts**, or with `plugins = ["catalog"]`
in `site.toml`.

![The Catalog panel](images/catalog.png)

## Categories

A tree, as deep as you need, with the items in it. Drag an item or a category to move it, and
right-click for more. The address follows it: an item `pen-box` in
`Goods/Boxes` is at `/goods/pen-box/`, listed at `/goods/` and `/goods/boxes/`.

A top-level category has a kind, which decides the fields its items have:

| Kind | Fields |
|---|---|
| Software | platforms, download and other links, version, licence, what it needs, icon, large picture |
| Made to order | price or starting price, lead time, stock, dimensions, finish, weight, SKU, pictures |
| General | the same as made to order |

An item can have a different kind from its category.

They're kept in `records/catalog.toml`:

```toml
[categories."Goods"]
kind = "made-to-order"
description = "Made in the shop, one at a time."

[categories."Goods/Boxes"]
aliases = ["/boxes/"]
```

## Items

One Markdown file each in `records/catalog/`:

```yaml
kind: item
category: Goods/Boxes
title: Walnut pen box
description: Holds six, lined in wool felt.
tags: [Walnut]
listing:
  price: 95
  lead_time: 3–4 weeks
  dimensions: 8 x 5 x 2 in
  images: [/images/catalog/pen-box.jpg]
  featured: true
```

```sh
pressroom catalog list
```

`draft: true` (**On the website** unticked) keeps an item off the site. Tags
**New Releases** and **In Development** on software put it in those places on the front
page and on its card.

An item's other fields, such as `materials` and `lines` from a business
application, are kept as they are and never shown: the site uses only what is in
this page's tables.

## On the front page

**Site settings > Front page** offers Featured, New releases, Software, and
Software filters.

## Older records

`catalog migrate` files `records/software` and `records/products` under
categories; `--dry-run` shows what would move.

```sh
pressroom catalog migrate --dry-run
```
