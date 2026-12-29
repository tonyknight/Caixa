"""The command by itself: its version and help, and what it does not need."""

from __future__ import annotations

import subprocess
import sys

import pytest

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
