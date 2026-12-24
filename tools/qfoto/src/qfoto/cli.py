"""The `qfoto` command."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from qfoto import __version__

DESCRIPTION = """\
Organize photos into a Master Folder of dated folders, keep everything they say about themselves in
a readable database beside them, and look through them in a gallery that opens with nothing running.
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qfoto", description=DESCRIPTION)
    parser.add_argument("--version", action="version", version=f"qfoto {__version__}")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    parser = _parser()
    parser.parse_args(arguments)
    parser.print_usage(sys.stderr)
    return 2
