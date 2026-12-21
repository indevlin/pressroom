#!/usr/bin/env python3
"""Runs from a checkout without installing: python3 run.py COMMAND ..."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / 'src'), str(HERE / 'vendor' / 'indevlin-appkit' / 'src')]

from pressroom.admin.cli import main  # noqa: E402

sys.exit(main())
