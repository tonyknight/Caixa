"""exiftool, kept running."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import needs
from photo_family import Family

from qfoto import exiftool
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool


def test_when_it_is_missing_it_says_how_to_install_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(exiftool, "PLACES", ())
    with pytest.raises(QfotoError, match="(?s)needs exiftool.*nstall"):
        exiftool.find()


def test_many_files_and_many_requests_from_one_exiftool(family: Family) -> None:
    paths = [family["Camera/IMG_0001.JPG"], family["Broken/nothing.jpg"], family["Scans/scan.tif"]]
    with Exiftool() as tool:
        for _ in range(3):
            photo, empty, scan = tool.read(paths)
            assert photo["ExifIFD:DateTimeOriginal"] == "2023:07:04 18:30:05"
            assert "Error" in empty and "Error" not in photo
            assert scan["XMP-photoshop:DateCreated"] == "1975"
        assert tool.read([]) == []
        assert "Error" in tool.read([family.folder / "not there.jpg"])[0]


@needs("exiftool")
@pytest.mark.skipif(os.name == "nt", reason="Windows has no such names")
def test_names_that_are_hard_to_say(tmp_path: Path, family: Family) -> None:
    names = ["two\nlines \\n.jpg", "-overwrite.jpg", "#[CSTR]x.jpg", " São “1”.jpg"]
    paths = [tmp_path / name for name in names]
    for path in paths:
        path.write_bytes(family["Camera/IMG_0001.JPG"].read_bytes())
    with Exiftool() as tool:
        assert [one.get("IFD0:Make") for one in tool.read(paths)] == ["Canon"] * 4


def test_an_answer_that_cannot_be_understood_is_asked_for_one_by_one(
    family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask = Exiftool.run
    asked = []

    def spoiled(self: Exiftool, words: list[str]) -> tuple[bytes, str]:
        answer, wrong = ask(self, words)
        asked.append(len(words) - len(exiftool.READ))
        return (answer if asked[-1] == 1 else answer[:-20]), wrong

    monkeypatch.setattr(Exiftool, "run", spoiled)
    with Exiftool() as tool:
        read = tool.read([family["Camera/IMG_0001.JPG"], family["Camera/IMG_0007.JPG"]])
    assert [one["IFD0:Make"] for one in read] == ["Canon", "Apple"] and asked == [2, 1, 1]


def test_one_that_stopped_says_so() -> None:
    with Exiftool() as tool:
        tool.run(["-ver"])
        assert tool._process is not None
        tool._process.kill()
        tool._process.wait()
        with pytest.raises(QfotoError, match="exiftool stopped"):
            tool.read([Path("x.jpg")])


KILLED = """
import os, sys, time
from qfoto.exiftool import Exiftool
tool = Exiftool()
tool.run(["-ver"])
print(tool._process.pid, flush=True)
time.sleep(float(sys.argv[1]))
print(tool.run(["-ver"])[0].decode(), flush=True)
time.sleep(60)
"""


@needs("exiftool")
@pytest.mark.skipif(os.name == "nt", reason="told apart from other programs only on POSIX")
@pytest.mark.parametrize("how", ["SIGKILL", "SIGTERM"])
def test_it_ends_when_qfoto_is_killed(how: str) -> None:
    """And not before: it waits longer than it takes to look, and still answers."""
    with subprocess.Popen(
        [sys.executable, "-c", KILLED, "2.5"], stdout=subprocess.PIPE, text=True
    ) as qfoto:
        assert qfoto.stdout is not None
        exiftool_id = int(qfoto.stdout.readline())
        assert float(qfoto.stdout.readline()) > 12
        qfoto.send_signal(getattr(signal, how))
        qfoto.wait()
    until = time.monotonic() + 5
    try:
        while time.monotonic() < until:
            os.kill(exiftool_id, 0)
            time.sleep(0.05)
        os.kill(exiftool_id, signal.SIGKILL)
        pytest.fail("exiftool goes on")
    except ProcessLookupError:
        pass
