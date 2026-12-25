"""Long jobs: workers that are processes of their own, and stopping them (D23)."""

from __future__ import annotations

import os
import select
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from photo_family import Family

from qfoto import faces, intake, parallel, scan, thumbnails
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.library import Library
from qfoto.parallel import Gone, Workers

# --- what the workers are given to do ---


def who(number: int, tool: Exiftool) -> tuple[int, int]:
    time.sleep(0.01)
    return number, os.getpid()


def fail(what: str, tool: Exiftool) -> None:
    if what == "end":
        os._exit(9)
    raise {"known": QfotoError("said so"), "disk": OSError(28, "No room"), "odd": Odd("x", 1)}[what]


class Odd(Exception):
    def __init__(self, one: str, two: int) -> None:
        super().__init__(one)  # (so it cannot be made again from what it holds)


def patient(folder: Path, number: int, tool: Exiftool) -> int:
    """The first waits until many others are done."""
    if number:
        (folder / str(number)).touch()
    until = time.monotonic() + 20
    while not number and len(os.listdir(folder)) < 14 and time.monotonic() < until:
        time.sleep(0.01)
    return len(os.listdir(folder)) if number == 0 else 0


# --- the workers ---


def test_in_a_long_job_each_worker_is_a_process_of_its_own() -> None:
    with Workers(3) as pool:
        pool.expect(100)
        done = list(pool.in_order(lambda number: pool.do(who, number), range(100)))
    assert [number for number, _ in done] == list(range(100))
    processes = {process for _, process in done}
    assert len(processes) == 3 and os.getpid() not in processes


def test_a_short_job_does_not_wait_for_processes_to_start() -> None:
    with Workers(3) as pool:
        pool.expect(5)
        assert {pool.do(who, n)[1] for n in range(5)} == {os.getpid()}


def test_what_goes_wrong_in_a_process_is_said_here() -> None:
    with Workers(1) as pool:
        pool.expect(100)
        with pytest.raises(QfotoError, match="said so"):
            pool.do(fail, "known")
        with pytest.raises(OSError) as full:
            pool.do(fail, "disk")
        assert full.value.errno == 28
        with pytest.raises(RuntimeError, match="Odd"):
            pool.do(fail, "odd")
        with pytest.raises(Gone):
            pool.do(fail, "end")
        assert pool.do(who, 7)[0] == 7  # another has taken its place


