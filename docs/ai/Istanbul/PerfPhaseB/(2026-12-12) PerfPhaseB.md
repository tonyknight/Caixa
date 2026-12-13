---
hierarchy:
- Istanbul
- PerfPhaseB
last_reviewed: 2026-12-12
focus: "Unified, incremental, dependency-friendly cross-domain retrieval store (.caixa/index.sqlite + native vector index) powering Stage 2's custom local personal LLM and Phase C's low-RAM Rust server"
status: draft — execute gated after Photos, Video, and Obsidian/Markdown collectors
---

# PerfPhaseB

## Background

Following the completion of `Istanbul/PerfPhaseA` (merged to `working` at `50f021b0`), Caixa's authoring pipeline on an Apple Silicon Mac is fast across SQLite indexing, page rendering, attachment filing, mail parsing, PDF OCR/AI throughput, HTTP serving, and frontend UI responsiveness. However, `PerfPhaseA` deliberately left **semantic search and cross-domain retrieval** untouched aside from adding the `chunks(embedding_model)` index and `np.argpartition` top-k selection (**Decision D3** in `PerfPhaseA`), deferring the replacement of brute-force vector search to **Phase B**.

At the same time, Caixa's roadmap has two major consumers waiting on retrieval:

1. **Three remaining Phase 1.5+ collectors:** **Photos (with EXIF/GPS/caption metadata)**, **Home Videos (with speech transcripts and keyframes)**, and **Markdown / Obsidian vaults (with frontmatter, headings, tags, and `[[wikilinks]]`)**.
2. **Phase 2 (Stage 2 — Custom Local Personal LLM):** As set out in `README.md` Part 2, Caixa's personal AI obeys one governing rule: **facts come from records and are cited, never memorized inside model weights**. Training is for *archivist skill* (querying the box, citing stable record IDs, distinguishing similar events by date/person, and refusing when the record is silent), using retrieval-augmented fine-tuning (RAFT) over grounded box passages with `private` items excluded.
3. **Phase C (Stage 3 — Read-Only Presentation Server):** Serving the box (and Ask) on modest hardware such as a **Raspberry Pi or Pi Zero** via a standalone Rust binary with zero Python or NumPy runtime dependencies.

### Current limits in `working` (`50f021b0`)

1. **Split retrieval silos inside `caixa.sqlite`:**
   - **Documents (`caixa/documents/search.py`, `caixa/documents/ask.py`):** Hybrid lexical (`documents_fts`) + semantic (`chunks`) search hard-joins `chunks` directly to `documents` (`JOIN documents d ON d.item_id = c.item_id`) and assumes PDF-specific locators (`page`, `start`, `end` from `caixa/documents/passages.py`).
   - **Messages / Mail / Social (`caixa/textsearch.py`):** Lexical-only `items_fts` (`WHERE type != 'document'`) over individual `items.text` rows — no conversation-session grouping, no semantic vectors, and no connection to `ask.py`.
2. **Brute-force full-BLOB matrix scans in Python RAM (`search.py:_close()`):**
   - Every semantic query loads *all* matching `(text, embedding)` rows for the active `embedding_model` from SQLite into Python, unpacks raw `float32` buffers, allocates a contiguous `np.vstack(...)` matrix, multiplies against the query vector, and extracts top-k via `np.argpartition`.
   - At synthetic PDF benchmark scale (`1,200` chunks), this takes `0.0052 s` on an M-series Max. Once messages, mail, social posts, Obsidian notes, photos, and video transcripts are embedded (250k–1M+ chunks across a lifetime archive), raw float32 vectors + passage strings reach **0.8–4.0 GB** per query scan — stalling searches, starving a local LLM's RAM/KV cache, and OOM-killing a Raspberry Pi Zero (512 MB RAM).
3. **Archival DB bloat and model churn:**
   - Embedding BLOBs live inside the archival `caixa.sqlite` `chunks` table alongside immutable personal records. Changing embedding models or adding a visual embedding space bloats and fragments `caixa.sqlite`.
4. **Under-used incremental and privacy primitives:**
   - `caixa.sqlite` already maintains the append-only `change_log` (`change`, `item_id`, `operation` `insert`/`update`/`link`/`delete`, `version`), `items.privacy` (`private`, `family`, `public`), and normalized `item_people` roles — all built specifically so downstream Stage 2 indexes can catch up incrementally instead of rescanning the archive.

