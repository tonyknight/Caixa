"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from audio_family import Family

import qaudio
from qaudio import cli, telling


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"qaudio {qaudio.__version__}"


def test_help_says_what_it_is_for(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--help"])
    assert stop.value.code == 0
    assert "vaults" in capsys.readouterr().out


def test_it_runs_as_a_module_and_needs_nothing_of_caixa() -> None:
    program = (
        "import sys, runpy\n"
        "for one in ('caixa', 'chattr', 'qfoto', 'mutagen'):\n"
        "    sys.modules[one] = None\n"
        "sys.argv = ['qaudio', '--version']\n"
        "runpy.run_module('qaudio', run_name='__main__')\n"
    )
    done = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("qaudio ")


def run(*given: str | Path) -> int:
    return cli.main([str(one) for one in given])


def test_an_import_by_command(
    tmp_path: Path, own_family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    vault = tmp_path / "Radio"
    assert run("import", own_family.radio, "--to", vault, "--purpose", "spoken", "--dry-run") == 0
    said = capsys.readouterr().out
    assert (
        "The Harbour Watch/1942/1942-06-17 The Last Boat.mp3" in said
        and "Nothing was written." in said
        and not vault.exists()
    )
    assert run("import", own_family.radio, "--to", vault, "--purpose", "spoken") == 0
    said = capsys.readouterr().out
    assert (
        "Making a new vault for spoken word" in said
        and "9 episodes came in." in said
        and "index.html" in said
    )
    assert run("import", own_family.radio, "--to", vault) == 0
    assert "Nothing new came in." in capsys.readouterr().out
    (vault / "The Harbour Watch/1944/1944 Salvage.mp3").rename(vault / "here.mp3")
    assert run("scan", vault) == 0 and "1 episode moved or renamed." in capsys.readouterr().out


def test_moving_is_asked_about(
    tmp_path: Path, own_family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    file = own_family.radio / "Kettle/1.mp3"
    assert run("import", file, "--to", tmp_path / "v", "--move") == 2
    assert "--yes" in capsys.readouterr().err and file.exists()
    assert run("import", file, "--to", tmp_path / "v", "--move", "--yes") == 0 and not file.exists()


def test_a_folder_where_it_lies_by_command(
    own_family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("import", "--in-place", own_family.radio, "--purpose", "spoken") == 0
    assert "9 episodes new." in capsys.readouterr().out
    assert run("import", "--in-place", own_family.radio, "--move") == 2


def test_all_the_vaults_of_a_folder_at_once(
    tmp_path: Path, own_family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("import", own_family.radio, "--to", tmp_path / "Radio", "--purpose", "spoken") == 0
    assert run("import", own_family.music / "Night Ferry", "--to", tmp_path / "Music") == 0
    (tmp_path / "Radio/The Harbour Watch/1944/1944 Salvage.mp3").unlink()
    capsys.readouterr()
    assert run("scan", tmp_path) == 0
    said = capsys.readouterr().out
    assert said.index("Music\nNothing has changed.") < said.index("Radio\n1 episode missing.")


def test_how_long_the_rest_takes() -> None:
    assert telling.left(2, 50, 100) == "" and telling.left(9, 0, 100) == ""  # not to be judged yet
    assert telling.left(9, 100, 100) == ""
    assert telling.left(10, 50, 100) == ", less than a minute left"
    assert telling.left(60, 50, 100) == ", about 1 minute left"
    assert telling.left(60, 10, 100) == ", about 9 minutes left"
    assert telling.left(60, 1, 181) == ", about 3 hours left"


def test_how_far_it_is_stands_on_a_screen_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with cli.progress() as (tell, _cancelled):
        tell("reading", 100, 10, "a.mp3")
    assert capsys.readouterr().err == ""
    now = iter((0.0, 0.0, 60.0, 0.0))
    monkeypatch.setattr(cli.time, "monotonic", lambda: next(now))
    monkeypatch.setattr(cli.sys.stderr, "isatty", lambda: True)
    with cli.progress() as (tell, _cancelled):
        tell("reading", 100, 10, "a.mp3")
        tell("reading", 100, 20, "b.mp3")
    said = capsys.readouterr().err
    assert "Reading: 10 of 100\r" in said and "Reading: 20 of 100, about 4 minutes left" in said


def test_what_is_wrong_is_said_in_a_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("import", tmp_path / "gone", "--to", tmp_path / "v") == 2
    assert run("scan", tmp_path) == 2
    said = capsys.readouterr().err
    assert "There is no" in said and "Traceback" not in said
    assert cli.main([]) == 2
