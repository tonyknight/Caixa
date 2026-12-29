"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from video_family import Family

import qvideo
from qvideo import cli


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"qvideo {qvideo.__version__}"


def test_help_says_what_it_is_for(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--help"])
    assert stop.value.code == 0
    assert "vaults" in capsys.readouterr().out


def test_it_runs_as_a_module_and_needs_nothing_of_the_others() -> None:
    program = (
        "import sys, runpy\n"
        "for one in ('caixa', 'chattr', 'qfoto', 'qaudio'):\n"
        "    sys.modules[one] = None\n"
        "sys.argv = ['qvideo', '--version']\n"
        "runpy.run_module('qvideo', run_name='__main__')\n"
    )
    done = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("qvideo ")


def test_import(tmp_path: Path, family: Family, capsys: pytest.CaptureFixture[str]) -> None:
    source, vault = family.home / "2004", tmp_path / "Library" / "Home Videos"
    assert cli.main(["import", str(source), "--to", str(vault)]) == 2
    assert "--purpose entertainment, or --purpose home" in capsys.readouterr().err
    given = ["import", str(source), "--to", str(vault), "--purpose", "home"]
    assert cli.main([*given, "--dry-run"]) == 0
    said = capsys.readouterr().out
    assert "4 videos would come in." in said and "Nothing was written." in said
    assert not vault.exists()
    assert cli.main(given) == 0
    said = capsys.readouterr().out
    assert "Making a new vault for home videos" in said and "4 videos came in." in said
    assert f"The page: {vault / 'index.html'}" in said and "4 videos, " in said
    assert cli.main([*given, "--move"]) == 2  # nobody is there to be asked
    assert "Add --yes" in capsys.readouterr().err
    assert cli.main([*given]) == 0 and "Nothing new came in." in capsys.readouterr().out


def test_in_place_and_scan(tmp_path: Path, own_family: Family, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    folder = own_family.home / "2004"
    assert cli.main(["import", str(folder), "--in-place", "--purpose", "home", "--move"]) == 2
    assert "--move" in capsys.readouterr().err
    assert cli.main(["import", str(folder), "--in-place", "--purpose", "home"]) == 0
    assert "4 videos new." in capsys.readouterr().out
    assert cli.main(["scan", str(folder)]) == 0
    assert "Nothing has changed." in capsys.readouterr().out
    assert cli.main(["scan", str(tmp_path / "nothing")]) == 2
