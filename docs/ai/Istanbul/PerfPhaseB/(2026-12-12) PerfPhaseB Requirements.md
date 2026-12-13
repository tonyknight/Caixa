---
hierarchy:
- Istanbul
- PerfPhaseB
last_reviewed: 2026-12-12
focus: "Unified, incremental, privacy-aware cross-domain retrieval store (.caixa/index.sqlite + usearch mmap sidecars) powering Stage 2's custom local personal LLM and Phase C's low-RAM Rust server"
status: approved 2026-12-12 (execution deferred until Obsidian, Photos, and Video collectors land)
---

# PerfPhaseB Requirements

> **Execution gate:** This specification and its tickets are approved for planning on `working` and **held from execution** until the Phase 1.5+ **Obsidian/Markdown**, **Photos**, and **Videos** collectors are implemented and validated on real data. When ready to execute, branch `2026-Istanbul/PerfPhaseB` from `working`, verify Ticket 5's column mappings against the landed collector tables, and begin Ticket 1.

## Overview

`PerfPhaseB` replaces `caixa.sqlite`'s PDF-only brute-force NumPy vector scan (`caixa/documents/search.py:_close()`) and splits away derived search artifacts into a rebuildable, incremental, multi-domain retrieval layer: `.caixa/index.sqlite` paired with memory-mapped `usearch` `f16` HNSW sidecar files (`D1`, `D2`).

The work covers six deliverables across 9 tickets:

1. **Benchmark & recall baseline harness:** 250k–500k multi-domain synthetic chunk generator timing initial indexing, `change_log` incremental updates, RSS memory usage, cold/warm query latency, and recall@20 vs. exact brute-force float32 scans.
2. **Derived store `.caixa/index.sqlite`:** Relational chunk store, `chunks_fts` (FTS5 BM25), normalized `chunk_people`/`chunk_tags` filters, `item_links` graph edges, per-space watermarks (`index_state`), WAL + 30 s timeout + idle-WAL `immutable=1` read-only support.
3. **`usearch` vector adapter & lossless seed (`D1`, `D2`, `D3`):** Persistent atomic `.caixa/index.<space>.usearch` stores (`f16` default, `mmap` read-only opens), one-time seed from matching `caixa.sqlite:chunks` rows, explicit `caixa index prune-legacy` (`VACUUM`) command, and clean read-only fallback when un-indexed.
4. **Pluggable domain chunkers (all 7 domains, `D4`, `D5`):** Standardized chunk units and citation locators for PDFs, same-day 60-minute Messages sessions (`body` + `transcript` + `translation`), Mail, Social, Obsidian/Markdown vaults (heading-aware + `[[wikilinks]]`), Photos (EXIF/GPS/place/caption/OCR), and Videos (timed Whisper `start_ms..end_ms` segments).
5. **`change_log`-driven incremental sync & unified hybrid retriever:** Handles `insert`, `update` (live Obsidian edits and `privacy` changes), `link` (updating people links without re-embedding), and `delete`, feeding a hybrid FTS5 + multi-space ANN + RRF retriever with adaptive filtering (`<= 2,000` exact scoring vs. adaptive over-fetch) and hard `privacy` enforcement.
6. **Cross-domain `Ask`, Stage 2 RAFT hooks & Phase C contract:** Generalizes `ask.py` + deterministic citation verification across all 7 domains, adds domain-diversity ranking & 1-hop `item_links` expansion, exposes privacy-excluding RAFT dataset/hard-negative export helpers for Phase 2, updates web UIs + `caixa/data/web/`, and documents the frozen read-only binary/SQLite contract for Phase C's Rust server.

## Goals

