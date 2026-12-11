---
hierarchy:
- Istanbul
- PerfPhaseA
last_reviewed: 2026-12-10
focus: "Eliminate the highest-impact Python, SQLite, rendering, collector, and web-serving performance bottlenecks across Caixa and Chattr without changing visible box layout or requiring re-imports"
status: approved 2026-12-10
---

# PerfPhaseA Requirements

## Overview

PerfPhaseA eliminates the largest measured and audited performance bottlenecks in Caixa and Chattr while keeping the codebase in Python/TypeScript, preserving the visible box layout (`LAYOUT = 2`) and HTML structure, and keeping Chattr standalone.

The work is organized into six deliverables:

1. **Synthetic performance benchmark** (`tools/perf-benchmark/` or `caixa/benchmark.py` perf harness) so every optimization is measured honestly on synthetic data before and after.
2. **SQLite schema & query fixes:** additive indexes across `caixa.sqlite` (Migration 11), `chattr.sqlite` (Migration 7), `mail/index.sqlite` (in-place non-destructive), and `library.sqlite`; WAL mode + 30 s timeout on `chattr.sqlite` and `jobs.sqlite`; O(N²)/N+1 fixes for identity/tag linking, Names to match, Maintenance queues, and mail summaries; chunked SQL `IN (...)` to fix the >32,766 mail import crash; streaming SHA-256 hashing to prevent multi-GB OOMs.
3. **Pre-render input fingerprinting & persistent worker pool:** skip unchanged pages *before* building contexts, JSON islands, HTML sanitization, or base64 image payloads; filter dirty pages in the parent; load `Renderer` + `_Relations` once per read-only worker process; eliminate redundant parent-side `Renderer` loads, double `draw_documents()`, and double publishes on mail imports with summaries; stop calling `stat()` per attachment in `_stats()`.
4. **Incremental & parallel attachment filing:** memoize mail image dimensions in `attachments.processing_info` so `_mail_noise()` stops opening 31,000 images on every redraw; skip already-filed attachments whose target path is unchanged; parallelize Pillow/FFmpeg/ffprobe conversions and batch EXIF writes with a persistent `exiftool -stay_open` worker.
5. **Collector, mail, PDF & local AI throughput:** bulk iMessage attachment loading and handle/group caching; directory map caching in Google Voice and Voicemail parsers; single-pass mbox parsing and contiguous `.part` verification; pre-OCR `source_sha256` deduplication; cached `tesseract` probing; OCR-page-only pixel-diff validation; non-blocking enrichment workers, pre-normalized document text, HTTP keep-alive, and leak-safe Apple Intelligence timeouts.
6. **Web server (`caixa/web.py`) & frontend responsiveness:** eliminate double file reads in `_box_file()` and uncached script reads in `_box_page()`; add `ETag`/`304` and gzip compression; debounce/optimize box JS filters and fix `mousemove` layout thrashing; switch `index.js` from 700 ms `jobs.list` polling to SSE; window/paginate large React lists (`MailList.tsx`, `LeftoversSection.tsx`).

Existing boxes migrate automatically on first open with zero re-imports and zero re-indexing of mboxes.

## Goals

1. Cut incremental `Update the pages` (e.g., 3 changed pages in a multi-thousand-page box) by an order of magnitude or more (targeting < 2 s on the 48k-page workload that previously took ~126 s).
2. Eliminate full-archive redundant loads (`4 × workers` in rendering, 3× parent `Renderer` loads, double mail-import publish, 31k `PIL.Image.open()` calls in `_mail_noise()`).
3. Add missing SQLite indexes and WAL mode across all box databases without dropping data or breaking `--read-only` access to un-migrated boxes.
4. Fix hard scaling bugs: >32,766 mail import `SQLITE_MAX_VARIABLE_NUMBER` crash, full-file `read_bytes()` OOMs on large zips/videos, and Apple Intelligence worker-slot leaks/unbounded hangs.
5. Speed up real-world imports and maintenance (iMessage, Google Voice, Voicemail, Mbox, PDF re-imports/OCR/enrichment, Maintenance tab).
6. Make `caixa serve` and the box/React browser interfaces responsive and frugal on disk I/O and bandwidth.
7. Keep the `chunks` vector table clean and dependency-free in preparation for Stage 2's unified cross-domain `.caixa/index.sqlite` store.

