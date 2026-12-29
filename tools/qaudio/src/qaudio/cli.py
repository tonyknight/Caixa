"""The `qaudio` command."""

from __future__ import annotations

import argparse
import shlex
import signal
import sys
import time
import webbrowser
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Callable, Iterator, Sequence

from qaudio import (
    __version__,
    answers,
    bring,
    ffmpeg,
    history,
    describe,
    importer,
    index,
    library,
    lookup,
    loudness,
    pages,
    purposes,
    running,
    scan,
    serve,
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
    looking.add_argument("vault", type=Path, help="the vault, or a folder with several")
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

    finding = commands.add_parser(
        "lookup",
        help="look up artists, shows and albums",
        description="Ask MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about those who are new, as an import and a scan do by"
        " themselves, and go on where that was stopped. Only names, titles and numbers are sent.",
    )
    finding.add_argument("vault", type=Path, help="the vault, or a folder with several")
    which = finding.add_mutually_exclusive_group()
    which.add_argument(
        "--check", action="store_true", help="choose who is meant, where only you can say"
    )
    which.add_argument(
        "--missing",
        action="store_true",
        help="list who has no photo or no text, and why; nothing is asked",
    )
    which.add_argument(
        "--again", action="store_true", help="ask about everyone anew; what you wrote is kept"
    )
    _workers(finding)
    finding.set_defaults(run=_lookup)

    serving = commands.add_parser(
        "serve",
        help="the player, with everything one does in it kept in the vault",
        description="Serve the player to a browser on this computer, and to no other. There, playlists, stars and notes can be made and"
        " changed, what was played is written down, and songs of an album are joined exactly; everything else is as when index.html is"
        " opened from its folder.",
    )
    serving.add_argument("folder", type=Path, nargs="?", help="a vault, or a folder with several")
    serving.add_argument(
        "--port",
        type=int,
        metavar="N",
        help=f"where the browser finds it (usual: {serve.PORT}, or another if that is in use; 0: any that is free)",
    )
    serving.add_argument("--read-only", action="store_true", help="change nothing")
    serving.add_argument("--open", action="store_true", help="open it in the browser at once")
    serving.add_argument(
        "--stop",
        action="store_true",
        help="end the player that runs, from any window; with a folder, only that folder's",
    )
    serving.set_defaults(run=_serve)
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
    try:
        if chosen.command is None:
            if not sys.stdin.isatty():  # nobody is there to be asked
                asked.print_help(sys.stderr)
                return 2
            from qaudio import interview

            return interview.run()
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
    with open_or_make(root, chosen.purpose) as vault:
        moves = vault.config.handling == "move" if chosen.move is None else chosen.move
        if moves and not chosen.yes and not _agreed():
            return 1
        return taken_in(vault, source, moves, chosen.workers)


def taken_in(
    vault: Vault,
    source: Path,
    move: bool,
    workers: int | None = None,
    then: Callable[[Vault], None] | None = None,
) -> int:
    """Take a folder in, and say what came; the exit status. `then`: what comes before all that takes long and nobody has to wait for."""
    with progress() as (tell, cancelled):
        result = importer.take_in(
            vault, source, move=move, workers=workers, progress=tell, cancelled=cancelled
        )
    print(telling.imported(result, vault.purpose))
    if result.of("transferred"):
        _say_names(vault)
    _say_where(vault)
    if not result.stopped:
        if then:
            then(vault)
        _afterwards(vault, workers)
    return 1 if result.stopped or result.of("failed") else 0


def _in_place(root: Path, chosen: argparse.Namespace) -> int:
    if chosen.move is not None or chosen.dry_run:
        raise QaudioError(
            "With --in-place nothing is moved or copied, so --move, --copy and --dry-run mean nothing."
        )
    if not root.is_dir():
        raise QaudioError(f"{root} is no folder.")
    with open_or_make(root, chosen.purpose, in_place=True) as vault:
        return scanned(vault, chosen.workers)


def _scan(chosen: argparse.Namespace) -> int:
    roots, worst = _each(chosen.vault), 0
    for root in roots:  # first all of them, and then what takes long
        with Vault.open(root) as vault:
            worst = max(worst, scanned(vault, chosen.workers, alone=len(roots) == 1))
    for root in roots if len(roots) > 1 and not worst else ():
        with Vault.open(root) as vault:
            _afterwards(vault, chosen.workers)
    return worst


def _each(folder: Path) -> list[Path]:
    """The vault that is meant, or all that are in the folder."""
    root: Path = folder.expanduser()
    if Vault.exists(root) or not root.is_dir():
        return [root]
    return library.vaults(root) or [root]


def _of_each(chosen: argparse.Namespace, do: Callable[[Vault, argparse.Namespace], int]) -> int:
    """Do it with the vault that is meant, or with one after the other."""
    roots, worst = _each(chosen.vault), 0
    for root in roots:
        with Vault.open(root) as vault:
            if len(roots) > 1:
                print(f"\n{vault.name}")
            worst = max(worst, do(vault, chosen))
    return worst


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
        _afterwards(vault, chosen.workers)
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


def scanned(
    vault: Vault,
    workers: int | None = None,
    then: Callable[[Vault], None] | None = None,
    alone: bool = True,
) -> int:
    """Bring a vault up to date, and say what was found; the exit status. `then`: as for `taken_in`."""
    if not alone:
        print(f"\n{vault.name}")
    with progress() as (tell, cancelled):
        report = scan.scan(vault, workers=workers, progress=tell, cancelled=cancelled)
    print(telling.scanned(report, vault.purpose))
    if report:
        _say_names(vault)
        _say_where(vault)
    if alone and not report.stopped:
        if then:
            then(vault)
        _afterwards(vault, workers)
    return 1 if report.stopped or report.failed else 0


def _serve(chosen: argparse.Namespace) -> int:
    folder: Path | None = chosen.folder and chosen.folder.expanduser()
    if chosen.stop:
        return _stop(folder)
    if folder is None:
        raise QaudioError("Which folder? Say it like this: qaudio serve <folder>")
    with (
        serve.Server(folder, chosen.port, chosen.read_only) as server,
        running.noted(server, folder),
    ):
        for trouble in server.troubles:
            print(f"Left out: {trouble}", file=sys.stderr)
        print(f"The player is at {server.address}", flush=True)
        print("Only this computer can open it. To stop it, press Ctrl-C here, or run anywhere: qaudio serve --stop", flush=True)  # fmt: skip
        if chosen.open:
            webbrowser.open(server.address)
        try:
            server.serve_forever()
            print("Stopped.")
        except KeyboardInterrupt:
            print("\nStopped.")
    return 0


def _stop(folder: Path | None) -> int:
    ended = running.stop(folder)
    for one in ended:
        print(f"Stopped {one['folder']}, which was at {one['address']}")
    if ended:
        return 0
    others = running.notes()
    if folder and others:
        print(f"{folder} is not being served. These are:")
        for one in others:
            print(f"  {one['folder']}, at {one['address']}")
    elif address := running.without_note():
        print(f"There is a player at {address} that cannot be stopped from here: it was started by an earlier qaudio, or by someone else"
              " on this computer. Press Ctrl-C in the window where it runs.")  # fmt: skip
    else:
        print("No player is running.")
    return 0


def _lookup(chosen: argparse.Namespace) -> int:
    return _of_each(chosen, _looked_up)


def _looked_up(vault: Vault, chosen: argparse.Namespace) -> int:
    if chosen.missing:
        print(telling.missing(lookup.missing(vault), vault))
        return 0
    if not vault.config.look_up:
        raise QaudioError(
            f"Looking up is turned off for this vault: `look_up: off` in {vault.folder / 'vault.yaml'}."
        )
    if chosen.check and not _check(vault, chosen.workers):
        return 0
    looking = lookup.LookingUp(vault, again=chosen.again)
    if not looking:
        print("Everyone here is looked up.")
        return 0
    _announce(looking)
    return 1 if _look_up(looking) else 0


def _check(vault: Vault, workers: int | None) -> bool:
    """Go through those of whom only the owner can say who they are; whether anything was answered."""
    waiting = lookup.to_check(vault)
    if not waiting:
        print("There is nobody to choose here.")
        return False
    if not sys.stdin.isatty():
        for one, said in waiting:
            print(telling.candidates(one, said))
        return False
    path = vault.folder / answers.FILE
    said_so = answers.read(path)
    print("Who is it? A number: that one; n: none of them; Enter: later; q: enough.")
    changed = False
    for number, (one, said) in enumerate(waiting, start=1):
        print(f"\n{number} of {len(waiting)}:  {telling.candidates(one, said)}")
        answer = input(f"[1-{len(said['candidates'])}/n/Enter/q] ").strip().lower()
        if answer == "q":
            break
        if answer == "n":
            said_so.say_leave(one.name)
        elif answer.isdecimal() and 0 < int(answer) <= len(said["candidates"]):
            chosen = said["candidates"][int(answer) - 1]["id"]
            said_so.say_link(one.name, lookup.page_of(chosen))
        else:
            continue
        changed = True
        answers.write(path, said_so)
    if changed and bring.follow(vault):
        scan.again(vault, workers=workers)
    if changed:
        print("\nThe answers are in", path)
    return changed


def _announce(looking: lookup.LookingUp) -> None:
    vault, many = looking.vault, len(looking.tasks)
    if not lookup.found.folder(vault).exists():
        print(
            f"Now asking MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about {many:,} {telling.who(vault.purpose, many)}. Only"
            f" names, titles and numbers are sent. To turn it off: `look_up: off` in {vault.folder / 'vault.yaml'}"
        )
    if many > 40:
        print(
            f"This takes about {telling.count(max(1, looking.seconds // 60), ('minute', 'minutes'))} or more, as the sources allow few questions a second. What is found comes onto the"
            " page meanwhile: load it again to see it. You can listen, or stop this with Ctrl-C: the next import or scan goes on."
        )


def _look_up(looking: lookup.LookingUp) -> bool:
    """Wait for it; whether it was stopped."""
    many = 0

    def show() -> None:
        nonlocal many
        many += describe.written(looking.vault).written

    with progress() as (tell, cancelled):
        report = looking.finish(progress=tell, cancelled=cancelled, meanwhile=show)
    written = describe.written(looking.vault)
    written.written += many
    print(telling.looked_up(report, looking.vault))
    print(telling.described(written), end="")
    return report.stopped


def _afterwards(vault: Vault, workers: int | None) -> None:
    """What takes long, and nobody has to wait for: hearing how loud everything is, and asking who everyone is."""
    looking = lookup.LookingUp(vault)
    if looking:
        _announce(looking)
        looking.begin()
    if _measure(vault, workers):
        looking.stop()
    if looking:
        _look_up(looking)


def _measure(vault: Vault, workers: int | None) -> bool:
    """Hear how loud everything is; whether it was stopped."""
    many = len(loudness.waiting(vault)) if ffmpeg.tool() else 0
    if not many:
        return False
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
    return report.stopped


def open_or_make(root: Path, purpose: str, in_place: bool = False) -> Vault:
    if Vault.exists(root):
        return Vault.open(root)
    Vault.check_free(root, in_place)
    print(f"Making a new vault for {purposes.known(purpose).title.lower()} in {root}.")
    return Vault.create(root, purpose, in_place=in_place)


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
    page = pages.page(vault.root)
    if page:
        print(f"The page: {page}")
    around = library.library_of(vault.root)
    above = around and pages.page(around)
    if above:
        print(f"All vaults together: {above}")


@contextmanager
def progress() -> Iterator[tuple[Progress, Cancelled]]:
    """Say how far the work is and how long the rest takes, on a screen; and let Ctrl-C stop it once the files begun are finished."""
    shown = sys.stderr.isatty()
    asked = False
    since: dict[str, float] = {}

    def tell(what: str, total: int, done: int, name: str) -> None:
        if shown:
            took = time.monotonic() - since.setdefault(what, time.monotonic())
            print(
                f"\r\033[K{what.capitalize()}: {done:,} of {total:,}{telling.left(took, done, total)}",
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
