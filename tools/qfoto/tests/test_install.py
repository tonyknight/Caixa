"""The installer of a checkout: which Python it chooses, and that a trial run changes nothing."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "tools" / "install.sh"
pytestmark = pytest.mark.skipif(os.name == "nt", reason="a shell script")


def tried(tmp_path: Path, system: str, pythons: dict[str, str], *there: str) -> str:
    """What the installer would do on a computer with only these programs."""
    programs, home = tmp_path / "bin", tmp_path / "qfoto"
    programs.mkdir()
    (home / "tools").mkdir(parents=True)
    shutil.copy(SCRIPT, home / "tools")
    for name in ("bash", "dirname", "env", "cat", "id"):
        (programs / name).symlink_to(shutil.which(name) or name)
    says = {name: f"echo {version}" for name, version in pythons.items()}
    says |= {name: "true" for name in there} | {"uname": f"echo {system}"}
    for name, does in says.items():
        (programs / name).write_text(f"#!/bin/sh\n{does}\n")
        (programs / name).chmod(0o755)
    ran = subprocess.run(
        [programs / "bash", home / "tools/install.sh", "--dry-run"],
        env={"PATH": str(programs)},
        capture_output=True,
        text=True,
    )
    assert not (home / ".venv").exists()
    return f"{ran.returncode}\n{ran.stdout}{ran.stderr}"


def test_a_mac_with_only_a_python_that_is_too_new(tmp_path: Path) -> None:
    said = tried(tmp_path, "Darwin", {"python3": "3.15"}, "brew")
    assert said.startswith("0")
    assert "brew install exiftool ffmpeg python@3.14" in said
    assert "python3.14 -m venv" in said


def test_what_is_there_is_used(tmp_path: Path) -> None:
    pythons = {"python3": "3.15", "python3.12": "3.12", "python3.13": "3.13"}
    said = tried(tmp_path, "Darwin", pythons, "brew", "exiftool", "ffmpeg")
    assert "brew install" not in said and "python3.13 -m venv" in said


def test_debian(tmp_path: Path) -> None:
    said = tried(tmp_path, "Linux", {"python3": "3.12"}, "apt-get", "sudo", "exiftool")
    assert "apt-get install -y ffmpeg python3-venv" in said and "python3 -m venv" in said


def test_without_a_python_that_will_do_it_says_what_to_install(tmp_path: Path) -> None:
    said = tried(tmp_path, "Linux", {"python3": "3.9"}, "exiftool", "ffmpeg")
    assert said.startswith("1") and "3.10 to 3.14" in said


def test_it_is_a_program(tmp_path: Path) -> None:
    assert os.access(SCRIPT, os.X_OK)