## Non-goals

- **Splitting monolithic person HTML pages (`People/<Name>/<Name>.html`)** or changing HTML page templates (D1). Targeted optimization for very large person pages is deferred to a separate project.
- **Native vector search engines (`sqlite-vec` / `usearch`)** (D3). Deferred to Stage 2 / Phase B when cross-domain indexing (`.caixa/index.sqlite`) is designed around the custom personal LLM.
- **Rust read-only presentation server** (Phase C / Stage 3) — separate future project.
- **Changing `LAYOUT = 2`, archival naming rules, `chattr-cli rebuild` format, or visual UI design.**
- **Breaking Chattr's standalone independence:** Chattr must never import Caixa, and standalone `chattr-cli` workflows and tests remain green.

## Architecture

### Components

| Component | Where | Change |
| --- | --- | --- |
| **Synthetic perf benchmark** | `tests/perf/` or `caixa/benchmark.py` (synthetic generator + timer) | Builds a deterministic large synthetic box (thousands of mail pages, identities, attachments, PDFs) and times filing, 3-page redraw, full redraw, `sync_chattr`, identity linking, maintenance load, and search. Kept out of default `pytest` (`@pytest.mark.slow` or standalone script). |
| **Master DB migrations & queries** | `caixa/schema.py` (Migration 11), `caixa/master.py`, `caixa/documents/search.py`, `caixa/documents/maintenance.py`, `caixa/summaries.py` | Pure additive `CREATE INDEX IF NOT EXISTS` migration; `np.argpartition` top-k in `search.py:_close()`; single grouped `LEFT JOIN` aggregate in `maintenance._rows()`; two-step `summaries.pending()` (hashes first, text only for pending). |
| **Identity & tag sync** | `caixa/documents/people.py`, `caixa/identities/{authors,tags,names}.py`, `caixa/service.py` | Pre-load folded `people` + `aliases` lookup maps once per sync/list pass; batch alias fetches in `_identities()`; avoid full `list_names` rescans on single-row decisions and `master.people()`/`master.aliases()` inside loops. |
| **Chattr DB & rendering engine** | `tools/chattr/src/chattr/{schema,database_manager,pages,commands,render}.py` | Migration 7 (additive attachment indexes); WAL + 30 s timeout on writable opens; `?mode=ro` read-only mode on `DatabaseManager`; pre-render `v2` input fingerprinting (D2, clean break); parent-side dirty filtering + `ProcessPoolExecutor(initializer=...)`; return page-path map from `publish()`; use stored `attachments.size` in `_stats()`. |
| **Attachment filing & hashing** | `tools/chattr/src/chattr/{filing,records,attachment_manager}.py`, `caixa/collectors/inputs.py` | Memoize `{"w", "h"}` in `attachments.processing_info` for `_mail_noise()`; skip already-filed rows whose destination is unchanged; parallelize Pillow/FFmpeg/ffprobe via `in_parallel` / thread pool; persistent `exiftool -stay_open` helper; streaming SHA-256 everywhere (no `read_bytes()`). |
| **Collectors & mail pipeline** | `caixa/collectors/{chattr,pdfImport}.py`, `caixa/service.py`, `caixa/mail/{index,write,clean,senders}.py`, `tools/chattr/src/chattr/parsers/{imessage_database_parser,google_voice_parser,voicemail_parser,mbox_parser}.py` | Chunk `_mail_import` SQL `IN (...)` by 500; in-place additive indexes in `MailIndex._schema()`; single-pass publish on mail import with summaries; bulk iMessage attachment `JOIN` + handle/group caches; cached directory maps in GV/Voicemail; raw-byte `From ` line & offset-based mbox worker tasks; contiguous chunk verification in `mail/write.py`. |
| **PDF & local AI pipeline** | `caixa/documents/pdf/{ocr,validate,inspect}.py`, `caixa/documents/{enrich,importing,reconcile}.py`, `caixa/library/{store,analyze,rename}.py`, `caixa/parallel.py`, `caixa/apple_intelligence.py`, `tools/chattr/src/chattr/translation.py` | Check `source_sha256` before OCR in `pdfImport.py`; process-cached `ocr.tools()`; pixel-diff validation only on OCR-modified pages (and skip destructive validation/metadata-restore in `library/analyze.py`); deduplicate SHA-256 passes in organized import; decouple worker refill from `ordered=True` in `in_parallel`; pre-normalize document text once in `enrich._header()`; HTTP keep-alive in `OpenAICompatibleTranslator`; read timeout + safe helper replacement in `apple_intelligence.py`. |
| **Web server & frontend** | `caixa/web.py`, `tools/chattr/src/chattr/templates/{index,find}.js`, `caixa/documents/templates/documents-index.js`, `web/src/client/mail/MailList.tsx`, `web/src/client/pages/LeftoversSection.tsx` | Eliminate double read in `_box_file()` and per-request disk reads in `_box_page()`; `ETag`/`304` + gzip + `Cache-Control: no-cache` on static/box assets; debounced filters & no redundant NFD folding; fix marquee `mousemove` reflows; SSE instead of 700 ms `jobs.list` polling in `index.js`; windowed rows in `MailList.tsx` and pagination in `LeftoversSection.tsx`. |

