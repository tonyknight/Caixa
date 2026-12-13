---
hierarchy:
- Istanbul
- PerfPhaseC
last_reviewed: 2026-12-13
focus: "Standalone zero-dependency Rust read-only presentation server (`tools/caixa-serve/` → `caixa-serve`) targeting Banana Pi BPI-M4 Zero with embedded llama.cpp, mDNS hostname access, and hybrid SD + eMMC staging"
status: approved 2026-12-13 (execution deferred until PerfPhaseB and Phase 2 Ask contract stabilize)
---

# PerfPhaseC Requirements

> **Execution gate:** This specification and its 8 deferred `todo` tickets are approved for planning on `working` and **held from execution** until:
> 1. Obsidian/Markdown, Photos, and Video collectors exist on `working`;
> 2. `Istanbul/PerfPhaseB` finishes and freezes `.caixa/index.sqlite` + `.caixa/index.<space>.usearch` in `docs/Documentation/IndexContract.md`; and
> 3. Phase 2's `Ask` prompt and citation schema stabilize on real data.
> When ready to execute, branch `2026-Istanbul/PerfPhaseC` from `working`.

## Overview

`PerfPhaseC` delivers the Stage 3 read-only presentation binary (`tools/caixa-serve/` building `caixa-serve`) — a single statically compiled Rust executable that turns any finished Caixa box into either:
- a zero-install heirloom reader across Linux (`aarch64` ARMv8.0-A / `x86_64`), macOS, and Windows decades after authoring, or
- a dedicated low-power pocket appliance running on a **Banana Pi BPI-M4 Zero** (`Allwinner H618`, `4 GB` or `2 GB` LPDDR4, `8/32 GB` eMMC + microSD/USB) with optional on-device AI (`Ask`) via compiled-in `llama.cpp` (`llama-cpp-2`), mDNS `.local` LAN access, and automatic hot-file staging from a self-contained read-only SD card onto local eMMC/SSD (`--cache-dir`).

Python (`caixa` + `tools/chattr/`) remains the authoring/importing workbench; `caixa-serve` contains zero import, editing, OCR, Whisper, or migration write logic.

## Goals

1. **Single-binary heirloom & appliance delivery (`D2`, `D3`, `D5`):** Package the async web/media server, SQLite + `usearch` hybrid retriever, built `caixa/data/web/` React bundle, and `llama.cpp` inference into one standalone `caixa-serve` binary (`tools/caixa-serve/`).
2. **Banana Pi BPI-M4 Zero hardware efficiency:** Target `aarch64` (`ARMv8.0-A` NEON, `GGML_NATIVE=OFF`), cold-start in `< 50 ms`, hold `<= 25 MB` idle RSS (no LLM loaded) and `<= 80 MB` non-LLM active working set, freeing `~3.1–3.5 GB` on a `4 GB` BPI-M4 Zero for a local 1.5B–3B `Q4_K_M` Phase 2 personal LLM + query embedder (and graceful static/search/remote-LLM mode on `2 GB` boards).
3. **Self-contained SD card + hybrid fast local caching (`D4`):** Keep the box on microSD/USB 100% portable and mounted read-only, while `--cache-dir` automatically stages/refreshes hot random-I/O files (`caixa.sqlite`, `index.sqlite`, `index.*.usearch`, GGUF models) onto onboard eMMC/SSD with seamless fallback to direct SD reads.
4. **Safe LAN appliance + mDNS `.local` convenience (`D1`):** Default to `127.0.0.1`; support opt-in `--listen` LAN mode and `--hostname <name>` advertising `<name>.local` over mDNS/Avahi with strict `Host` DNS-rebinding checks, optional `--token`, and conservative `--max-privacy family` defaults.
5. **100% read-only HTTP, security & search parity:** Match `caixa/web.py` routes/headers (`CSP`, `.caixa/` confinement, `INLINE`, `Range`, `ETag`/`304`, `gzip`) and `PerfPhaseB` (`IndexContract.md`) retrieval/citation verification bit-for-bit across Python and Rust.

## Non-goals

- Authoring, exporting/collecting, importing, attachment conversion, OCR, Whisper transcription, `Update the pages`, person editing/merging, or rebuilding `.caixa/index.*` from Rust.
- Training/fine-tuning LoRA/RAFT adapters on the presentation device.
- Mutating `caixa.sqlite`, `chattr.sqlite`, or box media files on the source archive under any circumstance.
- Breaking `file://` direct browser viewing or Chattr's standalone zero-`caixa`-import boundary in `tools/chattr/`.

