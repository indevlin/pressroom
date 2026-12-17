# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller's instructions. scripts/build.sh and scripts/build.ps1 use them."""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
SRC = ROOT / 'src'
PACKAGE = SRC / 'pressroom'
sys.path.insert(0, str(SRC))

datas = [(str(p), str(Path('pressroom') / p.parent.relative_to(PACKAGE))) for p in PACKAGE.rglob('*') if p.is_file() and p.suffix not in ('.py', '.pyc')]
datas += [(str(ROOT / 'version'), 'pressroom'), (str(ROOT / 'docs'), 'pressroom/docs'), (str(ROOT / 'THIRD-PARTY-NOTICES.md'), 'pressroom')]
datas += collect_data_files('tzdata')
hidden = ['PySide6.QtSvg']
for name in ('pressroom', 'mdit_py_plugins', 'rich', 'paramiko'):
    hidden += collect_submodules(name)
more_datas, binaries, more_hidden = collect_all('textual')

a = Analysis(
    [str(ROOT / 'packaging' / 'entry.py')], pathex=[str(SRC)], binaries=binaries, datas=datas + more_datas, hiddenimports=hidden + more_hidden,
    excludes=['tkinter', 'pytest', 'numpy', 'IPython', 'matplotlib'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='Pressroom', console=True, upx=False)
