---
hierarchy:
- Istanbul
- PerfPhaseA
last_reviewed: 2026-12-10
worktree: false
origin_branch: working
focus: "Eliminate the highest-impact Python, SQLite, rendering, collector, and web-serving performance bottlenecks across Caixa and Chattr without changing visible box layout or requiring re-imports"
---

# PerfPhaseA

## Background

Across the completed Istanbul projects (`Phase1-Collector`, `Phase 1.5 - Mbox`, `Phase 1.5 - PDF`, `InterfaceUpdates`, and `PDF-Maintenance`), Caixa has grown to handle real-world archives of 48,000+ pages, 30,000+ attachments, multi-gigabyte mboxes, and thousands of PDFs. Most authoring and importing runs on a fast Apple Silicon Mac (M-series Max), while the long-term target for serving the static box and optional read-only service includes lower-end hardware such as a Raspberry Pi or Pi Zero.

A codebase audit on `working` (`40837b42`) showed that the biggest authoring slowdowns are **not** Python bytecode limits — the CPU/GPU heavy lifting (SQLite/FTS5, PyMuPDF, pikepdf, Pillow/libheif, NumPy BLAS, FFmpeg, Tesseract, Whisper.cpp, Apple Intelligence, local LLMs) is already native code. Instead, wall time is dominated by **redundant full-archive work, missing SQLite indexes, O(N²)/N+1 patterns, serial media/I/O orchestration, and uncached web-serving reads**:

### Measured & Audited Findings

1. **Page redraws & worker pool overhead (`tools/chattr/src/chattr/pages.py`, `caixa/collectors/chattr.py`, `caixa/service.py`)**
   - On a 48,012-page / 31,117-file box where only 3 pages changed, `Update the pages` took **126 s** (`41 s` filing + `85 s` rendering on 4 workers).
   - `_Site.draw()` checks `pages.fingerprints.json` *after* constructing each page's full context (message dicts, JSON column parsing, base64 inline mail images up to 4 MB, HTML sanitization, `#chattr-data` JSON island) and running `json.dumps(context)` twice.
   - `_draw_in_workers()` splits pages into `workers * 4` shares with no worker initializer; every share opens `chattr.sqlite` read-write (non-WAL, 5 s timeout) and loads the entire archive via `Renderer(db)` + `_Relations` (**32 full-archive loads** at 8 workers).
   - `_Chattr._publish()` constructs `Renderer(db)` 3 times in the parent process and calls `draw_documents(box)` twice; mail imports with summaries enabled run full publish **twice** (`collector.run()` then `_summarize()` → `_refresh_all()`).
   - `_stats()` calls `file.stat().st_size` on disk for every attachment in the archive on every index redraw, even for category-only (`scope="index"`) updates.

2. **Attachment filing & media processing (`tools/chattr/src/chattr/filing.py`, `attachment_manager.py`, `caixa/collectors/inputs.py`)**
   - `_mail_noise()` opens *every already-filed mail image* with `PIL.Image.open()` on every redraw; Passes 1–2 scan disk paths across all attachments even when nothing moved.
   - Pillow HEIC/PNG/WebP → JPEG conversion, FFmpeg → `.m4a` transcoding, `ffprobe`, and per-JPEG `exiftool` Perl subprocesses all run strictly single-threaded.
   - `inputs.unpack()` (`archive.read_bytes()`), `records.py`, `google_voice_parser.py`, and `voicemail_parser.py` read entire `.zip` or media files into RAM just to compute SHA-256 (OOM risk on multi-GB archives/videos).

3. **SQLite schema, locking, & O(N²)/N+1 queries (`caixa/schema.py`, `caixa/master.py`, `caixa/identities/`, `caixa/documents/maintenance.py`, `caixa/mail/`, `caixa/service.py`)**
   - Missing indexes cause full-table scans on `aliases(normalized, service)` (hit on every unknown mail recipient in `sync_chattr`), `items(service)`, `chunks(embedding_model)`, `document_tags(tag)`, `document_fields(field, item_id)`, `document_runs(stage, item_id)`, `documents(ocr_status, ai_status, processing_status)`, `mail/index.sqlite:mails(sha256, sender_address)`, and `library.sqlite:proposals(state, confidence)`.
   - `chattr.sqlite` and `jobs.sqlite` do not enable WAL mode (`chattr.sqlite` also uses the default 5 s lock timeout), causing reader/writer contention.
   - `sync_authors` and `sync_tags` call `people.match()` per author/tag, re-querying and NFKD-normalizing the entire `people` and `aliases` tables every time (`O((D·T + U) · (P + A))`). `identities/names.py` runs N+1 alias and shared-item queries plus `O(F · I · A)` repeated folding.
   - `maintenance._rows()` runs 6 correlated per-document subqueries (including `SUM(LENGTH(text))` over all `document_pages`) and re-parses all `document_runs` JSON on every tab open.
   - `_mail_import()` (`caixa/service.py:1609`) passes all selected mail positions into a single unchunked SQL `IN (?, ...)` — crashing beyond SQLite's 32,766 parameter limit. `summaries.pending()` loads every email's full text in the box into RAM just to check which threads need summaries.