## Architecture

### Components

| Component | Where | Responsibility |
| --- | --- | --- |
| **Rust binary workspace & CLI** | `tools/caixa-serve/Cargo.toml`, `tools/caixa-serve/src/{main,cli,config}.rs` | Parses CLI/env config (`--box`, `--cache-dir`, `--listen`, `--port`, `--hostname`, `--max-privacy`, `--token`, `--model`, `--embed-model`, `--llm-url`, `--llm-threads`, `--llm-ctx`, `--web-dir`), validates paths/privacy defaults, and orchestrates startup. |
| **Read-only box & hybrid cache manager** | `tools/caixa-serve/src/{box_store,cache}.rs` | Verifies `.caixa/box.yaml`, computes archive/file fingerprints, atomically stages hot files into `<cache-dir>/<box-key>/` when `--cache-dir` has headroom, and falls back to direct SD reads transparently. |
| **Async HTTP, media & static server** | `tools/caixa-serve/src/http.rs` | `tokio` + `axum` + `tower-http`: serves embedded `caixa/data/web/` (`--web-dir` override) on `/` and `/app/*`, `/box/<path>` with `.caixa/` block, inline script-hash CSP + `PDF_CSP`, `ETag`/`304`, streaming `gzip`, and async `Range` video/audio seeking. |
| **LAN guard & mDNS advertiser** | `tools/caixa-serve/src/mdns.rs` | Advertises `_http._tcp.local` for `<hostname>.local` while `caixa-serve` runs in LAN mode and maintains the allowed `Host` / `Origin` set (`127.0.0.1`, localhost, bound IP, `<hostname>`, `<hostname>.local`). |
| **Native hybrid retriever & RPC router** | `tools/caixa-serve/src/{retrieval,rpc}.rs` | `rusqlite` (bundled SQLite + FTS5, `?mode=ro&immutable=1`) + `usearch` Rust crate (`mmap` `f16` HNSW) implementing Phase B `IndexContract.md`, un-indexed `caixa.sqlite` fallback, hard `privacy` ceiling, and read-only `/api/caixa/rpc` + `/api/caixa/status` + `/api/caixa/events`. |
| **Embedded `llama.cpp` + citation verifier** | `tools/caixa-serve/src/{ask,verify}.rs` | `llama-cpp-2` FFI (`ARMv8.0-A`, `GGML_NATIVE=OFF`) running query embeddings + 1.5B–3B `Q4_K_M` generation over 4–6 concise passages + optional `--llm-url` remote client, plus deterministic `[n]` citation checking across all 7 domains (`Ask` degrades cleanly to search-only without a model). |
| **Parity harness & appliance docs** | `tests/test_perf_present_parity.py`, `tools/caixa-serve/Dockerfile`, `docs/Documentation/ApplianceBpiM4Zero.md` | Verifies identical responses between `caixa serve --read-only` and `caixa-serve`; documents static cross-compile targets, Docker image, and BPI-M4 Zero `systemd` appliance setup. |

### Data model