1. Cut cross-domain retrieval query memory and latency at lifetime scale (250k–1M+ chunks) to constant-memory, sub-10 ms / ≤ 20 ms p95 on M-Max and tight-RAM viability for Raspberry Pi / Pi Zero.
2. Keep `caixa.sqlite` compact and purely archival by isolating disposable embeddings and derived FTS indexes inside rebuildable `.caixa/index.*` files synced incrementally via `change_log`.
3. Provide complete **training/inference parity** for Phase 2's custom personal LLM (matching chunk boundaries, metadata headers, hybrid retrieval, hard negatives, privacy exclusion, and citation verification).
4. Keep the on-disk `.caixa/index.sqlite` + `usearch` files language-neutral and read-only `mmap`-safe so Phase C's Rust presentation binary can query them with zero Python or NumPy dependencies.
5. Prepare multi-space (`text` active now, `visual` ready) plumbing (`D4`) without forcing heavy vision dependencies into Phase B itself.

## Non-goals

- Implementing the Obsidian/Markdown, Photos, or Video collectors themselves (prerequisite Phase 1.5+ projects).
- Shipping a CLIP/SigLIP vision model runtime or video keyframe extractor inside Phase B (`D4` — multi-space schema/fusion ships now; visual embedder is added separately).
- Implementing Phase 2's LLM training/adapter pipeline or Phase C's Rust server binary inside `PerfPhaseB`.
- Altering `LAYOUT = 2` box folder structure, archival file naming, `tools/chattr/` HTML structure, or Chattr's standalone zero-`caixa`-import boundary.
- Sending personal records, passages, or embeddings to external cloud services by default.

## Architecture

### Components

| Component | Where | Responsibility |
| --- | --- | --- |
| **Synthetic retrieval benchmark** | `tests/perf_retrieval_benchmark.py`, `tests/test_perf_retrieval.py` | Generates 250k–500k synthetic multi-domain chunks (optional CI smoke subset in default pytest) and measures build speed, incremental delta sync, RSS, p50/p95 query latency, and recall@20 vs. float32 exact scan. |
| **Derived index store** | `caixa/retrieval/store.py` | Manages `.caixa/index.sqlite` schema/migrations, WAL + 30 s timeout, idle-WAL `immutable=1` read-only opens, FTS5 sync, `chunk_people`/`chunk_tags`/`item_links`, watermarks, and full rebuilds. |
| **Vector store adapter** | `caixa/retrieval/vectors.py` | Manages `.caixa/index.<space>.usearch` files (`f16`/`i8`, atomic save/swap, read-only `mmap` via `view=True`), adds/removes uint64 keys, scores filtered subsets directly (`get()`), and handles legacy `caixa.sqlite:chunks` seeding. |
| **Domain chunkers** | `caixa/retrieval/chunkers.py` | Registry of chunk builders for PDF, Messages (`D5`), Mail, Social, Obsidian/Markdown, Photos, and Videos returning normalized chunks, `locator_json`, people, tags, and `item_links`. |
| **Incremental sync engine** | `caixa/retrieval/sync.py` | Consumes `caixa.sqlite:change_log` cursor (`change > last_change_id`), resolves re-sessionized message windows and edits, runs parallel embedding batches via `caixa.parallel.in_parallel`, and updates SQLite + `.usearch` consistently. |
| **Hybrid retriever & fallback** | `caixa/retrieval/search.py`,adapters in `caixa/documents/search.py` & `caixa/textsearch.py` | Unified search across FTS5 BM25, `text` ANN, and optional `visual` ANN via RRF; implements `<= 2,000` exact scoring vs. adaptive over-fetch; enforces `privacy`; delegates from existing modules with `caixa.sqlite` fallback when un-indexed. |
| **Cross-domain Ask, UI & RAFT hooks** | `caixa/retrieval/raft.py`, `caixa/documents/ask.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/` | Generalizes `Ask` retrieval & citation verification across all 7 domains (`page`, `#m-<id>`, `start_ms..end_ms`, `heading_path`), adds domain diversity & 1-hop `item_links` expansion, exposes privacy-safe RAFT sampling + `caixa index` CLI/service commands + UI updates. |
| **Phase C read-only contract** | `docs/Documentation/IndexContract.md` (or section in Architecture docs) | Documents the frozen `.caixa/index.sqlite` schema, `.usearch` key mapping, and read-only opening rules for the Stage 3 Rust binary. |

