# Third-party notices

Pressroom is under the [MIT License](LICENSE). It uses these, each under its own license,
and a built binary contains them.

| Component | License | Used for |
|---|---|---|
| PyYAML | MIT | front matter |
| Jinja2, MarkupSafe | BSD 3-Clause | templates |
| markdown-it-py, mdurl, mdit-py-plugins | MIT | Markdown |
| Pillow | MIT-CMU | images |
| Rich | MIT | help in the terminal |
| Pygments | BSD 2-Clause | a dependency of Rich |
| Textual and its dependencies | MIT | the terminal interface |
| Paramiko | LGPL 2.1 | SFTP |
| cryptography, bcrypt, PyNaCl | Apache 2.0 (cryptography also BSD) | a dependency of Paramiko |
| cffi | MIT | a dependency of cryptography |
| tzdata | Apache 2.0; the data is public domain | time zones |
| Qt for Python (PySide6, Shiboken) and Qt | LGPL 3 | the window |
| Python | PSF License | built binaries |

## Qt and Paramiko under the LGPL

Qt and Qt for Python are used unmodified, under the LGPL 3, and Paramiko under
the LGPL 2.1. The texts are in
[licenses/](licenses/), which is in every archive beside the binary.

Anyone may replace those libraries with their own build of them. The whole source of
Pressroom is public, `packaging/` has the build's instructions, and the libraries are
installed with pip, so `scripts/build.sh` makes the same binary with whichever version of
them is installed.

## Icons

The icons in `src/pressroom/assets/glyphs/ui` are part of Pressroom, under the same license.

The brand marks in `src/pressroom/assets/glyphs/brands` are from
[Simple Icons](https://simpleicons.org), released under CC0 1.0, except PeerTube's,
which is from joinpeertube.org under CC BY-SA 4.0. Each mark is its owner's
trademark, used to link to that service; `SOURCES.txt` beside them names each
owner and links its brand guidelines. They are not covered by Pressroom's license.
