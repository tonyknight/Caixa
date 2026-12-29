"""Artists that are perhaps one: listed and asked about, and never made one by themselves."""

from __future__ import annotations

from pathlib import Path

import pytest
from artists import vault_of
from video_family import film

from qvideo import alike, answers, cli, commands
from qvideo.vault import Vault

NAMES = [
    "Paper Lanterns", "Paper Lanterns", "Paper Lantern", "Prado, Rui", "Rui Prado", "Orchestra of the Quay", "Orchestre of the Quai", "Sola", "Solo",
    "Harbour 81 Band", "Harbour 82 Band", "Tomás Vale", "Thomas Vale",
]  # fmt: skip


def pairs(vault: Vault) -> set[frozenset[str]]:
    return {frozenset((one.one, one.other)) for one in alike.probable(vault)}


def test_which_are_listed(tmp_path: Path) -> None:
    with vault_of(tmp_path / "v", *((name, f"Song {n}") for n, name in enumerate(NAMES))) as vault:
        assert pairs(vault) == {
            frozenset(("Paper Lanterns", "Paper Lantern")), frozenset(("Prado, Rui", "Rui Prado")), frozenset(("Tomás Vale", "Thomas Vale")),
            frozenset(("Orchestra of the Quay", "Orchestre of the Quai")),
        }  # fmt: skip
        first = alike.probable(vault)[0]
        assert (first.one, first.other, first.uses) == ("Paper Lanterns", "Paper Lantern", (2, 1))


def test_they_are_asked_about(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, left = tmp_path / "v", ["what", "n", "2", "q"]
    for look, name in enumerate(["Prado, Rui", "Rui Prado", "Tomás Vale", "Thomas Vale", "Olle Brandtson", "Olle Brandtsen", "Ana Reis Lobo", "Ana Reis Loba"]):  # fmt: skip
        film(tmp_path / f"from/[{name}] [Song {look}].mp4", "avc", look, 1)
    commands.take_in(root, tmp_path / "from", purpose="entertainment", look_up=False)
    assert cli.main(["lookup", str(root), "--check"]) == 0  # nobody is there to be asked
    assert "  Prado, Rui  (1)    Rui Prado  (1)" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda question="": left.pop(0))
    # (it is asked also where nothing is looked up)
    assert cli.main(["lookup", str(root), "--check"]) == 0 and not left
    with Vault.open(root) as vault:
        said = answers.read(vault.folder / "names.yaml")
        assert len(said.same) == 1 and len(said.different) == 1
        assert len(alike.probable(vault)) == 2
        [(shown, others)] = said.same.items()
        assert vault.database.execute("SELECT count(*) FROM cx_name WHERE name IN (?, ?)", (shown, *others)).fetchone() == (1,)  # fmt: skip
