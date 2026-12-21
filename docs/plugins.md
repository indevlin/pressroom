# Plugins and embedding

## Add-ons

A plugin is a subclass of `pressroom.plugin.SitePlugin`. Every hook is
optional:

| Hook | Returns |
|---|---|
| `taxonomies(host)` | `{singular: plural}` added to the site |
| `site_pages(host, builder)` | extra `Page`s |
| `site_ready(builder)` | after pages are collected and linked, before rendering |
| `site_helpers(builder)` | functions templates call as `site.<name>()` |
| `site_css(host, builder)` | stylesheet URLs |
| `write_assets(host, builder)` | writes files with `builder.write(path, data)` |
| `shortcodes()` | `{name: function(call, builder) -> html}` |
| `default_home(host)` | front page blocks while site.toml lists none |
| `template_dir()` / `static_dir()` | default: `templates/` and `static/` beside the module |

Register it under the `pressroom.plugins` entry point group and list its name
in site.toml `plugins`.

`name`, `summary`, `glyph`, `requires`, `home_blocks()`, `checks(host)` and
`initialise(host)` describe it to the interfaces. `brand` and `catalog` are
built this way, in `src/pressroom/plugins/`.

## Embedding

An application can have Pressroom build, edit and publish the website of something
it manages. It passes a host: any object with the attributes of
`pressroom.project.Project`.

| Attribute | |
|---|---|
| `root`, `site_dir`, `build_dir`, `dist_dir` | folders |
| `profile` | `name` and `social`, and whatever else the `business` shortcode shows |
| `plugins()` | the plugins in use |
| `config()` | `SiteConfig.load(site_dir / 'site.toml')` |
| `enabled(name)` | whether a part is on |
| `brand_dir`, `records_dir`, `records(kind)` | for the brand and the catalog |
| `has_site` | optional: `False` while there is a catalog or a brand and no website |
| `watch_paths()` | optional: what the preview watches |
| `catalog_params(data, kind)` | optional: page parameters to add to a catalog item |
| `catalog_extras()` | optional: more sections for the catalog's form, `pressroom.gui.extras.CatalogExtra` |

```python
from pressroom import api

api.require(3)  # stops if the interface is another version

api.panels(host)  # id, title, glyph, group, and a factory(host, window) for the widget
api.actions(host)  # entries for a menu
api.command(host, ['push'], program='shop site')
api.book()  # this documentation
```

An application that shows these lists, not panels it names itself, gets new
panels, settings, commands and pages of help by moving to a later version of
Pressroom. `api.API` goes up when a host has to change.

`pressroom.gui.shell.Shell` is the window around the panels: subclass it, and override
`groups()` and the menus. It is `indevlin.appkit.gui.shell.Shell` with the preview, publishing
and the Website menu.

Import `pressroom.gui` before anything that reads colours: it gives the shared look its palettes.

Underneath, without any interface:

```python
from pressroom.build import Builder
from pressroom.deploy import publish
from pressroom.preview import Preview

Builder(host).build()
Preview(host).start()
publish(host)  # scheduled or plain, as site.toml says
```

`Builder(host, now=...)` builds the site as it is at that moment.

As a submodule, put `src/` and `vendor/indevlin-appkit/src` on `sys.path`.