### Why we are writing this plan now — and waiting to execute it

Experience across `Phase1`, `Mbox`, `PDF`, `InterfaceUpdates`, and `Social` proved that **real exports finish the schema**. Designing and executing Phase B's index *before* Photos, Videos, and Obsidian vaults are implemented would force us to guess their final schemas, transcript structures, and metadata conventions — causing avoidable migrations and refactors.

Instead, we document **Istanbul/PerfPhaseB** thoroughly now (and finalize Requirements + tickets after design agreement) so that:
- The **Photos, Video, and Obsidian collectors** are built with the minimal archival hooks Phase B requires on the first pass.
- **Execution of `PerfPhaseB` begins immediately after** those three collectors are validated against real user data, targeting finalized schemas across all seven domains at once.

---

## Why we are doing Phase B (Concrete Gains)

### 1. Retrieval performance & low-memory serving (Pi / Pi Zero + Phase C)
- **Sub-10 ms, constant-memory ANN queries:** Native ANN search (`usearch` HNSW over `mmap` or `sqlite-vec`) returns only the top-$k$ `chunk_id` candidates; SQLite reads full passage text and metadata *only for the winning ~20–50 rows* instead of scanning gigabytes of float32 blobs in Python.
- **`f16` / `int8` quantization:** Shrinks memory footprint by **2×–4×** with minimal recall drop (and optionally supports exact float32 rescoring of top candidates + reciprocal rank fusion with FTS5).
- **Zero-Python Phase C compatibility:** Both `usearch` and `sqlite-vec` read the identical on-disk binary format natively from **Rust** and **Python**, letting an M-Max build/update indexes while a Pi / Pi Zero serves the box and Ask with zero Python or NumPy overhead.

### 2. Directly enables Phase 2 (Custom Local Personal LLM)
Phase B is not just an optimization — it is the retrieval and training-data backbone required by Stage 2:
- **Coherent cross-domain context for small models:** Isolated chat messages (`"Yes!"`, `"At 4"`) fail both embedding similarity and small-LLM comprehension. Session-level message grouping, heading-aware Markdown splitting, timed video transcript segments, and photo metadata cards give 3B–8B local models clean, self-contained evidence with exact provenance.
- **Training/inference parity for RAFT fine-tuning:** Generating RAFT `(question, retrieved chunks, cited answer / refusal)` datasets uses the *exact same* chunk boundaries, metadata headers (speaker/date/domain), hybrid retriever, hard-negative distractors, and citation locators as live `Ask` inference — preventing distribution shift between adapter training and runtime.
- **Fast synthetic RAFT generation & automated eval gating:** Sub-10 ms cross-domain retrieval allows sampling thousands of realistic hard-negative distractor sets and running deterministic citation verification evals across the full archive in minutes whenever a new adapter is trained or swapped.
- **Enforced privacy boundaries (`private` / `family` / `public`):** Syncing `items.privacy` into `.caixa/index.sqlite` guarantees sealed/private items are **never included in RAFT fine-tuning corpora** (so private facts never enter LoRA weights) and are excluded from non-owner/heir queries at runtime — taking effect immediately on privacy edits without retraining.
- **Multi-domain balance & graph context:** Domain tagging stops high-volume casual chat logs from drowning out dense Obsidian notes or official PDFs during top-$k$ selection, while `[[wikilink]]` edges unlock 1-hop context expansion for Phase 2 reasoning.
- **RAM headroom for local inference:** Keeping vector search memory-mapped and compact prevents retrieval from competing with local LLM weights and KV cache on laptops or Pi-class hosts.
- **Zero-risk re-indexing across decades of model churn:** Separating derived `.caixa/index.*` artifacts from archival `caixa.sqlite` lets the owner upgrade embedding models (e.g., to Apple `NLContextualEmbedding` or a newer local GGUF embedder) cleanly at any time without mutating archival history.

---

## Target architecture & how we get there

