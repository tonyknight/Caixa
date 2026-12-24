"""The `qfoto` command."""

from __future__ import annotations

import argparse
import signal
import sys
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Callable, Iterator, Sequence

from qfoto import __version__, intake, video
from qfoto.errors import QfotoError
from qfoto.intake import Result
from qfoto.library import Library, language_found
from qfoto.months import MONTHS

DESCRIPTION = """\
Organize photos into a Master Folder of dated folders, keep everything they say about themselves in
a readable database beside them, and look through them in a gallery that opens with nothing running.
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qfoto", description=DESCRIPTION)
    parser.add_argument("--version", action="version", version=f"qfoto {__version__}")
    commands = parser.add_subparsers(title="commands", metavar="<command>", dest="command")

    taking = commands.add_parser(
        "import",
        help="take photos in from a folder",
        description="Copy the photos and videos of a folder into a library, by date. The library is"
        " made if there is none. Running the same import again adds only what is not there yet.",
    )
    taking.add_argument("source", type=Path, help="the folder of photos, or one photo")
    taking.add_argument(
        "--to", type=Path, required=True, metavar="FOLDER", help="the Master Folder"
    )
    handling = taking.add_mutually_exclusive_group()
    handling.add_argument(
        "--move",
        action="store_const",
        const=True,
        help="remove each original once its copy is checked and recorded",
    )
    handling.add_argument(
        "--copy", dest="move", action="store_const", const=False, help="leave the originals (usual)"
    )
    taking.add_argument("--dry-run", action="store_true", help="say what would happen, only")
    taking.add_argument("--yes", action="store_true", help="do not ask before moving")
    _workers(taking)
    taking.set_defaults(run=_import)
    return parser


def _workers(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--workers", type=int, metavar="N", help="how many photos to work on at once"
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    parser = _parser()
    chosen = parser.parse_args(arguments)
    if chosen.command is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        status: int = chosen.run(chosen)
        return status
    except QfotoError as error:
        print(f"qfoto: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


# --- import ---


def _import(chosen: argparse.Namespace) -> int:
    source, root = chosen.source, chosen.to
    if not source.expanduser().exists():
        raise QfotoError(f"There is no {source}.")
    with _progress("photos") as (tell, cancelled):
        if chosen.dry_run:
            result = intake.dry_run(
                *(root, source),
                move=chosen.move,
                workers=chosen.workers,
                progress=tell,
                cancelled=cancelled,
            )
        else:
            with _open_or_make(root) as library:
                if _moves(library, chosen) and not chosen.yes and not _agreed():
                    return 1
                result = intake.take_in(
                    *(library, source),
                    move=chosen.move,
                    workers=chosen.workers,
                    progress=tell,
                    cancelled=cancelled,
                )
    if chosen.dry_run:
        for one in result.of("transferred"):
            print(f"{one.source}  ->  {one.destination}")
    print(said(result))
    return 1 if result.failed_or_stopped else 0


def _moves(library: Library, chosen: argparse.Namespace) -> bool:
    if chosen.move is not None:
        return bool(chosen.move)
    return any(library.config.for_kind(kind)[1] == "move" for kind in ("photo", "video"))


def _agreed() -> bool:
    print("Photos will be moved: each original is removed once its copy is checked and recorded,")
    print("and the library then holds the only copy. The log says where each file came from.")
    if not sys.stdin.isatty():
        raise QfotoError("Add --yes to move photos without being asked.")
    return input("Move them? [y/N] ").strip().lower() in ("y", "yes")


def _open_or_make(root: Path) -> Library:
    if Library.exists(root):
        return Library.open(root)
    settings = {}
    found = language_found(root)
    if found and found != "en":
        months = f"{MONTHS[found][0]}, {MONTHS[found][1]}"
        print(f"The month folders here are named {months} and so on.")
        if not sys.stdin.isatty() or input("Go on in that language? [Y/n] ").lower() not in (
            "n",
            "no",
        ):
            settings["month_language"] = found
    print(f"Making a new library in {root}.")
    return Library.create(root, **settings)


def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number:,} {one if number == 1 else many or one + 's'}"


def said(result: Result) -> str:
    """How an import ended, in a few lines."""
    would = "would be " if result.dry_run else ""
    done = result.of("transferred")
    by = {action: [o for o in done if o.action == action] for action in ("copy", "move", "convert")}
    lines = []
    for action, word in (("copy", "copied"), ("move", "moved"), ("convert", "converted to JPEG")):
        if by[action]:
            lines.append(f"{_count(len(by[action]), 'file')} {would}{word}")
    if not done:
        lines.append(f"Nothing {'would be ' if result.dry_run else ''}taken in")
    undated = sum("Undated/" in one.destination for one in done)
    if undated:
        lines.append(f"  of these, {undated:,} with no date, in Undated")
    unread = sum(one.reason.startswith("metadata unreadable") for one in done)
    if unread:
        lines.append(f"  of these, {unread:,} whose metadata could not be read")
    if result.originals_left:
        folders = sorted({str(path.parent) for path in result.originals_left})
        some = ", ".join(folders[:3]) + (
            f" and {len(folders) - 3} more" if len(folders) > 3 else ""
        )
        lines.append(
            f"{_count(len(result.originals_left), 'original')} left where they were: {some}"
        )
    if result.videos_waiting:
        many = _count(result.videos_waiting, "video has", "videos have")
        lines.append(f"{many} no picture, as FFmpeg is not installed.")
        lines.append(f"  Install it ({video.how_to_install()}), then run: qfoto scan")
    if result.not_drawn:
        many = _count(len(result.not_drawn), "file has", "files have")
        lines.append(f"{many} no picture, as nothing could be drawn from them:")
        lines += [f"  {path}: {why}" for path, why in result.not_drawn[:20]]
    for reason, number in sorted(result.reasons.items(), key=lambda one: -one[1]):
        lines.append(f"{_count(number, 'file')} skipped: {reason}")
    failed = result.of("failed")
    if failed:
        lines.append(f"{_count(len(failed), 'file')} failed:")
        lines += [f"  {one.source}: {one.reason}" for one in failed[:20]]
        if len(failed) > 20:
            lines.append(f"  and {len(failed) - 20:,} more, in the log")
    if result.stopped:
        lines.append("Stopped before the end. Run the same import again to go on.")
    if result.log:
        lines.append(f"The log: {result.log}")
    return "\n".join(lines)


@contextmanager
def _progress(what: str) -> Iterator[tuple[Callable[[int, int, str], None], Callable[[], bool]]]:
    """Say how far the work is, on a screen; and let Ctrl-C stop it after the photos in hand."""
    shown = sys.stderr.isatty()
    asked = False

    def tell(done: int, total: int, name: str) -> None:
        if shown:
            print(f"\r\033[K{done:,} of {total:,} {what}", end="", file=sys.stderr, flush=True)

    def stop(number: int, frame: FrameType | None) -> None:
        nonlocal asked
        if asked:
            raise KeyboardInterrupt
        asked = True
        print("\nStopping after the photos in hand. Again, to stop at once.", file=sys.stderr)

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
