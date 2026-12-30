"""The `qfoto` command."""

from __future__ import annotations

import argparse
import signal
import sys
import webbrowser
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Callable, Iterator, Sequence

from qfoto import __version__, index, intake, rebuild, scan, serve, streets, video
from qfoto.commands import maps
from qfoto.errors import QfotoError
from qfoto.intake import NO_VIDEOS, Result
from qfoto.library import Library, language_found
from qfoto.months import MONTHS
from qfoto.parallel import usual
from qfoto.scan import Report
from qfoto.source import QUIET

DESCRIPTION = """\
Organize photos into a Master Folder of dated folders, keep everything they say about themselves in
a readable database beside them, and look through them in a gallery that opens with nothing running.
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qfoto",
        description=DESCRIPTION,
        epilog="With no command, qfoto asks what to do, step by step.",
    )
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

    scanning = commands.add_parser(
        "scan",
        help="find what changed in the Master Folder",
        description="Bring a library in step with its files: photos that were edited, moved, renamed,"
        " put there by hand, or are gone. A photo in Undated that has gained a date is filed under"
        " it. In a folder that has no library yet, one is made of the photos there, and none is moved.",
    )
    scanning.add_argument("folder", type=Path, help="the Master Folder")
    _workers(scanning)
    scanning.set_defaults(run=_scan)

    again = commands.add_parser(
        "rebuild",
        help="make the database again from the photos",
        description="Make the database again, from the photos and what they say about themselves,"
        " when it is lost or broken. The one there was stays until the new one is complete.",
    )
    again.add_argument("folder", type=Path, help="the Master Folder")
    again.add_argument(
        "--maps",
        action="store_true",
        help="download the street maps again as well, as they are today",
    )
    _workers(again)
    again.set_defaults(run=_rebuild)

    mapping = commands.add_parser(
        "maps",
        help="street maps of where the photos were taken",
        description="Download street maps (OpenStreetMap, from Protomaps) of the places where photos"
        " were taken, and keep them in the library, so that the gallery shows them without a network."
        " An import, a scan and a rebuild do this by themselves, unless it is turned off.",
    )
    mapping.add_argument("folder", type=Path, help="the Master Folder")
    mapping.add_argument(
        "--again", action="store_true", help="download all of them again, as they are today"
    )
    mapping.add_argument(
        "--off",
        action="store_true",
        help="download no more, also not by themselves; those there stay",
    )
    mapping.add_argument(
        "--from", dest="source", metavar="MAP", help="another map: a .pmtiles file or its address"
    )
    _workers(mapping)
    mapping.set_defaults(run=_maps)

    serving = commands.add_parser(
        "serve",
        help="the gallery, with albums that can be changed",
        description="Serve the gallery to a browser on this computer, and to no other. There, smart"
        " albums and albums can be made and changed; everything else is as when index.html is opened"
        " from its folder.",
    )
    serving.add_argument("folder", type=Path, help="the Master Folder")
    serving.add_argument(
        "--port",
        type=int,
        metavar="N",
        help=f"where the browser finds it (usual: {serve.PORT}, or another if that is in use;"
        " 0: any that is free)",
    )
    serving.add_argument("--read-only", action="store_true", help="change nothing")
    serving.add_argument("--open", action="store_true", help="open it in the browser at once")
    serving.set_defaults(run=_serve)
    return parser


def _workers(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--workers",
        type=int,
        metavar="N",
        help=f"how many photos to work on at once (usual: every processor core but one, here {usual()})",
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    parser = _parser()
    chosen = parser.parse_args(arguments)
    try:
        if chosen.command is None:
            if not sys.stdin.isatty():  # (nobody is there to answer)
                parser.print_usage(sys.stderr)
                return 2
            from qfoto import interview

            return interview.run()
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
    with progress("photos") as (tell, cancelled):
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
    if not chosen.dry_run:
        if not result.stopped:
            follow_maps(root, workers=chosen.workers)
        _say_where(root)
    return 1 if result.failed_or_stopped else 0


def _say_where(root: Path) -> None:
    page = index.page(root)
    if page:
        print(f"The gallery: {page}")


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
    Library.check_free(root)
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


# --- scan and rebuild ---


def _scan(chosen: argparse.Namespace) -> int:
    if not chosen.folder.is_dir():
        raise QfotoError(f"There is no folder {chosen.folder}.")
    with progress("files") as (tell, cancelled), _open_or_make(chosen.folder) as library:
        report = scan.scan(library, workers=chosen.workers, progress=tell, cancelled=cancelled)
    print(scanned(report))
    if not report.stopped:
        follow_maps(chosen.folder, workers=chosen.workers)
    if report.log:  # (something changed)
        _say_where(chosen.folder)
    return 1 if report.stopped or report.failed else 0


def _rebuild(chosen: argparse.Namespace) -> int:
    with progress("files") as (tell, cancelled):
        report = rebuild.rebuild(
            chosen.folder, workers=chosen.workers, progress=tell, cancelled=cancelled
        )
    print(scanned(report, again=True))
    if not report.stopped:
        follow_maps(chosen.folder, again=chosen.maps, workers=chosen.workers)
    _say_where(chosen.folder)
    return 1 if report.stopped or report.failed else 0


# --- street maps ---


def _maps(chosen: argparse.Namespace) -> int:
    if not Library.exists(chosen.folder):
        raise QfotoError(f"There is no qfoto library in {chosen.folder}.")
    if chosen.off:
        with Library.open(chosen.folder) as library:
            streets.want(library, False)
        print("No more street maps are downloaded. Those that are there stay.")
        return 0
    report = get_maps(chosen.folder, chosen.again, chosen.source, chosen.workers)
    print(streets.said(report))
    return 1 if report.stopped else 0


def get_maps(
    root: Path, again: bool = False, source: str | None = None, workers: int | None = None
) -> streets.Report:
    """Download street maps, and remember that this library is to have them."""
    with progress("pieces of the map") as (tell, cancelled):
        return maps(*(root, again, source), workers=workers, progress=tell, cancelled=cancelled)


def follow_maps(root: Path, again: bool = False, workers: int | None = None) -> None:
    """After an import, a scan or a rebuild: the street maps that are missing, when this library is to
    have any; with `again`, all of them. What goes wrong is said, and is no fault of the work done.
    """
    with Library.open(root, read_only=True) as library:
        if not (again or library.config.street_maps):
            return
    try:
        report = get_maps(root, again, workers=workers)
        if report.got or report.stopped:
            print(streets.said(report))
    except QfotoError as error:
        print(f"{error} The next import or scan will try again.")


def scanned(report: Report, again: bool = False) -> str:
    """How a scan or a rebuild ended, in a few lines."""
    lines = []
    for paths, what in (
        (report.added, "read again" if again else "new"),
        (report.changed, "changed, and read again"),
        (report.found_again, "found again"),
        (report.missing, "missing, and kept in the library in case it is only elsewhere for now"),
    ):
        if paths:
            lines.append(f"{count(len(paths), 'file')} {what}")
    if report.moved:
        lines.append(f"{count(len(report.moved), 'file')} moved or renamed by someone")
    gained = [f"{old}  ->  {new}" for old, new in report.filed if "Undated/" in old]
    if gained:
        lines.append(f"{count(len(gained), 'undated photo')} filed by the date gained:")
        lines += _some(gained)
    if never := [f"{old}  ->  {new}" for old, new in report.filed if "Undated/" not in old]:
        lines.append(
            f"{count(len(never), 'video')} filed anew, as the camera's clock was never set:"
        )
        lines += _some(never)
    if not lines and not report.stopped:
        lines.append("Nothing has changed.")
    for reason, number in Counter(why for _, why in report.left if why not in QUIET).most_common():
        lines.append(f"{count(number, 'file')} left out: {reason}")
    if report.drawn.videos_waiting:
        lines += _waiting(report.drawn.videos_waiting)
    if report.drawn.failed:
        lines += _not_drawn(report.drawn.failed)
    if report.waiting:
        lines.append(
            f"{count(report.waiting, 'photo')} of the albums not found. They stay in"
            " .qfoto/albums.yaml, and are in their albums again when they are back."
        )
    if report.failed:
        lines.append(f"{count(len(report.failed), 'file')} failed:")
        lines += _some([f"{path}: {why}" for path, why in report.failed])
    if report.stopped:
        lines.append(
            "Stopped before the end. Run it again to pick up where it left off."
            + (" The database there was is as it was." if again and not report.drawn.photos else "")
        )
    if report.log:
        lines.append(f"The log: {report.log}")
    return "\n".join(lines)


def _some(lines: list[str]) -> list[str]:
    more = [f"  and {len(lines) - 20:,} more, in the log"] if len(lines) > 20 else []
    return [f"  {line}" for line in lines[:20]] + more


def _waiting(videos: int) -> list[str]:
    many = count(videos, "video has", "videos have")
    return [
        f"{many} no picture, as FFmpeg is not installed.",
        f"  Install it ({video.how_to_install()}), then run: qfoto scan",
    ]


def _not_drawn(files: list[tuple[str, str]]) -> list[str]:
    many = count(len(files), "file has", "files have")
    return [
        f"{many} no picture, as nothing could be drawn from them:",
        *_some([f"{path}: {why}" for path, why in files]),
    ]


def count(number: int, one: str, many: str | None = None) -> str:
    return f"{number:,} {one if number == 1 else many or one + 's'}"


def said(result: Result) -> str:
    """How an import ended, in a few lines."""
    would = "would be " if result.dry_run else ""
    done = result.of("transferred")
    by = {action: [o for o in done if o.action == action] for action in ("copy", "move", "convert")}
    lines = []
    for action, word in (("copy", "copied"), ("move", "moved"), ("convert", "converted to JPEG")):
        if by[action]:
            lines.append(f"{count(len(by[action]), 'file')} {would}{word}")
    if not done:
        lines.append(f"Nothing {'would be ' if result.dry_run else ''}taken in")
    if result.clips:
        clips = count(result.clips, "is the clip of a Live Photo", "are the clips of Live Photos")
        lines.append(f"  of these, {clips}, and stay with their photo")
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
            f"{count(len(result.originals_left), 'original')} left where they were: {some}"
        )
    if result.videos_waiting:
        lines += _waiting(result.videos_waiting)
    if result.not_drawn:
        lines += _not_drawn(result.not_drawn)
    if result.videos_left:
        left = count(result.videos_left, "video")
        lines.append(f"{left} left where they are: this library takes none in (`videos: false`)")
    for reason, number in sorted(result.reasons.items(), key=lambda one: -one[1]):
        if reason not in QUIET and reason != NO_VIDEOS:
            lines.append(f"{count(number, 'file')} skipped: {reason}")
    failed = result.of("failed")
    if failed:
        lines.append(f"{count(len(failed), 'file')} failed:")
        lines += _some([f"{one.source}: {one.reason}" for one in failed])
    if result.stopped:
        lines.append(
            "Stopped before the end. Run the same import again to pick up where it left off."
        )
    if result.log:
        lines.append(f"The log: {result.log}")
    return "\n".join(lines)


@contextmanager
def progress(what: str) -> Iterator[tuple[Callable[[int, int, str], None], Callable[[], bool]]]:
    """Say how far the work is, on a screen; and let Ctrl-C stop it once the photos begun are finished."""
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
        print(
            "\nStopping as soon as the photos being worked on are finished."
            " Press Ctrl-C again to stop right away.",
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


# --- serve ---


def _serve(chosen: argparse.Namespace) -> int:
    with serve.Server(chosen.folder, chosen.port, chosen.read_only) as server:
        print(f"The gallery is at {server.address}", flush=True)
        print("Only this computer can open it. Press Ctrl-C to stop it.", flush=True)
        if chosen.open:
            webbrowser.open(server.address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
    return 0
