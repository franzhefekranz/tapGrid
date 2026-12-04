# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
"""Einstieg für tapgrid-server.exe (PyInstaller)."""
import sys

from web.server import main

if __name__ == "__main__":
    sys.exit(main())
