"""The command `qvideo`."""

from __future__ import annotations

import argparse
import signal
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Iterator, Sequence

from qvideo import __version__, importer, loudness, pages, purposes, stills, telling
from qvideo.errors import QvideoError
from qvideo.files import size_in_words
from qvideo.parallel import usual
from qvideo.reading import Cancelled, Progress
from qvideo.vault import FOLDER, Vault

ABOUT = "Keep music videos and home videos in vaults: ordinary folders with pages to find and watch them."
MANY = 50  # videos: of more it is said that they take a while
IN_BYTES = ("comparing", "copying", "moving")  # work whose steps are bytes


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="qvideo", description=ABOUT)
    made.add_argument("--version", action="version", version=f"qvideo {__version__}")
    commands = made.add_subparsers(title="commands", metavar="<command>", dest="command")

    taking = commands.add_parser(
        "import",
        help="take videos in from a folder",
        description="Copy the videos of a folder into a vault, filed by what their names say. The vault is made if there is none."
        " Running the same import again adds only what is not there yet.",
    )
    taking.add_argument("source", type=Path, help="the folder of videos, or one file")
    taking.add_argument("--to", type=Path, metavar="FOLDER", required=True, help="the vault")
    taking.add_argument("--purpose", choices=purposes.NAMES, help="what a new vault is for")
    handling = taking.add_mutually_exclusive_group()
    handling.add_argument(
        "--move",
        action="store_const",
        const=True,
        help="remove each original once it is checked and recorded",
    )
    handling.add_argument(
        "--copy", dest="move", action="store_const", const=False, help="leave the originals (usual)"
    )
    taking.add_argument("--dry-run", action="store_true", help="say what would happen, only")
    taking.add_argument("--yes", action="store_true", help="move without asking first")
    _workers(taking)
    taking.set_defaults(run=_import)
    return made


def _workers(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--workers",
        type=int,
        metavar="N",
        help=f"files worked on at once (usual: {usual()}, every processor core but one)",
    )


def main(given: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    asked = parser()
    chosen = asked.parse_args(given)
    if chosen.command is None:
        asked.print_help(sys.stderr)
        return 2
    try:
        status: int = chosen.run(chosen)
        return status
    except QvideoError as error:
        print(f"qvideo: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


def _import(chosen: argparse.Namespace) -> int:
    source, root = chosen.source.expanduser(), chosen.to.expanduser()
    if not source.exists():
        raise QvideoError(f"There is no {source}.")
    if chosen.dry_run:
        purpose = _purpose(root, chosen.purpose)
        with progress() as (tell, cancelled):
            result = importer.dry_run(
                root, source, purpose=purpose.purpose if purpose.purpose in purposes.NAMES else "home", move=chosen.move,
                workers=chosen.workers, progress=tell, cancelled=cancelled,
            )  # fmt: skip
        for one in result.of("transferred"):
            print(f"{one.source}  ->  {one.destination}")
        print(telling.imported(result, purpose))
        return 0
    with open_or_make(root, chosen.purpose) as vault:
        moves = vault.config.handling == "move" if chosen.move is None else chosen.move
        if moves and not chosen.yes and not _agreed():
            return 1
        with progress() as (tell, cancelled):
            result = importer.take_in(
                vault, source, move=moves, workers=chosen.workers, progress=tell, cancelled=cancelled,
                before=lambda result: _say(telling.coming(result, vault.purpose)),
            )  # fmt: skip
        print(telling.imported(result, vault.purpose))
        if page := pages.page(vault.root):
            print(f"The page: {page}")
        stopped = result.stopped or _afterwards(vault, chosen.workers)
        return 1 if stopped or result.of("failed") else 0


def _purpose(root: Path, asked: str | None) -> purposes.Purpose:
    """What the vault is for, or is to be for."""
    if Vault.exists(root):
        return purposes.read(root / FOLDER / purposes.FILE)
    if asked is None:
        raise QvideoError(
            f"{root} would be a new vault. Say what it is for: --purpose entertainment, or --purpose home."
        )
    return purposes.known(asked)


def open_or_make(root: Path, purpose: str | None) -> Vault:
    said = _purpose(root, purpose)
    if Vault.exists(root):
        return Vault.open(root)
    Vault.check_free(root)
    print(f"Making a new vault for {said.title.lower()} in {root}.")
    return Vault.create(root, said.purpose)


def _afterwards(vault: Vault, workers: int | None) -> bool:
    """What takes long, and nobody has to wait for: the pictures, and how loud everything is. Whether it was stopped."""
    for part, one, many in (
        (stills, "Now making the pictures of", "The page has them bit by bit: load it again now and then."),
        (loudness, "Now hearing how loud these are, so that all play at an even volume:", ""),
    ):  # fmt: skip
        wanted = len(part.waiting(vault))
        if not wanted:
            continue
        if wanted > MANY:
            videos = telling.count(wanted, vault.purpose.words["video"])
            print(f"{one} {videos}. You can watch meanwhile. {many}".rstrip(), flush=True)
        with progress() as (tell, cancelled):
            report = part.keep(vault, workers=workers, progress=tell, cancelled=cancelled)
        if report.stopped:
            print(
                f"{report.done:,} of {wanted:,} are done. The same import again goes on with the rest."
            )
            return True
        if report.failed:
            what = "1 video has" if report.failed == 1 else f"{report.failed:,} videos have"
            print(f"{what} no picture that FFmpeg can show; its name stands there instead." if report.failed == 1
                  else f"{what} no picture that FFmpeg can show; their names stand there instead.")  # fmt: skip
    return False


def _agreed() -> bool:
    print("The files will be moved: the vault then has the only copy. The log says where each came from.")  # fmt: skip
    if not sys.stdin.isatty():
        raise QvideoError("Add --yes to move without being asked.")
    return input("Move them? [y/N] ").strip().lower() in ("y", "yes")


def _say(what: str) -> None:
    if sys.stderr.isatty():
        print("\r\033[K", end="", file=sys.stderr, flush=True)
    if what:
        print(what, flush=True)


@contextmanager
def progress() -> Iterator[tuple[Progress, Cancelled]]:
    """Say how far the work is and how long the rest takes, on a screen; and let Ctrl-C stop it once the files begun are finished."""
    shown = sys.stderr.isatty()
    asked = False
    since: dict[str, float] = {}

    def tell(what: str, total: int, done: int, name: str) -> None:
        if shown:
            took = time.monotonic() - since.setdefault(what, time.monotonic())
            far = (
                f"{size_in_words(done)} of {size_in_words(total)}"
                if what in IN_BYTES
                else f"{done:,} of {total:,}"
            )
            print(
                f"\r\033[K{what.capitalize()}: {far}{telling.left(took, done, total)}",
                end="",
                file=sys.stderr,
                flush=True,
            )

    def stop(number: int, frame: FrameType | None) -> None:
        nonlocal asked
        if asked:
            raise KeyboardInterrupt
        asked = True
        print(
            "\nStopping, once the files being worked on are finished. Press Ctrl-C again to stop at once.",
            file=sys.stderr,
        )

    before = None
    try:
        before = signal.signal(signal.SIGINT, stop)
    except ValueError:
        pass  # (called from another thread, where signals do not go)
    try:
        yield tell, lambda: asked
    finally:
        if before is not None:
            signal.signal(signal.SIGINT, before)
        if shown:
            print("\r\033[K", end="", file=sys.stderr, flush=True)