4. **Collectors, mail, PDF & local AI throughput (`parsers/`, `caixa/mail/write.py`, `caixa/collectors/pdfImport.py`, `caixa/documents/pdf/`, `caixa/documents/enrich.py`, `caixa/apple_intelligence.py`, `caixa/parallel.py`)**
   - `imessage_database_parser.py` opens a fresh SQLite connection *per message with attachments*, recomputes uncached `phonenumbers.parse()` and group chat names per row, and suffers lock/GIL contention in its threaded path.
   - `google_voice_parser.py` and `voicemail_parser.py` call `.glob()` on large directories per attachment (`O(M · N_dir)`).
   - `mbox_parser.py` calls `box.get_message(key)` just to read the `From ` line (double-parsing every mail) and loads/pickles all raw mbox bytes into RAM for worker IPC. `caixa/mail/write.py` verifies `.part` files with strided slicing (`[i::count]`) that defeats OS sequential read-ahead.
   - `pdfImport.py` runs `_examine_all(..., ocr=ocr)` *before* checking `source_sha256` against `master.sqlite` (re-OCRing already-imported scans on folder re-import); `ocr.py` spawns 2 uncached `tesseract` subprocesses on every PDF; `validate.py` pixel-diffs untouched digital pages (and `library/analyze.py` runs full OCR + metadata-restore + validation only to immediately delete the PDF); organized-only imports hash files up to 4 times.
   - `in_parallel(..., ordered=True)` causes head-of-line blocking during `enrich_documents`; `enrich._header()` runs `O(authors × doc_bytes)` Unicode normalization; `OpenAICompatibleTranslator` has no HTTP keep-alive; `apple_intelligence.py` has no read timeout on `stdout.readline()` and leaks worker slots on unexpected exceptions.

5. **Web server & frontend responsiveness (`caixa/web.py`, `tools/chattr/src/chattr/templates/*.js`, `caixa/documents/templates/*.js`, `web/src/client/`)**
   - `caixa/web.py:_box_file()` calls `browse.file`, reading text/HTML/JS files ≤ 2 MB into RAM only for `_send_file` to discard the buffer and read from disk a second time. `_box_page()` reads 8 `.js` template files from disk uncached on every HTML request and regex-scans up to 512 KB. Every response sends `Cache-Control: no-store` with no `ETag`/`304` or gzip compression.
   - `index.js`, `documents-index.js`, and `find.js` run un-debounced O(N) filtering and redundant Unicode folding on every keystroke; `index.js` marquee drag triggers `getBoundingClientRect()` layout thrashing on every `mousemove` and polls `jobs.list` every 700 ms instead of using `/api/caixa/events` SSE.
   - `MailList.tsx` and `ImproveSection.tsx` render unvirtualized tables; `LeftoversSection.tsx` hard-caps display at 300 proposals without pagination.
   - *(Tracked for scoping decision)* Monolithic person HTML pages (e.g. 84 MB / 718k DOM nodes at 100k messages) and eager download of all `.data/*.js` pieces on page load.

## Goals

1. **Establish a repeatable synthetic performance benchmark** covering redraws (3-page incremental and full), attachment filing, master sync, identity linking, maintenance load, and search so every optimization is measured honestly before and after.
2. **Make incremental page redraws and attachment filing fast** — skip unchanged pages before rendering/serialization, filter dirty pages before spawning a persistent read-only worker pool, stop double-publishing, memoize mail image dimensions, and parallelize media conversions.
3. **Eliminate SQLite & algorithmic bottlenecks** — add missing indexes across `caixa.sqlite`, `chattr.sqlite`, `mail/index.sqlite`, and `library.sqlite`; enable WAL on `chattr.sqlite` and `jobs.sqlite`; fix O(N²)/N+1 identity, maintenance, and summary queries; fix the >32k SQL `IN (...)` crash and full-file `read_bytes()` OOM hazards.
4. **Remove wasted work in collectors, mail, PDF, and local AI pipelines** — bulk iMessage attachment loading, directory caching for GV/Voicemail, streaming/contiguous mbox parsing & verification, pre-OCR duplicate skipping, cached `tesseract` probing, targeted validation, non-blocking enrichment workers, HTTP keep-alive, and safe Apple Intelligence timeouts.
5. **Make `caixa serve` and the browser pages lightweight and responsive** — remove double file reads and uncached template reads, add `ETag`/`304` and gzip, debounce/optimize box JS filters, replace 700 ms polling with SSE, and window/paginate large React lists.
6. **Migrate existing boxes automatically, in place, with zero re-importing** — purely additive SQLite migrations, non-destructive `mail/index.sqlite` index upgrades, lazy `processing_info` dimension backfill, and a clean `pages.fingerprints.json` upgrade that avoids rewriting 48,000 unchanged HTML pages on first open.

