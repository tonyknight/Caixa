"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import subprocess
import sys

import pytest

import qfoto
from qfoto import cli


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