```text
  caixa.sqlite  (archival truth: items, people, aliases, privacy, item_people,
                 domain tables, append-only change_log cursor)
       │
       │  incremental read: "rows since change_id N"
       ▼
  Domain Chunkers + Index Sync Pipeline (Python on authoring host)
   ├─ PDFs              ─► 1,000-char overlapping page passages (page, start..end)
   ├─ Messages          ─► time/turn conversation sessions (item_ids, #m-<id>)
   ├─ Mail & Social     ─► per-email / per-post chunks + metadata (#m-<id> / post)
   ├─ Photos            ─► EXIF/GPS/place/album/caption/OCR card + optional key visual vec
   ├─ Videos            ─► timed Whisper segments (start_ms..end_ms) + sampled frames
   └─ Obsidian/Markdown ─► heading-aware sections (heading_path) + frontmatter + [[links]]
       │
       ▼
  Derived Index Sidecar  (.caixa/index.sqlite + named vector index files)
   ├─ chunks            (chunk_id, domain, primary_item_id, item_ids_json, ts_start, ts_end,
   │                     privacy, title, locator_json, text, content_hash)
   ├─ chunks_fts        (FTS5 BM25 virtual table over chunk text + place/title/tags)
   ├─ chunk_people      (chunk_id, person_id, role)
   ├─ chunk_tags        (chunk_id, tag)
   ├─ item_links        (from_item_id, to_item_id, kind, label — Obsidian [[wikilinks]] etc.)
   ├─ index_state       (space, model_id, last_change_id, schema_version, updated_at)
   └─ vectors           (per-space file, e.g. index.text.usearch, optional index.visual.usearch)
       │
       ├──► Python Retrieval API  ──► `Ask`, unified search UI, RAFT dataset builder, evals
       └──► Phase C Rust Binary   ──► read-only serving & retrieval on Pi / Pi Zero
```

### Six architectural pillars

1. **Clean separation between archival DB and derived index (`.caixa/index.*`):**
   - `caixa.sqlite` remains the portable, compact archival master. All derived FTS5 tables, quantized ANN files, watermarks, and graph/filter lookup tables live in `.caixa/index.sqlite` (+ sidecar `*.usearch` files when `usearch` is selected).
   - Deleting `.caixa/index.*` loses zero user data; running an index rebuild regenerates it deterministically from `caixa.sqlite` and archived files on disk.
2. **Multiple named vector spaces (`text` + `visual`):**
   - Indexes are namespaced by `(space, model_id)` (`text` first for all seven domains; optional `visual` later for CLIP/SigLIP photo and video-keyframe embeddings).
   - A query searches lexical FTS5 + `text` vector space out of the box, and automatically blends `visual` ANN hits via reciprocal rank fusion (RRF) when present — with zero schema migration needed to enable visual search later.
3. **Pluggable per-domain chunkers & unified citation locators:**

   | Domain | Chunk unit | Citation locator | Structured metadata indexed |
   | --- | --- | --- | --- |
   | **PDFs** | 1,000-char overlapping page passages (`passages.py`) | `{"page": int, "start": int, "end": int}` | `author`, `category`, `tags`, `date` |
   | **Messages** | Conversation session (contiguous messages grouped by gap/cap) | `{"anchor": "#m-<id>", "item_ids": [...]}` | `service`, `conversation`, `people`, time span |
   | **Mail** | Cleaned email / thread entry | `{"anchor": "#m-<id>", "account": ...}` | `sender`, recipients, `subject`, `date` |
   | **Social** | Post / album description + media context | `{"platform": ..., "post_id": ...}` | `place`, `lat`/`lon`, `kind`, tagged people |
   | **Photos** | Metadata card (EXIF time, place/reverse-geo, caption, album, OCR/VLM notes) + optional `visual` vector | `{"item_id": ..., "path": ..., "kind": "photo"}` | `taken_at`, `lat`/`lon`, `place`, `depicted` people, album/tags |
   | **Videos** | Time-windowed speech transcript chunks (e.g., ~30–60 s windows with overlap) + sparse keyframes | `{"item_id": ..., "start_ms": int, "end_ms": int}` | `taken_at`, `lat`/`lon`, `place`, speakers/people, tags |
   | **Obsidian / Markdown** | Heading-aware section preserving `# H1 > ## H2` breadcrumb + YAML frontmatter context | `{"item_id": ..., "heading_path": ..., "slug": ..., "block_id": ...}` | frontmatter dates/props, `#tags`, outgoing `[[wikilinks]]` |