### Data model

All database changes are **strictly additive** (indexes, WAL mode, and optional JSON keys inside existing `processing_info` columns). No tables are dropped or rebuilt, and no columns are removed.

1. **`caixa.sqlite` — Migration 11 (`caixa/schema.py`):**
   ```sql
   CREATE INDEX IF NOT EXISTS aliases_by_normalized ON aliases (normalized, service);
   CREATE INDEX IF NOT EXISTS items_by_service ON items (service);
   CREATE INDEX IF NOT EXISTS chunks_by_model ON chunks (embedding_model);
   CREATE INDEX IF NOT EXISTS document_tags_by_tag ON document_tags (tag);
   CREATE INDEX IF NOT EXISTS document_fields_by_field ON document_fields (field, item_id);
   CREATE INDEX IF NOT EXISTS document_runs_by_stage ON document_runs (stage, item_id);
   CREATE INDEX IF NOT EXISTS documents_by_status ON documents (ocr_status, ai_status, processing_status);
   ```
2. **`chattr.sqlite` — Migration 7 (`tools/chattr/src/chattr/schema.py`):**
   ```sql
   CREATE INDEX IF NOT EXISTS attachments_by_message ON attachments (message_id);
   CREATE INDEX IF NOT EXISTS attachments_by_sha ON attachments (sha256);
   ```
   Writable opens set `PRAGMA journal_mode = WAL` and `timeout=30`. Read-only opens use `?mode=ro` and skip `apply_migrations` / `PRAGMA journal_mode`.
3. **`mail/index.sqlite` (`caixa/mail/index.py`):**
   Keep `SCHEMA_VERSION = "4"` (or add a non-destructive v4→v5 migration branch) and run idempotent `CREATE INDEX IF NOT EXISTS mails_by_sha256 ON mails (sha256); CREATE INDEX IF NOT EXISTS mails_by_sender ON mails (sender_address);` inside `_schema()` **without** dropping existing tables.
4. **`library.sqlite` (`caixa/library/store.py`) & `jobs.sqlite` (`caixa/jobs.py`):**
   Add `CREATE INDEX IF NOT EXISTS proposals_by_state_confidence ON proposals (state, confidence DESC);` to `Library` `SCHEMA` (already uses `IF NOT EXISTS`). Enable `PRAGMA journal_mode = WAL` on writable `JobStore` opens.
5. **`pages.fingerprints.json` (`tools/chattr/src/chattr/pages.py`, D2):**
   Replace post-render `v1` hashes with pre-render `v2` input hashes (`"v2:<sha256>"`, stored as `[fingerprint, size, mtime_ns]`). Any legacy entry without the `"v2:"` prefix is treated as stale on the first `pages` redraw (clean break), redrawing once via the new persistent worker pool and seeding `"v2:"` for all subsequent redraws.