def test_where_no_process_can_be_started_the_work_is_done_here(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for python in ("/no/such/python3", "/Applications/Some Program", ""):
        monkeypatch.setattr(sys, "executable", python)
        with Workers(2) as pool:
            pool.expect(100)
            assert pool.do(who, 1) == (1, os.getpid())


def test_one_slow_item_does_not_leave_the_others_waiting(tmp_path: Path) -> None:
    with Workers(2) as pool:
        first = next(pool.in_order(lambda n: pool.do(patient, tmp_path, n), range(100)))
    assert first >= 14


def test_stopping_keeps_what_was_begun_in_order() -> None:
    asked: list[bool] = []
    begun: list[int] = []

    def work(number: int) -> int:
        begun.append(number)
        time.sleep(0.02)
        return number

    done = []
    with Workers(3) as pool:
        for one in pool.in_order(work, range(1000), lambda: bool(asked)):
            done.append(one)
            if one == 5:
                asked.append(True)
    assert done == sorted(begun) == list(range(len(done))) and 6 <= len(done) <= 12


# --- what they do ---


def everything(root: Path) -> tuple[Any, ...]:
    """What a library holds, but for the moments things were done."""
    with Library.open(root, read_only=True) as library:
        ask = library.database.execute
        return (
            *ask("SELECT photo_id, file_path, original_sha256 FROM cx_photo ORDER BY photo_id"),
            *ask("SELECT photo_id, metadata_status, thumbnail_error FROM cx_photo_status"),
            *ask("SELECT file_path, file_sha256 FROM cx_sidecar ORDER BY file_path"),
            *ask("SELECT * FROM cx_face_region ORDER BY 1, 2, 3"),
            *((p.name, p.read_bytes()) for p in sorted((root / ".qfoto/thumbs").rglob("*.jpg"))),
            *(p.name for p in sorted((root / ".qfoto/faces").rglob("*.jpg"))),
        )


def test_processes_and_threads_make_the_same_library(
    family: Family, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, outcomes = [], []
    for few in (10_000, 0):
        monkeypatch.setattr(parallel, "FEW", few)
        root = tmp_path / str(few)
        with Library.create(root, time_zone="UTC") as library:
            result = intake.take_in(library, family.folder, workers=3)
        outcomes.append([(o.source, o.outcome, o.reason, o.destination) for o in result.outcomes])
        shutil.rmtree(root / ".qfoto/thumbs")
        shutil.rmtree(root / ".qfoto/faces", ignore_errors=True)
        for path in sorted(root.rglob("*.jpg"))[:3]:
            os.utime(path, (1, 1))
        with Library.open(root) as library:
            scan.scan(library, workers=3)
        made.append(everything(root))
    assert outcomes[0] == outcomes[1]
    assert made[0] == made[1]


def test_a_photo_that_ends_a_process_fails_and_the_others_come_in(
    family: Family, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "in"
    shutil.copytree(family["Same name"], source)
    monkeypatch.setattr(parallel, "FEW", 0)
    real = Workers.do

    def do(self: Workers, work: Any, *given: Any) -> Any:
        if work is intake._make_ready and any("2" in one.photo.path.parts for one in given[0]):
            return real(self, fail, "end")
        return real(self, work, *given)

    monkeypatch.setattr(Workers, "do", do)
    with Library.create(tmp_path / "library", time_zone="UTC") as library:
        result = intake.take_in(library, source, workers=2)
    assert {one.source.parent.name for one in result.of("failed")} == {"2"}
    assert result.of("transferred")


@pytest.mark.parametrize("work", [thumbnails.refresh, faces.refresh])
def test_they_say_how_much_there_is(
    family: Family, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, work: Any
) -> None:
    said: list[int] = []
    real = Workers.expect
    monkeypatch.setattr(Workers, "expect", lambda self, n: (said.append(n), real(self, n)))
    with Library.create(tmp_path / "library", time_zone="UTC") as library:
        intake.take_in(library, family.folder, workers=2)
        shutil.rmtree(library.thumbnails)
        shutil.rmtree(library.faces)
        said.clear()
        work(library, workers=2)
    assert said and said[0] > 0


# --- Ctrl-C ---


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such terminal")
def test_ctrl_c_stops_soon_and_keeps_what_was_ready(family: Family, tmp_path: Path) -> None:
    import pty

    source, root = tmp_path / "in", tmp_path / "library"
    source.mkdir()
    photo = family["Same name/1/x.jpg"].read_bytes()
    for number in range(3000):
        (source / f"{number:04}.jpg").write_bytes(photo + str(number).encode())
    words = [sys.executable, "-m", "qfoto", "import", str(source), "--to", str(root)]
    process, screen = pty.fork()
    if process == 0:
        os.execv(sys.executable, words)
    said, pressed = b"", 0.0
    while True:
        if select.select([screen], [], [], 0.1)[0]:
            try:
                more = os.read(screen, 9999)
            except OSError:
                break
            if not more:
                break
            said += more
        if not pressed and b" of 3,000" in said:
            pressed = time.monotonic()
            os.write(screen, b"\x03")
    took = time.monotonic() - pressed
    assert os.waitstatus_to_exitcode(os.waitpid(process, 0)[1]) == 1
    text = said.decode()
    assert "Stopping" in text and "Run the same import again" in text and "failed" not in text
    assert took < 8  # (exiftool heard Ctrl-C too, and then five seconds were waited for each)
    with Library.open(root, read_only=True) as library:
        [(many,)] = library.database.execute("SELECT count(*) FROM cx_photo")
        assert 0 < many < 3000
