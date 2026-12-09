---
hierarchy:
- Istanbul
- PDF-Maintenance
last_reviewed: 2026-12-07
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

### 20261206-01-per-identity-counts-and-honest-estimates — Per-identity counts and honest estimates

- **Outcome:** `caixa/documents/maintenance.py` gains `groups(box, task, identities)` (who needs OCR, a summary or an embedding, one group per identity with documents, pages, seconds and the seconds divided by the Workers setting, totals, the workers and the basis) and `item_ids`; `candidates` and the filter take several `identities` (`""` is the documents with none). `documents.reprocess` and `documents.embed` take `identities` (and `item_ids`) and run only those documents with the Workers setting; an empty list is refused. Service `maintenance.groups`, command `caixa documents maintenance --groups text|summary|embed`.
- **Files:** `caixa/documents/maintenance.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_groups.py` (new), `tests/test_worker_protocol.py`
- **Errors:** no scan in the box has an identity at import here, so the identity tests give one scan an author directly; the first summary-count test wrongly equalled the documents with text (a locked file or a probable duplicate cannot be read, so they are left out of summaries, not of embeddings)
- **Verify:** `python -m pytest tests/test_documents_groups.py tests/test_worker_protocol.py -q`; full Python suite (2621) and web suite (367) green at close

### 20261206-02-summary-trials — Summary trials

- **Outcome:** `caixa/documents/trials.py`: a private sidecar of trials (provider, model, rows with the summary, the model's own date and author when their quotes were found on the page, agreement with the name, error, kept); `run_trial` asks the model chosen for the run (Apple Intelligence or the endpoint, with the endpoint's model overridable) for at most 100 documents with the Workers setting and writes nothing to the documents; `keep` adds only `summary` and `summary_model` from the stored words, asking nobody. The advisory reading no longer writes a type or a category (D5). Service `documents.summaries.try` (job), `.trials`, `.keep`; commands `summary-try`, `summary-trials`, `summary-keep`.
- **Files:** `caixa/documents/trials.py` (new), `caixa/documents/enrich.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_trials.py` (new), `tests/test_documents_advisory.py`, `tests/test_worker_protocol.py`
- **Errors:** a test pinned by the earlier ticket 03 expected the advisory reading to record a type and a category; that was changed (and its docstring) because the maintainer's decision D5 says a summary only; disclosed here
- **Verify:** `python -m pytest tests/test_documents_trials.py tests/test_documents_advisory.py tests/test_worker_protocol.py -q`; full suites green at close

### 20261206-03-look-for-names-in-one-go — Look for names in one go

- **Outcome:** `propose.compose` takes the PDF's properties as the weakest evidence: an Author property counts only when it names an identity of the box and after the name and the model; a creation date is used only when nothing else gives a date, is labelled as when the PDF was made, and caps the confidence at 0.6 (never 'confident', 0.9); each proposal says where its date and author came from. `analyze.look` scans and proposes as one run; `library.proposals` gives each proposal a group (ready, partial, none) and counts them. Service `library.look` (job), commands `caixa library look` and `proposals --group`.
- **Files:** `caixa/library/propose.py`, `analyze.py`, `store.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py`, `tests/test_library_import.py`, `tests/test_worker_protocol.py`
- **Errors:** two pinned tests were updated because the new rules require it: the proposals' counts now carry `groups`, and the R14 guard now lists `library.look`, `library.handoff` and `maintenance.groups` (it exists to fail when a method has no command)
- **Verify:** `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py -q`; full suites green at close

### 20261206-04-rename-and-import — Rename and import