6. **`attachments.processing_info` (JSON column in `chattr.sqlite`):**
   Mail image rows gain optional `{"w": <int>, "h": <int>}` populated lazily on first inspection by `_mail_noise()`, and filed rows record enough target metadata for `file_attachments()` to skip disk probes when the person/path hasn't changed.

### Key flows

1. **Upgrading an existing box (first open after PerfPhaseA):**
   - Writable `box.open` / CLI command opens `caixa.sqlite` → Migration 11 adds 7 indexes (~1–3 s once).
   - Opening `jobs.sqlite` enables WAL (<10 ms).
   - Opening `mail/index.sqlite` (if present) adds 2 indexes in place (~0.5–2 s once), preserving all indexed sources and import positions.
   - First `Update the pages` or import opens `chattr.sqlite` → Migration 7 adds 2 indexes + WAL (~0.5–2 s once); `file_attachments()` lazily backfills `{"w", "h"}` on mail images; `render_pages()` performs one clean-break redraw via the persistent read-only worker pool (D2), seeding `"v2:"` fingerprints.
   - Every subsequent `Update the pages` computes pre-render `"v2:"` hashes in memory, skips all unchanged pages before rendering/island construction, skips all already-filed attachments, and redraws only the changed pages + index.
   - Opening an un-migrated box with `caixa serve --read-only` continues to work with zero writes (all queries remain valid without the new indexes).
2. **Incremental redraw (`scope="pages"`):**
   - `link_documents(box)` runs with pre-loaded folded identity/alias maps (no O(N²) scans).
   - `file_attachments()` skips already-filed rows whose destination didn't change and runs any new conversions in parallel.
   - Parent builds `Renderer(db)` once, computes `"v2:"` pre-render hash per `PageSpec`, checks `pages.fingerprints.json` + `(size, mtime_ns)`, and filters to `dirty_specs`.
   - If `dirty_specs` is small (< threshold, e.g. < 50 pages), parent renders them directly without spawning workers; otherwise spawns a `ProcessPoolExecutor` with `initializer=_init_worker` (read-only `chattr.sqlite`, 1 `Renderer` load per worker).
   - `commands.publish()` returns `{message_id: page_path}` directly to `_publish()` → `sync_chattr()` → single index + document page redraw.
3. **Mail import with summaries enabled:**
   - Selected positions are queried in chunks of 500; working mbox extracted; `Mail` collector imports into `chattr.sqlite` and syncs master **without** a premature full HTML render; `_summarize()` writes summaries to `master.sqlite`; one single `_publish()` renders conversation pages, person pages, index, and document pages with summaries already present.
4. **Serving a box (`caixa serve`):**
   - `GET /box/<path>` resolves path & MIME without calling `browse.file`'s 2 MB eager text read; computes/checks `ETag` (`size-mtime_ns` + script fingerprint for HTML) → returns `304 Not Modified` when unchanged, else streams (gzip-encoded when client accepts gzip and content is compressible).
   - `index.js` subscribes to `/api/caixa/events` SSE for job/pending status instead of polling `jobs.list` every 700 ms.

## Requirements

- **R1. Repeatable synthetic performance benchmark:** A synthetic benchmark script/command builds a multi-thousand-item box (identities, mail conversations, attachments, PDFs) using synthetic fixtures only, and reports wall times for filing, 3-page incremental redraw, full redraw, `sync_chattr`, identity/tag linking, maintenance load, and search.
- **R2. Additive SQLite migrations & WAL mode:** `caixa.sqlite` (Migration 11), `chattr.sqlite` (Migration 7), `mail/index.sqlite` (non-destructive in-place), `library.sqlite`, and `jobs.sqlite` add the indexes and WAL settings in *Data model*. Existing boxes migrate automatically on open without dropping data or requiring re-imports; un-migrated boxes still open in `--read-only` mode.
- **R3. O(N²)/N+1 & hard-limit fixes:**
  - `sync_authors`, `sync_tags`, and `identities.names` load/fold identity and alias maps once per call (verified by query-count or scale test).
  - `_mail_import` chunks `position IN (...)` (tested with >35,000 synthetic positions) and `DatabaseManager.remove_people` chunks handle lists.
  - `summaries.pending()` loads full `items.text` only for threads whose `mails_hash` changed or lacks a summary.
  - `maintenance._rows()` uses grouped aggregation rather than per-document correlated page-text subqueries.
  - `inputs.unpack()` and attachment/media hashers stream SHA-256 in fixed chunks (never `Path.read_bytes()`).
