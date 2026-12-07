"""Rename and import in one step (PDF-Maintenance ticket 20261206-04, R23, R24, D9): the files a person ticked are
renamed in their folder (with the names they edited), the folder's ready files are imported with the organized
import, each original is deleted once filed, and the folder is scanned again to say what is left."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from caixa import settings
from caixa.box import Box
from caixa.service import Service, ServiceError

HAND_NAMED = "(2024-03-12) Water bill (Maria Costa).pdf"
INSURANCE = "Insurance_2023-05 (Maria Costa).pdf"
RECEIPT = "Receipt.pdf"
LEASE = "Lease.pdf"


def _pdf(path: Path, *lines: str) -> None:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    page = document.new_page()
    for number, line in enumerate(lines):
        page.insert_text((72, 72 + 18 * number), line)
    document.save(path)
    document.close()


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
    settings.save(made, {"workers": 1, "documents.ocr": True})
    return made


@pytest.fixture
def library(tmp_path: Path) -> Path:
    folder = tmp_path / "library"
    _pdf(folder / HAND_NAMED, "Water bill")
    _pdf(folder / INSURANCE, "Policy issued 17 May 2023")
    _pdf(folder / RECEIPT, "Receipt 12 March 2024")
    _pdf(folder / LEASE, "A lease")
    return folder


def _service(box: Box, read_only: bool = False) -> Service:
    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def _looked(service: Service, library: Path) -> dict[str, int]:
    done = service.wait(service.call("library.look", {"folder": str(library)})["id"], 180)
    assert done["status"] == "done", done["error"]
    return {p["name"]: p["file_id"] for p in service.call("library.proposals", {})["proposals"]}


def test_the_ticked_files_are_renamed_with_the_edits_then_imported_and_what_is_left_is_told(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        ids = _looked(service, library)
        names = {str(ids[RECEIPT]): "(2024-03-12) Receipt (Maria Costa)"}  # (edited by hand in the table)
        job = service.call("library.handoff", {"file_ids": [ids[INSURANCE], ids[RECEIPT]], "names": names, "confirm": True})
        done = service.wait(job["id"], 180)
        assert done["status"] == "done", done["error"]
        result = done["result"]
        assert result["renamed"] == 2 and result["edited"] == 1 and result["refused"] == []
        assert result["inserted"] == 3 and result["originals_removed"] == 3  # (the two renamed and the one named by hand)
        assert result["library"]["ready"] == 0 and result["library"]["leftover"] == 1
        assert [p.name for p in library.iterdir()] == [LEASE]
        with box.master() as master:
            from caixa.documents import records

            found = {d["original_filename"] for d in records.list_documents(master)}
        assert found == {HAND_NAMED, "(2023-05-17) Insurance (Maria Costa).pdf", "(2024-03-12) Receipt (Maria Costa).pdf"}
    finally:
        service.close()


def test_nothing_is_ticked_but_files_named_by_hand_are_imported(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        _looked(service, library)
        done = service.wait(service.call("library.handoff", {"confirm": True})["id"], 180)
        assert done["status"] == "done", done["error"]
        assert done["result"]["renamed"] == 0 and done["result"]["inserted"] == 1
        assert sorted(p.name for p in library.iterdir()) == sorted([INSURANCE, RECEIPT, LEASE])
    finally:
        service.close()


def test_a_ticked_file_that_changed_since_it_was_read_is_refused_and_the_rest_go_on(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        ids = _looked(service, library)
        _pdf(library / INSURANCE, "A different policy altogether")  # (changed after it was read)
        done = service.wait(service.call("library.handoff", {"file_ids": [ids[INSURANCE], ids[RECEIPT]], "names": {str(ids[RECEIPT]): "(2024-03-12) Receipt (Maria Costa)"}, "confirm": True})["id"], 180)
        result = done["result"]
        assert result["renamed"] == 1 and len(result["refused"]) == 1 and "changed" in result["refused"][0]["why"]
        assert (library / INSURANCE).exists() and not (library / RECEIPT).exists()  # (the changed one stays where it was)
        assert result["inserted"] == 2
    finally:
        service.close()


def test_the_hand_off_is_refused_before_a_job_when_it_is_not_sure_or_not_possible(box: Box, library: Path, tmp_path: Path) -> None:
    service = _service(box)
    try:
        ids = _looked(service, library)
        for params, why in (
            ({"file_ids": [ids[INSURANCE]]}, "cannot be undone"),  # (no yes)
            ({"file_ids": [ids[INSURANCE]], "confirm": False}, "cannot be undone"),
            ({"file_ids": [999999], "confirm": True}, "not a file of"),
            ({"file_ids": [ids[INSURANCE]], "names": {str(ids[INSURANCE]): "a/b"}, "confirm": True}, "slash"),
            ({"file_ids": [ids[INSURANCE]], "names": {str(ids[RECEIPT]): "Receipt"}, "confirm": True}, "ticked"),  # (a name for a file not ticked)
            ({"file_ids": [ids[INSURANCE]], "folder": str(tmp_path), "confirm": True}, "not been scanned"),
        ):
            with pytest.raises(ServiceError, match=why) as refused:
                service.call("library.handoff", params)
            assert refused.value.kind == "invalid_params", params
        assert not [j for j in service.call("jobs.list", {}) if j["kind"] == "library-handoff"]
        assert sorted(p.name for p in library.iterdir()) == sorted([HAND_NAMED, INSURANCE, RECEIPT, LEASE])  # (nothing touched)
    finally:
        service.close()


def test_with_nothing_ticked_and_nothing_ready_there_is_nothing_to_do(box: Box, library: Path) -> None:
    (library / HAND_NAMED).unlink()
    service = _service(box)
    try:
        _looked(service, library)
        with pytest.raises(ServiceError, match="Nothing is ticked"):
            service.call("library.handoff", {"confirm": True})
    finally:
        service.close()


def test_a_box_open_read_only_cannot_hand_off(box: Box, library: Path) -> None:
    quiet = _service(box, read_only=True)
    try:
        with pytest.raises(ServiceError) as refused:
            quiet.call("library.handoff", {"confirm": True})
        assert refused.value.kind == "read_only"
    finally:
        quiet.close()


def test_the_command_asks_first_and_takes_names(box: Box, library: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    from caixa import cli

    root = str(box.root)
    assert cli.main(["library", "look", str(library), "--box", root]) == 0
    capsys.readouterr()
    assert cli.main(["library", "proposals", "--box", root, "--json"]) == 0
    ids = {p["name"]: p["file_id"] for p in json.loads(capsys.readouterr().out)["proposals"]}
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    assert cli.main(["library", "handoff", str(ids[INSURANCE]), "--box", root]) == 1
    said = capsys.readouterr().out
    assert "deleted" in said and "tags" in said and (library / INSURANCE).exists()
    args = ["library", "handoff", str(ids[INSURANCE]), str(ids[RECEIPT]), "--name", f"{ids[RECEIPT]}=(2024-03-12) Receipt (Maria Costa)", "--yes", "--box", root]
    assert cli.main(args) == 0
    said = capsys.readouterr().out
    assert "2 PDFs renamed" in said and "3 PDFs imported" in said and "Left in" in said
    assert [p.name for p in library.iterdir()] == [LEASE]