4. **First-class structured filters & personal knowledge graph:**
   - Every chunk row carries uniform filter columns (`domain`, `ts_start`, `ts_end`, `privacy`, `latitude`, `longitude`, `place_text`) paired with indexed join tables `chunk_people(chunk_id, person_id, role)` and `chunk_tags(chunk_id, tag)`.
   - Queries such as *"photos of Ana in Lisbon in 2019"*, *"Obsidian notes tagged `#health` since 2023"*, or *"videos from December 2021"* resolve accurately by combining SQLite predicate filtering with FTS5 and ANN retrieval.
   - `item_links` stores directed edges (starting with Obsidian `[[wikilinks]]` and identity links), supporting 1-hop context expansion and domain-diverse top-$k$ selection for Stage 2's LLM context builder.
5. **Incremental sync driven by `change_log`:**
   - A background job / CLI command reads `change_log WHERE change > last_change_id ORDER BY change`:
     - `insert`: run the item's domain chunker (or re-sessionize touched message window), index text/FTS/tags/people, and batch-embed new chunks.
     - `update` (essential for live Obsidian vault edits and metadata/privacy edits): replace affected chunks in `.caixa/index.sqlite`, remove stale vector IDs, update `privacy`, and re-embed only modified chunks.
     - `link`: update `chunk_people` / `item_links` metadata cleanly with zero re-embedding.
     - `delete`: tombstone/delete removed chunks and vacuum/prune vector IDs on threshold.
6. **Unified hybrid retriever & deterministic citation verifier (`Ask` + Stage 2 RAFT):**
   - Replace/generalize single-domain retrieval behind a unified retriever (`lexical BM25` + `text ANN` + optional `visual ANN` + RRF fusion + optional domain-diversity / 1-hop graph boost) enforcing `privacy` rules before any snippet returns.
   - Preserve existing `caixa/documents/search.py` and `caixa/textsearch.py` callers via backward-compatible adapters while letting `Ask` cite messages, mails, social posts, PDFs, photos, timestamps inside videos (`02:22`), and Obsidian headings.

---

## Phase 1.5+ readiness contract (before Phase B executes)

Implementing **Obsidian/Markdown**, **Photos**, and **Videos** *before* executing `PerfPhaseB` guarantees Phase B is built against real schemas and real data. While building those three collectors, each should satisfy four lightweight archival rules so Phase B snaps cleanly on top with zero schema rewrites:

1. **Standard Master contract:** Every imported note, photo, and video creates/updates an `items` row (with `privacy`, `timestamp_utc`, `tz_offset_minutes`, `time_precision`, `content_hash`, `version`), `item_people` links (`author`, `depicted`, `mentioned`, `participant`), and append-only `change_log` entries — including `update` log entries when an Obsidian Markdown note changes on re-import.
2. **Videos preserve timed transcript segments:** Store Whisper/speech segments with exact `(start_ms, end_ms, text)` timestamps rather than flattening the transcript into one undifferentiated blob, so Phase B can emit timestamped deep-link citations (`#t=...` / `start_ms..end_ms`).
3. **Photos and Videos preserve spatial/temporal metadata:** Record original capture timestamp + offset, GPS `(latitude, longitude)`, optional reverse-geocoded place string (city/region/country), captions/titles, and album/folder groupings.
4. **Obsidian / Markdown preserves structure & links:** Keep raw Markdown source (or section structure with `#` headings) alongside normalized body text so heading breadcrumbs survive chunking; extract YAML frontmatter tags/dates/aliases and resolve `[[wikilinks]]` / note targets cleanly.

---

## Execution path (high-level work packages once unblocked)

When Photos, Video, and Obsidian are live and `Istanbul/PerfPhaseB` enters Requirements + execution, the implementation breaks down cleanly into staged work:

1. **Benchmark & recall baseline harness:** Extend synthetic benchmarking to 250k–500k multi-domain chunks across PDFs, message sessions, mail, photos, videos, and Obsidian notes; measure index build time, incremental update latency, cold/warm RSS memory, query p50/p95, and recall@k vs. exact float32 scan (validating on an M-Max and under memory/CPU budgets matching Pi hardware).
2. **Derived index schema & incremental `change_log` cursor:** Create `.caixa/index.sqlite` schema (`chunks`, `chunks_fts`, `chunk_people`, `chunk_tags`, `item_links`, `index_state`), watermark tracking, privacy propagation, and incremental `insert`/`update`/`link`/`delete` sync daemon/command.
3. **Pluggable domain chunkers (all 7 domains):** PDFs (`passages.py` adapter), gap-bounded Messages sessions, Mail/Social chunks, Photo metadata cards, time-windowed Video transcript chunks, and heading/frontmatter-aware Obsidian chunker + `[[wikilink]]` graph extractor.
4. **Native vector index engine & quantization layer:** Wrap the chosen engine (`usearch` mmap + optional `sqlite-vec` comparison) behind a clean Python storage/search abstraction supporting named spaces (`text`, `visual`), `f16`/`i8` quantization, filtered queries, and clean rebuild/upgrade when switching embedding models; add explicit migration/cutover path for existing `PerfPhaseA` `caixa.sqlite:chunks` rows.
5. **Unified cross-domain hybrid retriever & `Ask` integration:** Fuse FTS5 + ANN via RRF across all domains, enforce `privacy` filtering, expand `ask.py` + web search UIs to cite cross-domain sources cleanly (including video timestamps, photo lightboxes, and note headings), and expose domain/person/date/tag/place filters.
6. **Phase 2 & Phase C integration hooks:** Expose deterministic chunk-sampling, hard-negative distractor mining, 1-hop `item_links` graph retrieval, and strict `privacy`-excluding corpus export APIs for the Phase 2 personal LLM / RAFT trainer, and document the frozen `.caixa/index.*` read-only file contract for Phase C's Rust server.

---

## Goals

- Replace brute-force Python/NumPy vector scans over `caixa.sqlite:chunks` with a constant-memory, sub-10 ms native index built for 250k–1M+ multi-domain chunks.
- Unify PDFs, Messages, Mail, Social, Photos, Videos, and Obsidian/Markdown notes into one privacy-aware hybrid retriever (FTS5 + dense vectors + structured filters + knowledge links).
- Keep `caixa.sqlite` clean as archival truth by moving disposable, model-specific vectors and derived FTS tables into rebuildable `.caixa/index.*` artifacts synced incrementally from `change_log`.
- Guarantee full **training/inference parity** for Phase 2's custom personal LLM (chunk structure, hard-negative mining, privacy exclusion, deterministic citation locators).
- Ship an open, language-neutral on-disk index format readable directly in read-only mode by a future **Phase C** Rust server on a Raspberry Pi / Pi Zero with no Python or NumPy dependency.

## Non-goals

