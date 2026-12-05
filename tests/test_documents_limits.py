"""Time-boxed jobs (PDF-Maintenance ticket 20261205-02, R2): OCR and reading take `max_minutes` and
`max_documents`, stop cleanly between documents, say what is left, and the next run takes it."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from caixa.documents.pdf import ocr
from pdf_family import PdfFamily

needs_ocr = pytest.mark.skipif(not ocr.tools().ready, reason="OCR tools missing here")


# --- Limits (T01) -------------------------------------------------------------------------------------------


def test_documents_are_counted_as_they_start_and_the_limit_is_exact() -> None:
    from caixa.documents.limits import Limits

    limits = Limits(max_documents=2)
    limits.start()
    drawn = []
    for item in limits.draw(iter("abcde")):  # (what `in_parallel` does: ask `reached` before each draw)
        drawn.append(item)
        if limits.reached():
            break
    assert drawn == ["a", "b"] and limits.reached() == "documents" and limits.started == 2


def test_minutes_pass_on_the_clock_given() -> None:
    from caixa.documents.limits import Limits

    now = [1000.0]
    limits = Limits(max_minutes=2, clock=lambda: now[0])
    limits.start()
    assert limits.reached() is None
    now[0] += 119
    assert limits.reached() is None
    now[0] += 2
    assert limits.reached() == "minutes"


def test_no_limit_never_stops_and_a_run_says_how_it_ended() -> None:
    from caixa.documents.limits import Limits

    limits = Limits()
    limits.start()
    assert list(limits.draw(iter(range(1000)))) == list(range(1000)) and limits.reached() is None
    assert limits.outcome(chosen=1000) == {"done": 1000, "remaining": 0, "stopped_by": "finished"}
    capped = Limits(max_documents=3)
    capped.start()
    list(capped.draw(iter(range(3))))
    assert capped.outcome(chosen=10) == {"done": 3, "remaining": 7, "stopped_by": "documents"}
