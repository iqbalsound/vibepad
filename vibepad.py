#!/usr/bin/env python3
"""VibePad 3.0.0 — Modern, sleek text & rich-document editor."""

import os
import sys

# Ensure installed Linux package path (/usr/share/vibepad) is importable
SHARE_DIR = "/usr/share/vibepad"
if os.path.isdir(SHARE_DIR) and SHARE_DIR not in sys.path:
    sys.path.insert(0, SHARE_DIR)

from vibepad_core.app import main  # noqa: E402


if __name__ == "__main__":
    main()
