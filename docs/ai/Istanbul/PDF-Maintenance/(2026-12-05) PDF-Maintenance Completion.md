---
hierarchy:
- Istanbul
- PDF-Maintenance
last_reviewed: 2026-12-05
status: complete
origin_branch: working
execute_branch: working
---

# PDF-Maintenance Completion

Focus: OCR and local-model reading done later, on request, outside the import; and a library workbench to name the PDFs an organized import leaves behind

Verify command (Requirements *Testing requirements*): **`(not named in Requirements)`**

---

## Tickets

### 20261205-01-maintenance-candidates-and-estimates — Maintenance candidates and estimates

- **Outcome:** `caixa/documents/maintenance.py` answers what OCR and a model could still add: `candidates(box, queue, filter)` for `text` (OCR never run, failed, partial or left as the unchanged copy; pages classed needs_ocr, broken_text or poor) and `reading` (organized documents not yet read advisorily; others pending, processing, failed or needing another reading; locked and probable duplicates left out), with pages, characters, why and an estimated duration; `readiness(box)` (documents with text, a summary, embeddings). Estimates rest on the seconds earlier OCR (`ocr`, `reprocess`) and reading (`enrich`) runs now record, the median per page and per document, and on defaults (6 s/page, 25 s/document) before any. The service method `maintenance.documents` (both queues, or one, under a filter of years, identity, category, tag or item ids; read-only safe) and `caixa documents maintenance [--queue] [--year FROM TO] [--identity] [--category] [--tag] [--json]`.
- **Files:** `caixa/documents/maintenance.py` (new), `caixa/documents/importing.py` (`ocr_effort`), `caixa/documents/reprocess.py`, `caixa/documents/enrich.py` (`seconds` on the run), `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_maintenance.py` (new), `tests/test_worker_protocol.py`
- **Errors:** none unexpected. The first full run of the suite spanned edits to ticket 02's code, so it was run again on the final code.
- **Verify:** `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py -q` (61 passed); the OCR, reading, privacy and collector files (98 passed); the whole suite, see ticket 02's report

### 20261205-02-time-boxed-jobs — Time-boxed jobs

