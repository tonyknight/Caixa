"""Query-count, SQLite limit, and streaming SHA-256 regression tests (PerfPhaseA ticket 20261210-03)."""

from __future__ import annotations

from pathlib import Path

import pytest

from caixa.box import Box
from caixa.documents import people as doc_people
from caixa.documents import records
from caixa.identities import authors as id_authors
from caixa.identities import names as id_names
from caixa.identities import tags as id_tags

NOW = "2026-12-10T00:00:00+00:00"


def test_sync_authors_and_tags_build_name_map_once_per_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    box = Box.create(tmp_path / "Box", name="Sync")
    calls = 0
    real_names = doc_people._names

    def counted(master):
        nonlocal calls
        calls += 1
        return real_names(master)

    monkeypatch.setattr(doc_people, "_names", counted)

    with box.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        for i in range(25):
            pid = master.add_person(f"Person {i:02d}")
            master.add_alias(pid, f"Alias {i:02d}", "name")
        for j in range(30):
            author = f"Unknown Author {j:02d}" if j % 2 else f"Person {j % 25:02d}"
            item_id, _ = records.save_document(
                master,
                records.DocumentRecord(
                    format="pdf",
                    original_filename=f"doc_{j}.pdf",
                    source_sha256=f"{j:064x}",
                    size=100,
                    file_path=f"Documents/PDF/2024/{author}/(2024-01-01) Doc {j}.pdf",
                    title=f"Doc {j}",
                    author=author,
                    date="2024-01-01",
                    date_precision="day",
                ),
                None,
            )
            org = f"(2024-01-01) Doc {j} ({author}) [Person {j % 25:02d}] [Tag{j:02d}].pdf"
            master.connection.execute(
                "INSERT INTO document_fields (item_id, field, value, source, state) "
                "VALUES (?, 'organized', ?, 'original_filename', 'applied')",
                (item_id, org),
            )
        master.commit()

        calls = 0
        id_authors.sync_authors(master)
        assert calls <= 1
        calls = 0
        id_tags.sync_tags(master)
        assert calls <= 1


def test_list_names_batches_queries_and_preserves_matching_semantics(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Names")
    with box.master() as master:
        owner = master.add_person("Maria Costa", is_owner=True)
        p1 = master.add_person("Banco Atlântico")
        p2 = master.add_person("Ana Costa")
        master.add_alias(p2, "anacosta", "username", service="instagram")
        for i in range(35):
            pid = master.add_person(f"Extra Person {i:02d}")
            master.add_alias(pid, f"Extra Alias {i:02d}", "name")

        # Pending found names covering exact, username, suffix, close, shared-item, and unmatched
        entries = [
            ("Banco Atlântico", "author"),
            ("@anacosta", "follower"),
            ("Banco Atlântico SA", "author"),
            ("Ana", "author"),
            ("Totally Unknown Org", "author"),
            ("Pending Tag", "filename_tag"),
        ] + [(f"Unmatched Co {i:02d}", "author") for i in range(30)]
        for idx, (fname, src) in enumerate(entries):
            cur = master.connection.execute(
                "INSERT INTO found_names (name, normalized, source, status, created_at) "
                "VALUES (?, ?, ?, 'pending', ?)",
                (fname, f"norm-{idx}-{fname.casefold()}", src, NOW),
            )
            fid = int(cur.lastrowid or 0)
            item_id = f"pdf:{idx:064x}"
            master.connection.execute(
                "INSERT INTO items (id, type, collector, timestamp_utc, content_hash, file_path) "
                "VALUES (?, 'document', 'pdf', ?, ?, ?)",
                (item_id, NOW, f"h{idx}", f"Documents/PDF/2024/X/{idx}.pdf"),
            )
            master.connection.execute(
                "INSERT INTO documents (item_id, format, original_filename, source_sha256, size, "
                "created_at, updated_at) VALUES (?, 'pdf', ?, ?, 10, ?, ?)",
                (item_id, f"{idx}.pdf", f"{idx:064x}", NOW, NOW),
            )
            master.connection.execute(
                "INSERT INTO found_name_items (found_name_id, item_id, role) VALUES (?, ?, 'author')",
                (fid, item_id),
            )
            if fname == "Totally Unknown Org":
                master.connection.execute(
                    "INSERT INTO item_people (item_id, person_id, role) VALUES (?, ?, 'named')",
                    (item_id, p1),
                )
        # Ensure owner doesn't break anything
        assert owner > 0
        master.commit()

        queries: list[str] = []
        master.connection.set_trace_callback(queries.append)
        try:
            listed = id_names.list_names(master)
            followers = id_names.list_names(master, source="follower")
        finally:
            master.connection.set_trace_callback(None)

        by_name = {row["name"]: row for row in listed}
        assert by_name["Banco Atlântico"]["best"]["person_id"] == p1
        assert by_name["Banco Atlântico"]["best"]["sure"] is True
        assert by_name["Banco Atlântico SA"]["best"]["person_id"] == p1
        assert by_name["Banco Atlântico SA"]["best"]["sure"] is True
        assert by_name["Ana"]["best"]["person_id"] == p2
        assert by_name["Ana"]["best"]["reason"] == "close to it"
        assert by_name["Totally Unknown Org"]["best"]["person_id"] == p1
        assert "with it on 1 item" == by_name["Totally Unknown Org"]["best"]["reason"]
        assert followers[0]["best"]["person_id"] == p2
        assert followers[0]["best"]["reason"] == "the same name (username)"
        # Batched queries (not N+1 per person or per found name)
        assert len(queries) <= 20

        target_id = by_name["Banco Atlântico"]["id"]
        single = id_names.list_names(master, status=None, found_id=target_id)
        assert single == [by_name["Banco Atlântico"]]
        only_p1 = master.summary(person_id=p1)
        assert len(only_p1) == 1 and only_p1[0]["id"] == p1
