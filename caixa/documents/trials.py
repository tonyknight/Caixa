"""Summary trials (PDF-Maintenance R19, R20, D5, D6): try a model on a few documents before it is kept.

A trial asks a model on this computer (Apple Intelligence, or the endpoint in Settings; `provider` and `model`
choose for one trial) to read up to `MOST` chosen documents, as many at once as the Workers setting, and keeps
what came back in a private sidecar, `.caixa/work/documents/trials.sqlite`: for each document the summary, the
model's own date and author when their quotes were found on the page, and whether they agree with the document's
name. **Nothing is written to the documents.** The person reads the rows, may try another model on the same
documents, and `keep` then adds only the summary (and which model wrote it) to the documents they choose,
without asking the model again. A summary never changes a document's name, date, author, tags, type, category
or place.
"""

from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Callable, Iterator, Optional, Sequence

from caixa import settings, summaries
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.documents import enrich, records
from caixa.documents.limits import Limits
from caixa.parallel import in_parallel

#: The most documents one trial reads.
MOST = 100
PROVIDERS = ("apple", "endpoint")
#: This many failures in a row end a trial (the model is not answering).
FAILURES = 5

SCHEMA = """
CREATE TABLE IF NOT EXISTS trials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    made_at TEXT NOT NULL,
    requested INTEGER NOT NULL,
    seconds REAL,
    status TEXT NOT NULL DEFAULT 'running'
);
CREATE TABLE IF NOT EXISTS rows (
    trial_id INTEGER NOT NULL REFERENCES trials (id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    summary TEXT,
    model_date TEXT,
    model_author TEXT,
    date_agrees INTEGER,
    author_agrees INTEGER,
    seconds REAL,
    error TEXT,
    kept INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (trial_id, item_id)
);
"""


class TrialError(ValueError):
    """The trial cannot be made or kept (the message says why)."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Trials:
    """The trial sidecar, open. Use `Trials.open(box)` as a context manager."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db

    @classmethod
    def exists(cls, box: Box) -> bool:
        return (box.caixa_dir / "work" / "documents" / "trials.sqlite").is_file()

    @classmethod
    def open(cls, box: Box, read_only: bool = False) -> "Trials":
        if read_only:
            path = (box.caixa_dir / "work" / "documents" / "trials.sqlite").resolve()
            if not path.is_file():  # (asking about trials makes none: there are none)
                empty = sqlite3.connect(":memory:")
                empty.row_factory = sqlite3.Row
                empty.executescript(SCHEMA)
                return cls(empty)
            db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            return cls(db)
        folder = box.work_dir("documents")  # (private: only its owner opens it)
        path = folder / "trials.sqlite"
        os.close(os.open(path, os.O_RDWR | os.O_CREAT, 0o600))
        try:
            path.chmod(0o600)
        except OSError:
            pass
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        return cls(db)

    def __enter__(self) -> "Trials":
        return self

    def __exit__(self, *_: Any) -> None:
        self.db.commit()
        self.db.close()

    def create(self, provider: str, model: str, requested: int) -> int:
        made = self.db.execute(
            "INSERT INTO trials (provider, model, made_at, requested) VALUES (?, ?, ?, ?)",
            (provider, model, _now(), requested),
        )
        self.db.commit()
        return int(made.lastrowid or 0)

    def add_row(self, trial: int, item_id: str, **values: Any) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO rows (trial_id, item_id, summary, model_date, model_author, date_agrees, "
            "author_agrees, seconds, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (trial, item_id, values.get("summary"), values.get("model_date"), values.get("model_author"),
             values.get("date_agrees"), values.get("author_agrees"), values.get("seconds"), values.get("error")),
        )  # fmt: skip
        self.db.commit()

    def finish(self, trial: int, status: str, seconds: float) -> None:
        self.db.execute("UPDATE trials SET status = ?, seconds = ? WHERE id = ?", (status, round(seconds, 2), trial))
        self.db.commit()

    def trial(self, trial: int) -> Optional[dict[str, Any]]:
        row = self.db.execute("SELECT * FROM trials WHERE id = ?", (int(trial),)).fetchone()
        return dict(row) if row else None

    def rows(self, trial: int) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute("SELECT * FROM rows WHERE trial_id = ? ORDER BY rowid", (int(trial),))]

    def trials(self) -> list[dict[str, Any]]:
        """Every trial, newest first, with its rows, how many were kept and how often the model's date and author
        agreed with the names (`agreement`)."""
        found = []
        for row in self.db.execute("SELECT * FROM trials ORDER BY id DESC"):
            one = dict(row)
            sums = self.db.execute(
                "SELECT COUNT(*) AS n, COALESCE(SUM(kept), 0) AS kept, "
                "COALESCE(SUM(date_agrees IS NOT NULL), 0) AS d_of, COALESCE(SUM(date_agrees = 1), 0) AS d_ok, "
                "COALESCE(SUM(author_agrees IS NOT NULL), 0) AS a_of, COALESCE(SUM(author_agrees = 1), 0) AS a_ok "
                "FROM rows WHERE trial_id = ?",
                (one["id"],),
            ).fetchone()
            one.update(
                rows=int(sums["n"]), kept=int(sums["kept"]),
                agreement={"date": {"agree": int(sums["d_ok"]), "of": int(sums["d_of"])},
                           "author": {"agree": int(sums["a_ok"]), "of": int(sums["a_of"])}},
            )  # fmt: skip
            found.append(one)
        return found

    def mark_kept(self, trial: int, item_ids: Sequence[str]) -> None:
        for item in item_ids:
            self.db.execute("UPDATE rows SET kept = 1 WHERE trial_id = ? AND item_id = ?", (int(trial), item))
        self.db.commit()


