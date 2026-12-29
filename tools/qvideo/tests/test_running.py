"""`qvideo serve --stop`: it ends what serves, from another window, and nothing else."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

from qvideo import cli, index, running, serve
from qvideo.vault import Vault

SERVE = """
import sys
from pathlib import Path
from qvideo import cli, running
running.NOTES = Path(sys.argv[1])
sys.exit(cli.main(["serve", sys.argv[2], "--port", "0"]))
"""


@pytest.fixture
def vaults(tmp_path: Path) -> list[Path]:
    for name in ("Music", "Home"):
        with Vault.create(tmp_path / name) as vault:
            index.write(vault)
    return [tmp_path / "Music", tmp_path / "Home"]


@contextmanager
def serving(root: Path) -> Iterator[serve.Server]:
    """As the command does it, in this process."""
    with serve.Server(root, 0) as server, running.noted(server, root):
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(10)


def answers(server: serve.Server) -> bool:
    try:
        socket.create_connection(server.server_address[:2], 1).close()  # type: ignore[arg-type]
        return True
    except OSError:
        return False


def said(capsys: pytest.CaptureFixture[str], *words: str) -> str:
    assert cli.main(["serve", "--stop", *words]) == 0
    return capsys.readouterr().out


def test_the_command_ends_from_another_window(vaults: list[Path], capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    ran = subprocess.Popen(
        [sys.executable, "-u", "-c", SERVE, str(running.NOTES), str(vaults[0])],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    assert ran.stdout is not None
    address = ran.stdout.readline().split()[-1]
    assert "qvideo serve --stop" in ran.stdout.readline()
    end = time.monotonic() + 10
    while not list(running.NOTES.iterdir()) and time.monotonic() < end:
        time.sleep(0.02)
    [note] = running.NOTES.iterdir()
    if os.name != "nt":
        assert note.stat().st_mode & 0o077 == 0  # (what is in it can end the service)
    assert said(capsys) == f"Stopped {vaults[0]}, which was at {address}\n"
    out, error = ran.communicate(timeout=10)
    assert (ran.returncode, error, out.strip()) == (0, "", "Stopped.")
    assert not list(running.NOTES.iterdir())
    assert said(capsys).startswith("Nothing is being served")


def test_one_of_several_or_all(vaults: list[Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.setattr(running, "WAIT", 0)  # (here nobody closes them)
    with serving(vaults[0]) as music, serving(vaults[1]) as home:
        assert "is not being served" in said(capsys, str(vaults[0].parent))
        assert str(vaults[1]) in said(capsys, str(vaults[1]))
        assert [Path(one["folder"]) for one in running.notes()] == [vaults[0]]
        assert answers(music)
        assert said(capsys).count("Stopped") == 1
        assert not running.notes() and home.key != music.key


def test_by_the_folder_of_its_only_vault(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    """What is served then is the vault; the person said the folder."""
    with Vault.create(tmp_path / "Audio" / "Home") as vault:
        index.write(vault)
    with serving(tmp_path / "Audio") as server:
        assert server.root == vault.root
        assert said(capsys, str(tmp_path / "Audio")).startswith(f"Stopped {vault.root}")


def test_only_who_has_the_key_can_stop_it(vaults: list[Path]) -> None:
    with serving(vaults[0]) as server:
        for key in ("", "wrong", "é"):
            assert running.ask(server.address, key) == 403
        assert answers(server) and server.key
    with serve.Server(vaults[0], 0) as server:  # (one that another program made has none)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        assert running.ask(server.address, "") == 403
        server.shutdown()
        thread.join(10)


def test_a_note_that_is_left_over(vaults: list[Path], capsys: pytest.CaptureFixture[str]) -> None:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    here = str(vaults[0])
    about = {"address": f"http://127.0.0.1:{port}/", "folder": here, "asked": here, "key": "k"}
    (running.NOTES / f"{port}.json").write_text(json.dumps(about))
    (running.NOTES / "1.json").write_text("{")
    assert said(capsys).startswith("Nothing is being served")
    assert not list(running.NOTES.iterdir())


def test_one_of_an_earlier_version(vaults: list[Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """It left no note: it is told where it is, and how it ends."""
    with serve.Server(vaults[0], 0) as server:
        monkeypatch.setattr(serve, "PORT", server.server_address[1])
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        out = said(capsys)
        server.shutdown()
        thread.join(10)
    assert server.address in out and "Ctrl-C" in out


def test_it_serves_where_no_note_can_be_written(vaults: list[Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    (tmp_path / "file").write_text("")
    monkeypatch.setattr(running, "NOTES", tmp_path / "file" / "running")
    with serving(vaults[0]) as server:
        assert answers(server) and running.notes() == []


def test_a_folder_is_needed_to_serve(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["serve"]) == 2
    assert "qvideo serve <folder>" in capsys.readouterr().err
