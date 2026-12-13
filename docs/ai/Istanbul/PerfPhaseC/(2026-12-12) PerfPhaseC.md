---
hierarchy:
- Istanbul
- PerfPhaseC
last_reviewed: 2026-12-13
focus: "Standalone zero-dependency Rust read-only presentation server (`tools/caixa-serve/`) targeting Banana Pi BPI-M4 Zero (4 GB LPDDR4 / Allwinner H618 ARMv8.0-A) with embedded llama.cpp, mDNS hostname access, and hybrid SD + eMMC staging"
status: draft — execute gated after PerfPhaseB and Phase 2 Ask contract stabilize
---

# PerfPhaseC

## Background

Caixa separates authoring a personal archive from delivering it (`README.md` Parts 1–3, `Development.md`):

- **Authoring (`caixa` + `tools/chattr/` in Python)** runs on an Apple Silicon Mac (M-series Max) where fast ingestion, media conversion, Whisper speech-to-text, OCRmyPDF/Tesseract, RAFT adapter training, and `PerfPhaseB` `.caixa/index.*` indexing happen.
- **Presentation (Stage 3 / Phase C)** is the end product: letting the owner and future heirs open, browse, stream videos/photos, search across all seven domains, and ask grounded questions (`Ask`) on modest low-power hardware or a plain drive decades from now — **without installing Python, virtual environments, or native ML wheels**.

Following `Istanbul/PerfPhaseA` (merged on `working` at `50f021b0`) and the planned `Istanbul/PerfPhaseB` retrieval store (`docs/ai/Istanbul/PerfPhaseB/(2026-12-12) PerfPhaseB.md` at `44c55f6c`), **Phase C moves only the read-only serving layer into a single statically compiled Rust binary**.

### Minimum baseline hardware: Banana Pi BPI-M4 Zero

Rather than limiting Caixa to a 512 MB Raspberry Pi Zero W, the target baseline appliance is a compact SBC in the Pi Zero footprint (`65 mm × 30 mm`):

| Subsystem | Minimum Baseline Spec (`Banana Pi BPI-M4 Zero`) | Engineering Implication for Phase C |
| --- | --- | --- |
| **CPU / ISA** | Allwinner H618 quad-core 64-bit ARM Cortex-A53 @ up to 1.5 GHz (**ARMv8.0-A NEON**) | Must compile cleanly for baseline `aarch64` (`ARMv8.0-A`); **never** rely on ARMv8.2+ instructions (`fp16` FMA, `sdot`). Vector math goes through HNSW (`usearch`) rather than brute-force scans. |
| **GPU / Display** | ARM Mali-G31 MP2; 1× mini-HDMI 2.0a (up to 4K@60Hz HDR10 + audio) | Display/kiosk capability only; CPU (`llama.cpp` over NEON) runs local `Ask` models. |
| **RAM** | **4 GB LPDDR4** primary target (**2 GB LPDDR4** degradation mode) | Tight memory discipline required: Phase C web + search must live inside ~50–80 MB RSS so ~3.0–3.5 GB remains free for a RAFT-tuned 1.5B–3B `Q4_K_M` LLM + small query embedder on the 4 GB board (2 GB runs static/search/remote-`Ask`). |
| **Storage & I/O** | **8 GB / 32 GB onboard eMMC** + **microSD (SDIO 3.0)** + **USB 2.0 Type-C Host** (~35–40 MB/s) | Clean OS/model vs. archive separation: Linux + Rust binary + GGUF models live on fast eMMC; the large box archive lives on read-only microSD or USB SSD. USB 2.0 (~35–40 MB/s) easily feeds concurrent HTTP `Range` media streams. |
| **Networking** | Dual-band 2.4/5 GHz Wi-Fi; 100 Mbps Ethernet option (24-pin FPC) | Household browsing over LAN / AP / Tailscale matters alongside localhost kiosk playback. |
| **OS** | Debian / Ubuntu / Armbian (`aarch64`) | Target a static/minimal Linux binary (or tiny container) + cross-platform desktop builds (`macOS`, `x86_64 Linux`, `Windows`). |

### Why Python `caixa serve --read-only` is not enough for the end product

