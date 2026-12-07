"""The library workbench's hand-off (PDF-Maintenance ticket 20261205-09, R13, R14): the renamed files go to the organized
import, which deletes each original once it is filed; the sidecar then says what is left; and every method has a
command."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from caixa import settings
from caixa.box import Box
from caixa.service import Service, ServiceError

READY = "(2024-03-12) Water bill (Maria Costa).pdf"
INSURANCE = "Insurance_2023-05 (Maria Costa).pdf"
RECEIPT = "Receipt.pdf"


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
    _pdf(folder / READY, "Water bill")
    _pdf(folder / INSURANCE, "Policy issued 17 May 2023")
    _pdf(folder / RECEIPT, "Receipt 12 March 2024")
    return folder


def _service(box: Box) -> Service:
    service = Service()
    service.box_open(str(box.root))
    return service


def _run(service: Service, method: str, params: dict[str, Any], wait: int = 180) -> dict[str, Any]:
    done = service.wait(service.call(method, params)["id"], wait)
    assert done["status"] == "done", done["error"]
    return done


def test_the_whole_loop_scan_propose_accept_rename_import_and_what_is_left(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        assert _run(service, "library.scan", {"folder": str(library)})["result"]["ready"] == 1
        assert _run(service, "library.analyze", {})["result"]["analyzed"] == 2
        assert service.call("library.accept", {"min_confidence": 0.9})["accepted"] == 1  # (the insurance: a date, an identity)
        assert _run(service, "library.rename", {})["result"]["renamed"] == 1
        assert sorted(p.name for p in library.iterdir()) == sorted([READY, "(2023-05-17) Insurance (Maria Costa).pdf", RECEIPT])
        # the hand-off
        done = _run(service, "library.import", {"confirm": True})
        assert done["result"]["inserted"] == 2 and done["result"]["originals_removed"] == 2
        assert [p.name for p in library.iterdir()] == [RECEIPT]  # (what is left is what was never named)
        assert done["result"]["library"]["ready"] == 0 and done["result"]["library"]["leftover"] == 1
        told = service.call("library.status", {})
        assert told["counts"] == {"ready": 0, "leftover": 1, "reasons": told["counts"]["reasons"]} and [f["name"] for f in told["files"]] == [RECEIPT]
        assert len(service.call("documents.list", {})["documents"]) == 2
    finally:
        service.close()


def test_the_hand_off_is_refused_without_a_yes_and_when_there_is_nothing_ready(box: Box, library: Path, tmp_path: Path) -> None:
    service = _service(box)
    try:
        with pytest.raises(ServiceError) as refused:
            service.call("library.import", {})
        assert refused.value.kind == "invalid_params" and "cannot be undone" in str(refused.value)
        _run(service, "library.scan", {"folder": str(library)})
        for params in ({"confirm": False}, {}):
            with pytest.raises(ServiceError) as refused:
                service.call("library.import", params)
            assert refused.value.kind == "invalid_params"
        assert [p.name for p in library.iterdir()].count(READY) == 1  # (nothing was touched)
        for name in (READY,):
            (library / name).unlink()
        _run(service, "library.scan", {"folder": str(library)})
        with pytest.raises(ServiceError, match="named for the organized import"):
            service.call("library.import", {"confirm": True})
        (tmp_path / "other").mkdir()
        with pytest.raises(ServiceError, match="not been scanned"):
            service.call("library.import", {"confirm": True, "folder": str(tmp_path / "other")})
        assert not [j for j in service.call("jobs.list", {}) if j["kind"] == "import"]
    finally:
        service.close()


def test_a_box_open_read_only_cannot_hand_off(box: Box, library: Path) -> None:
    quiet = Service(read_only=True)
    quiet.box_open(str(box.root))
    try:
        with pytest.raises(ServiceError) as refused:
            quiet.call("library.import", {"confirm": True})
        assert refused.value.kind == "read_only"
    finally:
        quiet.close()


def test_the_command_asks_first_and_takes_a_yes(box: Box, library: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    from caixa import cli

    root = str(box.root)
    assert cli.main(["library", "scan", str(library), "--box", root]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    assert cli.main(["library", "import", "--box", root]) == 1
    assert "deleted" in capsys.readouterr().out and (library / READY).exists()
    assert cli.main(["library", "import", "--yes", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "1 PDF imported" in said and "1 original deleted" in said
    assert not (library / READY).exists() and (library / INSURANCE).exists()
    assert cli.main(["library", "status", "--box", root, "--json"]) == 0
    counts = json.loads(capsys.readouterr().out)["counts"]
    assert (counts["ready"], counts["leftover"]) == (0, 2)  # (the two that were never named for it are what is left)


# --- Every method has a command (R14) -------------------------------------------------------------------------


COMMANDS = {
    "library.scan": "scan", "library.status": "status", "library.analyze": "analyze", "library.proposals": "proposals",
    "library.accept": "accept", "library.decide": "decide", "library.rename": "rename", "library.undo": "undo",
    "library.renames": "renames", "library.file": "file", "library.import": "import", "library.look": "look", "library.handoff": "handoff", "library.forget": "forget",
}


def test_every_library_method_has_a_command_and_every_maintenance_one_a_flag() -> None:
    import argparse

    from caixa import cli
    METHODS = Service.METHODS

    wanted = {name for name in METHODS if name.startswith("library.")}
    assert wanted == set(COMMANDS), f"a library method without a command here: {wanted ^ set(COMMANDS)}"
    parser = cli.build_parser()
    library = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices["library"]  # noqa: SLF001
    actions = next(a for a in library._actions if isinstance(a, argparse._SubParsersAction)).choices  # noqa: SLF001
    assert set(COMMANDS.values()) <= set(actions)
    assert {name for name in METHODS if name.startswith("maintenance.")} == {"maintenance.documents", "maintenance.groups", "maintenance.value", "maintenance.tools"}
