#!/usr/bin/env python3
"""Entry point: ./zcab.py run SPEC.toml (see README.md)."""
import sys

if sys.version_info < (3, 11):
    sys.exit("zcab needs Python 3.11 or newer (it reads TOML with tomllib)")

from zcab.cli import main  # noqa: E402

main()