*(Constraint preserved: `tools/chattr/` is not modified for Phase B and continues to have zero `caixa` imports.)*

### Data model

All derived retrieval tables live in `<box>/.caixa/index.sqlite` (`SCHEMA_VERSION = 1`, WAL + 30 s timeout when writable; `?mode=ro&immutable=1` when idle read-only):

```sql
CREATE TABLE index_state (
    space TEXT PRIMARY KEY,              -- 'text', 'visual', ...
    model_id TEXT NOT NULL,
    dims INTEGER NOT NULL,
    dtype TEXT NOT NULL DEFAULT 'f16',   -- 'f16' | 'i8'
    last_change_id INTEGER NOT NULL DEFAULT 0,
    chunker_version INTEGER NOT NULL DEFAULT 1,
    schema_version INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- maps 1:1 to uint64 key in index.<space>.usearch
    domain TEXT NOT NULL,                 -- 'pdf'|'message'|'mail'|'social'|'photo'|'video'|'note'
    primary_item_id TEXT NOT NULL,
    item_ids_json TEXT NOT NULL,          -- JSON array of constituent item_ids (e.g. session msgs)
    session_key TEXT,                     -- dedup/re-chunk key for grouped chats or docs
    ts_start TEXT,
    ts_end TEXT,
    privacy TEXT NOT NULL DEFAULT 'private' CHECK (privacy IN ('private', 'family', 'public')),
    latitude REAL,
    longitude REAL,
    place_text TEXT,
    title TEXT,
    locator_json TEXT NOT NULL,           -- normalized citation target per domain
    text TEXT NOT NULL,
    content_hash TEXT NOT NULL
);
CREATE INDEX chunks_by_domain_time ON chunks (domain, ts_start);
CREATE INDEX chunks_by_primary_item ON chunks (primary_item_id);
CREATE INDEX chunks_by_session ON chunks (session_key);
CREATE INDEX chunks_by_privacy ON chunks (privacy);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
    text,
    title,
    place_text,
    content='chunks',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE chunk_items (
    chunk_id INTEGER NOT NULL REFERENCES chunks (id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chunk_id, item_id)
);
CREATE INDEX chunk_items_by_item ON chunk_items (item_id);

CREATE TABLE chunk_people (
    chunk_id INTEGER NOT NULL REFERENCES chunks (id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    PRIMARY KEY (chunk_id, person_id, role)
);
CREATE INDEX chunk_people_by_person ON chunk_people (person_id, role, chunk_id);

CREATE TABLE chunk_tags (
    chunk_id INTEGER NOT NULL REFERENCES chunks (id) ON DELETE CASCADE,
    tag TEXT NOT NULL,                    -- normalized lowercase/casefolded tag
    PRIMARY KEY (chunk_id, tag)
);
CREATE INDEX chunk_tags_by_tag ON chunk_tags (tag, chunk_id);

CREATE TABLE item_links (
    from_item_id TEXT NOT NULL,
    to_item_id TEXT NOT NULL,
    kind TEXT NOT NULL,                   -- e.g. 'wikilink', 'reply', 'thread', 'person_doc'
    label TEXT,
    PRIMARY KEY (from_item_id, to_item_id, kind)
);
CREATE INDEX item_links_by_target ON item_links (to_item_id, from_item_id);

CREATE TABLE chunk_vectors (
    chunk_id INTEGER NOT NULL REFERENCES chunks (id) ON DELETE CASCADE,
    space TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('ready', 'pending', 'deleted')),
    PRIMARY KEY (chunk_id, space)
);
CREATE INDEX chunk_vectors_by_state ON chunk_vectors (space, state);
```

