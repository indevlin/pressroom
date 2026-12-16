# Third-party notices

An installed or built Pressroom uses these, each under its own licence.

| Component | Licence | Used for |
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

## Built binaries

Qt and Paramiko are under the LGPL. Anyone given a binary must also get the
licence texts and be able to run it with their own build of those libraries.
A one-file binary unpacks them as ordinary files each time it starts, which
makes swapping them awkward. For copies that leave the company, use a folder build
(`--onedir` in place of `--onefile`) and put the LGPL 2.1, LGPL 3 and GPL 3
texts from gnu.org beside it.

## Icons

The icons in `src/pressroom/assets/glyphs/ui` are Indevlin's own. Brand marks belong to
their owners; `src/pressroom/assets/glyphs/brands/SOURCES.txt` says where each came from.