- **Outcome:** `caixa/documents/limits.py` (`Limits`: `max_minutes`, `max_documents`, a clock; `draw` counts started documents, `reached` says `documents` or `minutes`, `outcome` gives `done`, `remaining`, `stopped_by`). It is the `stop` of `parallel.in_parallel`, which asks before each new document, so a limit never cuts a document short. `reprocess` and `enrich_documents` take `limits` and report `done`, `remaining` and `stopped_by` (`enrich` also `failures` when the model failed several times in a row); what is left keeps its status for the next run. The service takes `max_minutes`, `max_documents` and a `filter` (`year_from`, `year_to`, `identity`, `category`, `tag`) on `documents.reprocess` and `documents.enrich`, resolving the filter to the item ids of the maintenance queue at run time (organized documents are left out of a reading filter until ticket 03); a filter that names nothing reads nothing. The two commands take `--max-minutes`, `--max-documents`, `--year`, `--identity`, `--category`, `--tag` and say what a limit left; the Jobs page shows "N done, M left for the next run (why)". The bundle was rebuilt.
- **Files:** `caixa/documents/limits.py` (new), `caixa/documents/reprocess.py`, `caixa/documents/enrich.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `caixa/data/web/*`, `tests/test_documents_limits.py` (new), `web/tests/jobs-page.test.tsx`
- **Errors:** the locale test refuses a key it cannot find used literally, so the page maps the stop reasons through a table of literal keys; `-q` output of a first CLI test failed on wording of my own test only.
- **Verify:** `python -m pytest tests/test_documents_limits.py tests/test_pdf_reprocess.py tests/test_documents_enrich.py -q` (73 passed), `tests/test_worker_protocol.py tests/test_web_server.py`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx` (35 passed), `npm run build`; the whole Python suite and the web suite before the ticket was closed

### 20261205-03-advisory-reading-and-the-value-report — Advisory reading and the value report

- **Outcome:** Reading an organized (`named_only`) document with the model is now always advisory, however it is asked for (an id, `--all`, or `advisory`): the answer is recorded as the model's and the name is left exactly as it was. `enrich_documents(advisory=True)` chooses the organized documents not yet read; an unnamed `documents enrich` leaves them alone. An advisory reading records the summary, the type and the category (on the document), the people and organizations named (`model_person`, `model_organization`), and the model's date and author beside the name's (`model_date`, `model_author`); it writes no tag, no title and no `author` or `date` field, runs no reconciliation, moves nothing, and marks the run `advisory`. `maintenance.value` (service method and `caixa documents maintenance --value`) reports how often the model's date (the same, or a coarser or finer form) and author (the same name, or one containing the other as words) agree with the names, and lists the disagreements without page text. `caixa documents enrich --advisory` and the service option `advisory` start it. A reading that cannot start, or has nothing to read, now reports `done`, `remaining` and `stopped_by` too (the Jobs page says "not run: no model could be used"). The row carries the summary (`data-summary`, `data-summary-by`, and the title link's tooltip), and the document overlay shows "Summary by <model>: …".
- **Files:** `caixa/documents/enrich.py`, `caixa/documents/maintenance.py` (`value`), `caixa/service.py`, `caixa/cli.py`, `caixa/documents/view.py`, `caixa/documents/templates/rows.html`, `document.js`, `document.css`, `web/src/client/pages/JobsPage.tsx`, `locales.ts`, `caixa/data/web/*`, `tests/test_documents_advisory.py` (new), `tests/test_worker_protocol.py`, `web/tests/jobs-page.test.tsx`, `web/tests/e2e-documents-rows.test.ts`
- **Errors:** none unexpected; the stand-in model offers a tag on purpose, and a test shows it is never kept.
- **Verify:** `python -m pytest tests/test_documents_advisory.py tests/test_documents_enrich.py tests/test_organized_import.py tests/test_documents_limits.py -q` (99 passed), `tests/test_worker_protocol.py tests/test_web_server.py`, `tests/test_documents_rows.py tests/test_documents_view.py tests/test_documents_pages.py`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx tests/e2e-documents-rows.test.ts`, `npm run build`; the whole suites before the ticket was closed

### 20261205-04-the-maintenance-tab — The Maintenance tab

- **Outcome:** A **Maintenance** tab after Import. It shows the Text and Reading queues from `maintenance.documents` (counts, pages, an estimate, the first candidates), a filter of years, identity and tag that narrows both and the runs, Phase 2 readiness with an Embed button, the tools (`maintenance.tools`: OCRmyPDF and Tesseract with versions, or what is missing; whether a model can be used) and the value report; a run starts `documents.reprocess` or `documents.enrich` (advisory for the organized, in full for the others) with `max_minutes`, `max_documents` and the filter, and goes to the job; a read-only box sees the numbers and no buttons. The PDF page's selection bar has **Read text** and **Read with model** for the rows chosen. `caixa documents maintenance --tools` says the tools in words. English and Chinese strings (key parity holds); the bundle was rebuilt. The `totals` of a queue also count the organized candidates.
- **Files:** `web/src/client/pages/MaintenancePage.tsx` (new), `CaixaPage.tsx`, `locales.ts`, `caixa/documents/maintenance.py` (`tools`, `totals.organized`), `caixa/service.py`, `caixa/cli.py`, `caixa/documents/templates/documents.html`, `documents-index.js`, `caixa/data/web/*`, `docs/Documentation/Collector.md`, `tests/test_documents_maintenance.py`, `tests/test_documents_rows.py`, `tests/test_worker_protocol.py`, `web/tests/maintenance-page.test.tsx` (new), `web/tests/e2e-maintenance.test.ts` (new), `web/tests/e2e-documents-rows.test.ts`, `web/tests/page.test.tsx` (the navigation list, as agreed by D4)
- **Errors:** none unexpected; the window reaches the new methods through `api.call`, so no wrapper was added to `Api`.
- **Verify:** `python -m pytest tests/test_documents_maintenance.py tests/test_worker_protocol.py tests/test_web_server.py tests/test_documents_rows.py -q`, `cd web && npx vitest run tests/maintenance-page.test.tsx tests/page.test.tsx tests/e2e-maintenance.test.ts tests/e2e-documents-rows.test.ts`, `npm run build`; the whole suites before the ticket was closed

### 20261205-05-library-scan — Library scan

- **Outcome:** `caixa/library/store.py` keeps, in a sidecar `.caixa/work/library/library.sqlite` (folder 0700, file 0600, never created wider, a read-only open for a read-only box), the folders scanned, their files (path, name, size, modification time, the SHA-256 once it is needed, `ready` or `leftover` with the reason) and the tables the next tickets use (`proposals`, `renames`). `caixa/library/scan.py` walks a folder (any-case `.pdf`, the folders inside it; no links, no hidden or system files, no zips, never the box, a folder inside the box refused), classifies each file by its name with `organized.read_strict`, and rescans incrementally: a file with the same size and time keeps its record, a new one is classified, a changed one is again, a vanished one is forgotten. `library.scan` (a job `library-scan`; the folder is checked first, a bad one is refused before a job is made) and `library.status` (counts by status and reason, a page of files, filters; empty before any scan, and asking makes nothing); `caixa library scan|status`. The Jobs page names the new job kinds (library scan, and the documents jobs, which had no names) and says what a scan found. The bundle was rebuilt.
- **Files:** `caixa/library/__init__.py`, `store.py`, `scan.py` (new), `caixa/box.py` (`library` is a private work folder), `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/JobsPage.tsx`, `locales.ts`, `caixa/data/web/*`, `docs/Documentation/Collector.md`, `tests/test_library_scan.py` (new), `tests/test_worker_protocol.py`, `web/tests/jobs-page.test.tsx`
- **Errors:** none unexpected; the built-window test caught that the bundle needed rebuilding after the locale change, as it should.
- **Verify:** `python -m pytest tests/test_library_scan.py tests/test_worker_protocol.py tests/test_web_server.py -q`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx`, `npm run build`; the whole suites before the ticket was closed

### 20261205-06-the-proposal-reader — The proposal reader

- **Outcome:** `caixa/library/names.py`: `read(name, identities)` reads a file name kindly for *proposals* and says where each part came from (`sources`). Dates: ISO with `-`, `_` or `.`, compact `YYYYMMDD`, `DD-MM-YYYY` and `MM-DD-YYYY` (settled when one number is over 12; otherwise `ambiguous`: the year stands and both days are listed, nothing is guessed), written months in English and Portuguese with the day before or after, `YYYY-MM`, a lone year; an impossible date leaves only its year; the most precise date is proposed. Authors: in brackets (whether or not an identity has that name; an identity's name or alias, accents aside, gives the identity's own name and is preferred, then the last in brackets), an identity named anywhere in the name (with `-` and `_` as spaces), and after a dash (the weakest); a month, number or copy number in brackets is no author. Tags from any `[…]`, `[(Name)]` being `Name`, each once; the subject left; a trailing copy number. `identity_names(box)` maps every identity's name and alias (folded) to the identity's own name, leaving out a name two identities share. The strict import and `organized.read_strict` are unchanged (their tests pass, and a test shows what the strict one still refuses).
- **Files:** `caixa/library/names.py` (new), `tests/test_library_names.py` (new), `docs/Documentation/Collector.md`
- **Errors:** none unexpected; an alias shorter than three letters (Zé) had to be accepted in brackets when it names an identity.
- **Verify:** `python -m pytest tests/test_library_names.py tests/test_organized_names.py tests/test_organized_import.py tests/test_documents_named_import.py tests/test_documents_evidence.py -q` (184 passed); the whole suite before the ticket was closed

### 20261205-07-library-analysis — Library analysis

- **Outcome:** `caixa/library/propose.py` composes `(date) Subject (Author) [Tag]` from the kind name reading, the dates on the pages and a checked model answer, listing what is missing and scoring confidence by Caixa's own rule. `caixa/library/analyze.py` is the time-boxed job: workers (`in_parallel`, processes) examine each leftover (OCR of scans into the sidecar's folder only, the copy removed at once), compose a proposal and, with a local model set, ask it, using its answers only where their quote is found on the cited page; the sidecar is written on one thread, keeps the file's SHA-256 and resumes (a proposal made of the file as it is is kept; a changed file is read again; `--redo` reads again only what is still merely proposed). Service `library.analyze` (write) and `library.proposals` (read), commands `caixa library analyze` and `caixa library proposals`, both in the protocol list, and the Jobs page says how far a run got. Nothing is renamed, no page text is stored or logged, and a remote model is never asked.
- **Files:** `caixa/library/propose.py`, `caixa/library/analyze.py` (new), `caixa/library/store.py` (proposal stamp, `to_analyze`, `put_proposal`, `proposals`, `proposal_counts`, `set_hash`), `caixa/service.py`, `caixa/cli.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py` (new), `tests/test_worker_protocol.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `web/tests/jobs-page.test.tsx`, `caixa/data/web`, `docs/Documentation/Collector.md`
- **Errors:** my first expectation that a receipt without a model would only lack an author was wrong (the pages alone give no date to propose, as designed); the tests were corrected, not the rule.
- **Verify:** `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py tests/test_library_scan.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run`; the whole suites before the ticket was closed.

### 20261205-08-review-and-rename-in-place — Review and rename in place

- **Outcome:** `caixa/library/rename.py`: `decide` (accept, edit with a typed name checked as a file name, skip, put back), `accept_confident`, `rename` (in place, same folder, only a file still as it was read: not a link, under the scanned folder, size, time and SHA-256 as recorded; a taken name gets ` (2)`…, made by hard link then unlink so a file that appears meanwhile is never replaced), `undo` (while the file has the new name and the recorded hash and nothing is at the old name) and `listed_file`. Service methods `library.decide`, `library.accept`, `library.rename` (a job), `library.undo`, `library.renames`, `library.file`, each with a `caixa library` command and in the protocol list; `GET /library/<id>` serves a PDF only while the sidecar lists it under the scanned folder, through the same same-site checks and ranges as the box's files (anything else is 404). The Maintenance tab's Library card scans, proposes names (time-boxed), shows the review table with evidence, opens a PDF over the page, accepts, edits, skips, accepts all confident, renames the accepted and undoes the last rename; a box open read-only shows the review and nothing that changes anything. The Jobs page says what a rename job did.
- **Files:** `caixa/library/rename.py` (new), `caixa/service.py`, `caixa/cli.py`, `caixa/web.py`, `tests/test_library_rename.py` (new), `tests/test_web_server.py`, `tests/test_worker_protocol.py`, `web/src/client/pages/LibraryCard.tsx` (new), `MaintenancePage.tsx`, `JobsPage.tsx`, `locales.ts`, `caixa.module.css`, `web/tests/library-card.test.tsx`, `web/tests/e2e-library.test.ts` (new), `web/tests/jobs-page.test.tsx`, `caixa/data/web`, `docs/Documentation/Collector.md`
- **Errors:** the browser test found a real race: a review read again after one row's action threw away a name typed in another row, so *Save edit* silently became *Accept*. The card now keeps a typed name through a reload unless it is the stored one (a unit test first failed without the fix). My CLI test also skipped a file whose proposal a rename had already dropped; the test, not the rule, was corrected.
- **Verify:** `python -m pytest tests/test_library_rename.py tests/test_web_server.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run tests/library-card.test.tsx tests/jobs-page.test.tsx tests/e2e-library.test.ts`; the whole suites before the ticket was closed.

### 20261205-09-hand-off-and-documentation — Hand-off and documentation

- **Outcome:** `library.import(folder, confirm)` queues the ordinary organized PDF import for a scanned folder: it refuses without `confirm` (each original is deleted once filed and the import cannot be undone), when the folder was never scanned and when nothing in it is ready. When such a job ends the service scans the folder again, so the sidecar and the job's result (`library: {ready, leftover}`) say what is left. The Library card has **Import the ready ones (N)** behind a confirmation that says the originals are deleted, the box's tags are cleared first and it cannot be undone; the Jobs page says what is left. `caixa library import` asks first (`--yes` to skip). A test guards R14: every `library.*` method has a `caixa library` command, so a method added without one fails. The whole loop (scan, propose, accept, rename, import, what is left) is tested in Python with the real service and in a browser with `caixa serve`. `Collector.md` describes the workbench from scan to import, the README says what the Maintenance tab and `caixa library` do, and the Requirements acceptance boxes R1-R14 are ticked, each backed by a named test.
- **Files:** `caixa/service.py`, `caixa/cli.py`, `tests/test_library_import.py` (new), `tests/test_worker_protocol.py`, `web/src/client/pages/LibraryCard.tsx`, `JobsPage.tsx`, `locales.ts`, `web/tests/library-card.test.tsx`, `jobs-page.test.tsx`, `e2e-library.test.ts`, `caixa/data/web`, `docs/Documentation/Collector.md`, `README.md`, the Requirements file
- **Errors:** my first command test expected the unrenamed insurance file to be ready after the import; it never was (its name is not a strict one), so the test was corrected, not the rule. `Box.create` takes no owner (the owner is a person of the master), so the test fixture adds one.
- **Verify:** `python -m pytest tests/test_library_import.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run tests/library-card.test.tsx tests/jobs-page.test.tsx tests/e2e-library.test.ts`; the whole suites before the ticket was closed.

---

## Errors and deviations

- **20261205-01-maintenance-candidates-and-estimates**: none unexpected. The first full run of the suite spanned edits to ticket 02's code, so it was run again on the final code.
- **20261205-02-time-boxed-jobs**: the locale test refuses a key it cannot find used literally, so the page maps the stop reasons through a table of literal keys; `-q` output of a first CLI test failed on wording of my own test only.
- **20261205-03-advisory-reading-and-the-value-report**: none unexpected; the stand-in model offers a tag on purpose, and a test shows it is never kept.
- **20261205-04-the-maintenance-tab**: none unexpected; the window reaches the new methods through `api.call`, so no wrapper was added to `Api`.
- **20261205-05-library-scan**: none unexpected; the built-window test caught that the bundle needed rebuilding after the locale change, as it should.
- **20261205-06-the-proposal-reader**: none unexpected; an alias shorter than three letters (Zé) had to be accepted in brackets when it names an identity.
- **20261205-07-library-analysis**: my first expectation that a receipt without a model would only lack an author was wrong (the pages alone give no date to propose, as designed); the tests were corrected, not the rule.
- **20261205-08-review-and-rename-in-place**: the browser test found a real race: a review read again after one row's action threw away a name typed in another row, so *Save edit* silently became *Accept*. The card now keeps a typed name through a reload unless it is the stored one (a unit test first failed without the fix). My CLI test also skipped a file whose proposal a rename had already dropped; the test, not the rule, was corrected.
- **20261205-09-hand-off-and-documentation**: my first command test expected the unrenamed insurance file to be ready after the import; it never was (its name is not a strict one), so the test was corrected, not the rule. `Box.create` takes no owner (the owner is a person of the master), so the test fixture adds one.

---

## Testing guide for human testers

Run `(not named in Requirements)` first and confirm it passes, then walk through each
ticket below by hand.

### 20261205-01-maintenance-candidates-and-estimates — Maintenance candidates and estimates

- Try: `maintenance.documents(queue, filter)` lists Text candidates (`ocr_status` needs_ocr, failed, partial, or `validation_status` unchanged_copy) and Reading candidates (organized documents not yet read; others unread, failed or needing a look), each with item id, title, identity, year, pages, characters and why
- Try: Totals and an estimated duration: median seconds per page of earlier `ocr` runs and per document of earlier `enrich` runs; defaults (6 s/page, 25 s/document) before any
- Try: Filters: year range, identity or category, tag, item ids
- Try: Readiness: documents with text, with a summary, with embeddings, out of all
- Try: `caixa documents maintenance [--queue text|reading] [--filter …] [--json]`; works with `--read-only`
- Try: The method name is in `tests/test_worker_protocol.py` and passes the web server's name guard

### 20261205-02-time-boxed-jobs — Time-boxed jobs

- Try: `max_documents` stops after that many documents; `remaining` counts the rest
- Try: `max_minutes` stops after the document in progress when the time has passed (tested with a fake clock); nothing is half-written
- Try: An unfinished run leaves the rest with their status so the next run takes them; a document left `processing` is read again
- Try: `filter` (item ids, resolved by the maintenance model) narrows a run; cancel still works
- Try: Both CLI commands accept the limits; the Jobs page shows done and remaining

### 20261205-03-advisory-reading-and-the-value-report — Advisory reading and the value report

- Try: An advisory run over `named_only` documents leaves title, date, author, file path, tags, people links and review exactly as before (a snapshot test)
- Try: It records `ai_inference` fields (summary, type, category, person, organization, model_date, model_author) and the summary on the document, and sets `ai_status` completed
- Try: It never runs in an import or in an unnamed `documents enrich`; only when asked for (`--advisory`, the tab)
- Try: `maintenance.value` returns counts, the share of date and author agreement and the disagreements, without page text
- Try: The overlay shows "Summary by <model>"; the row tooltip a short form

### 20261205-04-the-maintenance-tab — The Maintenance tab

- Try: A Maintenance entry in the window's navigation, with English and Chinese strings (key parity test passes)
- Try: Text and Reading cards show counts, pages, an estimate and a filter; Run for N minutes / N documents starts the job and shows progress and remaining
- Try: Readiness shows text, summary and embedding coverage and can start `documents.embed`; tool status and the value report are shown
- Try: A read-only box shows the page without run buttons
- Try: The PDF page's selection bar has Read text and Read with model for the chosen rows (served, not read-only)
- Try: `web/` rebuilt (`npm run build`) and the bundle committed

### 20261205-05-library-scan — Library scan

- Try: `caixa/library/store.py`: `.caixa/work/library/library.sqlite`, owner-only, with files, proposals and renames tables
- Try: `library.scan(folder)` is a job: finds PDFs with `PdfCollector.locate`, classifies with `organized.read_strict`, records path, size, mtime (SHA-256 lazily)
- Try: A rescan reads only what changed (size or mtime), and forgets files that are gone
- Try: `library.status` returns counts by reason and a page of files; `caixa library scan|status` commands
- Try: No page text in logs; method names in the protocol list

### 20261205-06-the-proposal-reader — The proposal reader

- Try: Dates: `12-03-2024`, `03-12-2024`, `12.03.2024`, `March 12, 2024`, `12 March 2024`, `20240312`, `2024_03_12`, `2024-03`, `2022` are read with their precision; an ambiguous day/month is flagged, not guessed
- Try: `(Author)` and `[Tag]` are read from any position in the name; copy numbers and month names are not authors
- Try: An author is matched to an identity by name or alias (accents and case aside); the result says where each part came from
- Try: `organized.read_strict` and the organized import are unchanged (their tests pass)

### 20261205-07-library-analysis — Library analysis

- Try: Each leftover gets a proposal with evidence (source, quote, page), a confidence by Caixa's rule, and a state `proposed`
- Try: The library file is never changed; scans are OCR'd into the sidecar only
- Try: The model is optional, local only, and its quotes are verified on the page they cite
- Try: Time-boxed like R2 (`max_minutes`, `max_documents`), resumable, cancellable
- Try: No page text in logs; `library.analyze` and `caixa library analyze` in the protocol list

### 20261205-08-review-and-rename-in-place — Review and rename in place

- Try: `library.rename` renames in place: same folder only, never overwrites (` (2)`), refuses a changed hash, records old and new names
- Try: `library.undo` renames back while the file still has the new name and the recorded hash
- Try: A file outside the scanned folder, or not in the sidecar, is refused
- Try: The file route serves only files the sidecar lists under the scanned folder, same-origin; anything else is 404
- Try: The review table works in the browser (Playwright) with the synthetic leftovers; read-only shows no rename buttons

### 20261205-09-hand-off-and-documentation — Hand-off and documentation

- Try: `library.import` starts the organized import for the folder; the panel shows the result and what remains
- Try: Every `library.*` and `maintenance.*` method has a `caixa` command and is in `tests/test_worker_protocol.py`
- Try: End to end with the synthetic family: scan, analyze, accept, rename, import, what is left
- Try: Documentation updated; nothing logs page text; the Completion report is assembled (`bora dev report`)

---

## Backlog

- The organized import's rules (D30a) do not change. No model tags, model-made identities, model dates or authors
  on named documents. No rename without review. No deleting files except the organized import's originals.
- No embeddings of leftovers, financial extraction or other formats.
- The Stage 2 personal model, search index and Ask themselves.


