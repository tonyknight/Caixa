"""Reviewing and renaming in place (PDF-Maintenance ticket 20261205-08, R11): a person accepts, edits or skips a
proposal; an accepted one renames the file in its own folder, never over another file, only while it is the file
that was read, and the rename can be undone while nothing has changed."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from caixa import settings
from caixa.box import Box
from caixa.library.analyze import analyze
from caixa.library.rename import accept_confident, decide, rename, renames, undo
from caixa.library.scan import LibraryError, scan
from caixa.library.store import Library

INSURANCE = "Insurance_2023-05_Banco Atlântico.pdf"
RECEIPT = "Receipt.pdf"
PROPOSED = "(2023-05-17) Insurance (Banco Atlântico).pdf"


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
        master.add_person("Banco Atlântico")
    settings.save(made, {"workers": 1, "documents.ocr": True})
    return made


@pytest.fixture
def library(tmp_path: Path, box: Box) -> Path:
    folder = tmp_path / "library"
    _pdf(folder / INSURANCE, "Policy issued 17 May 2023")
    _pdf(folder / RECEIPT, "Banco Atlântico", "Receipt 12 March 2024")
    scan(box, folder)
    analyze(box, folder)
    return folder


def _id(box: Box, name: str) -> int:
    with Library.open(box, read_only=True) as lib:
        return int(lib.db.execute("SELECT id FROM files WHERE name = ?", (name,)).fetchone()["id"])


def _row(box: Box, file_id: int) -> Any:
    with Library.open(box, read_only=True) as lib:
        return lib.db.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()


def _state(box: Box, file_id: int) -> str | None:
    with Library.open(box, read_only=True) as lib:
        row = lib.db.execute("SELECT state FROM proposals WHERE file_id = ?", (file_id,)).fetchone()
    return row["state"] if row else None


# --- Decisions ---------------------------------------------------------------------------------------------------


def test_a_proposal_is_accepted_edited_or_skipped(box: Box, library: Path) -> None:
    first, second = _id(box, INSURANCE), _id(box, RECEIPT)
    assert decide(box, [first], "accepted")["changed"] == 1 and _state(box, first) == "accepted"
    assert decide(box, [second], "skipped")["changed"] == 1 and _state(box, second) == "skipped"
    done = decide(box, [first], "edited", "(2023-05-17) Home insurance (Banco Atlântico).pdf")  # (a typed .pdf is taken off)
    assert done["changed"] == 1 and _state(box, first) == "edited"
    with Library.open(box, read_only=True) as lib:
        assert lib.proposals(1, state="edited")[0]["proposed"] == "(2023-05-17) Home insurance (Banco Atlântico)"
    assert decide(box, [first], "proposed")["changed"] == 1 and _state(box, first) == "proposed"  # (changed his mind)


@pytest.mark.parametrize("bad", ["", "   ", "a/b", "a\\b", ".hidden", "x" * 300, "bad\x00name"])
def test_an_edit_that_is_not_a_file_name_is_refused(box: Box, library: Path, bad: str) -> None:
    file_id = _id(box, INSURANCE)
    with pytest.raises(LibraryError):
        decide(box, [file_id], "edited", bad)
    assert _state(box, file_id) == "proposed"


def test_a_decision_about_a_file_with_no_proposal_is_refused(box: Box, library: Path) -> None:
    result = decide(box, [99999], "accepted")
    assert result["changed"] == 0 and result["refused"][0]["file_id"] == 99999


def test_every_confident_one_is_accepted_and_no_other(box: Box, library: Path) -> None:
    assert accept_confident(box, None, 0.9) == 1
    assert _state(box, _id(box, INSURANCE)) == "accepted" and _state(box, _id(box, RECEIPT)) == "proposed"
    assert accept_confident(box, None, 0.9) == 0  # (nothing is left to accept)


# --- Renaming ---------------------------------------------------------------------------------------------------


def test_an_accepted_file_is_renamed_in_its_own_folder_and_the_sidecar_follows(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    before = (library / INSURANCE).read_bytes()
    stamp = (library / INSURANCE).stat().st_mtime_ns
    decide(box, [file_id], "accepted")
    result = rename(box, [file_id])
    assert result["renamed"] == 1 and result["refused"] == []
    assert not (library / INSURANCE).exists()
    assert (library / PROPOSED).read_bytes() == before and (library / PROPOSED).stat().st_mtime_ns == stamp
    row = _row(box, file_id)
    assert row["name"] == PROPOSED and row["path"] == str((library / PROPOSED).resolve()) and row["status"] == "ready"
    assert _state(box, file_id) is None  # (it is a ready file now: no proposal)
    done = renames(box)
    assert len(done) == 1 and done[0]["old_path"].endswith(INSURANCE) and done[0]["new_path"].endswith(PROPOSED)
    assert done[0]["undone_at"] is None and done[0]["sha256"] == hashlib.sha256(before).hexdigest()


def test_only_an_accepted_or_edited_proposal_is_renamed(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    result = rename(box, [file_id])  # (still only proposed)
    assert result["renamed"] == 0 and "not accepted" in result["refused"][0]["why"]
    assert (library / INSURANCE).exists()
    assert rename(box)["renamed"] == 0  # (every accepted: none)


def test_an_edited_name_is_the_one_used(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "edited", "(2023) Home insurance (Banco Atlântico)")
    assert rename(box)["renamed"] == 1
    assert (library / "(2023) Home insurance (Banco Atlântico).pdf").is_file()


def test_a_name_that_is_taken_gets_a_number_and_the_other_file_is_untouched(box: Box, library: Path) -> None:
    _pdf(library / PROPOSED, "someone else's file")
    _pdf(library / "(2023-05-17) Insurance (Banco Atlântico) (2).pdf", "another")
    other = (library / PROPOSED).read_bytes()
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    assert rename(box, [file_id])["renamed"] == 1
    assert (library / "(2023-05-17) Insurance (Banco Atlântico) (3).pdf").is_file()
    assert (library / PROPOSED).read_bytes() == other


def test_a_file_that_appears_at_the_new_name_meanwhile_is_never_replaced(box: Box, library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    real = os.link
    appeared = []

    def late(source: Any, target: Any, **kwargs: Any) -> None:
        if not appeared:  # (somebody saves a file at that very name just before the link)
            _pdf(Path(target), "arrived meanwhile")
            appeared.append(Path(target).read_bytes())
        real(source, target, **kwargs)

    monkeypatch.setattr(os, "link", late)
    assert rename(box, [file_id])["renamed"] == 1
    assert (library / PROPOSED).read_bytes() == appeared[0]  # (theirs, intact)
    assert (library / "(2023-05-17) Insurance (Banco Atlântico) (2).pdf").is_file()


def test_a_file_that_changed_since_it_was_read_is_refused(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    _pdf(library / INSURANCE, "A different policy altogether")  # (another size and time)
    result = rename(box, [file_id])
    assert result["renamed"] == 0 and "changed" in result["refused"][0]["why"]
    assert (library / INSURANCE).exists()


def test_a_file_with_the_same_size_and_time_but_other_bytes_is_refused_by_its_hash(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    path = library / INSURANCE
    info = path.stat()
    data = bytearray(path.read_bytes())
    data[-5] ^= 0xFF
    path.write_bytes(bytes(data))
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
    result = rename(box, [file_id])
    assert result["renamed"] == 0 and "hash" in result["refused"][0]["why"]


def test_a_file_never_read_is_refused_for_want_of_a_hash(box: Box, library: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    with Library.open(box) as lib:
        lib.db.execute("UPDATE files SET sha256 = NULL WHERE id = ?", (file_id,))
    result = rename(box, [file_id])
    assert result["renamed"] == 0 and "read" in result["refused"][0]["why"]


def test_a_file_outside_its_folder_or_not_in_the_sidecar_is_refused(box: Box, library: Path, tmp_path: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    outside = tmp_path / "elsewhere" / INSURANCE
    _pdf(outside, "x")
    with Library.open(box) as lib:  # (a record that points out of the scanned folder)
        lib.db.execute("UPDATE files SET path = ? WHERE id = ?", (str(outside), file_id))
    result = rename(box, [file_id])
    assert result["renamed"] == 0 and "outside" in result["refused"][0]["why"] and outside.exists()
    assert rename(box, [424242])["refused"][0]["why"].startswith("not in the library")


def test_a_link_is_never_renamed(box: Box, library: Path, tmp_path: Path) -> None:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    target = tmp_path / "real.pdf"
    _pdf(target, "x")
    (library / INSURANCE).unlink()
    (library / INSURANCE).symlink_to(target)
    result = rename(box, [file_id])
    assert result["renamed"] == 0 and "link" in result["refused"][0]["why"]
    assert target.exists()


# --- Undo -------------------------------------------------------------------------------------------------------


def _renamed(box: Box, library: Path) -> int:
    file_id = _id(box, INSURANCE)
    decide(box, [file_id], "accepted")
    assert rename(box, [file_id])["renamed"] == 1
    return int(renames(box)[0]["id"])


def test_undo_puts_the_name_back_and_the_file_is_a_leftover_again(box: Box, library: Path) -> None:
    done = _renamed(box, library)
    result = undo(box, done)
    assert result["restored"].endswith(INSURANCE)
    assert (library / INSURANCE).is_file() and not (library / PROPOSED).exists()
    row = _row(box, _id(box, INSURANCE))
    assert row["name"] == INSURANCE and row["status"] == "leftover" and row["reason"]
    assert renames(box)[0]["undone_at"] is not None
    assert analyze(box, library)["analyzed"] == 1  # (and it can be proposed for again)


def test_undo_with_no_number_takes_the_latest_rename(box: Box, library: Path) -> None:
    _renamed(box, library)
    assert undo(box, None)["restored"].endswith(INSURANCE)
    with pytest.raises(LibraryError, match="nothing to undo"):
        undo(box, None)


def test_undo_is_refused_when_the_file_changed_or_the_old_name_is_taken_or_it_was_undone(box: Box, library: Path) -> None:
    done = _renamed(box, library)
    _pdf(library / INSURANCE, "someone saved a file at the old name")
    with pytest.raises(LibraryError, match="taken"):
        undo(box, done)
    (library / INSURANCE).unlink()
    _pdf(library / PROPOSED, "the renamed file was replaced")
    with pytest.raises(LibraryError, match="changed"):
        undo(box, done)
    (library / PROPOSED).unlink()
    with pytest.raises(LibraryError, match="no longer"):
        undo(box, done)
    with pytest.raises(LibraryError, match="no such rename"):
        undo(box, 999)


def test_a_rename_is_undone_once(box: Box, library: Path) -> None:
    done = _renamed(box, library)
    undo(box, done)
    with pytest.raises(LibraryError, match="already undone"):
        undo(box, done)


# --- The service and the commands (T02) -------------------------------------------------------------------------


def _service(box: Box, read_only: bool = False) -> Any:
    from caixa.service import Service

    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def test_the_review_is_a_set_of_calls_and_the_rename_is_a_job(box: Box, library: Path) -> None:
    first, second = _id(box, INSURANCE), _id(box, RECEIPT)
    service = _service(box)
    try:
        assert service.call("library.decide", {"file_ids": [second], "state": "skipped"})["changed"] == 1
        assert service.call("library.decide", {"file_ids": [first], "state": "edited", "name": "(2023) Policy (Banco Atlântico)"})["changed"] == 1
        job = service.call("library.rename", {})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        assert done["result"]["renamed"] == 1 and done["result"]["refused"] == []
        assert (library / "(2023) Policy (Banco Atlântico).pdf").is_file()
        told = service.call("library.renames", {})
        assert len(told["renames"]) == 1 and told["renames"][0]["undone_at"] is None
        assert service.call("library.undo", {})["restored"].endswith(INSURANCE)
        assert (library / INSURANCE).is_file()
        assert service.call("library.renames", {})["renames"][0]["undone_at"] is not None
    finally:
        service.close()


def test_every_confident_proposal_is_accepted_by_one_call(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        assert service.call("library.accept", {"min_confidence": 0.9})["accepted"] == 1
        assert service.call("library.proposals", {})["counts"]["accepted"] == 1
    finally:
        service.close()


def test_a_bad_call_is_refused_as_invalid_params(box: Box, library: Path) -> None:
    from caixa.service import ServiceError

    service = _service(box)
    try:
        for call, params in (
            ("library.decide", {"file_ids": [1], "state": "maybe"}),
            ("library.decide", {"file_ids": [1], "state": "edited", "name": "a/b"}),
            ("library.undo", {"rename": 123}),
        ):
            with pytest.raises(ServiceError) as refused:
                service.call(call, params)
            assert refused.value.kind == "invalid_params", call
    finally:
        service.close()


def test_a_box_open_read_only_changes_nothing(box: Box, library: Path) -> None:
    from caixa.service import ServiceError

    quiet = _service(box, read_only=True)
    try:
        for call, params in (
            ("library.decide", {"file_ids": [1], "state": "accepted"}),
            ("library.accept", {}),
            ("library.rename", {}),
            ("library.undo", {}),
        ):
            with pytest.raises(ServiceError) as refused:
                quiet.call(call, params)
            assert refused.value.kind == "read_only", call
        assert quiet.call("library.renames", {})["renames"] == []
    finally:
        quiet.close()


def test_the_file_is_told_only_when_the_sidecar_lists_it(box: Box, library: Path, tmp_path: Path) -> None:
    from caixa.service import ServiceError

    file_id = _id(box, INSURANCE)
    service = _service(box)
    try:
        told = service.call("library.file", {"id": file_id})
        assert told["absolute"] == str((library / INSURANCE).resolve()) and told["mime"] == "application/pdf"
        assert told["size"] == (library / INSURANCE).stat().st_size
        for bad in (424242, "x"):
            with pytest.raises(ServiceError) as refused:
                service.call("library.file", {"id": bad})
            assert refused.value.kind == "not_found"
        outside = tmp_path / "elsewhere" / "x.pdf"
        _pdf(outside, "x")
        with Library.open(box) as lib:
            lib.db.execute("UPDATE files SET path = ? WHERE id = ?", (str(outside), file_id))
        with pytest.raises(ServiceError) as refused:
            service.call("library.file", {"id": file_id})
        assert refused.value.kind == "not_found"  # (outside the folder that was scanned)
        with Library.open(box) as lib:
            lib.db.execute("UPDATE files SET path = ? WHERE id = ?", (str(library / "notes.txt"), file_id))
        (library / "notes.txt").write_text("not a pdf", encoding="utf-8")
        with pytest.raises(ServiceError):
            service.call("library.file", {"id": file_id})  # (only a PDF)
    finally:
        service.close()


def test_the_commands(box: Box, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    first = _id(box, INSURANCE)
    assert cli.main(["library", "accept", "--min-confidence", "0.9", "--box", root]) == 0
    assert "1 proposal accepted" in capsys.readouterr().out
    assert cli.main(["library", "proposals", "--state", "accepted", "--box", root]) == 0
    assert f"#{first}" in capsys.readouterr().out
    assert cli.main(["library", "edit", str(first), "(2023-05-17) Policy (Banco Atlântico)", "--box", root]) == 0
    capsys.readouterr()
    assert cli.main(["library", "rename", "--box", root]) == 0
    assert "1 PDF renamed" in capsys.readouterr().out
    assert (library / "(2023-05-17) Policy (Banco Atlântico).pdf").is_file()
    assert cli.main(["library", "renames", "--box", root]) == 0
    assert "(2023-05-17) Policy (Banco Atlântico).pdf" in capsys.readouterr().out
    assert cli.main(["library", "undo", "--box", root]) == 0
    assert INSURANCE in capsys.readouterr().out
    assert cli.main(["library", "file", str(first), "--box", root]) == 0
    assert capsys.readouterr().out.strip() == str((library / INSURANCE).resolve())
    assert cli.main(["library", "decide", str(_id(box, RECEIPT)), "--state", "skipped", "--box", root]) == 0
    assert "1 proposal skipped" in capsys.readouterr().out
    assert cli.main(["library", "undo", "--box", root]) == 1  # (nothing left to undo: said, not a crash)
    assert "nothing to undo" in capsys.readouterr().err.lower()
    assert cli.main(["library", "renames", "--box", root, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["renames"][0]["undone_at"]