Sidecar vector files live beside `index.sqlite` under `<box>/.caixa/`:
- `.caixa/index.text.usearch` — primary dense HNSW index (`f16`, cosine metric, unit-normalized vectors, keyed by `chunks.id`).
- `.caixa/index.visual.usearch` — optional visual HNSW index (`D4`, same keyspace or visual sub-item mapping in `chunk_vectors`).
- Crash-safe writes stage updated vector index files beside the target and atomically replace after SQLite watermark commit (pairing `.caixa/index.sqlite` state so any mismatch triggers clean incremental repair).

### Key flows

1. **First index build & one-time legacy seed (`D3`):**
   - Create `.caixa/index.sqlite` (WAL, 30 s timeout).
   - If `caixa.sqlite:chunks` contains embeddings matching the active `embedding_model`, copy those PDF chunks and vectors directly into `.caixa/index.sqlite` + `.caixa/index.text.usearch` (`f16` cast) without re-invoking the embedding endpoint.
   - Index remaining domains/items via their registered chunkers up to `MAX(change)` in `caixa.sqlite:change_log`, batch-embed unembedded chunks via `in_parallel`, commit FTS5/relational tables + `.usearch` atomically, and store `last_change_id` in `index_state`.
   - Never delete `caixa.sqlite:chunks` automatically; expose `caixa index prune-legacy` (service + CLI) to reclaim `caixa.sqlite` space and `VACUUM` explicitly when ready.

2. **Incremental sync (`change_log` cursor):**
   - Query `caixa.sqlite:change_log WHERE change > last_change_id ORDER BY change`:
     - **`link` only:** Refresh `chunk_people` / `item_links` in `.caixa/index.sqlite` with zero re-embedding.
     - **`update` (`privacy` / metadata):** Update scalar metadata/tags/`privacy` immediately; re-chunk and re-embed *only* if normalized text/hash changed (vital when a user continuously edits one Obsidian note).
     - **`insert` / `delete`:** Re-chunk touched items or conversation session windows (`session_key`), tombstoning/removing stale chunk IDs from `chunks`, `chunks_fts`, and `usearch`, inserting + batch-embedding replacements, and advancing `last_change_id`.
   - Switching `embedding_model` detects `model_id != index_state.model_id` and schedules a clean re-embed of `chunks` without discarding `caixa.sqlite` history.

3. **Unified hybrid search with adaptive filtering (`D2`, `D4`):**
   - Normalize filters (`domains`, `person_ids`, `tags`, `date_from`/`date_to`, geo bounding box, `allowed_privacy`).
   - Run FTS5 BM25 query (`chunks_fts MATCH ?`) constrained by the SQLite filter predicates to get top lexical hits.
   - Determine vector candidate strategy for each active space (`text`, and `visual` if populated):
     - If SQLite filters match `<= 2,000` eligible `chunk_id`s: load those exact vectors via `usearch.get(ids)` and compute exact NumPy scores (guaranteeing 100% recall on narrow slices such as one person × one year × one domain).
     - If SQLite filters match `> 2,000` chunks (or unfiltered): run `usearch.search(query, count=limit * 4)` via read-only `mmap`, filter returned keys against SQLite predicates + `privacy`, and adaptively expand `overfetch` (e.g. up to `16×`) or fall back to candidate scoring if filter selectivity is extreme.
   - Fuse FTS5 + active vector spaces with reciprocal rank fusion (`FUSION = 60`), enforce `privacy` once more before returning, and decode `locator_json` for citation links.

4. **Un-indexed & read-only fallback (`D3`):**
   - When `.caixa/index.sqlite` does not exist yet (e.g. a box opened with `caixa serve --read-only` immediately after migrating from PerfPhaseA), `caixa/documents/search.py` and `caixa/textsearch.py` fall back seamlessly to the existing `caixa.sqlite` queries without attempting writes.
   - When `.caixa/index.*` exists in a `chmod 0555` / `0444` read-only folder, both `index.sqlite` (`?mode=ro&immutable=1` when idle) and `.usearch` (`mmap` `view=True`) open with zero disk writes or `-wal`/`-shm` creation.

