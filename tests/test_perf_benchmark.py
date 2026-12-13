"""Smoke test for the synthetic performance benchmark harness (PerfPhaseA ticket 20261210-01)."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from perf_benchmark import EXPECTED_STAGES, format_table, run_benchmark


def test_synthetic_benchmark_runs_smoke_scale_and_reports_all_stages(tmp_path: Path) -> None:
    report = run_benchmark(
        tmp_path,
        people=12,
        threads=24,
        messages_per_thread=2,
        attachments=12,
        pdfs=10,
        found_names=8,
        workers=2,
    )
    assert set(EXPECTED_STAGES).issubset(report["timings"].keys())
    for stage in EXPECTED_STAGES:
        assert isinstance(report["timings"][stage], float)
        assert report["timings"][stage] >= 0.0
    assert report["counts"]["people"] >= 12
    assert report["counts"]["mail_threads"] == 24
    assert report["counts"]["documents"] == 10
    assert report["counts"]["chunks"] >= 10
    assert report["counts"]["hits_documents"] >= 1
    assert report["counts"]["hits_text"] >= 1
    table = format_table(report)
    assert "publish_initial" in table
    assert "publish_incremental_3" in table