- Implementing the Photos, Video, or Obsidian/Markdown collectors themselves (pre-requisite Phase 1.5+ projects).
- Training the Phase 2 fine-tuned LLM adapters, LoRA pipelines, or conversational persona layer (Phase 2 sits on top of Phase B).
- Writing the Phase C Rust HTTP/presentation server binary itself (Phase C reads Phase B's frozen `.caixa/index.*` + `caixa.sqlite` contract).
- Breaking Caixa's standalone HTML box browsing (`file://`), changing `LAYOUT = 2`, or violating Chattr's zero-`caixa`-import boundary.
- Sending personal data, embeddings, queries, or photos to external cloud services by default (strict local-first guarantee remains).

## Target users

- **Box authors on macOS (M-series Max):** Indexing large multi-domain personal archives quickly, re-embedding cleanly as local models improve, and editing live Obsidian vaults without slow full re-indexes.
- **Stage 2 Personal LLM / `Ask` users (owner & heirs):** Asking natural questions across an entire life archive with fast grounded citations, strict privacy controls, and zero hallucinated facts.
- **Low-end hardware deployments (Phase C / Pi / Pi Zero):** Running read-only search and retrieval within tight RAM budgets (< 512 MB total host memory).

## User stories

- As a box owner with 50k photos, 5k videos, 10k Obsidian notes, and decades of messages/mail/PDFs, I want searching or asking a question to return grounded, multi-domain results in milliseconds without saturating RAM.
- As the owner continuously editing my Obsidian vault and updating item privacy (`private` vs. `family`), I want `.caixa/index.*` to update incrementally in seconds from `change_log` — never hiding private records poorly or rebuilding from scratch.
- As the builder of Phase 2's personal local LLM, I want to generate RAFT training pairs using the exact same session chunks, filters, hard negatives, and citation verifiers that `Ask` uses at runtime.
- As a family member or future Phase C maintainer running a read-only box on a Raspberry Pi Zero, I want retrieval to memory-map read-only index files directly from Rust without installing Python or loading multi-gigabyte NumPy arrays.

## Constraints

- **Gated execution order:** Requirements and tickets may be refined now, **execution waits** until Obsidian/Markdown, Photos, and Video collectors exist in `working` and are validated on real data.
- **Zero data loss & rebuildability:** `caixa.sqlite` remains the single archival source of truth; `.caixa/index.*` must always be rebuildable from scratch from `caixa.sqlite` and box files, and `--read-only` mode must tolerate missing or un-built derived indexes gracefully (falling back to lexical FTS / SQL queries or clear status).
- **Chattr independence & existing test discipline:** `tools/chattr/` stays dependency-free from `caixa`; existing `caixa`, Chattr, and web suites remain green; all tests/benchmarks use synthetic data only.
- **No external runtime database servers:** Everything stays file-based inside the box's `.caixa/` directory (zero Docker/Postgres/Qdrant/Milvus sidecars required for a basic box).
- **Local-first privacy invariants:** Non-local endpoints require explicit configuration/consent; `private`/sealed items are excluded by hard SQL/index predicates both in RAFT export and non-owner retrieval.

## Success criteria

- Synthetic 250k–500k multi-domain chunk benchmark proves p95 query latency ≤ 20 ms on M-Max (and low bounded RSS compatible with Pi-class targets), recall@20 ≥ 0.98 vs. exact brute-force float32 search (with RRF/rescore), and incremental updates proportional to `change_log` delta size rather than total archive size.
- Editing an Obsidian note, toggling `items.privacy`, linking a person, or deleting an item propagates accurately via `change_log` sync with zero stale private hits.
- Existing `caixa.documents.search` and `caixa.textsearch` behaviors pass parity tests, while unified cross-domain retrieval + `Ask` verifies citations across PDFs, Messages, Mail, Social, Photos, Videos (`start_ms..end_ms`), and Obsidian headings.
- Derived index files open and query cleanly in read-only mode (`chmod 0555` dir / `0444` files) without sidecar mutations.

---

## Open design decisions (to resolve before writing Requirements)

Before populating `PerfPhaseB Requirements.md` and creating tickets, agree on:

1. **Vector storage engine (`usearch` + `.caixa/index.sqlite` vs. `sqlite-vec` single-file vs. dual adapter):**
   - *Recommendation:* **`.caixa/index.sqlite` + `usearch` mmap sidecars** keyed by `(space, model_id)` — sub-linear $O(\log N)$ HNSW latency at 300k–1M+ multi-modal chunks, true read-only `mmap` for Pi Zero / Rust Phase C, built-in `f16`/`i8` quantization. Keep SQLite FTS5 + normalized filter tables right beside it in `.caixa/index.sqlite`.
2. **Quantization & optional rescore strategy:**
   - Default to `f16` vs. `i8` inside `usearch`, and whether to fetch `limit * 4` candidates cleanly or keep an exact `f16` rescore step when needed.
3. **Filtered ANN execution strategy:**
   - When filtering to a tight slice (e.g., 1 person × 1 year × `domain='photo'`, which may be only ~400 chunks out of 500k): SQLite pre-filter into exact candidate scoring below a threshold (say `< 5,000` matching rows via ID/dot-product) vs. adaptive over-fetch + SQLite predicate filtering vs. `usearch` predicate filtering.
4. **Legacy `caixa.sqlite:chunks` migration / cutover:**
   - Automatically ingest existing PDF embeddings from `caixa.sqlite:chunks` into `.caixa/index.*` on first build, keep `chunks` untouched as legacy/fallback for un-indexed boxes vs. deprecate writing embeddings back into `caixa.sqlite:chunks`.
5. **Conversation session-chunking boundaries for Messages:**
   - Time gap threshold (e.g. 4 hours / same calendar day), max characters/tokens per session chunk, overlapping boundary turns, and how mixed-language / translated turns are indexed (`body`, `transcript`, `translation`).
6. **Visual vector space (`visual`) timing inside Phase B:**
   - Wire the multi-space schema, `index_state`, and `(space, model_id)` plumbing in Phase B with `text` active immediately and `visual` optional/ready for Phase 1.5+ / Stage 2, OR bundle a concrete local CLIP/SigLIP visual embedder directly inside `PerfPhaseB`.