5. **Cross-domain `Ask` & Phase 2 RAFT dataset builder:**
   - `caixa/documents/ask.py` (or `caixa/retrieval/ask.py` wrapper) retrieves top passages across all permitted domains, optionally applies domain-diversity caps (preventing chat logs from crowding out Obsidian notes/PDFs) and 1-hop `item_links` context expansion, feeds numbered passages to the local LLM, and deterministically verifies every `[n]` citation against `locator_json`.
   - `caixa/retrieval/raft.py` exports training examples from `privacy != 'private'` chunks, pairing gold chunks with top-$k$ hard-negative distractors returned by the identical live hybrid retriever.

## Requirements

- **R1. Synthetic multi-domain benchmark & recall gate:**
  - `tests/perf_retrieval_benchmark.py` builds deterministic synthetic chunks across all 7 domains (`250k–500k` configurable count, plus fast smoke mode in `pytest`), verifies recall@20 ≥ 0.98 against exact brute-force float32 cosine similarity, and records build time, incremental sync latency, RSS peak, and p50/p95 query latency.
- **R2. Derived `.caixa/index.sqlite` store:**
  - Lives strictly under `<box>/.caixa/index.sqlite`, independent of archival `caixa.sqlite`, safely rebuildable from scratch at any time.
  - Supports WAL mode + 30 s timeout when writable, `?mode=ro&immutable=1` when idle read-only, and clean querying in `0o555`/`0o444` directories without `-wal`/`-shm` sidecars.
- **R3. `usearch` vector engine (`D1`, `D2`, `D3`):**
  - Uses `usearch` (`f16` default, dtype stored in `index_state`, memory-mapped read-only `view=True` during search) stored in `.caixa/index.<space>.usearch`.
  - Declared in `pyproject.toml` and `caixa/requirements.py` cleanly so `tests/test_dependencies.py` stays green, with clear error/fallback if unavailable in constrained environments.
  - One-time seed imports matching-model rows from `caixa.sqlite:chunks` without re-embedding; explicit prune/`VACUUM` command reclaims `caixa.sqlite` space safely without automatic table modification on read/search.
- **R4. Pluggable 7-domain chunkers & citation locators (`D5`):**
  - PDFs preserve `passages.py` behavior (`page`, `start..end`).
  - Messages group per `(collector, conversation)` within the same local calendar day using a 60-minute inactivity threshold and ~1,500-char split with 2-message overlap, combining `body`, `transcript`, and `translation` while recording exact constituent `item_ids` and opening `#m-<id>` anchor.
  - Mail and Social chunk per message/post with headers and `#m-<id>` / post anchors.
  - Obsidian/Markdown splits on `#` headings preserving hierarchy breadcrumbs and frontmatter tags/dates, recording `heading_path`/`slug`/`block_id` and populating `item_links` from `[[wikilinks]]`.
  - Photos index EXIF timestamps, GPS, place text, album/title, captions, OCR text, and `depicted` people.
  - Videos split Whisper transcripts into time-windowed chunks preserving `(start_ms, end_ms)` locators.
- **R5. Incremental `change_log` sync & multi-space schema (`D4`):**
  - Processes `insert`, `update`, `link`, and `delete` since `index_state.last_change_id` incrementally; `link`-only changes never trigger re-embedding.
  - Multi-space schema (`(space, model_id)`) ships with `text` active and `visual` ready for future CLIP/SigLIP integration with zero schema migration.