- **R4. Pre-render `v2` fingerprinting & persistent worker pool:**
  - Unchanged pages are skipped *before* context construction, JSON island generation, base64 inline image encoding, or Jinja rendering.
  - Dirty pages are filtered in the parent before worker dispatch; workers open `chattr.sqlite` read-only (`?mode=ro`) and load `Renderer` + `_Relations` once per worker process via pool initializer.
  - Clean break on `pages.fingerprints.json` (`"v2:"` prefix, D2): legacy `v1` entries redraw once and write `"v2:"`.
  - Any change to message content, attachment path/processing, reaction, handle display/person name, summary, `page_links`, `identity`, `identity_documents`, or templates changes the `"v2:"` hash (verified by targeted invalidation tests for every input!).
- **R5. Single-pass publish & fast `_stats()`:**
  - `_Chattr._publish()` builds `Renderer(db)` once (not 3×) and calls `draw_documents(box)` once (not 2×).
  - Mail import with summaries enabled runs full publish once (not twice).
  - `_stats()` reads `attachments.size` from SQLite instead of calling `os.stat()` per attachment on disk (falling back only if `size IS NULL`).
- **R6. Incremental & parallel attachment filing:**
  - `_mail_noise()` stores `{"w", "h"}` in `attachments.processing_info` and does not re-open already-measured images on subsequent publishes.
  - Already-filed attachments whose target path is unchanged skip filesystem probes/globs.
  - New image/audio conversions run concurrently across up to the Workers setting, and EXIF writes batch through a persistent `exiftool -stay_open` process when ExifTool is used.
- **R7. Collector & mail throughput:**
  - iMessage loads attachments in bulk (not one SQLite connection per message) and caches handle/group name resolution.
  - Google Voice and Voicemail cache directory listings instead of per-attachment `.glob()`.
  - `MboxParser` reads the `From ` envelope without calling `box.get_message(key)` and avoids loading/pickling full multi-GB raw bytes into worker IPC.
  - `caixa/mail/write.py` verifies written mboxes using contiguous ranges (not strided slicing).
- **R8. PDF & local AI throughput:**
  - `PdfCollector.run()` skips OCR on files whose `source_sha256` is already in `master.sqlite`.
  - `ocr.tools()` caches `tesseract` version/language probe results per process.
  - `validate.py` renders/pixel-diffs only pages modified by OCR (still checking structure/page count/sizes/rotation/text retention across all pages); `library/analyze.py` skips unnecessary metadata-restore and pixel-diff validation on throwaway OCR copies.
  - Organized-only import avoids redundant SHA-256 re-hashing of the same file.
  - `in_parallel` keeps all workers fed without head-of-line blocking behind `order[0]`; `enrich._header()` normalizes document text once per document; `OpenAICompatibleTranslator` reuses HTTP connections; `apple_intelligence.py` enforces a read timeout and never leaks worker slots on unexpected exceptions.
  - `documents/search.py:_close()` uses `np.argpartition` for top-k and relies on `chunks_by_model` index (no new native vector dependencies, D3).
- **R9. Web server & browser efficiency:**
  - `_box_file()` does not call `browse.file`'s eager 2 MB file read; `_box_page()` caches `page_scripts()` in memory (reloaded if file mtimes change).
  - Static `/app/*`, `.data/*.js`, and box pages support `ETag`/`If-None-Match` (`304`) and gzip compression, using `Cache-Control: no-cache` instead of `no-store`.
  - `index.js`, `documents-index.js`, and `find.js` debounce filter inputs, drop redundant NFD normalization, fix `mousemove` layout thrashing in `index.js`, and replace `index.js`'s 700 ms `jobs.list` polling with SSE (`/api/caixa/events`).
  - `MailList.tsx` renders windowed/virtualized rows and `LeftoversSection.tsx` supports pagination beyond 300 rows (with built bundle committed in `caixa/data/web/`).
