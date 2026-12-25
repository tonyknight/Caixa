"""The `qaudio` command."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from qaudio import __version__

DESCRIPTION = """\
Keep music and spoken word in vaults: ordinary folders of audio files, with everything their tags say
in a readable database beside them, and a player that opens in any browser with nothing running.
"""


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="qaudio", description=DESCRIPTION)
    made.add_argument("--version", action="version", version=f"qaudio {__version__}")
    return made


def main(arguments: Sequence[str] | None = None) -> int:
    asked = parser()
    asked.parse_args(arguments)
    asked.print_help(sys.stderr)
    return 2