- **R6. Adaptive filtered hybrid search & privacy enforcement:**
  - Exact vector scoring when SQLite filter predicates match `<= 2,000` candidates; adaptive over-fetch when `> 2,000`.
  - RRF (`FUSION = 60`) blends FTS5 BM25 + active ANN spaces.
  - `privacy` filtering is enforced in SQL predicates *and* before output across all search, `Ask`, and RAFT helpers; toggling an item to `private` hides it immediately after sync.
  - Existing `caixa/documents/search.py` and `caixa/textsearch.py` delegate when indexed and fall back transparently to `caixa.sqlite` when un-indexed (including `--read-only`).
- **R7. Cross-domain `Ask`, Phase 2 RAFT & Phase C compatibility:**
  - `ask.py` answers and deterministically verifies `[n]` citations across all 7 domains, applying optional domain-diversity and 1-hop `item_links` context expansion.
  - `raft.py` generates `(question, chunks_with_hard_negatives, verified_citation_template)` training/eval fixtures excluding `private` items.
  - Freeze and document the `.caixa/index.sqlite` + `.usearch` schema and read-only contract for Phase C's Rust server.
- **R8. Standalone Chattr & box compatibility:**
  - Zero edits required in `tools/chattr/` that import `caixa`; existing `tools/chattr` tests, HTML output, and `caixa/web.py` read-only browsing remain intact.

## Decisions

- **D1 (2026-12-12, maintainer):** Vector engine is **`.caixa/index.sqlite` + `usearch` mmap sidecar files** per `(space, model_id)`.
- **D2 (2026-12-12, maintainer):** Default quantization is **`f16` in `usearch`** (scalar dtype recorded in `index_state`) paired with **adaptive filtered search** (exact vector scoring when SQLite predicates match `<= 2,000` chunks; adaptive over-fetch + SQLite filtering above).
- **D3 (2026-12-12, maintainer):** **Seed once** from existing `caixa.sqlite:chunks` for matching `embedding_model`; write new vectors exclusively to `.caixa/index.*`; expose an explicit prune/`VACUUM` maintenance command for legacy BLOBs; fall back transparently to `caixa.sqlite` when `.caixa/index.*` is absent (including `--read-only`).
- **D4 (2026-12-12, maintainer):** Ship the **multi-space `(space, model_id)` schema and RRF fusion plumbing** in `PerfPhaseB` with `text` active across all 7 domains, leaving visual CLIP/SigLIP embeddings to plug in cleanly later with zero schema rewrites.
- **D5 (2026-12-12, maintainer):** Chunk Messages **per conversation within the same local calendar day** with a tightened within-day gap (**60 minutes**), splitting long bursts past ~1,500 chars with a 2-message overlap and indexing `body`, `transcript`, and `translation` together while preserving exact original `item_id` citations.

## Acceptance criteria

- [ ] **R1:** Synthetic retrieval benchmark runs cleanly at 250k–500k scale, proves recall@20 ≥ 0.98 vs. exact float32 scan, and meets p95 query latency and bounded RSS targets.
- [ ] **R2:** Deleting `.caixa/index.*` loses zero archival data and rebuilds identically from `caixa.sqlite`; read-only queries work inside `0o555`/`0o444` directories without creating `-wal` or `-shm` files.
- [ ] **R3:** `usearch` (`f16` + `mmap`) persists atomically per `(space, model_id)`, seeds legacy matching `caixa.sqlite:chunks` without re-embedding, and `prune-legacy` clears legacy BLOBs safely without disturbing retrieval.
- [ ] **R4:** Chunker unit & integration tests verify PDF passages, per-conversation same-day 60-min Messages sessions (`body` + `transcript` + `translation`), Mail, Social, Obsidian headings + `[[wikilinks]]`, Photo EXIF/GPS cards, and timed Video transcript (`start_ms..end_ms`) locators.
- [ ] **R5:** Incremental `change_log` sync handles `insert`, live Obsidian `update`, `link`-only updates without re-embedding, `delete`, and clean model switches.
- [ ] **R6:** Adaptive filtered search (exact at `<= 2,000`, adaptive over-fetch above) hits 100% recall on narrow slices, `privacy` toggling hides private items immediately, and un-indexed boxes fall back cleanly under `--read-only`.
- [ ] **R7:** `Ask` cites and deterministically verifies hits from PDFs, Messages, Mail, Social, Photos, Videos, and Obsidian notes; RAFT helper excludes `private` records and samples hard negatives from the live hybrid retriever; Phase C read-only contract doc is complete.
- [ ] **R8:** Full Caixa, Chattr (zero `caixa` imports), `mypy`, and web/Playwright verification suites pass (`tests/test_dependencies.py` green with `usearch` properly declared).

