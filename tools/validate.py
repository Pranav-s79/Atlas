#!/usr/bin/env python3
"""Single dependency-free native ATLAS validation entry point."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbosity", type=int, default=2)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    suite = unittest.defaultTestLoader.discover(
        str(root / "tests" / "python"), pattern="test_*.py", top_level_dir=str(root)
    )
    result = unittest.TextTestRunner(verbosity=args.verbosity).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