## Non-goals

- **Phase B (native vector search index via `sqlite-vec` / `usearch`)** — out of scope for PerfPhaseA unless explicitly pulled in; brute-force NumPy search in `chunks` gets its missing `embedding_model` index here, while replacing the vector engine itself is a separate project.
- **Phase C (Rust read-only presentation server for Raspberry Pi / Pi Zero)** — separate future project. PerfPhaseA keeps the codebase in Python (and existing TypeScript/JS) while improving static/served behavior that benefits both.
- **Rewriting Chattr or breaking Chattr's standalone independence** — Chattr continues to run without importing Caixa, and all existing Chattr tests stay passing.
- **Changing the visible box folder layout (`LAYOUT = 2`) or archival naming rules** — existing boxes keep their paths and names unchanged.
- **Changing semantic behavior of collectors, cleaning rules, reconciliation, or UI visual design** — outputs remain functionally and visually equivalent (byte-identical HTML where templates are untouched).

## Target users

- The box owner authoring and maintaining a large real archive (tens of thousands of pages/attachments, multi-GB mboxes, thousands of PDFs) on an Apple Silicon Mac, who runs `Update the pages`, imports, and maintenance frequently.
- Anyone browsing a large served or static box on modest hardware (lower-end laptops, tablets, or later a Raspberry Pi host).

## User stories

- As the owner of a 48,000-page box, I want sorting or renaming a handful of people and clicking **Update the pages** to finish in a few seconds instead of two minutes, so authoring feels immediate.
- As the owner importing a large mail selection (>32,000 messages) or multi-GB zip export, I want Caixa to stream and batch cleanly without crashing on SQLite parameter limits or running out of memory.
- As the owner re-importing a folder of PDFs or running Maintenance, I want Caixa to skip OCR on files already in the box, open the Maintenance tab quickly, and keep all local LLM workers busy without stalling behind one slow document.
- As the owner upgrading an existing box, I want all performance improvements to apply automatically on first open without re-importing my exports, re-reading my mboxes, or rewriting 48,000 untouched HTML pages.

## Constraints

- **Automatic, non-destructive migration of existing boxes:** `caixa.sqlite` (Migration 11), `chattr.sqlite` (Migration 7), `mail/index.sqlite` (in-place additive indexes — never dropping existing indexed sources), `library.sqlite`, and `jobs.sqlite` must upgrade seamlessly on open while keeping un-migrated boxes readable in `--read-only` mode.
- **Chattr independence:** Changes inside `tools/chattr/` must work standalone without Caixa and remain compatible with the Chattr mirror workflow.
- **Long jobs use the Workers setting (`AGENTS.md`):** Parallelizable work uses `caixa.parallel.in_parallel` (or persistent worker pools), keeping database writes, file moves, and logs serial on one thread.
- **Synthetic data only:** All tests and benchmarks use synthetic fixtures only; never commit real personal data.
- **Verify & regression discipline:** Existing Python (`2,660+`), Chattr, and web/Playwright (`400+`) test suites must continue to pass; no test of existing behavior is changed or retired without maintainer agreement.

## Success criteria

- Synthetic large-box benchmark (established in Ticket 1) shows order-of-magnitude improvements on incremental redraws (few changed pages among thousands), attachment filing of already-filed archives, identity/tag linking, maintenance tab loading, and collector imports.
- Every database migration and `pages.fingerprints.json` / `processing_info` upgrade is verified against synthetic pre-Phase-A boxes (both read-write upgrade and `--read-only` open), with zero re-imports and no unnecessary full-box HTML rewrites.
- Large mail imports (>32,766 messages) and streaming zip/media hashing pass dedicated scale/regression tests without SQLite limit errors or full-file memory loads.
- All existing Python, Chattr, and web/Playwright tests pass, and `caixa serve` serves box files without double reads, uncached script reads, or unnecessary full-payload re-transfers.
