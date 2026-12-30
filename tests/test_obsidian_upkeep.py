"""Looking after the vaults in the box: what is said of each, *Update*, and *Draw again* (Istanbul/Obsidian, D37, R13)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from note_vaults import Repository, folder, repository, write

from caixa.box import Box
from caixa.obsidian import importing, reader
from caixa.service import Service, ServiceError


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield made
    made.close()


@pytest.fixture
def made(tmp_path: Path) -> Repository:
    return repository(tmp_path / "from" / "My Vault")


def done(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    ended = service.wait(job["id"], 120)
    assert ended["status"] == "done", ended["error"]
    return dict(ended["result"])


def vaults(service: Service) -> list[dict[str, Any]]:
    return list(service.box_status()["obsidian"]["vaults"])


def age(box: Box) -> None:
    """As if an older Caixa had drawn the notes."""
    for mark in (box.root / "Obsidian").rglob(reader.DRAWN):
        mark.write_text("another\n" + mark.read_text("utf-8").split("\n", 1)[1], "utf-8")


def test_the_box_says_which_vaults_it_has(service: Service, made: Repository, tmp_path: Path) -> None:
    assert service.box_status()["obsidian"] is None
    plain = folder(tmp_path / "from" / "Plain")
    for source in (made.at, plain):
        done(service, service.import_start("obsidian", str(source)))
    [one, other] = vaults(service)
    assert (one["name"], one["kind"], one["notes"], one["holds"]) == ("My Vault", "repository", 17, "17 notes")
    assert (one["branch"], one["commit"]) == ("main", made.git("rev-parse", "HEAD").strip()[:7]) and one["there"]
    assert (other["name"], other["kind"], other["branch"], other["commit"]) == ("Plain", "folder", None, None)
    assert other["source"] == str(plain.resolve()) and other["updated"][:4].isdigit()
    shutil.rmtree(plain)
    assert [vault["there"] for vault in vaults(service)] == [True, False]


def test_update_brings_a_vault_in_again_from_where_it_came(service: Service, made: Repository) -> None:
    done(service, service.import_start("obsidian", str(made.at), {"name": "Mine"}))
    made.commit("2021-05-01", "A new one", {"New.md": "New.\n", "Letter.md": None})
    said = done(service, service.obsidian_update("Mine"))
    assert said["inserted"] == 1
    [vault] = vaults(service)
    assert vault["commit"] == made.git("rev-parse", "HEAD").strip()[:7] and vault["notes"] == 17
    assert not (service._require_box().root / "Obsidian" / "Mine" / "Letter.md").exists()


def test_update_says_when_the_folder_is_not_there_or_the_vault_is_unknown(service: Service, made: Repository) -> None:
    done(service, service.import_start("obsidian", str(made.at)))
    made.at.rename(made.at.with_name("Elsewhere"))
    with pytest.raises(ServiceError) as refused:
        service.obsidian_update("My Vault")
    assert "is not there" in str(refused.value) and "say that it is My Vault" in str(refused.value)
    with pytest.raises(ServiceError) as unknown:
        service.obsidian_update("Another")
    assert unknown.value.kind == "not_found"
    assert vaults(service)[0]["notes"] == 17


def test_notes_drawn_by_an_older_caixa_are_drawn_again_with_the_pages(service: Service, made: Repository) -> None:
    done(service, service.import_start("obsidian", str(made.at)))
    box = service._require_box()
    assert not importing.behind(box)
    age(box)
    assert importing.behind(box)
    done(service, service._refresh_job("index"))
    assert not importing.behind(box)
    (box.root / "Obsidian" / ".reader" / "app" / "note.js").write_text("old")
    assert importing.behind(box)
    done(service, service._refresh_job("pages"))
    assert not importing.behind(box)


def test_and_when_the_box_is_opened_in_the_window(tmp_path: Path, made: Repository) -> None:
    first = Service(roots=[tmp_path], batch_pages=True)
    first.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    done(first, first.import_start("obsidian", str(made.at)))
    box = first._require_box()
    first.close()

    def opened(**how: Any) -> list[str]:
        again = Service(roots=[tmp_path], **how)
        again.box_open(str(box.root))
        jobs = [] if how.get("read_only") else again._jobs().list(limit=5)
        for job in jobs:
            again.wait(job["id"], 120)
        again.close()
        return [job["kind"] for job in jobs]

    before = opened(batch_pages=True)
    age(box)
    opened(read_only=True)
    assert opened() == before and importing.behind(box)  # (a command has something else to do)
    assert opened(batch_pages=True) == ["obsidian-draw", *before] and not importing.behind(box)
    assert opened(batch_pages=True) == ["obsidian-draw", *before]  # (nothing more to do)


def test_a_box_without_notes_is_never_behind(service: Service, tmp_path: Path) -> None:
    assert not importing.behind(service._require_box())
    write(tmp_path / "from" / "One", {"A.md": "A\n"})
    done(service, service.import_start("obsidian", str(tmp_path / "from" / "One")))
    assert vaults(service)[0]["holds"] == "1 note"
