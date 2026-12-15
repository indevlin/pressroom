#!/usr/bin/env python3
"""Runs from a checkout without installing: python3 run.py COMMAND ..."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

from pressroom.admin.cli import main  # noqa: E402

sys.exit(main())
