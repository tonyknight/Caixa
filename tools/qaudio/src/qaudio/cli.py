"""The `qaudio` command."""

from __future__ import annotations

import argparse
import shlex
import signal
import sys
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Iterator, Sequence

from qaudio import (
    __version__,
    answers,
    bring,
    ffmpeg,
    history,
    importer,
    index,
    loudness,
    purposes,
    scan,
    telling,
)
from qaudio.errors import QaudioError
from qaudio.parallel import usual
from qaudio.rebuild import rebuild
from qaudio.reading import Cancelled, Progress
from qaudio.vault import Vault

DESCRIPTION = """\
Keep music and spoken word in vaults: ordinary folders of audio files, with everything their tags say
in a readable database beside them, and a player that opens in any browser with nothing running.
"""


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="qaudio", description=DESCRIPTION)
    made.add_argument("--version", action="version", version=f"qaudio {__version__}")
    commands = made.add_subparsers(title="commands", metavar="<command>", dest="command")

    taking = commands.add_parser(
        "import",
        help="take audio in from a folder",
        description="Copy the audio of a folder into a vault, filed by what its tags say. The vault is made if there is none."
        " Running the same import again adds only what is not there yet.",
    )
    taking.add_argument("source", type=Path, help="the folder of audio, or one file")
    where = taking.add_mutually_exclusive_group(required=True)
    where.add_argument("--to", type=Path, metavar="FOLDER", help="the vault")
    where.add_argument(
        "--in-place",
        action="store_true",
        help="use the folder where it lies: nothing in it is moved, renamed or changed",
    )
    taking.add_argument(
        "--purpose",
        choices=purposes.NAMES,
        default="music",
        help="what a new vault is for (usual: music)",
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
    taking.add_argument("--yes", action="store_true", help="move without asking first")
    _workers(taking)
    taking.set_defaults(run=_import)

    looking = commands.add_parser(
        "scan",
        help="find what was changed, moved or added by hand",
        description="Bring a vault in step with its files: corrected tags, moved and renamed files, new and missing ones.",
    )
    looking.add_argument("vault", type=Path, help="the vault")
    _workers(looking)
    looking.set_defaults(run=_scan)

    making = commands.add_parser(
        "rebuild",
        help="make the database again from the files",
        description="Read every file again and make the database anew. No file is moved or changed; what you wrote and chose is kept.",
    )
    making.add_argument("vault", type=Path, help="the vault")
    _workers(making)
    making.set_defaults(run=_rebuild)

    knowing = commands.add_parser(
        "history",
        help="take over what Apple Music or iTunes knows",
        description="Read the library file that Apple Music or iTunes exports (File > Library > Export Library): when each song was"
        " added, how often and when last it was played, its stars, and the playlists. A newer one can be read again at any time.",
    )
    knowing.add_argument("file", type=Path, help="that file, such as Library.xml")
    knowing.add_argument("--to", type=Path, metavar="FOLDER", required=True, help="the vault")
    knowing.set_defaults(run=_history)

    asking = commands.add_parser(
        "names",
        help="names that are probably one",
        description="Go through names that are only probably the same person, band or show. The answers are kept in .qaudio/names.yaml.",
    )
    asking.add_argument("vault", type=Path, help="the vault")
    _workers(asking)
    asking.set_defaults(run=_names)
    return made


def _workers(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--workers",
        type=int,
        metavar="N",
        help=f"files worked on at once (usual: {usual()}, every processor core but one)",
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    asked = parser()
    chosen = asked.parse_args(arguments)
    if chosen.command is None:
        asked.print_help(sys.stderr)
        return 2
    try:
        status: int = chosen.run(chosen)
        return status
    except QaudioError as error:
        print(f"qaudio: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


def _import(chosen: argparse.Namespace) -> int:
    source = chosen.source.expanduser()
    if not source.exists():
        raise QaudioError(f"There is no {source}.")
    if chosen.in_place:
        return _in_place(source, chosen)
    root = chosen.to.expanduser()
    if chosen.dry_run:
        with progress() as (tell, cancelled):
            result = importer.dry_run(
                root,
                source,
                purpose=chosen.purpose,
                move=chosen.move,
                workers=chosen.workers,
                progress=tell,
                cancelled=cancelled,
            )
        for one in result.of("transferred"):
            print(f"{one.source}  ->  {one.destination}")
        purpose = (
            purposes.read(root / ".qaudio" / purposes.FILE)
            if Vault.exists(root)
            else purposes.known(chosen.purpose)
        )
        print(telling.imported(result, purpose))
        return 0
    with _open_or_make(root, chosen.purpose) as vault:
        moves = vault.config.handling == "move" if chosen.move is None else chosen.move
        if moves and not chosen.yes and not _agreed():
            return 1
        with progress() as (tell, cancelled):
            result = importer.take_in(
                vault,
                source,
                move=moves,
                workers=chosen.workers,
                progress=tell,
                cancelled=cancelled,
            )
        print(telling.imported(result, vault.purpose))
        if result.of("transferred"):
            _say_names(vault)
        _say_where(vault)
        if not result.stopped:
            _measure(vault, chosen.workers)
    return 1 if result.stopped or result.of("failed") else 0


def _in_place(root: Path, chosen: argparse.Namespace) -> int:
    if chosen.move is not None or chosen.dry_run:
        raise QaudioError(
            "With --in-place nothing is moved or copied, so --move, --copy and --dry-run mean nothing."
        )
    if not root.is_dir():
        raise QaudioError(f"{root} is no folder.")
    vault = (
        Vault.open(root)
        if Vault.exists(root)
        else Vault.create(root, chosen.purpose, in_place=True)
    )
    with vault:
        return _scanned(vault, chosen)


def _scan(chosen: argparse.Namespace) -> int:
    with Vault.open(chosen.vault.expanduser()) as vault:
        return _scanned(vault, chosen)


def _rebuild(chosen: argparse.Namespace) -> int:
    root = chosen.vault.expanduser()
    with progress() as (tell, cancelled):
        report = rebuild(root, workers=chosen.workers, progress=tell, cancelled=cancelled)
    with Vault.open(root, read_only=True) as vault:
        print(telling.rebuilt(report, vault.purpose))
    if report.stopped:
        return 1
    with Vault.open(root) as vault:
        _say_where(vault)
        _measure(vault, chosen.workers)
    return 1 if report.failed else 0


def _history(chosen: argparse.Namespace) -> int:
    with Vault.open(chosen.to.expanduser()) as vault:
        print(telling.history(history.take(vault, chosen.file.expanduser()), vault.purpose))
        _say_where(vault)
    return 0


def _names(chosen: argparse.Namespace) -> int:
    with Vault.open(chosen.vault.expanduser()) as vault:
        pairs = bring.probable(vault)
        if not pairs:
            print("There are no names here that look like one.")
            return 0
        if not sys.stdin.isatty():
            for pair in pairs:
                print(f"{pair.one}  ({pair.uses[0]:,})    {pair.other}  ({pair.uses[1]:,})")
            return 0
        path = vault.folder / answers.FILE
        said = answers.read(path)
        print(
            "Are these one? y: yes, shown as the first; 2: yes, shown as the second; n: no; Enter: later; q: enough."
        )
        for number, pair in enumerate(pairs, start=1):
            print(
                f"\n{number} of {len(pairs)}:  1  {pair.one}  ({pair.uses[0]:,})\n{' ' * len(f'{number} of {len(pairs)}')}   2  {pair.other}  ({pair.uses[1]:,})"
            )
            answer = input("[y/2/n/Enter/q] ").strip().lower()
            if answer == "q":
                break
            if answer in ("y", "yes", "1"):
                said.say_same(pair.one, pair.other)
            elif answer == "2":
                said.say_same(pair.other, pair.one)
            elif answer in ("n", "no"):
                said.say_different(pair.one, pair.other)
            else:
                continue
            answers.write(path, said)
        if bring.follow(vault):
            scan.again(vault, workers=chosen.workers)
            print("\nDone. The answers are in", path)
    return 0


def _scanned(vault: Vault, chosen: argparse.Namespace) -> int:
    with progress() as (tell, cancelled):
        report = scan.scan(vault, workers=chosen.workers, progress=tell, cancelled=cancelled)
    print(telling.scanned(report, vault.purpose))
    if report:
        _say_names(vault)
        _say_where(vault)
    if not report.stopped:
        _measure(vault, chosen.workers)
    return 1 if report.stopped or report.failed else 0


def _measure(vault: Vault, workers: int | None) -> None:
    """What takes long, and nobody has to wait for."""
    many = len(loudness.waiting(vault)) if ffmpeg.tool() else 0
    if not many:
        return
    if many > 100:
        print(
            f"Now hearing how loud {telling.count(many, vault.purpose.words['recording'])} are, so that all play at an even"
            " volume. You can listen meanwhile."
        )
    with progress() as (tell, cancelled):
        report = loudness.keep(vault, workers=workers, progress=tell, cancelled=cancelled)
    if report.stopped:
        print(
            f"{report.measured:,} of {many:,} are done. The next import or scan goes on with the rest."
        )


def _open_or_make(root: Path, purpose: str) -> Vault:
    if Vault.exists(root):
        return Vault.open(root)
    Vault.check_free(root)
    print(f"Making a new vault for {purposes.known(purpose).title.lower()} in {root}.")
    return Vault.create(root, purpose)


def _agreed() -> bool:
    print(
        "The files will be moved: each original is removed once its copy is checked and recorded, and the"
    )
    print("vault then has the only copy. The log says where each came from.")
    if not sys.stdin.isatty():
        raise QaudioError("Add --yes to move without being asked.")
    return input("Move them? [y/N] ").strip().lower() in ("y", "yes")


def _say_names(vault: Vault) -> None:
    if many := len(bring.probable(vault)):
        what = "pair of names is probably one" if many == 1 else "pairs of names are probably one"
        print(f"{many:,} {what}. To go through them: qaudio names {shlex.quote(str(vault.root))}")


def _say_where(vault: Vault) -> None:
    page = index.page(vault.root)
    if page:
        print(f"The page: {page}")


@contextmanager
def progress() -> Iterator[tuple[Progress, Cancelled]]:
    """Say how far the work is, on a screen; and let Ctrl-C stop it once the files begun are finished."""
    shown = sys.stderr.isatty()
    asked = False

    def tell(what: str, total: int, done: int, name: str) -> None:
        if shown:
            print(
                f"\r\033[K{what.capitalize()}: {done:,} of {total:,}",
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
