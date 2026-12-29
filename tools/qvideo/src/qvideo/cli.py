"""The command `qvideo`."""

from __future__ import annotations

import argparse
import signal
import sys
import time
import webbrowser
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Callable, Iterator, Sequence

from qvideo import (
    __version__,
    alike,
    answers,
    describe,
    importer,
    library,
    lookup,
    loudness,
    metadata,
    pages,
    purposes,
    running,
    scan,
    serve,
    stills,
    tags,
    telling,
)
from qvideo.errors import QvideoError
from qvideo.files import size_in_words
from qvideo.parallel import usual
from qvideo.reading import Cancelled, Progress
from qvideo.rebuild import rebuild
from qvideo.vault import FOLDER, Vault

STOPPED = 130  # what a command gives back that was ended with Ctrl-C

Then = Callable[[Vault], None]  # what comes before all that takes long and nobody has to wait for

ABOUT = "Keep music videos and home videos in vaults: ordinary folders with pages to find and watch them. Without a command, it asks what to do."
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
    where = taking.add_mutually_exclusive_group(required=True)
    where.add_argument("--to", type=Path, metavar="FOLDER", help="the vault")
    where.add_argument(
        "--in-place",
        action="store_true",
        help="use the folder where it lies: nothing in it is moved, renamed or changed",
    )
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

    looking = commands.add_parser(
        "scan",
        help="find what was changed, moved or added by hand",
        description="Bring a vault in step with its files: new names, moved files, new and missing ones.",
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

    finding = commands.add_parser(
        "lookup",
        help="look up the artists of a vault for entertainment",
        description="Ask MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about the artists who are new, as an import and a scan do"
        " by themselves, and go on where that was stopped. Only names, titles and numbers are sent. Nothing is ever asked about home"
        " videos.",
    )
    finding.add_argument("vault", type=Path, help="the vault")
    which = finding.add_mutually_exclusive_group()
    which.add_argument(
        "--check",
        action="store_true",
        help="choose which names are one and who is meant, where only you can say",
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

    asking = commands.add_parser(
        "tags",
        help="say who or what the tags of home videos are",
        description="Go through the tags of which nobody has said yet whether they are a person or something else. Each is asked about"
        " once. The answers are in .qvideo/tags.yaml, which can be written by hand as well.",
    )
    asking.add_argument("vault", type=Path, help="the vault")
    asking.set_defaults(run=_tags)

    serving = commands.add_parser(
        "serve",
        help="the page, with everything one does in it kept in the vault",
        description="Serve the page to a browser on this computer, and to no other. There, playlists and stars are kept in the vault, what"
        " was watched is written down, questions about tags are answered, and a video that no browser plays opens in this computer's own"
        " player; everything else is as when index.html is opened from its folder.",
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
        help="end the service that runs, from any window; with a folder, only that folder's",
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


def main(given: Sequence[str] | None = None) -> int:
    """Run the command; the number it returns is the exit status."""
    asked = parser()
    chosen = asked.parse_args(given)
    try:
        if chosen.command is None:
            if not sys.stdin.isatty():  # nobody is there to be asked
                asked.print_help(sys.stderr)
                return 2
            from qvideo import interview

            return interview.run()
        status: int = chosen.run(chosen)
        return status
    except QvideoError as error:
        print(f"qvideo: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return STOPPED


def _import(chosen: argparse.Namespace) -> int:
    source = chosen.source.expanduser()
    if not source.exists():
        raise QvideoError(f"There is no {source}.")
    if chosen.in_place:
        return _in_place(source, chosen)
    root = chosen.to.expanduser()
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
        return taken_in(vault, source, moves, chosen.workers)


def taken_in(vault: Vault, source: Path, move: bool, workers: int | None = None, then: Then | None = None) -> int:  # fmt: skip
    """Take a folder in, and say what came; the exit status."""
    with progress() as (tell, cancelled):
        result = importer.take_in(
            vault, source, move=move, workers=workers, progress=tell, cancelled=cancelled,
            before=lambda result: _say(telling.coming(result, vault.purpose)),
        )  # fmt: skip
    print(telling.imported(result, vault.purpose))
    _where(vault)
    _say("\n".join(telling.unanswered(vault)))
    if then and not result.stopped:
        then(vault)
    stopped = result.stopped or _afterwards(vault, workers, "import")
    return 1 if stopped or result.of("failed") else 0


def _in_place(root: Path, chosen: argparse.Namespace) -> int:
    if chosen.move is not None or chosen.dry_run:
        raise QvideoError(
            "With --in-place nothing is moved or copied, so --move, --copy and --dry-run mean nothing."
        )
    if not root.is_dir():
        raise QvideoError(f"{root} is no folder.")
    with open_or_make(root, chosen.purpose, in_place=True) as vault:
        return scanned(vault, chosen.workers)


def _scan(chosen: argparse.Namespace) -> int:
    roots, worst = each(chosen.vault.expanduser()), 0
    for root in roots:
        with Vault.open(root) as vault:
            if len(roots) > 1:
                print(f"\n{vault.name}")
            worst = max(worst, scanned(vault, chosen.workers))
        if worst == STOPPED:
            break
    return worst


def each(folder: Path) -> list[Path]:
    """The vault that is meant, or all that are in the folder."""
    if Vault.exists(folder) or not folder.is_dir():
        return [folder]
    return library.vaults(folder) or [folder]


def scanned(vault: Vault, workers: int | None = None, then: Then | None = None) -> int:
    """Bring a vault in step with its files, and say what was found; the exit status."""
    with progress() as (tell, cancelled):
        report = scan.scan(vault, workers=workers, progress=tell, cancelled=cancelled)
    print(telling.scanned(report, vault.purpose))
    _where(vault)
    _say("\n".join(telling.unanswered(vault)))
    if then and not report.stopped:
        then(vault)
    stopped = report.stopped or _afterwards(vault, workers, "scan")
    return STOPPED if stopped else 1 if report.failed else 0


def _rebuild(chosen: argparse.Namespace) -> int:
    root = chosen.vault.expanduser()
    with progress() as (tell, cancelled):
        report = rebuild(root, workers=chosen.workers, progress=tell, cancelled=cancelled)
    with Vault.open(root) as vault:
        print(telling.rebuilt(report, vault.purpose))
        stopped = report.stopped or _afterwards(vault, chosen.workers, "scan")
    return 1 if stopped or report.failed else 0


def _lookup(chosen: argparse.Namespace) -> int:
    with Vault.open(chosen.vault.expanduser()) as vault:
        if "artist" not in vault.purpose.look_up:
            raise QvideoError(f"{vault.root} is a vault for {vault.purpose.title.lower()}: nothing is ever looked up there.")  # fmt: skip
        if chosen.missing:
            print(telling.missing(lookup.missing(vault), vault))
            return 0
        paired = chosen.check and _pairs(vault, chosen.workers)
        if not vault.config.look_up:
            if chosen.check:
                if paired is None:
                    print("There is nobody to choose here.")
                return 0
            raise QvideoError(f"Looking up is turned off for this vault: `look_up: off` in {vault.folder / 'vault.yaml'}.")  # fmt: skip
        if chosen.check and not _check(vault, chosen.workers, bool(paired)):
            return 0
        looking = lookup.LookingUp(vault, again=chosen.again)
        if not looking:
            print("Everyone here is looked up.")
            return 0
        _announce(looking)
        return 1 if _look_up(looking) else 0


def _pairs(vault: Vault, workers: int | None) -> bool | None:
    """Go through the names that are perhaps one; whether anything was answered, and None when there are none."""
    pairs = alike.probable(vault)
    if not pairs:
        return None
    if not sys.stdin.isatty():
        print("These are perhaps one:")
        for pair in pairs:
            print(f"  {pair.one}  ({pair.uses[0]:,})    {pair.other}  ({pair.uses[1]:,})")
        return False
    path = vault.folder / answers.FILE
    said, changed = answers.read(path), False
    print("Are these one? y: yes, shown as the first; 2: yes, shown as the second; n: no; Enter: later; q: enough.")  # fmt: skip
    for number, pair in enumerate(pairs, start=1):
        begins = f"{number} of {len(pairs)}:"
        print(f"\n{begins}  1  {pair.one}  ({pair.uses[0]:,})\n{' ' * len(begins)}  2  {pair.other}  ({pair.uses[1]:,})")  # fmt: skip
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
        changed = True
    if changed:
        scan.heed(vault, workers=workers)
        print("\nThe answers are in", path)
    return changed


def _check(vault: Vault, workers: int | None, answered: bool = False) -> bool:
    """Go through those of whom only the owner can say who they are; whether anything was answered, also before."""
    waiting = lookup.to_check(vault)
    if not waiting:
        if not answered:
            print("There is nobody to choose here.")
        return answered
    if not sys.stdin.isatty():
        for one, said in waiting:
            print(telling.candidates(one, said))
        return answered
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
    if changed:
        scan.heed(vault, workers=workers)
        print("\nThe answers are in", path)
    return changed or answered


def _where(vault: Vault) -> None:
    """Where the page is, and that of all vaults beside it."""
    if page := pages.page(vault.root):
        print(f"The page: {page}")
    if (around := library.library_of(vault.root)) and (above := pages.page(around)):
        print(f"All vaults together: {above}")


def _serve(chosen: argparse.Namespace) -> int:
    folder: Path | None = chosen.folder and chosen.folder.expanduser()
    if chosen.stop:
        return _stop(folder)
    if folder is None:
        raise QvideoError("Which folder? Say it like this: qvideo serve <folder>")
    with (
        serve.Server(folder, chosen.port, chosen.read_only) as server,
        running.noted(server, folder),
    ):
        for trouble in server.troubles:
            print(f"Left out: {trouble}", file=sys.stderr)
        print(f"The page is at {server.address}", flush=True)
        print("Only this computer can open it. To stop it, press Ctrl-C here, or run anywhere: qvideo serve --stop", flush=True)  # fmt: skip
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
        print(f"There is one at {address} that cannot be stopped from here: it was started by an earlier qvideo, or by someone else"
              " on this computer. Press Ctrl-C in the window where it runs.")  # fmt: skip
    else:
        print("Nothing is being served.")
    return 0


def _tags(chosen: argparse.Namespace) -> int:
    """Go through the tags of which only the owner can say what they are."""
    with Vault.open(chosen.vault.expanduser()) as vault:
        if vault.purpose.centre != "day":
            raise QvideoError(f"{vault.root} is a vault for {vault.purpose.title.lower()}: its videos have no tags.")  # fmt: skip
        ask_tags(vault)
    return 0


def ask_tags(vault: Vault) -> None:
    waiting = tags.waiting(vault.database)
    if not waiting:
        print("Every tag here has its answer.")
        return
    if not sys.stdin.isatty():
        print("\n".join(telling.question(*one) for one in waiting))
        return
    path = vault.folder / tags.FILE
    said, changed = tags.read_answers(path), False
    print("Who or what is it? p: a person; s: a subject, such as a place or an event; n: no tag, only a remark;"
          " the name of another: the same as that one; Enter: later; q: enough.")  # fmt: skip
    for number, one in enumerate(waiting, start=1):
        print(f"\n{number} of {len(waiting)}:  {telling.question(*one)}")
        answer = _answer(vault, said, one[0])
        if answer is None:
            break
        if answer:
            tags.write(path, said)
            changed = True
    if changed:
        scan.heed(vault)
        print("\nThe answers are in", path)


def _answer(vault: Vault, said: tags.Answers, tag: str) -> bool | None:
    """Ask about one; whether something was said, and None for enough."""
    while True:
        answer = input("[p/s/n/a name/Enter/q] ").strip()
        if answer.lower() in ("", "q"):
            return None if answer else False
        if part := {"p": "people", "s": "subjects", "n": "none"}.get(answer.lower()):
            said.say(tag, part)
            return True
        there = tags.called(vault.database, answer)
        if there and metadata.key(there[0]) != metadata.key(tag):
            what = there[1]
            while what not in ("person", "subject"):  # (nobody has said it of that one either)
                what = {"p": "person", "s": "subject"}.get(input(f"And {there[0]}? [p/s] ").strip().lower())  # fmt: skip
            said.say_same(tag, there[0], "people" if what == "person" else "subjects")
            return True
        print(f"Nobody and nothing here is called {answer}.")


def _announce(looking: lookup.LookingUp) -> None:
    vault, many = looking.vault, len(looking.tasks)
    if not lookup.found.folder(vault).exists():
        artists = telling.count(many, vault.purpose.words["centre"])
        print(f"Now asking MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about {artists}. Only names, titles and numbers are"
              f" sent. To turn it off: `look_up: off` in {vault.folder / 'vault.yaml'}")  # fmt: skip
    if many > MANY:
        took = telling.count(max(1, looking.seconds // 60), ("minute", "minutes"))
        print(f"This takes about {took} or more, as the sources allow few questions a second. What is found comes onto the page"
              " meanwhile: load it again to see it. You can watch, or stop this with Ctrl-C: the next import or scan goes on.",
              flush=True)  # fmt: skip


def _look_up(looking: lookup.LookingUp) -> bool:
    """Wait for it; whether it was stopped."""
    with progress() as (tell, cancelled):
        report = looking.finish(
            progress=tell, cancelled=cancelled, meanwhile=lambda: _bring(looking)
        )
    written = describe.written(looking.vault)
    written.written += looking.written
    print("\n".join([telling.looked_up(report, looking.vault), *telling.described(written)]))
    return report.stopped


def _bring(looking: lookup.LookingUp) -> None:
    """Put what was found so far into the vault, and on its page."""
    looking.written += describe.written(looking.vault).written


def _purpose(root: Path, asked: str | None) -> purposes.Purpose:
    """What the vault is for, or is to be for."""
    if Vault.exists(root):
        return purposes.read(root / FOLDER / purposes.FILE)
    if asked is None:
        raise QvideoError(
            f"{root} would be a new vault. Say what it is for: --purpose entertainment, or --purpose home."
        )
    return purposes.known(asked)


def open_or_make(root: Path, purpose: str | None, in_place: bool = False) -> Vault:
    said = _purpose(root, purpose)
    if Vault.exists(root):
        return Vault.open(root)
    Vault.check_free(root, in_place)
    print(f"Making a new vault for {said.title.lower()} in {root}.")
    return Vault.create(root, said.purpose, in_place=in_place)


def _afterwards(vault: Vault, workers: int | None, next_time: str) -> bool:
    """What takes long, and nobody has to wait for: the pictures, how loud everything is, and beside them who the artists are.
    Whether it was stopped."""
    looking = lookup.LookingUp(vault)
    if looking:
        _announce(looking)
        looking.begin()
    stopped = _worked(vault, workers, next_time, looking)
    if stopped:
        looking.stop()
    return (_look_up(looking) if looking else False) or stopped


def _worked(vault: Vault, workers: int | None, next_time: str, looking: lookup.LookingUp) -> bool:
    """Make the pictures, and hear how loud everything is; whether it was stopped."""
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
                f"{report.done:,} of {wanted:,} are done. The next {next_time} goes on with the rest."
            )
            return True
        if looking:
            looking.show(lambda: _bring(looking))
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