1. **Memory competition against the personal LLM:** `caixa serve --read-only` imports CPython, `caixa.service`, collectors, and `numpy`, burning ~100–300 MB before serving a single page and tempting Python callers into RAM allocations. On a 4 GB BPI-M4 Zero running a 1.5B–3B local LLM + query embedder inside the process, every ~100 MB wasted by the web server means either a smaller model quantization, shorter context window, or swap thrashing on eMMC.
2. **Thread-per-request blocking & cold startup on ARM Cortex-A53:** `caixa/web.py` uses Python's standard `ThreadingHTTPServer`. Under multi-client Wi-Fi photo galleries, thumbnail fetches, and concurrent `Range` video scrubbing, async I/O (`tokio` / `hyper` / `axum`) delivers predictably low tail latency, minimal CPU usage, and `< 50 ms` cold boots.
3. **20-year zero-install reliability for non-technical heirs:** Asking an heir in 2036–2046 to debug Python versions, compiled `usearch`/`numpy`/`pillow` wheels, or `.venv` paths fails the digital-legacy promise (`README.md`: *nothing that depends on a company, a cloud account or even on Caixa itself*). One single standalone binary (`caixa-serve`, ~15–35 MB including embedded `llama.cpp` + React UI) next to the box works out of the box across macOS, Linux ARM64/x86_64, and Windows.
4. **Safety when sharing on a home LAN:** Today `caixa/web.py` enforces strict `127.0.0.1` binding because it shares an address space with mutating collector/import/delete RPCs. A dedicated read-only Rust binary has **zero write endpoints in compiled code**, defaults to `127.0.0.1`, and supports opt-in `--listen` LAN mode + `--hostname <name>` mDNS advertisement (`<name>.local`) with a strict `--max-privacy family` ceiling — making pocket-appliance or home-Wi-Fi sharing practical without exposing authoring mutations or sealed `private` records.

### Sequencing gate (why Phase C is documented now, built last)

Phase C depends directly on the frozen SQLite + `usearch` file contract from **`Istanbul/PerfPhaseB`** (`docs/Documentation/IndexContract.md`, itself gated on Obsidian, Photos, and Video collectors) and on a stabilized **Phase 2 `Ask` prompt + citation JSON schema**. Defining `PerfPhaseC` now documents the hardware floor and system boundaries while **deferring implementation** until Phase B and Phase 2 settle on real data — keeping `tools/caixa-serve/` focused, minimal, and free of churn.

---

## Target architecture & how we get there