- **R10. HTML & Chattr compatibility:**
  - HTML templates (`page.html`, `index.html`, `conversation.html`, `documents.html`) keep their structure and `chattr-cli rebuild` round-trips cleanly (D1).
  - Chattr remains independent (zero imports from `caixa`).

## Decisions

- **D1 (2026-12-10, the maintainer): Keep HTML templates unchanged; defer splitting monolithic person pages.** Very large person pages affect a small number of people and will be addressed separately later; PerfPhaseA keeps HTML structure and `chattr-cli rebuild` untouched.
- **D2 (2026-12-10, the maintainer): Clean break to `v2` pre-render fingerprints (`pages.fingerprints.json`).** Replace post-render `v1` hashes directly with `"v2:"` pre-render input hashes rather than carrying dual-fingerprint migration logic. Existing boxes perform one full redraw through the new persistent worker pool on first `Update the pages`, then skip unchanged pages in < 2 s thereafter.
- **D3 (2026-12-10, the maintainer): Keep vector search dependency-free in PerfPhaseA (defer `sqlite-vec` / `usearch` to Stage 2 / Phase B).** Adding only the `chunks(embedding_model)` index and `np.argpartition` now keeps `caixa.sqlite` clean while Stage 2 designs the unified cross-domain `.caixa/index.sqlite` store for the custom personal LLM.
- **D4 (2026-12-10, the maintainer): Project branch is `2026-Istanbul/PerfPhaseA`**, branched from `working`.

## Acceptance criteria

- [ ] **R1:** Synthetic benchmark runs cleanly on synthetic data and records baseline vs. post-PerfPhaseA timings for every measured stage.
- [ ] **R2:** Pre-Phase-A synthetic boxes upgrade automatically on open (`caixa.sqlite` v10→v11, `chattr.sqlite` v6→v7 + WAL, `mail/index.sqlite` in-place preserving all sources, `library.sqlite`, `jobs.sqlite` WAL) and un-migrated boxes still open in `--read-only` mode.
- [ ] **R3:** Scale/regression tests prove `sync_authors`/`sync_tags`/`list_names` run in linear queries, `_mail_import` succeeds past 32,766 positions, `summaries.pending()` skips reading text for already-summarized threads, `maintenance._rows()` uses grouped aggregation, and zip/media hashing streams without `read_bytes()`.
- [ ] **R4:** Every input affecting a page (message, attachment, reaction, handle/person name, summary, `page_links`, `identity`, `identity_documents`, template) invalidates the `"v2:"` pre-render fingerprint; unchanged pages skip `_message_page`/`_mail_page` completely; parallel renderers open `chattr.sqlite` read-only and load `Renderer` once per worker; legacy `v1` `pages.fingerprints.json` cleanly transitions to `"v2:"`.
- [ ] **R5:** `_Chattr._publish()` builds `Renderer` once and draws documents once; mail import with summaries publishes once; `_stats()` does not `stat()` attachments on disk when `attachments.size` is populated.
- [ ] **R6:** `_mail_noise()` does not call `PIL.Image.open()` on already-measured images on a second publish; already-filed attachments skip filesystem probes; new conversions run in parallel and reuse a persistent `exiftool -stay_open` worker when invoked.
- [ ] **R7:** iMessage loads attachments in one bulk query with cached handle/group formatting; GV/Voicemail do not glob per attachment; `MboxParser` does not call `get_message()` for `From ` and passes offsets instead of full raw bytes; `mail/write.py` verifies contiguous ranges.
- [ ] **R8:** Re-importing a folder of scanned PDFs performs zero OCR on already-imported hashes; `ocr.tools()` probes `tesseract` once per process; `validate.py` skips pixel-diff rendering on untouched digital pages; `in_parallel` avoids head-of-line blocking; `enrich._header()` normalizes document text once; `OpenAICompatibleTranslator` reuses connections; `apple_intelligence.py` times out hung helpers without leaking slots; `search.py:_close()` uses `np.argpartition`.
- [ ] **R9:** `_box_file()` reads each file once; `_box_page()` caches `page_scripts()`; `ETag`/`304` and gzip work on `/box/` and `/app/`; `index.js` uses SSE instead of 700 ms polling and debounces filters without `mousemove` reflow storms; `MailList.tsx` windows rows and `LeftoversSection.tsx` paginates past 300 rows; rebuilt `caixa/data/web/` passes bundle freshness tests.
- [ ] **R10:** Full Python, Chattr, mypy, and web/Playwright test suites pass with zero unapproved test retirements; Chattr standalone tests pass with zero Caixa imports.

