#!/usr/bin/env python3
"""Executable entry point for the local demo render CLI (stdlib only)."""
import sys
from pathlib import Path

REPO_SRC = Path(__file__).resolve().parents[1] / "src"
if str(REPO_SRC) not in sys.path:
    sys.path.insert(0, str(REPO_SRC))

from devloop.demo_cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
