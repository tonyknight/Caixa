"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from photo_family import Family

import qfoto
from qfoto import cli
from qfoto.cli import main
from qfoto.intake import Result


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"qfoto {qfoto.__version__}"


def test_help_says_what_it_is_for(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--help"])
    assert stop.value.code == 0
    assert "Master Folder" in capsys.readouterr().out


def test_with_nothing_to_do_it_shows_the_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 2
    assert "usage: qfoto" in capsys.readouterr().err


def test_it_runs_as_a_module_and_never_needs_caixa_or_chattr() -> None:
    program = (
        "import sys, runpy\n"
        "sys.modules['caixa'] = None; sys.modules['chattr'] = None\n"
        "sys.argv = ['qfoto', '--version']\n"
        "runpy.run_module('qfoto', run_name='__main__')\n"
    )
    ran = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
    assert (ran.returncode, ran.stdout.strip()) == (0, f"qfoto {qfoto.__version__}"), ran.stderr


# --- import ---


def test_import_makes_the_library_and_says_what_happened(
    family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    words = ["import", str(family["Same name"]), "--to", str(root)]
    assert main([*words, "--dry-run"]) == 0
    said = capsys.readouterr().out
    assert "->  Undated/x 5.jpg" in said and "5 files would be copied" in said and not root.exists()
    assert main(words) == 0
    said = capsys.readouterr().out
    assert "Making a new library" in said and "5 files copied" in said
    assert "5 with no date, in Undated" in said and "The log: " in said
    assert said.endswith(f"The gallery: {root / 'index.html'}\n")
    assert len(list(root.glob("Undated/*.jpg"))) == 5
    assert main(words) == 0
    assert "Nothing taken in\n5 files skipped: duplicate" in capsys.readouterr().out


def test_moving_asks_first(
    family: Family,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "in"
    shutil.copytree(family["Same name"], source)
    words = ["import", str(source), "--to", str(tmp_path / "library"), "--move"]
    assert main(words) == 2  # nobody is there to ask
    assert "--yes" in capsys.readouterr().err
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda question: "n")
    assert main(words) == 1
    assert "holds the only copy" in capsys.readouterr().out
    assert len(list(source.rglob("*.jpg"))) == 5
    monkeypatch.setattr("builtins.input", lambda question: "y")
    assert main(words) == 0
    assert "5 files moved" in capsys.readouterr().out and not list(source.rglob("*.jpg"))


def test_an_import_goes_on_in_the_language_of_the_folders(
    family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "library/2019/7 - Juli").mkdir(parents=True)
    assert (
        main(["import", str(family["Camera/IMG_0001.JPG"]), "--to", str(tmp_path / "library")]) == 0
    )
    assert "Januar, Februar" in capsys.readouterr().out
    assert list((tmp_path / "library/2023/7 - Juli").iterdir())


def test_what_cannot_be_done_is_said_without_a_trace(
    family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["import", str(tmp_path / "nowhere"), "--to", str(tmp_path / "library")]) == 2
    assert "There is no" in capsys.readouterr().err and not (tmp_path / "library").exists()


def test_a_failure_shows_in_the_exit_status(
    family: Family,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(source: Path, target: Path) -> None:
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(shutil, "copyfile", failing)
    assert main(["import", str(family["Same name"]), "--to", str(tmp_path / "library")]) == 1
    assert "5 files failed:" in capsys.readouterr().out


def test_what_has_no_picture_is_said_once() -> None:
    result = Result(Path("in"), videos_waiting=3, not_drawn=[("Undated/x.jpg", "it is broken")])
    said = cli.said(result)
    assert said.count("FFmpeg") == 1 and "3 videos have no picture" in said
    assert "1 file has no picture" in said and "Undated/x.jpg: it is broken" in said


def test_scan_and_rebuild(
    tmp_path: Path, family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "photos"
    root.mkdir()
    shutil.copy2(family["Camera/IMG_0001.JPG"], root / "one.jpg")
    assert main(["scan", str(root)]) == 0
    said = capsys.readouterr().out
    assert "Making a new library" in said and "1 file new" in said and "The log: " in said
    assert said.endswith(f"The gallery: {root / 'index.html'}\n")
    assert (root / "index.html").exists() and (root / "one.jpg").exists()
    assert main(["maps", str(root), "--off"]) == 0 and capsys.readouterr()
    assert main(["scan", str(root)]) == 0
    assert capsys.readouterr().out == "Nothing has changed.\n"
    assert main(["rebuild", str(root)]) == 0
    said = capsys.readouterr().out
    assert "1 file read again" in said and "The gallery: " in said
    (root / "nothing.jpg").write_bytes(b"\xff\xd8\xff")
    assert main(["scan", str(root)]) == 0  # nothing says what it is, nor can it be drawn
    assert "1 file has no picture" in capsys.readouterr().out
    assert main(["scan", str(tmp_path / "nowhere")]) == 2
    assert "There is no folder" in capsys.readouterr().err


def test_nothing_is_said_of_what_is_no_photo(
    family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, root = tmp_path / "in", tmp_path / "library"
    shutil.copytree(family["Same name"], source)
    for name in (".DS_Store", "notes.txt", "Thumbs.db"):
        (source / name).write_text("not a photo")
    assert main(["import", str(source), "--to", str(root)]) == 0
    said = capsys.readouterr().out
    assert "5 files copied" in said and "skipped" not in said
    [log] = root.glob(".qfoto/logs/*import.csv")
    assert "notes.txt" in log.read_text("utf-8")
    (source / "drawing.psd").write_text("a picture")
    main(["import", str(source), "--to", str(root)])
    assert "1 file skipped: a photo or video qfoto cannot take in" in capsys.readouterr().out
    (root / "notes.txt").write_text("not a photo")
    assert main(["scan", str(root)]) == 0
    assert capsys.readouterr().out.strip() == "Nothing has changed."
