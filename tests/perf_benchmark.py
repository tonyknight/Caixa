"""Synthetic performance benchmark harness for PerfPhaseA (R1).

Builds a deterministic synthetic box (identities, WhatsApp & Mail conversations, PNG attachments,
PDFs with page text/tags/authors/embeddings, and pending found names) and measures wall times for
Caixa's core authoring, linking, maintenance, and search paths.

Usage:
    PYTHONUNBUFFERED=1 .venv/bin/python tests/perf_benchmark.py --people 200 --threads 600 --pdfs 200 --workers 4
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CHATTR_TESTS = ROOT / "tools" / "chattr" / "tests"
CHATTR_SRC = ROOT / "tools" / "chattr" / "src"
for entry in (str(CHATTR_TESTS), str(CHATTR_SRC), str(ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from bigbox import SUBJECTS, name_of  # noqa: E402
from chattr import blobs, commands  # noqa: E402
from chattr.database_manager import DatabaseManager  # noqa: E402
from chattr.records import AttachmentRecord, ConversationRecord, MessageRecord  # noqa: E402
from fixtures import family  # noqa: E402

from caixa import settings as box_settings  # noqa: E402
from caixa import textsearch  # noqa: E402
from caixa.box import Box  # noqa: E402
from caixa.collectors.chattr import INCOMING, MAIL_ATTACHMENTS, MESSAGES, WhatsApp, _Chattr  # noqa: E402
from caixa.documents import maintenance, records  # noqa: E402
from caixa.documents import search as doc_search  # noqa: E402
from caixa.documents.people import link_documents  # noqa: E402
from caixa.identities import names as id_names  # noqa: E402

EXPECTED_STAGES = (
    "publish_initial",
    "publish_incremental_3",
    "publish_index_only",
    "link_documents",
    "list_names",
    "maintenance",
    "search_documents",
    "search_text",
)

CATEGORIES = ("family", "friends", "business", "acquaintance", None)
TYPES = ("statement", "invoice", "letter", "receipt", "contract")
TAGS = ("Taxes", "Insurance", "Travel", "Health", "Home", "Car")


def _png_bytes(seed: int) -> bytes:
    """Create a tiny valid non-1x1 RGB PNG whose bytes vary deterministically by `seed`."""
    image = Image.new("RGB", (48, 48), (seed % 251, (seed * 7) % 251, (seed * 13) % 251))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _unit_vector(seed: int, dims: int = 64) -> np.ndarray:
    vec = np.zeros(dims, dtype=np.float32)
    vec[seed % dims] = 1.0
    vec[(seed * 3 + 1) % dims] = 0.5
    norm = float(np.linalg.norm(vec)) or 1.0
    return (vec / norm).astype(np.float32)


def build_synthetic_box(
    root: Path,
    *,
    people: int = 200,
    threads: int = 600,
    messages_per_thread: int = 3,
    attachments: int = 120,
    pdfs: int = 200,
    found_names: int = 80,
    workers: int = 4,
) -> Box:
    """Create a synthetic box populated with messages, mail, attachments, PDFs, and chunks."""
    box_root = root / "PerfBox"
    box = Box.create(box_root, name="Perf Benchmark Box")
    box_settings.save(box, {"workers": workers})

    chattr_root = box.work_dir("chattr")
    chattr_settings = _Chattr()._settings(chattr_root)
    db_path = commands.central_database(chattr_settings)
    mail_stage = box.caixa_dir / INCOMING / MAIL_ATTACHMENTS
    msg_stage = box.caixa_dir / INCOMING / MESSAGES
    mail_stage.mkdir(parents=True, exist_ok=True)
    msg_stage.mkdir(parents=True, exist_ok=True)

    # Pre-build a small pool of distinct valid PNGs so attachment generation stays fast.
    png_pool_size = min(max(attachments, 1), 64)
    mail_blobs = [blobs.store_by_hash(mail_stage, _png_bytes(i + 1), ".png") for i in range(png_pool_size)]
    msg_blobs = [blobs.store_by_hash(msg_stage, _png_bytes(i + 1000), ".png") for i in range(png_pool_size)]

    names = [name_of(i) for i in range(people)]
    with box.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        for i, name in enumerate(names):
            pid = master.add_person(name)
            cat = CATEGORIES[i % len(CATEGORIES)]
            if cat:
                master.set_category([pid], cat)
            master.add_alias(pid, f"{name.split()[0].lower()}{i}@example.com", "email", service="Mail")
            master.add_alias(pid, f"@{name.split()[0].lower()}{i}", "username", service="Instagram")

        for n in range(pdfs):
            year, month, day = 2012 + n % 14, 1 + n % 12, 1 + n % 27
            author = names[n % len(names)]
            item_id, _ = records.save_document(
                master,
                records.DocumentRecord(
                    format="pdf",
                    original_filename=f"scan_{n:04d}.pdf",
                    source_sha256=f"{n:064x}",
                    archived_sha256=f"{n:064x}",
                    size=2048 + n,
                    pages=2,
                    file_path=f"Documents/PDF/{year}/{author}/({year}-{month:02d}-{day:02d}) Statement {n}.pdf",
                    title=f"{TYPES[n % len(TYPES)].capitalize()} number {n}",
                    author=author,
                    type=TYPES[n % len(TYPES)],
                    date=f"{year}-{month:02d}-{day:02d}",
                    date_precision="day",
                    ocr_status="needs_ocr" if n % 5 == 0 else "not_needed",
                    ai_status="pending" if n % 4 == 0 else "completed",
                    summary=f"Lisbon statement {n} summary for {author}.",
                    summary_model="stand-in" if n % 4 != 0 else None,
                ),
                None,
            )
            records.set_pages(
                master,
                item_id,
                [
                    records.PageText(1, f"Lisbon statement {n} account summary for {author}.", page_class="needs_ocr" if n % 5 == 0 else "text"),
                    records.PageText(2, f"Payment confirmation {n} amount EUR {10 + n % 90}.00.", page_class="text"),
                ],
            )
            records.set_tags(master, item_id, [TAGS[n % len(TAGS)], TAGS[(n + 2) % len(TAGS)]], "user")
            if n % 2 == 0:
                org_name = (
                    f"({year}-{month:02d}-{day:02d}) Statement {n} ({author}) "
                    f"[{TAGS[n % len(TAGS)]}] [{names[(n + 1) % len(names)]}].pdf"
                )
                master.connection.execute(
                    "INSERT INTO document_fields (item_id, field, value, source, state) "
                    "VALUES (?, 'organized', ?, 'original_filename', 'applied')",
                    (item_id, org_name),
                )
            records.add_run(
                master,
                item_id,
                "ocr" if n % 5 == 0 else "enrich",
                "ok",
                report={"seconds": 1.25, "pages": 2},
            )
            for page_no in (1, 2):
                vec = _unit_vector(n * 2 + page_no)
                master.connection.execute(
                    "INSERT INTO chunks (item_id, page, start, end, text, embedding, embedding_model) "
                    "VALUES (?, ?, 0, 60, ?, ?, ?)",
                    (
                        item_id,
                        page_no,
                        f"Lisbon statement {n} page {page_no} details for {author}.",
                        vec.tobytes(),
                        "stand-in-embed",
                    ),
                )

        # Pending found names (authors & tags) to exercise identities.names.list_names()
        for f in range(found_names):
            fname = f"Unknown Issuer {f:03d}" if f % 2 == 0 else f"{names[f % len(names)].split()[0]} Corp {f}"
            cur = master.connection.execute(
                "INSERT OR IGNORE INTO found_names (name, normalized, source, status, created_at) "
                "VALUES (?, ?, 'author', 'pending', '2026-12-01T00:00:00+00:00')",
                (fname, fname.casefold()),
            )
            fid = cur.lastrowid
            if fid and pdfs:
                target_item = f"pdf:{(f % pdfs):064x}"
                master.connection.execute(
                    "INSERT OR IGNORE INTO found_name_items (found_name_id, item_id, role) "
                    "VALUES (?, ?, 'author')",
                    (fid, target_item),
                )
        master.commit()

    att_remaining = attachments
    with DatabaseManager(db_path) as db:
        for i, name in enumerate(names):
            msgs = []
            for k in range(messages_per_thread):
                atts: tuple[AttachmentRecord, ...] = ()
                if att_remaining > 0 and k == 0 and i % 2 == 0:
                    sha, rel = msg_blobs[i % len(msg_blobs)]
                    atts = (
                        AttachmentRecord(
                            sha256=sha,
                            original_filename=f"photo_{i}.png",
                            mime_type="image/png",
                            size=128,
                            storage_path=rel,
                        ),
                    )
                    att_remaining -= 1
                msgs.append(
                    MessageRecord(
                        timestamp=family.at(2016 + (i + k) % 9, 1 + k % 12, 1 + (i + k) % 27, 9, k % 60),
                        sender=name,
                        sender_name=name,
                        body=f"Hello from Lisbon {i} message {k}",
                        attachments=atts,
                    )
                )
            db.upsert(ConversationRecord("WhatsApp", f"wa-{i}", name=name), msgs)

        for m in range(threads):
            account = ("Gmail", "Work")[m % 2]
            who = names[m % len(names)]
            email = f"{who.split()[0].lower()}{m % len(names)}@example.com"
            mail_msgs = []
            for k in range(messages_per_thread):
                atts = ()
                if att_remaining > 0 and k == 0:
                    sha, rel = mail_blobs[m % len(mail_blobs)]
                    atts = (
                        AttachmentRecord(
                            sha256=sha,
                            original_filename=f"inline_{m}.png",
                            mime_type="image/png",
                            size=128,
                            storage_path=rel,
                        ),
                    )
                    att_remaining -= 1
                mail_msgs.append(
                    MessageRecord(
                        timestamp=family.at(2015 + (m + k) % 10, 1 + (m + k) % 12, 1 + m % 27, 11, k % 60),
                        sender=email,
                        sender_name=who,
                        body=f"Lisbon mail thread {m} message {k} details.",
                        content_type="email",
                        source_id=f"<msg-{m}-{k}@perf.example.com>",
                        mail_headers={"labels": ["Inbox"] if m % 3 else ["Inbox", "Receipts"]},
                        service_specific={"account": account},
                        attachments=atts,
                    )
                )
            db.upsert(
                ConversationRecord("Mail", f"thread-{m}", name=f"{SUBJECTS[m % len(SUBJECTS)]} {m}"),
                mail_msgs,
            )
        db._db.execute(
            "UPDATE handles SET person = COALESCE(display_name, identifier) WHERE person IS NULL"
        )
        db.commit()

    return box


def run_benchmark(
    root: Path,
    *,
    people: int = 200,
    threads: int = 600,
    messages_per_thread: int = 3,
    attachments: int = 120,
    pdfs: int = 200,
    found_names: int = 80,
    workers: int = 4,
) -> dict[str, Any]:
    """Run all benchmark stages on a freshly built synthetic box and return timings."""
    timings: dict[str, float] = {}
    t_build = time.perf_counter()
    box = build_synthetic_box(
        root,
        people=people,
        threads=threads,
        messages_per_thread=messages_per_thread,
        attachments=attachments,
        pdfs=pdfs,
        found_names=found_names,
        workers=workers,
    )
    timings["build_fixture"] = round(time.perf_counter() - t_build, 4)

    collector = WhatsApp()
    silent = lambda _p: None

    # 0. Identity / document linking on fresh unlinked authors & organized tags
    t0 = time.perf_counter()
    link_documents(box, announce=False)
    timings["link_documents"] = round(time.perf_counter() - t0, 4)

    # 1. Initial full publish (filing + rendering + sync_chattr + documents + index)
    t0 = time.perf_counter()
    res_initial = collector.refresh(box, scope="pages", progress=silent)
    timings["publish_initial"] = round(time.perf_counter() - t0, 4)

    # 2. Incremental 3-page redraw (modify 3 conversations, leave all others unchanged)
    db_path = commands.central_database(_Chattr()._settings(box.work_dir("chattr")))
    with DatabaseManager(db_path) as db:
        for idx in range(min(3, people)):
            conv_id = ConversationRecord("WhatsApp", f"wa-{idx}", name=name_of(idx)).id
            db.upsert(
                ConversationRecord("WhatsApp", f"wa-{idx}", name=name_of(idx)),
                [
                    MessageRecord(
                        timestamp=family.at(2025, 6, 15, 12, idx),
                        sender=name_of(idx),
                        sender_name=name_of(idx),
                        body=f"Updated message for incremental benchmark {idx}",
                    )
                ],
            )
            _ = conv_id
        db._db.execute(
            "UPDATE handles SET person = COALESCE(display_name, identifier) WHERE person IS NULL"
        )
        db.commit()

    t0 = time.perf_counter()
    collector.refresh(box, scope="pages", progress=silent)
    timings["publish_incremental_3"] = round(time.perf_counter() - t0, 4)

    # 3. Index-only refresh
    t0 = time.perf_counter()
    collector.refresh(box, scope="index", progress=silent)
    timings["publish_index_only"] = round(time.perf_counter() - t0, 4)

    # 5. Found names listing
    with box.master() as master:
        t0 = time.perf_counter()
        listed_names = id_names.list_names(master)
        timings["list_names"] = round(time.perf_counter() - t0, 4)

    # 6. Maintenance queues + per-identity groups + readiness
    t0 = time.perf_counter()
    maint_docs = maintenance.candidates(box, "text")
    maintenance.candidates(box, "reading")
    maint_groups = maintenance.groups(box, "text")
    maintenance.readiness(box)
    timings["maintenance"] = round(time.perf_counter() - t0, 4)

    # 7 & 8. Search (documents hybrid + full-text messages/mail)
    query_vec = _unit_vector(1).tolist()
    with box.master() as master:
        t0 = time.perf_counter()
        doc_hits = doc_search.search(
            master,
            "Lisbon statement",
            model="stand-in-embed",
            embed=lambda _texts: [query_vec],
            limit=20,
        )
        timings["search_documents"] = round(time.perf_counter() - t0, 4)

        t0 = time.perf_counter()
        text_hits = textsearch.search_text(master, "Lisbon", limit=50)
        timings["search_text"] = round(time.perf_counter() - t0, 4)

        doc_count = int(master.connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
        chunk_count = int(master.connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
        item_count = int(master.connection.execute("SELECT COUNT(*) FROM items").fetchone()[0])

    return {
        "config": {
            "people": people,
            "threads": threads,
            "messages_per_thread": messages_per_thread,
            "attachments": attachments,
            "pdfs": pdfs,
            "found_names": found_names,
            "workers": workers,
        },
        "counts": {
            "people": people,
            "mail_threads": threads,
            "pages": res_initial.pages,
            "items": item_count,
            "documents": doc_count,
            "chunks": chunk_count,
            "pending_names": len(listed_names),
            "maint_text_candidates": len(maint_docs.get("candidates", [])),
            "maint_groups": len(maint_groups.get("groups", [])),
            "hits_documents": len(doc_hits),
            "hits_text": len(text_hits),
        },
        "timings": timings,
    }


def format_table(report: dict[str, Any]) -> str:
    lines = ["| Stage | Seconds |", "| --- | ---: |"]
    for key, val in report["timings"].items():
        lines.append(f"| {key} | {val:.4f} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Caixa synthetic performance benchmark.")
    parser.add_argument("--people", type=int, default=200)
    parser.add_argument("--threads", type=int, default=600)
    parser.add_argument("--messages-per-thread", type=int, default=3)
    parser.add_argument("--attachments", type=int, default=120)
    parser.add_argument("--pdfs", type=int, default=200)
    parser.add_argument("--found-names", type=int, default=80)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--json", action="store_true", help="Print JSON output only")
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix="caixa-perf-") as tmp:
        report = run_benchmark(
            Path(tmp),
            people=args.people,
            threads=args.threads,
            messages_per_thread=args.messages_per_thread,
            attachments=args.attachments,
            pdfs=args.pdfs,
            found_names=args.found_names,
            workers=args.workers,
        )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(json.dumps(report["config"]))
        print(json.dumps(report["counts"]))
        print(format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