## Testing requirements

Verify commands (ticket plan **Verify:** lines copy from here):

- **Targeted Python tests (per ticket):** `PYTHONUNBUFFERED=1 python -m pytest -q <test_files>`
- **Chattr standalone suite (whenever `tools/chattr/` changes):** `(cd tools/chattr && PYTHONUNBUFFERED=1 python -m pytest -q)`
- **Full Python suite (Caixa + Chattr):** `PYTHONUNBUFFERED=1 python -m pytest -q`
- **Type checking (no new errors beyond baseline):** `python -m mypy --python-version 3.12 caixa`
- **Web build & tests (whenever `web/src` or box JS changes):** `pnpm --dir web run build && pnpm --dir web run check-types && pnpm --dir web test`
- **Project hygiene:** `bora dev lint "Istanbul/PerfPhaseA" && bora dev status "Istanbul/PerfPhaseA"`
- **Synthetic data only:** All tests and benchmarks use synthetic fixtures (`tests/fixtures/`, `tools/chattr/tests/fixtures/`). Never commit real personal data.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification command passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] Relevant test suites and `mypy` passed (and `pnpm --dir web run build` + `pnpm --dir web test` when `web/src` or box JS changed)
- [ ] Author and committer are the maintainer (repo-local git identity); AI assistance credited with a `Co-Authored-By:` trailer
- [ ] No real personal data, generated databases, or untracked artifacts staged
- [ ] Commit message format: `{ticket-id} {task-id}: {title}`
- **Branch:** `2026-Istanbul/PerfPhaseA` (merged into `working` when complete; never commit to `main`).

## Tasks Breakdown

Each item becomes one ticket after Requirements approval. Order puts measurement first, then lowest-risk database/correctness wins, then the highest-payoff rendering/filing wins, then collectors/PDF/AI, then web/frontend:

1. **Synthetic performance benchmark harness** (R1): deterministic large synthetic box generator and timing script measuring baseline wall times across filing, incremental/full redraw, `sync_chattr`, identity linking, maintenance load, and search; record baseline numbers in the ticket notes.
2. **Additive SQLite indexes & WAL mode across all databases** (R2): `caixa.sqlite` Migration 11, `chattr.sqlite` Migration 7 + WAL + read-only `?mode=ro` support, non-destructive in-place `mail/index.sqlite` indexes, `library.sqlite` index, `jobs.sqlite` WAL; migration + `--read-only` upgrade tests.
3. **Fix O(N²)/N+1 queries, >32k SQL limit, and streaming SHA-256** (R3): single-pass identity/alias maps in `sync_authors`, `sync_tags`, `identities.names`, and `Service` people methods; chunked `IN (...)` in `_mail_import` and `remove_people`; grouped SQL in `maintenance._rows()`; two-step `summaries.pending()`; streaming chunked SHA-256 in `inputs.py` and Chattr parsers/records.
4. **Pre-render `v2` fingerprinting & persistent read-only worker pool** (R4, D2): pre-render input digest for every `PageSpec`, exhaustive invalidation tests, parent-side dirty filtering, `ProcessPoolExecutor` worker initializer with read-only `chattr.sqlite`, clean break from `v1` `pages.fingerprints.json`.
5. **Single-pass publish, single mail-import publish & SQLite `_stats()`** (R5): return page-path map from `commands.publish()`, eliminate 2nd/3rd `Renderer(db)` loads and duplicate `draw_documents()` in `_Chattr._publish()`, run summaries before final publish in `_mail_import`, use `attachments.size` in `_stats()`.
6. **Incremental & parallel attachment filing** (R6): memoize mail image dimensions (`w`, `h`) in `attachments.processing_info` for `_mail_noise()`, skip unchanged filed rows without disk probes, parallelize Pillow/FFmpeg/ffprobe conversions, persistent `exiftool -stay_open` helper.
7. **Collector & mail parser throughput** (R7): bulk iMessage attachment `JOIN` + cached handle/group formatting; cached directory maps in Google Voice & Voicemail; single-pass `MboxParser` (no `get_message()` for `From `, offset-based worker reads); contiguous range verification in `mail/write.py`.
8. **PDF, OCR, validation & local AI throughput** (R8, D3): skip OCR on already-imported `source_sha256` in `PdfCollector.run()`; cache `ocr.tools()` probe; OCR-page-only pixel-diff validation (and skip throwaway validation/metadata-restore in `library/analyze.py`); remove duplicate SHA-256 passes in organized import; decouple worker refill from `ordered=True` in `in_parallel`; pre-normalize document text once in `enrich._header()`; HTTP keep-alive in `OpenAICompatibleTranslator`; timeout + leak-free error handling in `apple_intelligence.py`; `np.argpartition` top-k in `documents/search.py:_close()`.
9. **Web server (`caixa/web.py`) single-read, caching & compression** (R9): remove double file read in `_box_file()`, cache `page_scripts()` in `_box_page()`, add `ETag`/`304`, `Cache-Control: no-cache`, and gzip compression.
10. **Box JS & React UI responsiveness** (R9, R10): debounce filters and drop redundant NFD folding in `index.js`, `documents-index.js`, and `find.js`; fix `mousemove` layout thrashing in `index.js`; replace 700 ms `jobs.list` polling with SSE; window rows in `MailList.tsx` and add pagination beyond 300 rows in `LeftoversSection.tsx`; rebuild `caixa/data/web/`.
11. **Post-optimization benchmark comparison & documentation** (R1, R10): re-run the Ticket 1 synthetic benchmark, record before/after numbers in `Development.md` and the project completion report, and run full Python + Chattr + mypy + web/Playwright verification.

## Risks and assumptions

- **Pre-render fingerprint completeness (Ticket 4):** Missing any input that affects rendered HTML would cause a stale page to be skipped. Mitigated by writing explicit invalidation tests for every single input (messages, attachments, reactions, handles, summaries, `page_links`, `identity`, `identity_documents`, templates) and running an equivalence test comparing full vs. incremental output byte-for-byte.
- **SQLite WAL sidecars (`-wal`/`-shm`) with `undo` and `--read-only`:** `undo._copy_database()` uses SQLite's online `backup()` API which handles WAL safely, and we must verify clean WAL checkpointing on close so a box copied to read-only media (or opened `--read-only`) never fails on an uncheckpointed WAL file.
- **Mail import deferred publish (Ticket 5):** Skipping publish during `collector.run()` inside `_mail_import` must still leave the box consistent if `_summarize()` fails or is cancelled — `_publish()` must always run in a `finally`/post-summary step even when summaries fail or are cancelled.
- **ExifTool `-stay_open` lifecycle (Ticket 6):** Persistent subprocess must cleanly terminate (`-stay_open False`) on normal exit, errors, and job cancellation, and gracefully fall back when ExifTool is not installed.
- **HTTP `ETag`/`304` and Safari/Chromium caching (Ticket 9):** Must never serve stale box pages after `Update the pages`; `Cache-Control: no-cache` forces revalidation on every request while letting unchanged assets return `304` with zero body transfer.

## Open questions

- None blocking approval. Once the maintainer approves these Requirements and gives the word to go, tickets 1–11 will be created from the Tasks Breakdown on branch `2026-Istanbul/PerfPhaseA`.
