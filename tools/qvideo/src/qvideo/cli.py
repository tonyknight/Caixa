"""The command `qvideo`."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from qvideo import __version__

ABOUT = "Keep music videos and home videos in vaults: ordinary folders with pages to find and watch them."


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="qvideo", description=ABOUT)
    made.add_argument("--version", action="version", version=f"qvideo {__version__}")
    return made


def main(given: Sequence[str] | None = None) -> int:
    asked = parser()
    asked.parse_args(given)
    asked.print_help(sys.stderr)
    return 2
