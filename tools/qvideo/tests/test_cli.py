"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from video_family import Family

import qvideo
from qvideo import cli, scan
from qvideo.vault import Vault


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


def test_several_vaults_at_once_and_a_stop_ends_them_all(
    tmp_path: Path, own_family: Family, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:  # fmt: skip
    for name, folder in (("One", own_family.home / "tapes"), ("Two", own_family.home / "phone")):
        assert cli.main(["import", str(folder), "--to", str(tmp_path / "all" / name), "--purpose", "home"]) == 0  # fmt: skip
    capsys.readouterr()
    assert cli.main(["scan", str(tmp_path / "all")]) == 0
    said = capsys.readouterr().out
    assert said.index("\nOne\n") < said.index("\nTwo\n") and said.count("Nothing has changed.") == 2
    real = scan.scan
    monkeypatch.setattr(scan, "scan", lambda *given, **more: real(*given, **{**more, "cancelled": lambda: True}))  # fmt: skip
    for name in ("One", "Two"):
        for path in (tmp_path / "all" / name).rglob("*.*"):
            os.utime(path)
    assert cli.main(["scan", str(tmp_path / "all")]) == 130
    assert "\nTwo\n" not in capsys.readouterr().out


def test_without_a_command_and_nobody_there_it_says_how_to_use_it(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert cli.main([]) == 2 and "usage: qvideo" in capsys.readouterr().err


def test_nobody_to_choose_where_nothing_is_looked_up(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    Vault.create(tmp_path / "v", "entertainment", look_up=False).close()
    assert cli.main(["lookup", str(tmp_path / "v"), "--check"]) == 0
    assert capsys.readouterr().out == "There is nobody to choose here.\n"