1. **Read-only box inputs (`<box>/.caixa/` — zero writes ever performed on source):**
   - `box.yaml` — box name, layout version, UUID/identity metadata.
   - `caixa.sqlite` — opened strictly `?mode=ro&immutable=1` when idle (never creating `-wal` or `-shm`).
   - `index.sqlite` + `index.<space>.usearch` (frozen by Phase B's `IndexContract.md`) — opened `?mode=ro&immutable=1` + `usearch` `view()` `mmap` read-only.
   - Optional local GGUF model files referenced by `--model` / `--embed-model` (stored either alongside the box on microSD/USB or directly on the SBC's eMMC).

2. **Hybrid local cache store (`<cache-dir>/<box-key>/` when `--cache-dir` is enabled):**
   - `<cache-dir>/<box-key>/manifest.json` — records staged source box fingerprint + each file's `(rel_path, size, mtime_ns, sha256_head)` and staging state.
   - `<cache-dir>/<box-key>/caixa.sqlite`, `index.sqlite`, `index.*.usearch`, and optionally cached GGUF weights — written to temporary `.tmp` files and atomically renamed into place so an interrupted sync never leaves half-staged files active.
   - If the source SD box changes (new `Last-Modified` / size / DB version), hot files refresh atomically on startup (or via explicit `caixa-serve` cache check); if `--cache-dir` lacks required free space (respecting a conservative safety margin on 8 GB/32 GB eMMC), `caixa-serve` logs a clear warning and reads un-staged files directly from the SD card.

### Key flows

1. **Cold boot & hybrid `--cache-dir` hydration (`D4`):**
   - Inspect `--box` read-only; check free space and `<box-key>/manifest.json` in `--cache-dir` (if provided).
   - Stage updated `caixa.sqlite`, `index.sqlite`, and `index.<space>.usearch` files atomically onto local eMMC/SSD (and reuse existing cached GGUF models), keeping HTML/photos/videos/documents on the portable SD card (`--box`), falling back cleanly to direct SD reads for any un-cached artifact.
   - Open SQLite DBs via `?mode=ro&immutable=1` and `.usearch` files via `mmap` `view()`.
2. **Network binding & mDNS discovery (`D1`):**
   - Default binds `127.0.0.1:<port>` (safe localhost-only mode).
   - Passing `--listen <addr>` (e.g., `0.0.0.0`) starts LAN appliance mode: sets default `--max-privacy family` unless overridden, optionally enforces `--token` bearer/cookie auth, validates `Host` against explicit LAN hosts + bound interface IP, and (when `--hostname <name>` is given) advertises `<name>.local` via mDNS while allowing `<name>` and `<hostname>.local` in `Host`.
3. **Static `/app/*` & `/box/<path>` serving (`D3`):**
   - Serve built React UI (`caixa/data/web/` embedded or `--web-dir`) with `APP_CSP` and `read_only: true` in `/api/caixa/status`.
   - Resolve `/box/<path>` canonically inside `<box>`, rejecting `.caixa/` and `..` escapes; detect inline HTML box scripts to compute exact SHA-256 `CSP` script hashes matching `caixa/web.py`, apply `PDF_CSP` on PDFs, compute weak `ETag` + `304`, stream `gzip` on eligible bodies, and serve `206 Partial Content` byte `Range` streams cleanly for photos, audio, and 4K video over USB 2.0 / microSD.
4. **Zero-Python native search & read-only RPC:**
   - Dispatch `POST /api/caixa/rpc` read-only methods (`box.status`, `people.*`, `identities.*`, `documents.search`, `documents.ask`, `search.text`, `social.*`, `browse.*`, `retrieval.*`); refuse any non-read-only method cleanly with `read_only` error envelope.
   - Enforce server-wide `--max-privacy` on every SQL query and result payload.
   - Query `.caixa/index.sqlite` + `.usearch` `mmap` (or fall back seamlessly to `caixa.sqlite` if un-indexed).
5. **Embedded `llama.cpp` inference & deterministic citation check (`D2`):**
   - Keep `caixa-serve` runnable with **zero LLM flags** (search + browse + media only).
   - When `--model` (and optional `--embed-model`) or `--llm-url` is configured, load quantized GGUF (`ARMv8.0-A` NEON, bounded `--llm-threads` / `--llm-ctx`), run hybrid retrieval for `4–6` concise passages, generate `[n]`-cited answers, and deterministically validate every `[n]` citation against retrieved passage IDs/locators before sending the response.

## Requirements

- **R1. Banana Pi BPI-M4 Zero hardware & toolchain floor:**
  - Builds cleanly for baseline `aarch64` (`ARMv8.0-A NEON`, `GGML_NATIVE=OFF`) with zero ARMv8.2+ `fp16` FMA or `sdot` assumptions, plus `x86_64` Linux, macOS, and Windows.
  - Cold startup `< 50 ms` (without synchronous model load); HTTP/idle RSS `<= 25 MB`; active non-LLM HTTP + retrieval + video `Range` streaming RSS `<= 80 MB`, leaving `>= 3.0 GB` headroom on `4 GB` BPI-M4 Zero (and graceful `2 GB` search/browse mode).
- **R2. Strict read-only box & hybrid `--cache-dir` staging (`D4`):**
  - Never writes to `<box>` (`0o555` / `0o444` test pass with zero `-wal` or `-shm` creation via `?mode=ro&immutable=1` + `usearch` `view()`).
  - `--cache-dir` atomically stages/refreshes hot files (`caixa.sqlite`, `index.sqlite`, `index.<space>.usearch`, GGUF models) onto local eMMC/SSD based on fingerprints + free-space checks, falling back cleanly to direct SD reads.
  - Enforces `--max-privacy` (`public` | `family` | `private`) globally across RPC and search APIs.
- **R3. Async HTTP, security & embedded React UI parity (`D3`):**
  - Preserves `caixa/web.py` security & caching contract (`APP_CSP`, `PDF_CSP`, HTML inline script-hash CSP, `.caixa/` block, `INLINE` allowlist, `ETag`/`304`, `Cache-Control: no-cache` / `no-store`, streaming `gzip`, `206` async `Range` video seeking).
  - Embeds `caixa/data/web/` (`--web-dir` override) and sets `read_only: true` on `/api/caixa/status`; `/api/caixa/events` emits read-only SSE heartbeat cleanly.
- **R4. Opt-in LAN mode & mDNS hostname access (`D1`):**
  - Defaults to `127.0.0.1` only.
  - `--listen` enables LAN binding with default `--max-privacy family`, optional `--token`, and strict `Host` allowlisting; `--hostname <name>` advertises `<name>.local` over mDNS while `caixa-serve` is running and allowlists `<name>` / `<hostname>.local` in HTTP `Host` checks.
- **R5. Native `IndexContract.md` retrieval & read-only RPC compatibility:**
  - Implements Phase B retrieval natively in Rust via `rusqlite` + `usearch` (FTS5 + `f16` `mmap` HNSW + exact scoring on `<= 2,000` filtered candidates + RRF + 1-hop `item_links` + `privacy`), with seamless fallback to `caixa.sqlite` on un-indexed boxes.
  - Returns exact JSON RPC schemas expected by `web/src/` and refuses any mutating method cleanly (`read_only`).
- **R6. Embedded `llama.cpp` inference & `[n]` citation verifier (`D2`):**
  - Compiles `llama.cpp` into `caixa-serve` (`llama-cpp-2` with `ARMv8.0-A` flags, bounded `--llm-threads`/`--llm-ctx`), supporting embedded GGUF chat + embedding models, optional `--llm-url` remote override, and graceful search-only mode when omitted.
  - Deterministically verifies every `[n]` citation across all 7 domains before returning `Ask` answers.
- **R7. Python/Rust contract parity & cross-platform distribution (`D5`):**
  - Crate lives cleanly at `tools/caixa-serve/` building `caixa-serve` (zero impact on Python `caixa`, Chattr independence, or `LAYOUT = 2`).
  - Automated parity suite tests `caixa serve --read-only` vs. `caixa-serve` side by side on identical synthetic boxes; ships cross-platform release scripts, minimal `Dockerfile`, and `docs/Documentation/ApplianceBpiM4Zero.md` real-hardware test checklist.

## Decisions

- **D1 (2026-12-12, maintainer):** Default to `127.0.0.1`; support opt-in `--listen` LAN appliance mode with conservative `--max-privacy family` default and optional `--token`, plus `--hostname <name>` advertising `<name>.local` via mDNS/Avahi while running and allowlisting `<name>` / `<hostname>.local` in the `Host` guard.
- **D2 (2026-12-12, maintainer):** Compile `llama.cpp` directly into the Rust binary (`llama-cpp-2` FFI, `GGML_NATIVE=OFF` targeting baseline `ARMv8.0-A` NEON, bounded threads/ctx), with graceful search-only mode when no GGUF model is configured and optional `--llm-url` remote endpoint fallback.
- **D3 (2026-12-12, maintainer):** Embed the built React bundle from `caixa/data/web/` inside `caixa-serve` (`--web-dir` dev override), return `read_only: true` on `/api/caixa/status`, and implement only the read-only `/api/caixa/rpc` subset.
- **D4 (2026-12-13, maintainer):** Hybrid portable SD card + fast local SSD/eMMC staging (`--cache-dir`): the box on microSD/USB remains 100% self-contained and strictly read-only, while `--cache-dir` atomically mirrors/refreshes hot DB, index, and model files onto local storage on low-power devices with automatic fallback to direct SD reads.
- **D5 (2026-12-13, maintainer):** Workspace lives at `tools/caixa-serve/` building binary `caixa-serve`.

## Acceptance criteria

- [ ] **R1:** `tools/caixa-serve` compiles cleanly for host and `aarch64-unknown-linux-gnu` (`ARMv8.0-A`, `GGML_NATIVE=OFF`), cold-boots in `< 50 ms`, and holds idle/active non-LLM RSS within `<= 25 MB` / `<= 80 MB`.
- [ ] **R2:** Verified `0o555`/`0o444` read-only box serving creates zero `-wal`/`-shm` or box writes; `--cache-dir` stages hot files atomically, refreshes on source box change, and falls back to SD card cleanly on low disk space.
- [ ] **R3:** Embedded `/app/*` and `/box/*` pass CSP, `.caixa/` confinement, `ETag`/`304`, `gzip`, and multi-range `Range` video tests.
- [ ] **R4:** LAN `--listen` + mDNS `--hostname` tests verify `Host` allowlisting (`<name>.local`), unknown `Host` DNS-rebinding rejection, `--token` check, and `--max-privacy family` defaults.
- [ ] **R5:** Native `rusqlite` + `usearch` search passes filtered (`<= 2,000` exact vs. adaptive over-fetch), un-indexed `caixa.sqlite` fallback, privacy, and read-only RPC rejection tests.
- [ ] **R6:** Embedded `llama.cpp` + citation verifier passes mock/tiny-GGUF integration tests, `[n]` hallucination refusal tests, `--llm-url` override tests, and no-model search-only tests.
- [ ] **R7:** `pytest` parity suite (`tests/test_perf_present_parity.py`) passes identically against `caixa serve --read-only` and `caixa-serve`; real **Banana Pi BPI-M4 Zero (4 GB)** manual verification passes; `Development.md` and Completion report are finalized.

## Testing requirements

Verify commands (copied into ticket plans once execution unblocks):

- **Rust build, tests & lint:**
  `(cd tools/caixa-serve && cargo test && cargo clippy --all-targets -- -D warnings)`
- **ARMv8.0-A baseline cross-compile check:**
  `(cd tools/caixa-serve && cargo check --target aarch64-unknown-linux-gnu)`
- **Python vs. Rust contract parity & HTTP tests:**
  `CAIXA_APPLE_INTELLIGENCE=/nonexistent TMPDIR="$(.venv/bin/python -c 'import os; print(os.path.realpath(os.environ.get("TMPDIR", "/tmp")))')" PATH="$PWD/.venv/bin:$PATH" PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_perf_present_parity.py tests/test_web_server.py`
- **Full Caixa, Chattr, `mypy`, and web verification:**
  `CAIXA_APPLE_INTELLIGENCE=/nonexistent TMPDIR="$(.venv/bin/python -c 'import os; print(os.path.realpath(os.environ.get("TMPDIR", "/tmp")))')" PATH="$PWD/.venv/bin:$PATH" PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q`
  `(cd tools/chattr && PYTHONUNBUFFERED=1 python -m pytest -q)`
  `.venv/bin/python -m mypy --python-version 3.12 caixa`
  `pnpm --dir web run build && pnpm --dir web run check-types && NODE_OPTIONS='--no-experimental-webstorage' pnpm --dir web test`
- **Bora hygiene:**
  `PATH="$PWD/.venv/bin:$PATH" bora dev lint "Istanbul/PerfPhaseC" && PATH="$PWD/.venv/bin:$PATH" bora dev status "Istanbul/PerfPhaseC"`
- **Synthetic data only:** All automated tests use synthetic fixtures only. Never commit real personal data.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit during execution:

- [ ] Plan-task verification command passed (`RED` then `GREEN`)
- [ ] `cargo test` + `cargo clippy -- -D warnings` (plus parity `pytest` when applicable) passed cleanly
- [ ] Commits authored by the maintainer with a `Co-Authored-By:` trailer
- [ ] No real personal data, local `.gguf` weights, or build `target/` artifacts staged
- [ ] Commit message format: `{ticket-id} {task-id}: {title}`
- **Execution branch (when unblocked):** `2026-Istanbul/PerfPhaseC`, branched from `working` (merged to `working` when complete; never commit to `main`).

## Tasks Breakdown

Each item becomes one deferred `todo` ticket under `docs/ai/Istanbul/PerfPhaseC/tickets/` (held until `PerfPhaseB` and Phase 2 `Ask` stabilize):

1. **Rust crate scaffold, ARMv8.0-A cross-compile config, and BPI-M4 Zero benchmark** (`R1`, `D5`): `tools/caixa-serve/` workspace (`Cargo.toml`), baseline `aarch64` (`ARMv8.0-A`, `GGML_NATIVE=OFF`) build setup, and boot/RSS harness.
2. **Read-only box opener, hybrid `--cache-dir` staging, and `--max-privacy` guard** (`R2`, `D4`): `?mode=ro&immutable=1` opener, `0o555`/`0o444` safety, atomic SD-to-eMMC hot-file staging with free-space checks and SD fallback, global privacy ceiling.
3. **Async HTTP static server, CSP, Range, ETag, gzip, and embedded React UI** (`R3`, `D3`): `tokio`/`axum` serving embedded `caixa/data/web/` (`--web-dir` override), `/box/*` path confinement & `.caixa/` refusal, script-hash CSP + `PDF_CSP`, `ETag`/`304`, streaming `gzip`, `206` `Range` media streaming, `/api/caixa/status`, `/api/caixa/events`.
4. **LAN mode, mDNS hostname advertisement, and `Host` allowlist** (`R4`, `D1`): `127.0.0.1` default, opt-in `--listen` with `--max-privacy family` default & optional `--token`, mDNS `.local` broadcaster (`--hostname`), and DNS-rebinding `Host` allowlist.
5. **Native read-only SQLite and `usearch` hybrid search and RPC layer** (`R5`): `rusqlite` + `usearch` `mmap` implementing `IndexContract.md` (FTS5 + `f16` HNSW + exact `<= 2,000` filtered scoring + RRF + 1-hop `item_links` + `privacy`), un-indexed `caixa.sqlite` fallback, and read-only `/api/caixa/rpc`.
6. **Embedded `llama.cpp` inference and cross-domain `Ask` citation verifier** (`R6`, `D2`): `llama-cpp-2` GGUF chat + embedding runner (`ARMv8.0-A` NEON, bounded threads/ctx), `4–6` passage prompts, deterministic `[n]` verifier across all 7 domains, `--llm-url` remote override, and no-model search-only degradation.
7. **Python versus Rust contract parity test suite** (`R7`): side-by-side integration suite comparing Python `caixa serve --read-only` against `caixa-serve` across HTTP headers, security guards, search hits, privacy, and `Ask` citations.
8. **Cross-platform release builds, BPI-M4 Zero validation, and completion** (`R1`, `R7`): `aarch64`/x86_64/macOS/Windows release packaging, minimal `Dockerfile`, `docs/Documentation/ApplianceBpiM4Zero.md`, real **BPI-M4 Zero (4 GB)** verification, `Development.md` update, full test runs, and Completion report.

## Risks and assumptions

- **C++/CMake cross-compilation of `llama-cpp-2` + `usearch`:** Both wrap C++ libraries; mitigate early in Ticket 1 by pinning cross-compile toolchain/CMake flags (`GGML_NATIVE=OFF`, ARMv8.0-A baseline, static/bundled C++ stdlib) and verifying on a real `aarch64` Linux target.
- **Single-process OOM bounds (`D2`):** Because `llama.cpp` shares the `caixa-serve` process, loading too large a GGUF model or KV cache on a 4 GB / 2 GB board could starve HTTP handlers; mitigate via explicit `--llm-ctx` / batch defaults, upfront free-RAM probe / warning, and `search-only` fallback on model load failure.
- **eMMC space exhaustion during `--cache-dir` staging (`D4`):** An 8 GB eMMC BPI-M4 Zero (smaller than the 32 GB variant) may not hold both GGUF weights and a large box index; prioritize staging in order (`index.sqlite` + `caixa.sqlite` → `usearch` → models), enforce a free-space reserve (e.g. `>= 10%` or `512 MB`), and fall back cleanly to SD reads per file.
- **mDNS multicast quirks across home routers (`D1`):** Some Wi-Fi networks isolate mDNS or drop multicast; allow plain LAN IP/port access alongside `<hostname>.local` cleanly.
- **Contract drift with Python:** Mitigated by `IndexContract.md` (`PerfPhaseB`) and Ticket 7's automated parity suite comparing both servers directly.

## Open questions

- None blocking approval. Execution remains intentionally deferred until Obsidian, Photos, Videos, `PerfPhaseB`, and Phase 2's `Ask` contract are complete and validated on real exports.
