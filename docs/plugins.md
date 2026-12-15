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

## Embedding

The builder takes any object with `root`, `site_dir`, `build_dir`, `dist_dir`,
`profile` (with `social`), `plugins()` and, for the preview, `watch_paths()`.

```python
from pressroom.build import Builder
from pressroom.deploy import publish
from pressroom.preview import Preview

Builder(host).build()
Preview(host).start()
publish(host)  # scheduled or plain, as site.toml says
```

`Builder(host, now=...)` builds the site as it is at that moment.

As a submodule, put `src/` on `sys.path`.