def _values(box: Box, provider: Optional[str], model: Optional[str]) -> dict[str, Any]:
    """The settings for one trial: the provider (and the endpoint's model) chosen for it over the saved ones."""
    values = dict(settings.load(box))
    if provider:
        values["summaries.provider"] = provider
    if model:
        values["summaries.model"] = model
    return values


def _agree(name_date: Optional[str], model_date: Optional[str], name_author: Optional[str], model_author: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    from caixa.documents.organized import compatible
    from caixa.documents.reconcile import _same_author

    date = int(compatible(str(name_date), str(model_date))) if name_date and model_date else None
    author = int(_same_author(str(name_author), str(model_author))) if name_author and model_author else None
    return date, author


Item = tuple[str, Optional[enrich.DocumentInput], Optional[str], Optional[str], Optional[str]]


def run_trial(
    box: Box,
    item_ids: Sequence[str],
    provider: Optional[str] = None,
    model: Optional[str] = None,
    progress: Callable[[Progress], None] = lambda step: None,
    limits: Optional[Limits] = None,
) -> dict[str, Any]:
    """Try the model on these documents (at most `MOST`); returns the `trial`, its `provider` and `model`, `done`,
    `remaining`, `stopped_by`, `workers` and `seconds`. When no model can be used, no trial is made and `reason` and
    `message` say why. `TrialError` for a choice that cannot be a trial."""
    chosen = list(dict.fromkeys(str(i) for i in item_ids))
    if not chosen:
        raise TrialError("Choose the documents to try the model on.")
    if len(chosen) > MOST:
        raise TrialError(f"A trial reads at most {MOST} documents; {len(chosen)} were chosen.")
    if provider and provider not in PROVIDERS:
        raise TrialError(f"The provider is one of {', '.join(PROVIDERS)}.")
    limits = limits or Limits()
    limits.start()
    values = _values(box, provider, model)
    try:
        client, info = enrich.provider(values)
    except enrich.EnrichUnavailable as unavailable:
        return {"reason": unavailable.reason, "message": unavailable.message, "done": 0, "remaining": len(chosen), "stopped_by": "unavailable"}
    workers = max(1, int(values.get("workers") or 1))
    began = time.monotonic()
    result: dict[str, Any] = {"provider": info["provider"], "model": info["model"], "workers": workers}
    state = {"done": 0, "failures": 0, "in_a_row": 0, "stopped": False}
    try:
        with Trials.open(box) as trials:
            trial = trials.create(str(info["provider"]), str(info["model"]), len(chosen))

            def items() -> Iterator[Item]:
                for item_id in chosen:
                    with box.master(read_only=True) as master:
                        try:
                            found = records.get_document(master, item_id)
                        except KeyError:
                            yield item_id, None, None, None, "there is no such document"
                            continue
                        document = enrich._input(master, item_id)  # noqa: SLF001
                    name_date, name_author = (found.get("date") or None), (found.get("author") or None)
                    if not any(text.strip() for _, text in document.pages):
                        yield item_id, None, name_date, name_author, "it has no text yet: read its scans first (OCR)"
                    else:
                        yield item_id, document, name_date, name_author, None

            def ask(item: Item) -> dict[str, Any]:
                item_id, document, _, _, problem = item
                if document is None:
                    return {"error": problem}
                began_one = time.monotonic()
                try:
                    found = enrich.read(client, document, int(info["budget"]), second_look=False)
                except enrich.TranslationError as failure:
                    return {"error": str(failure) or "the model did not answer"}
                if not found.ok:
                    return {"error": found.error or "the model's answer could not be used"}
                return {"answer": found.answer, "seconds": round(time.monotonic() - began_one, 2)}

            def save(item: Item, future: Any) -> None:
                item_id, document, name_date, name_author, _ = item
                seen = future.result()
                state["done"] += 1
                if "answer" not in seen:
                    state["in_a_row"] += 1
                    trials.add_row(trial, item_id, error=seen["error"])
                else:
                    state["in_a_row"] = 0
                    answer = seen["answer"]
                    date = answer.get("date") if isinstance(answer.get("date"), dict) else {}
                    author = answer.get("author") if isinstance(answer.get("author"), dict) else {}
                    model_date = date.get("value") if date.get("verified") else None  # (only what its page shows)
                    model_author = author.get("name") if author.get("verified") else None
                    agrees = _agree(name_date, model_date, name_author, model_author)
                    trials.add_row(
                        trial, item_id, summary=" ".join(str(answer.get("summary") or "").split()) or None,
                        model_date=model_date, model_author=model_author, date_agrees=agrees[0],
                        author_agrees=agrees[1], seconds=seen["seconds"],
                    )  # fmt: skip
                progress(Progress("trying", state["done"], len(chosen), document.filename if document else item_id))
                if state["in_a_row"] >= FAILURES:
                    state["stopped"] = True

            def stop() -> Optional[str]:
                return "failures" if state["stopped"] else limits.reached()

            in_parallel(limits.draw(items()), ask, save, workers=workers, stop=stop)
            trials.finish(trial, "stopped" if state["stopped"] else "done", time.monotonic() - began)
    finally:
        enrich.close(client)
    outcome = limits.outcome(len(chosen))
    if state["stopped"]:
        outcome["stopped_by"] = "failures"
    return {**result, "trial": trial, "seconds": round(time.monotonic() - began, 2), **outcome}


def keep(box: Box, trial: int, item_ids: Optional[Sequence[str]] = None) -> dict[str, Any]:
    """Add the summaries of a trial to its documents (those named, or every row that has one): only `summary` and
    `summary_model`, the trial's words, with no model asked. `TrialError` when there is no such trial."""
    from dataclasses import replace

    with Trials.open(box) as trials:
        found = trials.trial(trial)
        if found is None:
            raise TrialError(f"There is no such trial ({trial}).")
        wanted = set(item_ids) if item_ids is not None else None
        rows = [r for r in trials.rows(trial) if r["summary"] and not r["error"] and (wanted is None or r["item_id"] in wanted)]
        done: list[str] = []
        with box.master() as master:
            for row in rows:
                try:
                    record = records.load_record(master, row["item_id"])
                except KeyError:
                    continue
                records.save_document(
                    master, replace(record, summary=summaries._cut(str(row["summary"])), summary_model=str(found["model"])), None  # noqa: SLF001
                )
                done.append(row["item_id"])
        trials.mark_kept(trial, done)
    return {"kept": len(done), "trial": int(trial), "model": str(found["model"])}


__all__ = ["MOST", "TrialError", "Trials", "keep", "run_trial"]
