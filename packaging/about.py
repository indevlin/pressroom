"""What scripts/build.py builds."""

import tomllib
from pathlib import Path

PROJECT = tomllib.loads((Path(__file__).resolve().parent.parent / 'pyproject.toml').read_text(encoding='utf-8'))['project']
NAME = 'Pressroom'
COMMAND = 'pressroom'
ID = 'com.indevlin.pressroom'
SUMMARY = 'Websites written in Markdown'
CATEGORIES = 'Development;WebDevelopment;'
OPENS = 'gui'  # what the menu entry runs the command with
ICON = ''
SPEC = 'packaging/app.spec'
VERSION_ARGS = ['--version']
REQUIRES = ['pyinstaller>=6.6', 'pytest>=8.0', *PROJECT['dependencies'], *(d for part in ('gui', 'tui', 'sftp') for d in PROJECT['optional-dependencies'][part])]
MODULES = ['textual', 'yaml', 'jinja2', 'markdown_it', 'mdit_py_plugins', 'PIL', 'rich', 'paramiko', 'PySide6']
#: What moves the application's own files, and commands the finished binary has to manage. {tmp} is an empty folder.
HOME = 'PRESSROOM_CONFIG_DIR'
TRIES = [['init', '{tmp}/site', 'Larkfield', '--theme', 'webcomic', '--plugins', 'brand,catalog'], ['-s', '{tmp}/site', 'build'], ['help', 'start']]
INCLUDE = ['README.md', 'CHANGELOG.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md', 'licenses']


def check() -> str:
    """What else stops a build, if anything."""
    for kit in ('indevlin-appkit', 'indevlin-conduits'):
        if not (Path(__file__).resolve().parent.parent / 'vendor' / kit / 'src' / 'indevlin').is_dir():
            return f'vendor/{kit} is empty: git submodule update --init'
    return ''
