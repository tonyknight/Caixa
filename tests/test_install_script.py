"""tools/install.sh: which Python it chooses, and what it says when none will do.

It is tried on made-up computers, where only a few programs exist and none of them does anything."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "tools" / "install.sh"
pytestmark = pytest.mark.skipif(os.name == "nt", reason="a shell script")


def program(path: Path, does: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{does}\n")
    path.chmod(0o755)


def tried(
    tmp_path: Path,
    system: str,
    pythons: dict[str, str],
    *there: str,
    options: tuple[str, ...] = (),
    venv: Optional[str] = None,
) -> tuple[int, str]:
    """What the installer would do on a computer with only these programs, and with an environment
    of this Python's, if one is given."""
    programs, home = tmp_path / "bin", tmp_path / "Caixa"
    (home / "tools").mkdir(parents=True)
    shutil.copy(SCRIPT, home / "tools")
    programs.mkdir()
    for name in ("bash", "dirname", "cat", "id", "tr"):
        (programs / name).symlink_to(shutil.which(name) or name)
    for name, version in pythons.items():
        program(programs / name, f"echo {version}")
    for name in there:
        program(programs / name, "true")
    program(programs / "uname", f"echo {system}")
    if venv is not None:
        program(home / ".venv" / "bin" / "python", f"echo {venv}")
    ran = subprocess.run(
        [programs / "bash", home / "tools" / "install.sh", "--dry-run", *options],
        env={"PATH": str(programs)},
        capture_output=True,
        text=True,
    )
    return ran.returncode, ran.stdout + ran.stderr


def test_a_mac_with_only_a_python_that_is_too_new(tmp_path: Path) -> None:
    code, said = tried(tmp_path, "Darwin", {"python3": "3.15"}, "brew")
    assert code == 0, said
    assert "brew install exiftool ffmpeg ocrmypdf python@3.14" in said
    assert "$ python3.14 -m venv" in said


def test_a_python_that_will_do_is_used_and_no_other_installed(tmp_path: Path) -> None:
    pythons = {"python3": "3.15", "python3.12": "3.12", "python3.13": "3.13"}
    code, said = tried(tmp_path, "Darwin", pythons, "brew")
    assert code == 0 and "$ python3.13 -m venv" in said and "python@" not in said


def test_the_usual_python_comes_first(tmp_path: Path) -> None:
    pythons = {"python3": "3.12", "python3.14": "3.14"}
    code, said = tried(tmp_path, "Linux", pythons, "apt-get", "sudo")
    assert code == 0 and "$ python3 -m venv" in said


@pytest.mark.parametrize("version", ["3.9", "3.15"])
@pytest.mark.parametrize(
    "system, there, options",
    [
        ("Darwin", (), ()),
        ("Darwin", ("brew",), ("--no-system",)),
        ("Linux", ("apt-get", "sudo"), ()),
    ],
)
def test_without_a_python_that_will_do_it_says_so_first(
    tmp_path: Path, version: str, system: str, there: tuple[str, ...], options: tuple[str, ...]
) -> None:
    code, said = tried(tmp_path, system, {"python3": version}, *there, options=options)
    assert code == 1 and "3.10 to 3.14" in said and version in said
    assert "$ " not in said, "nothing is installed before that is known"


def test_a_python_that_does_not_run(tmp_path: Path) -> None:
    """A Mac without Apple's command-line tools has a `python3` that only offers to install them."""
    stand_in = {"python3": ">/dev/null; exit 1"}
    code, said = tried(tmp_path / "a", "Darwin", stand_in)
    assert code == 1 and "3.10 to 3.14; python3 does not run" in said
    code, said = tried(tmp_path / "b", "Darwin", stand_in, options=("--python", "python3"))
    assert code == 1 and "python3 does not run" in said
    code, said = tried(tmp_path / "c", "Darwin", stand_in, "brew")
    assert code == 0 and "python@3.14" in said


def test_a_python_that_is_asked_for_has_to_do(tmp_path: Path) -> None:
    pythons = {"python3": "3.13", "python3.15": "3.15", "python3.12": "3.12"}
    code, said = tried(
        tmp_path / "a", "Darwin", pythons, "brew", options=("--python", "python3.15")
    )
    assert code == 1 and "python3.15" in said and "3.10 to 3.14" in said and "$ " not in said
    code, said = tried(
        tmp_path / "b", "Darwin", pythons, "brew", options=("--python", "python3.12")
    )
    assert code == 0 and "$ python3.12 -m venv" in said
    code, said = tried(
        tmp_path / "c", "Darwin", pythons, "brew", options=("--python", "python3.11")
    )
    assert code == 1 and "python3.11 was not found" in said


def test_an_environment_made_with_a_newer_python(tmp_path: Path) -> None:
    """It is left alone: the person is told how to remove it."""
    code, said = tried(tmp_path, "Darwin", {"python3": "3.15"}, "brew", venv="3.15")
    environment = tmp_path / "Caixa" / ".venv"
    assert code == 1 and "3.15" in said and f'rm -rf "{environment}"' in said
    assert "$ " not in said and environment.is_dir()


def test_an_environment_that_will_do_is_kept(tmp_path: Path) -> None:
    code, said = tried(tmp_path, "Darwin", {"python3": "3.15"}, "brew", venv="3.14")
    assert code == 0 and "Using the virtual environment" in said
    assert "python@" not in said and "-m venv" not in said


def test_caixa_and_qfoto_stop_at_the_same_python() -> None:
    """qfoto is what sets the limit, and Caixa installs it."""
    newest = [
        re.search(r"^NEWEST=(\d+)", script.read_text(encoding="utf-8"), re.M)
        for script in (SCRIPT, ROOT / "tools" / "qfoto" / "tools" / "install.sh")
    ]
    assert newest[0] and newest[1] and newest[0][1] == newest[1][1]
    assert f"Python 3.10 to 3.{newest[0][1]}" in (ROOT / "README.md").read_text(encoding="utf-8")
