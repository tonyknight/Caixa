"""The library workbench's analysis (PDF-Maintenance ticket 20261205-07, R10): for each leftover, a proposed name with
its evidence and a confidence, from the file name, the pages (a scan read by OCR into the sidecar's own folder) and,
when a local model is set, only what it said that was found on its page. Nothing is applied and no page text is kept."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.documents.limits import Limits
from caixa.library.analyze import analyze
from caixa.library.scan import LibraryError, scan
from caixa.library.store import Library
from stub_server import StubServer

MARKER = "Zebrafish7731"  # (on a page; it must never be found in what the sidecar or the box keeps)
READY = "(2024-03-12) Water bill (Águas do Vale).pdf"
INSURANCE = "Insurance_2023-05_Banco Atlântico.pdf"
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
        master.add_person("Banco Atlântico")
    settings.save(made, {"workers": 1, "documents.ocr": True})
    return made


@pytest.fixture
def library(tmp_path: Path, box: Box) -> Path:
    folder = tmp_path / "library"
    _pdf(folder / READY, "Water bill")
    _pdf(folder / INSURANCE, "Policy issued 17 May 2023", f"Reference {MARKER}")
    _pdf(folder / RECEIPT, "Banco Atlântico", "Receipt 12 March 2024")
    scan(box, folder)
    return folder


def _proposals(box: Box) -> dict[str, dict[str, Any]]:
    with Library.open(box, read_only=True) as library:
        rows = library.db.execute(
            "SELECT f.name, p.name AS proposed, p.parts, p.evidence, p.confidence, p.state FROM proposals p "
            "JOIN files f ON f.id = p.file_id"
        ).fetchall()
    return {str(r["name"]): {**dict(r), "evidence": json.loads(r["evidence"]), "parts": json.loads(r["parts"])} for r in rows}


def _fingerprint(folder: Path) -> dict[str, tuple[str, int]]:
    return {
        p.name: (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in sorted(folder.rglob("*.pdf"))
    }


def test_each_leftover_gets_a_proposal_with_evidence_and_the_ready_ones_none(box: Box, library: Path) -> None:
    result = analyze(box, library)
    assert result["analyzed"] == 2 and result["remaining"] == 0 and result["stopped_by"] == "finished"
    found = _proposals(box)
    assert set(found) == {INSURANCE, RECEIPT}
    insurance = found[INSURANCE]
    assert insurance["proposed"] == "(2023-05-17) Insurance (Banco Atlântico)"
    assert insurance["state"] == "proposed" and insurance["confidence"] == 0.9
    quote = next(row for row in insurance["evidence"] if row["part"] == "date" and row["source"] == "page")
    assert quote["quote"] == "17 May 2023" and quote["page"] == 1
    receipt = found[RECEIPT]
    assert receipt["parts"]["author"] is None and receipt["confidence"] == 0.0  # (no model: the pages alone name nobody)


def test_the_library_files_are_never_changed(box: Box, library: Path) -> None:
    before = _fingerprint(library)
    analyze(box, library)
    assert _fingerprint(library) == before
    assert sorted(p.name for p in library.iterdir()) == sorted(before)


def test_the_hash_is_kept_for_the_rename_to_check(box: Box, library: Path) -> None:
    analyze(box, library)
    with Library.open(box, read_only=True) as lib:
        row = lib.db.execute("SELECT sha256 FROM files WHERE name = ?", (INSURANCE,)).fetchone()
    assert row["sha256"] == hashlib.sha256((library / INSURANCE).read_bytes()).hexdigest()


def test_no_page_text_is_kept_anywhere_in_the_box(box: Box, library: Path) -> None:
    analyze(box, library)
    for path in box.root.rglob("*"):
        if path.is_file():
            assert MARKER.encode() not in path.read_bytes(), path


def test_a_run_resumes_and_a_changed_file_is_read_again(box: Box, library: Path) -> None:
    analyze(box, library)
    assert analyze(box, library)["analyzed"] == 0  # (nothing is left to do)
    _pdf(library / RECEIPT, "Banco Atlântico", "Receipt 30 June 2025", "A new page text")
    scan(box, library)
    assert analyze(box, library)["analyzed"] == 1
    assert analyze(box, library, redo=True)["analyzed"] == 2  # (both only proposed)


def test_redo_leaves_what_a_person_has_decided(box: Box, library: Path) -> None:
    analyze(box, library)
    with Library.open(box) as lib:
        lib.db.execute("UPDATE proposals SET state = 'accepted' WHERE file_id = (SELECT id FROM files WHERE name = ?)", (INSURANCE,))
    assert analyze(box, library, redo=True)["analyzed"] == 1  # (only the receipt, still only proposed)
    assert _proposals(box)[INSURANCE]["state"] == "accepted"
    _pdf(library / INSURANCE, "Policy issued 18 May 2023")  # (the file itself changed: its old proposal is stale)
    scan(box, library)
    assert analyze(box, library)["analyzed"] == 1
    assert _proposals(box)[INSURANCE]["state"] == "proposed"


def test_a_run_is_boxed_in_documents_and_the_rest_wait(box: Box, library: Path) -> None:
    result = analyze(box, library, limits=Limits(max_documents=1))
    assert (result["done"], result["remaining"], result["stopped_by"]) == (1, 1, "documents")
    assert len(_proposals(box)) == 1
    assert analyze(box, library)["analyzed"] == 1  # (the next run takes the rest)


def test_a_file_that_cannot_be_read_is_proposed_from_its_name_and_says_so(box: Box, library: Path) -> None:
    (library / "Broken 2020 (Banco Atlântico).pdf").write_bytes(b"not a pdf at all")
    scan(box, library)
    analyze(box, library)
    broken = _proposals(box)["Broken 2020 (Banco Atlântico).pdf"]
    assert broken["proposed"] == "(2020) Broken (Banco Atlântico)"
    assert any(row["source"] == "file" and "could not" in row["note"] for row in broken["evidence"])


def test_a_folder_that_was_never_scanned_is_refused(box: Box, tmp_path: Path) -> None:
    (tmp_path / "other").mkdir()
    with pytest.raises(LibraryError, match="not been scanned"):
        analyze(box, tmp_path / "other")


def test_a_model_on_the_internet_is_never_asked(box: Box, library: Path) -> None:
    settings.save(box, {"summaries.provider": "endpoint", "summaries.endpoint": "https://api.example.com/v1", "summaries.model": "x"})
    result = analyze(box, library)
    assert result["model"] == "remote" and result["analyzed"] == 2


def _answer(author: str, date: str, quote: str) -> dict[str, Any]:
    return {
        "category": "other", "type": "other", "title": "Receipt", "tags": ["invented"], "summary": "A receipt.",
        "author": {"name": author, "evidence": quote, "page": 1},
        "date": {"value": date, "precision": "day", "kind": "issue", "evidence": quote, "page": 1},
        "other_dates": [], "people": [], "organizations": [], "filename_conflicts": [],
    }  # fmt: skip


@pytest.fixture
def server() -> Iterator[StubServer]:
    stub = StubServer()
    yield stub
    stub.close()


def test_what_a_model_says_is_used_only_when_it_is_found_on_its_page(box: Box, library: Path, server: StubServer) -> None:
    def respond(request: dict[str, Any]) -> dict[str, Any]:
        first = next(m for m in request["messages"] if m["role"] == "user")["content"]
        if "Receipt.pdf" in first:  # (found on the page)
            answer = _answer("Banco Atlântico", "2024-03-12", "Receipt 12 March 2024")
        else:  # (made up: nothing like it is on the page)
            answer = _answer("Somebody Else", "1999-01-01", "words that are not there")
        return {"choices": [{"message": {"content": json.dumps(answer)}}]}

    server.respond = respond
    settings.save(box, {"summaries.provider": "endpoint", "summaries.endpoint": server.endpoint, "summaries.model": "stand-in"})
    result = analyze(box, library)
    assert result["model"] == "endpoint"
    found = _proposals(box)
    assert found[RECEIPT]["proposed"] == "(2024-03-12) Receipt (Banco Atlântico)"
    assert any(row["source"] == "model" and row["page"] == 1 for row in found[RECEIPT]["evidence"])
    assert "Somebody Else" not in found[INSURANCE]["proposed"] and "1999" not in found[INSURANCE]["proposed"]
    assert "invented" not in found[RECEIPT]["proposed"]  # (tags are the name's alone)


def test_a_scan_is_read_by_ocr_into_the_sidecar_only(box: Box, library: Path, pdf_family: Any, tmp_path: Path) -> None:
    from stand_in_documents import DocumentModel

    shutil.copy(pdf_family.root / "scan_00482.pdf", library / "scan_00482.pdf")
    scan(box, library)
    model = StubServer()
    model.respond = DocumentModel(pdf_family).respond
    settings.save(box, {"summaries.provider": "endpoint", "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})
    before = _fingerprint(library)
    try:
        analyze(box, library)
    finally:
        model.close()
    assert _fingerprint(library) == before  # (the scan itself is untouched)
    found = _proposals(box)["scan_00482.pdf"]
    assert found["parts"]["date"] == "2024-03-12" and found["parts"]["author"] == "Águas do Vale"
    leftovers = [p for p in (box.caixa_dir / "work" / "library").rglob("*.pdf")]
    assert leftovers == []  # (no OCR'd copy is kept)
    for path in box.root.rglob("*"):
        if path.is_file():
            assert b"Contador 77812" not in path.read_bytes(), path


def test_several_workers_share_the_reading(box: Box, library: Path) -> None:
    settings.save(box, {"workers": 2})
    assert analyze(box, library)["analyzed"] == 2
    assert set(_proposals(box)) == {INSURANCE, RECEIPT}


# --- The service, the commands and the Jobs page (T03) --------------------------------------------------------


def _service(box: Box, read_only: bool = False) -> Any:
    from caixa.service import Service

    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def test_the_analysis_is_a_job_and_the_proposals_can_be_listed(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        job = service.call("library.analyze", {"folder": str(library), "max_documents": 5})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        assert done["result"]["analyzed"] == 2 and done["result"]["stopped_by"] == "finished"
        told = service.call("library.proposals", {})
        assert told["folder"]["path"] == str(library.resolve())
        assert told["counts"] == {"proposed": 2, "accepted": 0, "edited": 0, "skipped": 0, "waiting": 0, "groups": {"ready": 1, "partial": 0, "none": 1}}
        found = {p["name"]: p for p in told["proposals"]}
        assert found[INSURANCE]["proposed"] == "(2023-05-17) Insurance (Banco Atlântico)"
        assert found[INSURANCE]["confidence"] == 0.9 and found[INSURANCE]["state"] == "proposed" and found[RECEIPT]["missing"] == ["date", "author"]
        assert found[INSURANCE]["evidence"][0]["part"] and found[INSURANCE]["path"].endswith(INSURANCE)
        assert len(service.call("library.proposals", {"min_confidence": 0.5})["proposals"]) == 1
        assert len(service.call("library.proposals", {"limit": 1})["proposals"]) == 1
    finally:
        service.close()


def test_a_folder_that_was_never_scanned_is_refused_before_a_job_is_made(box: Box, tmp_path: Path) -> None:
    from caixa.service import ServiceError

    (tmp_path / "other").mkdir()
    service = _service(box)
    try:
        for bad in (str(tmp_path / "other"), str(tmp_path / "nowhere")):
            with pytest.raises(ServiceError) as refused:
                service.call("library.analyze", {"folder": bad})
            assert refused.value.kind == "invalid_params"
        with pytest.raises(ServiceError):
            service.call("library.analyze", {})  # (nothing has been scanned: no folder to take)
        assert service.call("jobs.list", {}) == []
    finally:
        service.close()


def test_the_proposals_are_empty_before_any_and_read_only_safe(box: Box, library: Path) -> None:
    quiet = _service(box, read_only=True)
    try:
        assert quiet.call("library.proposals", {})["proposals"] == []
    finally:
        quiet.close()
    service = _service(box, read_only=True)
    try:
        assert service.call("library.proposals", {})["folder"]["path"] == str(library.resolve())
        assert service.call("library.proposals", {})["counts"]["waiting"] == 2  # (leftovers with no proposal yet)
    finally:
        service.close()


def test_the_commands(box: Box, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from caixa import cli

    root = str(box.root)
    assert cli.main(["library", "analyze", str(library), "--max-documents", "1", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "1 PDF analysed" in said and "Stopped by documents: 1 left" in said
    assert cli.main(["library", "analyze", "--box", root]) == 0  # (the folder scanned last)
    assert "1 PDF analysed" in capsys.readouterr().out
    assert cli.main(["library", "proposals", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "(2023-05-17) Insurance (Banco Atlântico)" in said and "0.9" in said and "missing date, author" in said
    assert cli.main(["library", "proposals", "--min-confidence", "0.5", "--box", root, "--json"]) == 0
    assert [p["name"] for p in json.loads(capsys.readouterr().out)["proposals"]] == [INSURANCE]


# --- Look for names in one go, and the groups (ticket 20261206-03, R21, R22) -------------------------------------


def _group(told: dict[str, Any]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for one in told["proposals"]:
        found.setdefault(one["group"], set()).add(one["name"])
    return found


def test_proposals_are_grouped_ready_partial_or_none(box: Box, library: Path) -> None:
    _pdf(library / "Lease 2023.pdf", "A lease")  # (a year, but nobody)
    service = _service(box)
    try:
        service.wait(service.call("library.scan", {"folder": str(library)})["id"], 60)
        service.wait(service.call("library.analyze", {})["id"], 120)
        told = service.call("library.proposals", {})
        assert _group(told) == {"ready": {INSURANCE}, "partial": {"Lease 2023.pdf"}, "none": {RECEIPT}}
        assert told["counts"]["groups"] == {"ready": 1, "partial": 1, "none": 1}
        assert [p["name"] for p in service.call("library.proposals", {"group": "partial"})["proposals"]] == ["Lease 2023.pdf"]
        assert service.call("library.proposals", {"group": "ready"})["counts"]["groups"]["none"] == 1  # (the counts are of the folder)
        from caixa.service import ServiceError

        with pytest.raises(ServiceError) as refused:
            service.call("library.proposals", {"group": "most"})
        assert refused.value.kind == "invalid_params"
    finally:
        service.close()


def test_a_pdfs_own_properties_help_where_the_rest_cannot(box: Box, library: Path) -> None:
    import pymupdf

    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Quarterly figures")
    document.set_metadata({"author": "Banco Atlântico", "creationDate": "D:20230517103000"})
    document.save(library / "Figures.pdf")
    document.close()
    scan(box, library)
    analyze(box, library)
    found = _proposals(box)["Figures.pdf"]
    assert found["proposed"] == "(2023-05-17) Figures (Banco Atlântico)" and found["parts"]["date_from"] == "properties"
    assert found["confidence"] <= 0.6  # (it says when the file was made: never confident)
    assert {row["source"] for row in found["evidence"]} >= {"properties"}


def test_look_scans_and_proposes_in_one_job_and_look_again_finds_what_was_renamed_by_hand(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        done = service.wait(service.call("library.look", {"folder": str(library)})["id"], 180)
        assert done["status"] == "done", done["error"]
        assert done["result"]["scan"]["leftover"] == 2 and done["result"]["analyzed"] == 2
        assert done["result"]["ready"] == 1 and done["result"]["leftover"] == 2
        (library / RECEIPT).rename(library / "(2024-03-12) Receipt (Maria Costa).pdf")  # (named by hand, in Finder)
        again = service.wait(service.call("library.look", {"folder": str(library)})["id"], 180)["result"]
        assert again["scan"]["new"] == 1 and again["scan"]["gone"] == 1 and again["analyzed"] == 0  # (the insurance keeps its proposal)
        assert again["ready"] == 2 and again["leftover"] == 1
        told = service.call("library.proposals", {})
        assert [p["name"] for p in told["proposals"]] == [INSURANCE]
    finally:
        service.close()


def test_look_refuses_a_folder_that_is_not_one_or_is_inside_the_box(box: Box, library: Path, tmp_path: Path) -> None:
    from caixa.service import ServiceError

    service = _service(box)
    try:
        for bad in (str(tmp_path / "nowhere"), str(box.root)):
            with pytest.raises(ServiceError) as refused:
                service.call("library.look", {"folder": bad})
            assert refused.value.kind == "invalid_params"
        assert not [j for j in service.call("jobs.list", {}) if j["kind"] == "library-look"]
    finally:
        service.close()


def test_the_look_command(box: Box, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from caixa import cli

    assert cli.main(["library", "look", str(library), "--box", str(box.root)]) == 0
    said = capsys.readouterr().out
    assert "3 PDFs" in said and "1 ready" in said and "2 proposals" in said
    assert cli.main(["library", "proposals", "--group", "ready", "--box", str(box.root)]) == 0
    assert INSURANCE in capsys.readouterr().out


# --- Sorted by confidence (ticket 20261206-07) --------------------------------------------------------------------


def test_proposals_can_be_sorted_by_confidence_or_by_file_name(box: Box, library: Path) -> None:
    _pdf(library / "Lease 2023.pdf", "A lease")  # (0%, a year but nobody)
    _pdf(library / "Policy 2022 (Banco Atlântico).pdf", "A policy")  # (70%: a year and an identity: 0.5 + 0.2)
    service = _service(box)
    try:
        service.wait(service.call("library.scan", {"folder": str(library)})["id"], 60)
        service.wait(service.call("library.analyze", {})["id"], 120)

        def order(sort: str | None) -> list[str]:
            params = {} if sort is None else {"sort": sort}
            return [p["name"] for p in service.call("library.proposals", params)["proposals"]]

        by_path = order("name")
        assert by_path == sorted(by_path, key=str.casefold) or by_path == sorted(by_path)  # (the folder's own order)
        high = order("confidence")
        confidences = [p["confidence"] for p in service.call("library.proposals", {"sort": "confidence"})["proposals"]]
        assert confidences == sorted(confidences, reverse=True) and confidences[0] > confidences[-1]
        assert order("confidence_asc") == list(reversed(high)) or [p["confidence"] for p in service.call("library.proposals", {"sort": "confidence_asc"})["proposals"]] == sorted(confidences)
        assert order(None) == high  # (the most sure first, unless asked otherwise)
        # sorted before the page is cut: the first of a short page is the surest of all, not of the first few by name
        top = service.call("library.proposals", {"sort": "confidence", "limit": 1})["proposals"][0]
        assert top["confidence"] == max(confidences)
        from caixa.service import ServiceError

        with pytest.raises(ServiceError) as refused:
            service.call("library.proposals", {"sort": "luck"})
        assert refused.value.kind == "invalid_params"
    finally:
        service.close()


def test_the_proposals_command_sorts_too(box: Box, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    assert cli.main(["library", "look", str(library), "--box", root]) == 0
    capsys.readouterr()
    assert cli.main(["library", "proposals", "--sort", "confidence_asc", "--box", root, "--json"]) == 0
    low = [p["confidence"] for p in json.loads(capsys.readouterr().out)["proposals"]]
    assert low == sorted(low) and low[0] < low[-1]
    assert cli.main(["library", "proposals", "--box", root, "--json"]) == 0
    assert [p["confidence"] for p in json.loads(capsys.readouterr().out)["proposals"]] == sorted(low, reverse=True)


# --- How a folder writes its dates (ticket 20261207-03) -----------------------------------------------------------


def _bills(folder: Path, days: tuple[tuple[int, int], ...]) -> None:
    for month, day in days:
        _pdf(folder / f"(7731custbi)ll{month:02d}{day:02d}2024 (Banco Atlântico) [Statement].pdf", f"Bill {month}/{day}")


def test_a_date_that_could_be_either_way_is_settled_by_how_the_rest_of_the_folder_writes_them(box: Box, tmp_path: Path) -> None:
    folder = tmp_path / "bills"
    _bills(folder, ((4, 18), (7, 13), (2, 14), (10, 11)))  # (the first three can only be month first)
    scan(box, folder)
    analyze(box, folder, ocr=False)
    found = _proposals(box)
    ambiguous = found["(7731custbi)ll10112024 (Banco Atlântico) [Statement].pdf"]
    assert ambiguous["parts"]["date"] == "2024-10-11"  # (October 11th, as its neighbours are written)
    assert any("other names in the folder" in row["note"] for row in ambiguous["evidence"] if row["part"] == "date")
    assert found["(7731custbi)ll04182024 (Banco Atlântico) [Statement].pdf"]["parts"]["date"] == "2024-04-18"


def test_with_nothing_to_learn_from_it_stays_a_year_and_a_setting_settles_it(box: Box, tmp_path: Path) -> None:
    folder = tmp_path / "bills"
    _bills(folder, ((10, 11), (5, 11)))  # (both could be either)
    scan(box, folder)
    analyze(box, folder, ocr=False)
    assert {p["parts"]["date"] for p in _proposals(box).values()} == {"2024"}
    settings.save(box, {"documents.date_order": "dmy"})
    analyze(box, folder, ocr=False, redo=True)
    assert {p["parts"]["date"] for p in _proposals(box).values()} == {"2024-11-10", "2024-11-05"}
    settings.save(box, {"documents.date_order": "mdy"})
    analyze(box, folder, ocr=False, redo=True)
    assert {p["parts"]["date"] for p in _proposals(box).values()} == {"2024-10-11", "2024-05-11"}


def test_the_setting_is_one_of_auto_month_first_or_day_first(box: Box) -> None:
    assert settings.load(box)["documents.date_order"] == "auto"
    with pytest.raises(Exception):
        settings.save(box, {"documents.date_order": "ymd"})