```text
  Apple Silicon Mac (Authoring Workbench — Python)
    collect exports ─► Chattr + Collectors ─► caixa.sqlite + HTML/Media
                                                └─► PerfPhaseB sync ─► .caixa/index.sqlite + index.*.usearch
          │
          ▼  copy / rsync / flash drive (mounted read-only)
  ─────────────────────────────────────────────────────────────────────────────────────────────
  Banana Pi BPI-M4 Zero Appliance (or Heir Laptop / NAS)

  [Onboard eMMC / Local SSD (32 GB)]              [microSD / USB Box (Self-Contained, Read-Only)]
   • Debian/Armbian ARM64 (~1.5 GB)                • Complete Portable Box Archive (50 GB – 2 TB+)
   • `caixa-serve` single Rust binary (with         ├─ index.html, People/, Groups/,
     embedded `llama.cpp` + React `data/web`)       ├─ Documents/, Social/, Photos/, Videos/
   • `--cache-dir`: auto-staged hot files           └─ .caixa/caixa.sqlite + index.sqlite + *.usearch
     (caixa.sqlite, index.sqlite, *.usearch, GGUF)     [+ optional embedded models]
          │                                                       ▲
          └──── zero-write `?mode=ro&immutable=1` + `mmap` ───────┘
                (reads local cache when staged; falls back cleanly to direct SD)
                        │
                        ├──► HTTP (`axum`): `/`, `/app/*`, `/box/*`, read-only `/api/caixa/rpc`
                        └──► Localhost / Home Wi-Fi (`http://<hostname>.local`) / HDMI Kiosk
```

### Memory budget on the baseline 4 GB (and 2 GB) BPI-M4 Zero

| Component | 4 GB BPI-M4 Zero Budget | 2 GB BPI-M4 Zero Budget |
| --- | ---: | ---: |
| Headless Linux ARM64 kernel + base services | ~250–350 MB | ~250–300 MB |
| `caixa-serve` Rust HTTP + static + `Range` server | ~10–20 MB | ~10–20 MB |
| `.caixa/index.sqlite` + `.caixa/caixa.sqlite` + `usearch` `mmap` working set | ~25–65 MB | ~25–65 MB |
| Embedded query embedder (`llama.cpp` GGUF `Q8_0`, small model) | ~50–300 MB | ~50–150 MB *(or omitted → FTS5 only)* |
| **Available for Embedded Phase 2 LLM (`Q4_K_M`) + KV Cache** | **~3.1–3.5 GB** *(fits 1.5B–3B cleanly)* | **~1.4–1.5 GB** *(1B model or `--llm-url` remote)* |

### Five architectural pillars

1. **Self-contained portable box + hybrid `--cache-dir` local SSD/eMMC staging (D4):**
   - The box on microSD/USB remains **100% self-contained, copyable, and mounted strictly read-only**.
   - Zero mutating endpoints exist in compiled code; unimplemented mutating RPC methods return `read_only` errors (`REFUSED`-compatible JSON envelope).
   - Opening `.caixa/caixa.sqlite` and `.caixa/index.sqlite` uses `?mode=ro&immutable=1`, and `.usearch` files open via `mmap` read-only views (`view()`), surviving sudden power loss with zero `-wal`/`-shm` creation.
   - When `--cache-dir <local_path>` is configured on low-power devices, `caixa-serve` automatically checks fingerprints against the SD card and atomically mirrors hot random-I/O files (`caixa.sqlite`, `index.sqlite`, `index.*.usearch`, GGUF models) onto fast onboard eMMC/SSD, seamlessly falling back to direct SD reads when `--cache-dir` is omitted or lacks free space.
   - Enforces a server-wide `--max-privacy` ceiling (`public` | `family` | `private`, defaulting to `family` when `--listen` binds beyond localhost).

2. **High-throughput async static, media & embedded UI serving (D1, D3):**
   - Built on `tokio` + `axum` + `tower-http`, preserving every read-only route and header security invariant from `caixa/web.py`:
     - `/`, `/app/*` embedding the built `caixa/data/web/` React bundle inside the binary (with `--web-dir` dev override), strict `APP_CSP` (`script-src 'self'`, `default-src 'none'`).
     - `/box/<path>` strict canonical path confinement (blocking `.caixa/` and traversal), MIME allowlist (`INLINE` + `PDF_CSP = frame-ancestors 'self'`), `nosniff`, HTML inline-script hash CSP calculation (matching `PAGE_SCRIPTS`), `ETag` + `If-None-Match` (`304`), `Cache-Control: no-cache`, streaming `gzip` compression, and **async `Range` seeking** for audio & video playback.
     - Defaults to `127.0.0.1`; opt-in `--listen` LAN mode supports `--hostname <name>` to advertise `<name>.local` via mDNS/Avahi while allowlisting `<name>` / `<name>.local` in the `Host` DNS-rebinding check and enforcing optional `--token` auth.
     - Read-only SSE stream (`/api/caixa/events` heartbeat) and `/api/caixa/status` (`read_only: true`) plus `POST /api/caixa/rpc` handling read-only queries (`box.status`, `people.*`, `identities.*`, `documents.search`, `documents.ask`, `search.text`, `social.*`, `browse.*`, and Phase B unified `retrieval.*`).

3. **Zero-Python native cross-domain hybrid retrieval:**
   - Links **`rusqlite`** (bundled SQLite 3 + FTS5) + **`usearch` Rust crate** reading Phase B's exact `.caixa/index.sqlite` and `.caixa/index.<space>.usearch` binary formats (`IndexContract.md`).
   - Replicates Phase B's retrieval logic natively in Rust: FTS5 BM25 (`chunks_fts`), exact vector scoring via `usearch` key lookup when SQLite predicates narrow candidates below threshold (`<= 2,000`), adaptive HNSW over-fetch above threshold, RRF (`FUSION = 60`), hard `privacy` enforcement, structured filters (`domain`, `person_id`, date range, `tag`, geo/place), and 1-hop `item_links` graph expansion, falling back to direct `caixa.sqlite` queries on un-indexed boxes.

4. **Embedded `llama.cpp` inference & deterministic citation verifier (D2):**
   - Compiles `llama.cpp` directly inside `caixa-serve` (`llama-cpp-2` FFI built with `GGML_NATIVE=OFF` / baseline `ARMv8.0-A` NEON flags for the Allwinner H618, with bounded `--llm-threads` and `--llm-ctx`).
   - Encodes query embeddings and runs 1.5B–3B `Q4_K_M` generation over 4–6 concise retrieved passages inside one single executable — plus deterministic `[n]` citation verification in Rust before returning answers.
   - Supports optional `--llm-url` to offload inference to a stronger LAN workstation, and degrades cleanly to search-only + static/media serving when no GGUF model is provided.

5. **Automated contract parity & single-binary distribution (D5):**
   - Crate lives at `tools/caixa-serve/` producing the `caixa-serve` binary.
   - Python/Rust integration parity tests run identical synthetic Phase B boxes against Python `caixa serve --read-only` and `caixa-serve`, asserting matching status codes, CSP/`ETag`/`Range` headers, search rankings, `privacy` exclusions, and `Ask` citation checks.
   - Cross-compiled releases target `aarch64-unknown-linux-gnu` / `musl` (strict ARMv8.0-A baseline for Allwinner H618 / Pi boards), `x86_64-unknown-linux-gnu` / `musl`, `aarch64-apple-darwin`, `x86_64-pc-windows-msvc`, plus a minimal `Dockerfile` and BPI-M4 Zero appliance setup guide.

---

## Goals

- Deliver a standalone single-binary Rust read-only server (`tools/caixa-serve/` → `caixa-serve`) that boots in `< 50 ms` and holds `<= 25 MB` HTTP/idle RSS (`<= 80 MB` active non-LLM search/streaming working set) on a **4 GB Banana Pi BPI-M4 Zero**.
- Free > 3 GB of RAM on the 4 GB BPI-M4 Zero so the compiled-in RAFT-tuned 1.5B–3B `Ask` LLM (`llama.cpp` via `llama-cpp-2`) runs reliably alongside full box browsing, HD video `Range` streaming, and cross-domain hybrid search.
- Achieve zero-install, zero-Python archival longevity across Linux ARM64 (`ARMv8.0-A`), Linux x86_64, macOS, and Windows for heirs decades after authoring.
- Match Python `caixa serve --read-only` behavior strictly on every read-only HTTP security invariant (`CSP`, `.caixa/` confinement, `Host`/`Origin` + mDNS `--hostname` / `--listen` rules, `privacy` ceilings, `Range`, `ETag`/`304`, `gzip`) and every `PerfPhaseB` search/citation contract.

## Non-goals

- Authoring, importing, converting attachments, OCR, Whisper transcription, `Update the pages`, identity editing/merging, or rebuilding indexes inside Rust (those stay in Python on the workstation).
- Training/fine-tuning LLM adapters on the device (Phase 2 RAFT training happens on the workstation).
- Supporting mutating RPCs or modifying `caixa.sqlite` / `.caixa/index.*` on the portable box from the presentation server.
- Replacing or breaking static `file://` opening in browsers (`caixa` boxes remain readable even without running `caixa-serve`).

## Target users

- **Box appliance builders / self-hosters:** Dropping a self-contained SD archive onto a Banana Pi BPI-M4 Zero (or Raspberry Pi / mini-PC / NAS) connected to Wi-Fi (`http://<hostname>.local`) or an HDMI display, optionally staging hot DB/index files onto onboard eMMC/SSD via `--cache-dir`.
- **Heirs & family members (10–30 years from now):** Browsing family photos, videos, chats, mail, PDFs, and Obsidian notes and asking questions on Windows/macOS/Linux by launching one executable with zero Python setup.
- **Low-memory household browsers:** Sharing family-safe (`--max-privacy family`) slices cleanly over home Wi-Fi to phones and tablets.

## User stories

- As a box owner setting up a 4 GB Banana Pi BPI-M4 Zero appliance with a self-contained archive SD card, I want `caixa-serve` to stage hot index/DB/model files onto onboard eMMC automatically (`--cache-dir`) while leaving the SD card read-only and leaving > 3 GB of RAM for the embedded personal LLM.
- As an heir opening a USB archive drive 20 years from now on a new computer, I want one single executable with zero external runtime dependencies (not even Python or a separate LLM daemon) that opens the box read-only, plays 4K videos smoothly, and answers questions with verified citations.
- As a family user on home Wi-Fi, I want to open `http://<hostname>.local` from a phone or laptop when the box appliance is running, with `private` records strictly filtered out by default and zero mutating routes exposed.
- As an offline user on a 2 GB BPI-M4 Zero without a generative GGUF model loaded, I want HTML browsing, video streaming, and cross-domain FTS5 + `usearch` search to stay fast and responsive with zero errors.

## Constraints

- **Execution gate:** Requirements and tickets are approved for planning on `working`; **execution waits** until `Istanbul/PerfPhaseB` (freezing `IndexContract.md`) and Phase 2's target `Ask` prompt contract stabilize.
- **Hardware baseline (Banana Pi BPI-M4 Zero):** Binaries must target baseline **`aarch64` (ARMv8.0-A NEON)** cleanly (`GGML_NATIVE=OFF`) — no ARMv8.2+ `fp16` arithmetic or `sdot` assumptions; peak non-LLM RSS must stay `<= 80 MB` and fit cleanly inside the 4 GB / 2 GB LPDDR4 budgets.
- **100% read-only box invariant & hybrid `--cache-dir`:** Zero SQLite writes or `-wal`/`-shm` creation on the source box (`?mode=ro&immutable=1`), zero `.caixa/` exposure over `/box/`, and safe fallback to direct SD reads when `--cache-dir` is absent or full.
- **Contract parity with Python:** No divergence in URL routes (`/`, `/app/*`, `/box/*`, `/api/caixa/*`), RPC envelopes, `ETag`/CSP rules, or `[n]` citation validation; parity test suite verifies both servers side by side on synthetic boxes.
- **Chattr & box layout untouched:** HTML pages (`LAYOUT = 2`) and `tools/chattr/` remain untouched and standalone.

## Success criteria

- Compiled static ARM64 (`aarch64` ARMv8.0-A baseline) and host binaries boot in `< 50 ms`, hold idle RSS `<= 25 MB` (without loaded LLM), keep active non-LLM HTTP/search working-set RSS `<= 80 MB`, and auto-stage hot files cleanly via `--cache-dir`.
- Automated HTTP + RPC + Search + Citation parity suite passes identically against both Python `caixa serve --read-only` and Rust `caixa-serve` on synthetic multi-domain boxes (including `0o555`/`0o444` read-only permissions, mDNS hostname `Host` header checks, and `private` item exclusion tests).
- Local end-to-end `Ask` benchmark via compiled-in `llama.cpp` (`1.5B–3B Q4_K_M`) verifies bounded latency on Cortex-A53, accurate `[n]` citation enforcement, `--llm-url` remote override, and clean search-only fallback when no model is loaded.
- Validated end-to-end on real **Banana Pi BPI-M4 Zero (4 GB)** Linux hardware before closing the project.

---

## Resolved design summary (`bora-design` 2026-12-12 → 2026-12-13)

All architectural decisions **D1–D5** are recorded in [(2026-12-12) PerfPhaseC Requirements.md](docs/ai/Istanbul/PerfPhaseC/(2026-12-12)%20PerfPhaseC%20Requirements.md): localhost default + `--listen` LAN mode + mDNS `--hostname` (`D1`), compiled-in `llama.cpp` via `llama-cpp-2` + `--llm-url` override (`D2`), embedded `caixa/data/web/` React UI + read-only RPCs (`D3`), self-contained SD card + hybrid `--cache-dir` local SSD/eMMC hot-file staging (`D4`), and workspace `tools/caixa-serve/` building `caixa-serve` (`D5`).
