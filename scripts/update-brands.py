#!/usr/bin/env python3
'''Makes the brand marks in src/pressroom/assets/glyphs/brands again from the newest Simple Icons.

    python scripts/update-brands.py
'''

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

from pressroom import glyphs  # noqa: E402

version, drawn, left = glyphs.bundle_brands(ROOT / 'src' / 'pressroom' / 'assets' / 'glyphs' / 'brands')
print(f'Simple Icons {version}: {len(drawn)} marks; not included: {", ".join(left)}')