- **Outcome:** `library.handoff` is one job: the ticked proposals are accepted (or edited to the names typed), those files are renamed in place, and the folder's ready files go through the ordinary organized import, which deletes each original once filed and scans the folder again (`library` in the result says what is left). It refuses before a job without `confirm`, for an unscanned folder, an id that is not a file of the folder, a name for an unticked file, a bad name, and when nothing is ticked and nothing is ready; a ticked file that changed is refused while the rest go on. The confirmation and the documentation now say truly what happens to tags: those a model made are removed, the tags in your file names stay. Command `caixa library handoff`.
- **Files:** `caixa/service.py`, `caixa/library/rename.py`, `caixa/cli.py`, `web/src/client/locales.ts`, `docs/Documentation/Collector.md`, `tests/test_library_handoff.py` (new), `tests/test_worker_protocol.py`
- **Errors:** the earlier confirmation said the box's existing tags are cleared, which was false (`_clear_tags` removes tags a model made and unused ones); corrected in English, Chinese and the documentation
- **Verify:** `python -m pytest tests/test_library_handoff.py tests/test_library_import.py tests/test_worker_protocol.py -q`; full Python suite (2621) and web suite (367) green at close

### 20261206-05-the-new-tab — The new tab

- **Outcome:** The Maintenance tab is now two sections over a shared progress line. `JobProgress` follows a started job in the store (what it is on, "37 of 201", a bar, Cancel, Details in Jobs) and tells its section when the job ends so it reads again; starting a job never leaves the tab. **Name leftover PDFs** is four steps on one page: Folder and *Look for names* (with a line saying which model helps, or that none is set), What was found in three groups with counts (the sure ones ticked; a name the import would not take cannot be ticked; each row has an editable name, the sureness, *Why* with each quote and page, and *Open*), *Rename and import N* behind a confirmation that says what is deleted and what is kept, and What is left with *Look again*. **Improve PDFs already in Caixa** has a header line, three tasks that say what they give, change and never change, an identity table with the time for the Workers setting, search, select all and a total, and *Read the scans* or *Build the search index* for the identities ticked; summaries are a trial (model choice, *Try on up to 100 documents*, each row with whether the date and author agree, *Keep the ticked summaries*, *Try again with* the other model, and a side-by-side comparison). The filter card, the Reading card, the Phase 2 card and the old Library card are gone with 77 unused text keys (English and Chinese); the bundle is rebuilt.
- **Files:** `web/src/client/pages/MaintenancePage.tsx`, `JobProgress.tsx`, `LeftoversSection.tsx`, `ImproveSection.tsx` (new), `LibraryCard.tsx` (removed), `locales.ts`, `caixa.module.css`, `caixa/data/web`, `caixa/documents/trials.py` (a trial's progress names the file), `caixa/service.py` (`maintenance.groups` carries the readiness), `web/tests/job-progress.test.tsx`, `leftovers-section.test.tsx`, `improve-section.test.tsx`, `maintenance-page.test.tsx` (new or replaced), `library-card.test.tsx` (removed), `e2e-library.test.ts`, `e2e-maintenance.test.ts` (rewritten)
- **Errors:** the old page's unit tests and two browser tests described cards that no longer exist and were replaced, not patched (disclosed); one web test (`e2e-people`, the People section) failed once in a full run, passed alone and in the next full run, and is not touched by this work (the same kind of one-off recorded on an earlier ticket)
- **Verify:** `cd web && npx vitest run` (383 passed, twice, after the one-off) and `python -m pytest -q` (2621 passed) green at close; the browser tests drive `caixa serve` with synthetic PDFs and a stand-in model

### 20261206-06-browser-tests-and-documentation — Browser tests and documentation

- **Outcome:** Browser tests of both loops (made with ticket 05, because the old ones would have failed): the leftover loop (look without leaving the tab, groups, a sure one ticked with the page's day as evidence, Open and the file route's 404, a name finished by hand, rename and import in one step, what is left, name the last by hand and look again, read-only) and the improve loop (who needs OCR by identity, a run for the identities ticked that recounts, a summary trial that saves nothing until kept and then adds only the summary, search by meaning's card, read-only). `Collector.md` and the README describe the two jobs, and the Requirements acceptance boxes R16-R24 are ticked, each backed by a named test.
- **Files:** `web/tests/e2e-library.test.ts`, `e2e-maintenance.test.ts`, `docs/Documentation/Collector.md`, `README.md`, the Requirements file
- **Errors:** none beyond those of ticket 05; the PDF page's selection bar still has *Read text* and *Read with model* from the earlier project: the second can read, rename and refile a document that is not organized, so it is the one place a model can still change a document from the window, which D5 says the Maintenance tab never does; left for the maintainer to decide whether it should become a summary trial there
- **Verify:** `python -m pytest -q` (2621 passed) and `cd web && npx vitest run` (383 passed); `bora dev lint` and `bora dev report build --force`

### 20261206-07-sort-leftovers-by-confidence-and-a-wider-proposed — Sort leftovers by confidence and a wider proposed-name column

- **Outcome:** `library.proposals` takes `sort` (`confidence`, the surest first, by default; `confidence_asc`; `name`), applied before a page is cut, and `caixa library proposals --sort`. In *Name leftover PDFs* the *Sure* and *File* headers sort the list (`aria-sort`, an arrow shows the order), and typed names and ticks survive a change of order. The proposed-name column starts at 440 px and is resized by dragging its edge, by the arrow keys, or fitted to the longest name by a double-click, between 160 and 2400 px, and the width is remembered; the name box fills the column (it was held to the 32 rem form width), and the table scrolls sideways when it is wider than the window.
- **Files:** `caixa/library/store.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/LeftoversSection.tsx`, `caixa.module.css`, `locales.ts`, `caixa/data/web`, `tests/test_library_analyze.py`, `web/tests/leftovers-section.test.tsx`, `web/tests/e2e-library.test.ts`
- **Errors:** none. The default order of `library.proposals` changed from the folder's order to the surest first, as asked; the store's own default is still the folder's order, so the rename and hand-off code is unaffected.
- **Verify:** `python -m pytest -q` (2623 passed) and `cd web && npx vitest run` (388 passed, including a real browser dragging the edge and the box growing) green at close.

### 20261207-01-start-over-update-the-pages-after-an-import-and — Start over, update the pages after an import, and shift-select a range

- **Outcome:** (1) **Start over**: `library.forget` (and `caixa library forget`) drops a folder's proposals and the decisions on them, leaving the files, the scan, the renames and the box alone; the section's button clears its ticks, typed names, results, progress and the what-is-left card, so a pass can be changed and run again later. (2) **Pages after an import**: reproduced with a box of messages and people: after a hand-off, `index.html` and the PDF page linked to `People/<author>/` pages that did not exist until the pages were updated (a blank window when opened), and the window was never told. An organized import in the window (the hand-off and `library.import`) now waits one change for the pages and announces `pages.pending` when the box has people pages and something was imported; its result carries `pending`; step 4 shows **Update the pages** (`people.update`, with progress in the tab) and the links then resolve; a finished hand-off has the box read again like an import; a box with no people pages is offered nothing. (3) **Shift-click** ticks or unticks the run between the file clicked before and this one, skipping names the import would not take; with no earlier click it ticks one; the start is forgotten when the group or order changes; a line says so.
- **Files:** `caixa/service.py` (`_offer_pages`, `library.forget`), `caixa/library/store.py`, `caixa/cli.py`, `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/store.ts`, `web/src/client/locales.ts`, `caixa/data/web`, `tests/test_library_pages.py` (new), `tests/test_worker_protocol.py`, `tests/test_library_import.py` (the R14 guard lists `library.forget`), `web/tests/leftovers-section.test.tsx`, `job-progress.test.tsx`, `e2e-library.test.ts`, `docs/Documentation/Collector.md`
- **Errors:** I could not see the maintainer's box, so the black window is explained by what I could reproduce (links to people pages that were not drawn), not by the window itself; if a document still will not open after **Update the pages**, that is something else and needs the file's path. The same missing-page links exist after any PDF import that finds a new author (the earlier project's), and are covered here only for organized imports from this tab; the tile of a person whose page is missing still opens a blank page until the pages are updated.
- **Verify:** `python -m pytest -q` (2630 passed) and `cd web && npx vitest run` (396 passed, including a real browser doing Shift-click and Start over) green at close.

### 20261207-02-a-new-look-clears-the-old-results — A new look clears the old results

- **Outcome:** Starting a look now empties step 2 at once, when the worker has accepted it: what was found, the ticks, the names typed, what was said and the Update the pages offer all go, and a line says Caixa is looking; nothing of an earlier run is read or shown while it runs. When the look ends, however it ends (done, cancelled or failed part way), step 2 shows what that look found, for that folder only. A look the worker refuses (a folder that is not one) leaves the page as it was. Every read and action in the section (status, proposals, hand-off, start over) now names the folder last looked at, where it used to take the newest scanned, which is what let an old folder's results show.
- **Files:** `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/locales.ts`, `caixa/data/web`, `web/tests/leftovers-section.test.tsx`
- **Errors:** none. Only the front end changed, so the Python suite was not re-run in full: the tests that check the built window, the web server and the protocol passed (54), and the whole web suite passed (401, including the real-browser tests).
- **Verify:** `cd web && npx vitest run` (401 passed).

### 20261207-03-a-kinder-reader-of-file-names-second-pass — A kinder reader of file names, second pass

- **Outcome:** On the maintainer's list (155 names) the reader now finds a day in 67, a month in 37 and a year in 3 (it found a date of any kind in 74, mostly a year only), and 26 of the days are time stamps, kept apart as weak. New: a month glued to a word or a year (`DetailedBillSep2022`, `Oct-2022`, with `Detailed Bill` as the subject); a year glued to the next word (`April 22, 2026BillSummary` keeps its day); all-digit dates with the year last (`04182024`), whose ambiguous cases (`10112024`, `12072025`) are settled by what the folder's other names cannot be otherwise (`date_order`: at least three, nine in ten agreeing; here month first) or by the new setting `documents.date_order`, and left a year when nothing says; time stamps (`2025_07_02_22_25_01`, `20250702_222501`) as a date for when the file was made, out of the subject, never confident; a bracket cut through a word (`(AB_2024_10)99-CONS`) and a bracket holding a year (`(Lisbon 2006)`) are no longer authors; the same author written twice in different case is one and leaves no trace; a part after a dash that is an identifier is no author (`Izzy - pygy6-116_japan_...`); a lone year stays in the subject when a finer date is found (the tax year in `MS_2024_1099...20250204`).
- **Files:** `caixa/library/names.py`, `propose.py`, `analyze.py`, `caixa/settings.py`, `docs/Documentation/Collector.md`, `tests/test_library_names.py`, `test_library_propose.py`, `test_library_analyze.py`
- **Errors:** the tests use the shapes of the maintainer's names with invented providers and numbers, never the names themselves (no real personal data in the repository). Not changed, on purpose: a name that gives only a month still proposes its year, because the strict import takes `(YYYY)` or a full day (37 of the 155 are of this kind: the telephone and payment statements); the maintainer decides whether `(YYYY-MM)` should be accepted. Names with no date at all (about 50, such as `Vet Specialist Report.pdf`) need the pages or the model.
- **Verify:** `python -m pytest -q` (2652 passed) and `cd web && npx vitest run` (401 passed) green at close.

### 20261207-04-month-only-names-accept-yyyy-mm-and-complete-a — Month-only names: accept (YYYY-MM) and complete a month name to its first day

- **Outcome:** The maintainer decided (D10, R25) that a month is a date. The strict import now takes `(YYYY-MM)` beside `(YYYY)` and `(YYYY-MM-DD)`: the scan, the organized import (a `(YYYY-MM)` document is stored at month precision and filed by its name), the window's own check and every text that names the accepted forms say so; `(2022-13)` is still "not a real date". The proposal reader completes a month named in a file name to the first day of that month: `DetailedBillSep2022 (Tmobile) [Statement].pdf` is proposed as `(2022-09-01) Detailed Bill (Tmobile) [Statement]`, `DetailedBillNov2022` as `(2022-11-01)`, `SummaryBillMay2026` as `(2026-05-01) Summary Bill (Tmobile) [Statement]`; so are `Oct-2022` and `2023-05`. The evidence says the name gives only a month and the 1st stands for the day, and the proposal counts as a full day for how sure it is (0.9 with an identity of the box, so ticked; 0.7 without one). A day written on the pages no longer replaces the 1st of a named month; a bare year is still completed by the one day written within it on the pages.
- **Files:** `caixa/documents/organized.py`, `caixa/library/propose.py`, `caixa/library/scan.py`, `caixa/collectors/pdfImport.py`, `web/src/client/pages/LeftoversSection.tsx` (the bundle rebuilt), `docs/Documentation/Collector.md`, the Requirements file (R25, D10), and the tests `test_organized_names.py`, `test_library_propose.py`, `test_library_names.py`, `test_library_scan.py`, `test_documents_named_import.py`, `test_documents_advisory.py`, `test_documents_trials.py`, `test_library_{analyze,handoff,import,rename}.py`, `web/tests/leftovers-section.test.tsx`, `e2e-library.test.ts`
- **Errors:** Tests that had counted the shared fixture's `(2024-03) Statement` as skipped now count it (4 organized documents, not 3; the model's date `2024-03-31` agrees with the month as a finer form, so 2 of 4). The library tests whose fixture was `Insurance_2023-05_…` expected the page's 17 May to complete a named month; per D10 that is now the 1st, so the fixture is the year-only name `Insurance 2023 …`, which keeps the page-day completion covered. Two Chattr tests (`test_web_convert`, `test_serve_command`) each failed once in a full run and pass alone; none of this project's commits touch `tools/chattr`.
- **Verify:** `python -m pytest -q` and `cd web && npx vitest run` green at close (2660 passed, 402 passed).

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
- **20261206-01-per-identity-counts-and-honest-estimates**: no scan in the box has an identity at import here, so the identity tests give one scan an author directly; the first summary-count test wrongly equalled the documents with text (a locked file or a probable duplicate cannot be read, so they are left out of summaries, not of embeddings)
- **20261206-02-summary-trials**: a test pinned by the earlier ticket 03 expected the advisory reading to record a type and a category; that was changed (and its docstring) because the maintainer's decision D5 says a summary only; disclosed here
- **20261206-03-look-for-names-in-one-go**: two pinned tests were updated because the new rules require it: the proposals' counts now carry `groups`, and the R14 guard now lists `library.look`, `library.handoff` and `maintenance.groups` (it exists to fail when a method has no command)
- **20261206-04-rename-and-import**: the earlier confirmation said the box's existing tags are cleared, which was false (`_clear_tags` removes tags a model made and unused ones); corrected in English, Chinese and the documentation
- **20261206-05-the-new-tab**: the old page's unit tests and two browser tests described cards that no longer exist and were replaced, not patched (disclosed); one web test (`e2e-people`, the People section) failed once in a full run, passed alone and in the next full run, and is not touched by this work (the same kind of one-off recorded on an earlier ticket)
- **20261206-06-browser-tests-and-documentation**: none beyond those of ticket 05; the PDF page's selection bar still has *Read text* and *Read with model* from the earlier project: the second can read, rename and refile a document that is not organized, so it is the one place a model can still change a document from the window, which D5 says the Maintenance tab never does; left for the maintainer to decide whether it should become a summary trial there
- **20261206-07-sort-leftovers-by-confidence-and-a-wider-proposed**: none. The default order of `library.proposals` changed from the folder's order to the surest first, as asked; the store's own default is still the folder's order, so the rename and hand-off code is unaffected.
- **20261207-01-start-over-update-the-pages-after-an-import-and**: I could not see the maintainer's box, so the black window is explained by what I could reproduce (links to people pages that were not drawn), not by the window itself; if a document still will not open after **Update the pages**, that is something else and needs the file's path. The same missing-page links exist after any PDF import that finds a new author (the earlier project's), and are covered here only for organized imports from this tab; the tile of a person whose page is missing still opens a blank page until the pages are updated.
- **20261207-02-a-new-look-clears-the-old-results**: none. Only the front end changed, so the Python suite was not re-run in full: the tests that check the built window, the web server and the protocol passed (54), and the whole web suite passed (401, including the real-browser tests).
- **20261207-03-a-kinder-reader-of-file-names-second-pass**: the tests use the shapes of the maintainer's names with invented providers and numbers, never the names themselves (no real personal data in the repository). Not changed, on purpose: a name that gives only a month still proposes its year, because the strict import takes `(YYYY)` or a full day (37 of the 155 are of this kind: the telephone and payment statements); the maintainer decides whether `(YYYY-MM)` should be accepted. Names with no date at all (about 50, such as `Vet Specialist Report.pdf`) need the pages or the model.
- **20261207-04-month-only-names-accept-yyyy-mm-and-complete-a**: Tests that had counted the shared fixture's `(2024-03) Statement` as skipped now count it (4 organized documents, not 3; the model's date `2024-03-31` agrees with the month as a finer form, so 2 of 4). The library tests whose fixture was `Insurance_2023-05_…` expected the page's 17 May to complete a named month; per D10 that is now the 1st, so the fixture is the year-only name `Insurance 2023 …`, which keeps the page-day completion covered. Two Chattr tests (`test_web_convert`, `test_serve_command`) each failed once in a full run and pass alone; none of this project's commits touch `tools/chattr`.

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

### 20261206-01-per-identity-counts-and-honest-estimates — Per-identity counts and honest estimates

- Try: `maintenance.groups` gives one row per identity (documents, pages, seconds) for `text`, `summary` and `embed`, with totals and the workers
- Try: Estimates are the measured speed divided by the Workers setting
- Try: `documents.reprocess` and `documents.embed` run only the identities or item ids given
- Try: `maintenance.groups` and any new commands are in the protocol list and have a `caixa` command

### 20261206-02-summary-trials — Summary trials

- Try: A trial writes nothing to the master and stores no page text
- Try: `keep` changes only `summary` and `summary_model` (a snapshot of every other field, tag, link and path is unchanged), without asking the model again
- Try: The provider (Apple Intelligence or the local endpoint) is chosen per trial, and a second trial can cover the same documents
- Try: Each trial reports how often the model's date and author agree with the name
- Try: Uses the Workers setting; time-boxed and cancellable; commands and protocol list

### 20261206-03-look-for-names-in-one-go — Look for names in one go

- Try: One job scans, then proposes with the Workers setting, the chosen model and OCR for scans
- Try: `library.proposals` gives each proposal a group (`ready`: date and author; `partial`; `none`)
- Try: An Author property naming an identity counts as an author; a creation date is used only when nothing else gives one, is labelled, and is never confident
- Try: Command and protocol list

### 20261206-04-rename-and-import — Rename and import

- Try: Refuses without `confirm`, when nothing is ticked, and for a folder not scanned
- Try: Edited names are applied, renamed files are imported and their originals deleted, and a rescan says what is left
- Try: The tags wording says: tags a model made are removed, the names' tags stay
- Try: Command and protocol list

### 20261206-05-the-new-tab — The new tab

- Try: A two-way switch; starting a job never leaves the tab and the section reloads when it ends
- Try: Leftovers: folder, Look for names, groups with ticks, editable names, evidence, Open, Rename and import with a truthful confirmation, what is left, Look again
- Try: Improve: header counts, three task cards saying what they give and what they never change, identity tables with ticks and estimates with workers, trial review with Keep and Try again with the other model
- Try: The filter card, the Reading card and the Phase 2 card are gone; read-only offers nothing that changes anything
- Try: Locales in English and Chinese; rebuilt bundle

### 20261206-06-browser-tests-and-documentation — Browser tests and documentation

- Try: Playwright: look, review, rename and import, what is left, look again
- Try: Playwright: pick identities, OCR, the list updates; summary trial, keep
- Try: `Collector.md`, the README and the Completion report are updated

### 20261206-07-sort-leftovers-by-confidence-and-a-wider-proposed — Sort leftovers by confidence and a wider proposed-name column

- Try: `library.proposals` takes `sort` (`confidence` by default, `confidence_asc`, `name`), applied before a page is cut, and `caixa library proposals --sort`
- Try: The *Sure* and *File* headers sort the list (with `aria-sort`), and ticks and typed names survive a change of order
- Try: The proposed-name column starts wide, is resized by dragging its edge, by the arrow keys, or fitted to the longest name by a double-click; it keeps a least and a most width and remembers the width
- Try: The name box fills its column (the narrow form width no longer applies), and the table scrolls sideways when it is wider than the window
- Try: Shown in a real browser: dragging the edge makes the box wider

### 20261207-01-start-over-update-the-pages-after-an-import-and — Start over, update the pages after an import, and shift-select a range

- Try: **Start over** (`library.forget`, `caixa library forget`) drops the pass's proposals and decisions for the folder and clears the section's ticks, typed names, results and progress; files, the scan, renames and the box are not touched, and a later look starts fresh
- Try: After a hand-off or an organized import in the window, a change waits for the pages and `pages.pending` is announced when the box has people pages; the section shows **Update the pages**, which draws them, and the links to the new people then resolve
- Try: A box with no people pages is offered nothing; a finished hand-off has the box read again like an import
- Try: Shift-click ticks or unticks the run from the file clicked before to this one, skipping names the import would not take; a Shift-click with no start ticks one; the start is forgotten when the list changes
- Try: Shown in a real browser

### 20261207-02-a-new-look-clears-the-old-results — A new look clears the old results

- Try: Starting a look empties step 2 at once (what was found, the ticks, the names typed, what was said, the Update the pages offer) and says it is looking; the old results are not read or shown meanwhile
- Try: When the look ends, whatever its outcome (done, cancelled or failed part way), step 2 shows what that look found for that folder only
- Try: A look that could not start leaves step 2 as it was
- Try: Everything the section reads or does (status, proposals, hand-off, start over) is for the folder last looked at, not the newest scanned

### 20261207-03-a-kinder-reader-of-file-names-second-pass — A kinder reader of file names, second pass

- Try: A month glued to a word or a year (`DetailedBillSep2022`, `Oct-2022`) is read as a month, and the words it was glued to become two words
- Try: A year glued to the next word (`April 22, 2026BillSummary`) no longer loses the day
- Try: All-digit dates with the year last (`04182024`, `12072025`) are read; one whose day and month could be either way is settled by what the folder's other names cannot be otherwise, or by a setting, and is left a year when nothing says
- Try: A time stamp in a name (`2025_07_02_22_25_01`) is a date that says when the file was made: used when nothing better is there, kept out of the subject, never confident
- Try: A bracket cut through a word (`(AB_2024_10)99-CONS`), a bracket that holds a year (`(Lisbon 2006)`), the same author written twice in different case, and a part after a dash that is an identifier are no longer read as authors, tags or subject
- Try: A lone year stays in the subject when a finer date is found
- Try: The strict import is unchanged

### 20261207-04-month-only-names-accept-yyyy-mm-and-complete-a — Month-only names: accept (YYYY-MM) and complete a month name to its first day

- Try: A file named `(YYYY-MM) Subject (Author)` is ready for the strict import (scan, organized import, the window's own check), is filed by its name, and is stored with the date at month precision
- Try: The reasons a name is refused no longer list `(YYYY-MM)`; a month that is not one (`(2024-13)`) is still "not a real date"
- Try: A month written in a file name (`DetailedBillSep2022`, `DetailedBillNov2022`, `SummaryBillMay2026`, `Oct-2022`, `2023-05`) proposes the first day of that month: `(2022-09-01) Detailed Bill (Tmobile) [Statement]`, `(2022-11-01) …`, `(2026-05-01) Summary Bill (Tmobile) [Statement]`
- Try: The proposal says in its evidence that the name gives a month and the 1st stands for the day, and counts as a full day for how sure it is (an identity of the box makes it 0.9, ticked)
- Try: A name that is ambiguous (day and month either way) and a lone year behave as before
- Try: A full day found on the pages no longer replaces the first of a month the name gives

---

## Backlog

- The organized import's rules (D30a) do not change. No model tags, model-made identities, model dates or authors
  on named documents. No rename without review. No deleting files except the organized import's originals.
- No embeddings of leftovers, financial extraction or other formats.
- The Stage 2 personal model, search index and Ask themselves.