## Testing requirements

Verify commands (copied into ticket plans once execution unblocks):

- **Targeted Python tests (per ticket):**
  `CAIXA_APPLE_INTELLIGENCE=/nonexistent TMPDIR="$(.venv/bin/python -c 'import os; print(os.path.realpath(os.environ.get("TMPDIR", "/tmp")))')" PATH="$PWD/.venv/bin:$PATH" PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q <test_files>`
- **Scale & recall benchmark (Tickets 1 & 9):**
  `PYTHONUNBUFFERED=1 .venv/bin/python tests/perf_retrieval_benchmark.py`
- **Full Caixa Python suite:**
  `CAIXA_APPLE_INTELLIGENCE=/nonexistent TMPDIR="$(.venv/bin/python -c 'import os; print(os.path.realpath(os.environ.get("TMPDIR", "/tmp")))')" PATH="$PWD/.venv/bin:$PATH" PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q`
- **Chattr standalone suite & zero-import boundary:**
  `(cd tools/chattr && PYTHONUNBUFFERED=1 python -m pytest -q)` and `grep -rn "import caixa\|from caixa" tools/chattr/src/` (must match nothing)
- **Type checking (no new errors beyond baseline):**
  `.venv/bin/python -m mypy --python-version 3.12 caixa`
- **Web build & tests (whenever `web/src/` changes):**
  `pnpm --dir web run build && pnpm --dir web run check-types && NODE_OPTIONS='--no-experimental-webstorage' pnpm --dir web test`
- **Bora project hygiene:**
  `PATH="$PWD/.venv/bin:$PATH" bora dev lint "Istanbul/PerfPhaseB" && PATH="$PWD/.venv/bin:$PATH" bora dev status "Istanbul/PerfPhaseB"`
- **Synthetic data only:** All tests and benchmarks use synthetic fixtures (`tests/fixtures/`, `tools/chattr/tests/fixtures/`). Never commit real personal data.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit during execution:

- [ ] Plan-task verification command passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] Relevant test suites and `mypy` passed (and `pnpm --dir web run build` + `pnpm --dir web test` when UI changed)
- [ ] Commits authored by the maintainer with a `Co-Authored-By:` trailer
- [ ] No real personal data, generated `.sqlite`/`.usearch` artifacts, or untracked test files staged
- [ ] Commit message format: `{ticket-id} {task-id}: {title}`
- **Execution branch (after Phase 1.5+ collectors land):** `2026-Istanbul/PerfPhaseB`, branched from `working` (merged to `working` when complete; never commit to `main`).

## Tasks Breakdown

Each item corresponds to one deferred ticket under `docs/ai/Istanbul/PerfPhaseB/tickets/` (held in `todo` until Obsidian, Photos, and Video collectors land on `working`):

