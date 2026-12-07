"""Module execution entrypoint for `python -m guma_devkit`."""

from __future__ import annotations

from guma_devkit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