1. **Multi-domain retrieval benchmark and recall harness** (`R1`): deterministic 250k–500k synthetic multi-domain chunk generator + timing/RSS/recall@20 harness (with fast smoke test in default `pytest`).
2. **Derived `index.sqlite` schema, watermarks, and read-only support** (`R2`): `caixa/retrieval/store.py`, WAL + idle-WAL `immutable=1`, `chunks_fts`, normalized filter & graph tables, rebuild-from-scratch, and `0o555`/`0o444` read-only tests.
3. **`usearch` vector store adapter, named spaces, and legacy chunks seed** (`R3`, `D1`, `D2`, `D3`, `D4`): `caixa/retrieval/vectors.py` (`f16` mmap, atomic saves, named spaces, `usearch` packaging in `pyproject.toml`/`requirements.py`), lossless seed from `caixa.sqlite:chunks`, and `caixa index prune-legacy`.
4. **Domain chunkers for PDF, Messages, Mail, and Social** (`R4`, `D5`): `caixa/retrieval/chunkers.py` adapters for `passages.py`, per-conversation same-day 60-min Messages sessions (`body` + `transcript` + `translation`), Mail, and Social.
5. **Domain chunkers for Obsidian vaults, Photos, and Videos** (`R4` — **gated on landed Phase 1.5+ schemas**): heading/frontmatter Markdown chunker + `[[wikilink]]` `item_links` extractor, Photo EXIF/GPS/place/caption/OCR card chunker, and timed Video Whisper segment chunker (`start_ms..end_ms`).
6. **`change_log` incremental sync and parallel batch embedding** (`R5`): `caixa/retrieval/sync.py` consuming `change_log`, handling `insert`/`update`/`link`/`delete` + live Obsidian edits + model changes, using `caixa.parallel.in_parallel` for batch embeddings.
7. **Unified cross-domain hybrid retriever and adaptive filtered search** (`R6`, `D2`, `D3`, `D4`): `caixa/retrieval/search.py` implementing FTS5 + multi-space ANN + RRF fusion, `<= 2,000` exact scoring vs. adaptive over-fetch, hard `privacy` enforcement, and `documents/search.py` + `textsearch.py` delegation with un-indexed `--read-only` fallback.
8. **Cross-domain Ask, UI wiring, and Phase 2 RAFT and eval hooks** (`R7`): `ask.py` multi-domain citations + verification across all 7 domains, domain diversity & 1-hop `item_links` context expansion, `caixa/retrieval/raft.py` privacy-safe hard-negative dataset export, `service.py`/`cli.py` index controls, and `web/src/` UI + rebuilt `caixa/data/web/`.
9. **Post-implementation benchmark, Phase C contract doc, and completion** (`R1`, `R7`, `R8`): re-run 250k–500k benchmark + recall suite, freeze the `.caixa/index.*` read-only binary/SQLite contract for Phase C Rust, update `Development.md`, run full project verification, and finalize the Completion report.

## Risks and assumptions

- **Phase 1.5+ schema variance (Ticket 5):** Photos, Videos, and Obsidian tables do not exist in `working` yet; Ticket 5's column mappings must be verified directly against the landed schemas when execution unblocks.
- **SQLite / `.usearch` crash consistency:** Updating two files (`index.sqlite` and `.usearch`) must tolerate crash or job cancellation mid-sync; mitigated by writing SQLite `chunk_vectors(state='pending')` markers before updating `.usearch`, staging temporary `.usearch` files with atomic rename, and advancing `last_change_id` only after both succeed.
- **`usearch` packaging across macOS Apple Silicon & ARM64 Linux (Raspberry Pi):** Wheel availability, glibc/ARMv7 Pi Zero support, and Python 3.12+ / 3.15 ABI compatibility should be verified cleanly during Ticket 3 (or tested on target Pi hardware early).
- **Tight filter selectivity in HNSW (`D2`):** Pure over-fetch in HNSW can under-fill results for rare combinations (e.g. 200 matching chunks in 500k); SQLite pre-count switching to exact `usearch.get(ids)` scoring below `<= 2,000` eliminates this cleanly.
- **Message re-sessionization churn (`D5`):** Appending new messages in an active conversation at the end of an import must cleanly update only the tail session chunk (`session_key`) rather than invalidating historical sessions from earlier days.

## Open questions

- None blocking design approval. Execution remains intentionally deferred until the Obsidian/Markdown, Photos, and Video collectors are implemented and validated on real exports.
