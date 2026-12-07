---
hierarchy:
- Istanbul
- PDF-Maintenance
last_reviewed: 2026-12-07
focus: "OCR and local-model reading later and in batches, an advisory reading of organized documents, and a library workbench to name the leftovers"
status: draft 2026-12-05, awaiting the maintainer's approval
---

# PDF-Maintenance Requirements

## Overview

The organized import files PDFs the owner has named well, by their names alone (InterfaceUpdates D30a). This
project adds what the import no longer does, **later and on request**, and a way to deal with the PDFs it leaves
behind:

- a **Maintenance** tab beside Import, for the documents in the box: what OCR and a local model could still add,
  what it would cost, and runs of either, time-boxed and resumable;
- an **advisory reading** of organized documents (a summary, a type, a category) that never changes what the name
  says, with a **value report** of how often the model agrees with the names;
- a **Library workbench**, for the folder of leftovers: scan, see why each was left, have names proposed with their
  evidence, review and rename in the folder, then import.

The decisions (the maintainer, 2026-12-05) are below as D1 to D4. The approved plan is in
`/root/.claude/plans/` and summarised in the briefing.

## Goals

1. The window has a Maintenance tab; `caixa documents maintenance` says the same.
2. For documents in the box, it lists candidates for **Text** (OCR) and **Reading** (model), each with pages,
   characters and an estimated time, filtered by year, identity or category, tag, or the rows chosen on the PDF
   page.
3. A run takes `max_minutes` and/or `max_documents`, stops cleanly after the document in progress, leaves the rest
   waiting, and resumes; progress and what remains are shown.
4. OCR from here makes a searchable PDF that replaces the archived file, validated and undoable (D2).
5. Reading organized documents is advisory (D3); a value report shows the model's agreement with the names.
6. Phase 2 readiness is shown: text coverage, summaries, embeddings, with a button to embed.
7. The document overlay shows a document's summary (small ticket), marked as a model's.
8. The Library workbench scans a folder, classifies each PDF (ready, or why not), proposes names with evidence,
   reviews, renames in place, undoes a rename, and hands the ready ones to the organized import (D1).
9. Every action is also a `caixa` command; the window is read-only safe (no tools when read-only).

## Non-goals

- The organized import's rules (D30a) do not change. No model tags, model-made identities, model dates or authors
  on named documents. No rename without review. No deleting files except the organized import's originals.
- No embeddings of leftovers, financial extraction or other formats.
- The Stage 2 personal model, search index and Ask themselves.

## Architecture

### Components

| Component | Where | What it does |
| --- | --- | --- |
| **Maintenance model** | `caixa/documents/maintenance.py` (new) | `candidates(box, queue, filter)`: documents, pages, characters and an estimate for `text` and `reading`; `readiness(box)`; `value(box)` (agreement). Reads only; one place the service, the CLI and the window use. |
| **Estimates** | same | Median seconds per page of earlier `ocr` runs (`document_runs.report`/`settings`), median seconds per document of earlier `enrich` runs; defaults before any (6 s/page, 25 s/document). |
| **Time-boxed jobs** | `reprocess.py`, `enrich.py`, `Service._enqueue` | The two existing jobs take `max_minutes`, `max_documents` and `filter` (item ids resolved by the maintenance model). A run ends after the document in progress when a limit is reached, reports `remaining`, and the rest keep their status so the next run takes them. |
| **Advisory reading** | `enrich.py` | For `named_only` documents: record summary, type, category, people and organizations as the model's (`ai_inference`), plus the model's date and author beside the name's; **skip** `_summary_and_tags`' tags, `reconcile_document`, any move or rename. `ai_status` becomes `completed`. |
| **Value report** | `maintenance.value` | For documents read advisorily: how many, and how often the model's date (equal, or a coarser form of it) and author (`records.normalize_author`, or one containing the other as words) agree with the name's. |
| **Maintenance tab** | `web/src/client/pages/MaintenancePage.tsx` (new), `api.ts`, `locales.ts` | Text and Reading cards, filter, "Run for N minutes / N documents", readiness, tool status (`ocr.tools`, the model), the value report. The PDF page's selection bar gains **Read text** and **Read with model**. |
| **Library store** | `caixa/library/store.py` (new) | Sidecar SQLite `.caixa/work/library/library.sqlite` (owner-only): `files` (folder, path, size, mtime, sha256, status, reason), `proposals` (file, name parts, evidence JSON, confidence, state), `renames` (old, new, hash, at). Never holds anything the box does not already guard; no page text in logs. |
| **Scan** | `caixa/library/scan.py` (new) | A job: `PdfCollector.locate`, `organized.read_strict` for `ready` or the reason; incremental by (path, size, mtime); SHA-256 lazily. |
| **Proposal reader** | `caixa/documents/evidence.py` (extended) and `caixa/library/propose.py` (new) | A kinder reader than the strict import's: more date forms (day-first `12-03-2024`, dotted `12.03.2024`, written-out months, compact `20240312`), `(Author)` and `[Tag]` read from any name, authors matched against **identities and their aliases** as well as known authors. Never used by the strict import. |
| **Analyze** | `caixa/library/analyze.py` (new) | A time-boxed job: inspect, read text (PyMuPDF; scans OCR'd by `ocr._read_broken` into the sidecar only; the library file untouched), gather evidence (filename, properties, `text_dates`, identity matched), optionally ask the local model (`enrich.read`, quotes verified by `verify_quote`), store a proposed name `(date) Subject (Author) [Tags]` with evidence and confidence. Applies nothing. |
| **Review and rename** | `caixa/library/rename.py` (new), the Maintenance tab's Library section, a read-only file route in `caixa/web.py` | Accept, Edit, Skip, Accept all confident. Rename: same folder only, never overwrites (` (2)`), checks the hash is unchanged, records old and new; `library.undo` renames back while the file is as it was. The route serves only files the sidecar lists, under the scanned folder, and only same-origin. |
| **Hand-off** | `Service`, the tab | **Import the ready ones** = `import.start` with `organized_only` for the folder; the tab then shows what is left. |

### Data model

No migration of the master. Advisory results use existing tables: `document_fields` (source `ai_inference`,
field `summary`, `type`, `category`, `person`, `organization`, plus `model_date`, `model_author` fields for the
value report), `documents.summary`/`summary_model`, `document_runs` (stage `enrich`, report `advisory: true`).
`named_only` marks the documents (InterfaceUpdates D30a). The library sidecar is a separate SQLite file (above).

### Key flows

1. **Text.** Maintenance tab → Text card lists candidates (`ocr_status` in needs_ocr, failed, partial, or
   `validation_status` unchanged_copy) with pages and an estimate → "Run for 60 minutes" → `documents.reprocess`
   with `max_minutes` → document by document: inspect, OCRmyPDF, validate, replace the archived file through a
   `.part`, `undo.keep_file`, update statuses and `document_pages` → stops at the limit, reports `remaining`.
2. **Reading.** Reading card → advisory run for organized documents (D3), or the ordinary reading for others →
   `documents.enrich` with limits → value report updates.
3. **Library.** Choose a folder → `library.scan` → counts by reason → `library.analyze` (time-boxed) → proposals →
   review → `library.rename` → rescan → **Import the ready ones** (organized import deletes each original once
   filed) → what is left stays in the folder.

## Requirements

- **R1** `maintenance.documents` (read-only, works read-only) returns, for `text` and `reading`: candidates (item
  id, title, identity, year, pages, characters, why it is a candidate), totals and an estimated duration, for a
  filter (year range, identity or category, tag, item ids).
- **R2** `documents.reprocess` and `documents.enrich` accept `max_minutes`, `max_documents` and a filter; a limit
  is checked between documents; the result has `done`, `remaining`, `stopped_by` (`minutes`, `documents` or
  `finished`); an unfinished run leaves the rest to be taken next time; nothing is half-written when it stops.
- **R3** Advisory reading (D3) of a `named_only` document changes no field of the name: `documents.title`,
  `date`, `author_id`, `file_path`, `document_tags`, `item_people` and `review` are as before; it records the
  summary, type, category, people, organizations, and the model's date and author as `ai_inference` fields.
  Reading such a document is never part of an import or of an unnamed `documents enrich`; it runs only when asked
  for by the Maintenance tab or `--advisory`.
- **R4** `maintenance.value` reports, for the documents read advisorily: how many, the share whose model date
  agrees with the name's (equal, or one a coarser form of the other), the share whose model author agrees, and the
  disagreements (ids, name's value, model's value) for review. No page text.
- **R5** Phase 2 readiness: documents with text (any page with text), with a summary, with embeddings, out of all;
  `documents.embed` can be started from the tab.
- **R6** A document's summary is shown in the overlay and as the row's tooltip, marked "Summary by <model>".
- **R7** The Maintenance tab and `caixa documents maintenance [--queue text|reading] [--filter …] [--run
  --minutes N --documents N]` expose R1, R2, R4 and R5; the PDF page's selection bar starts Read text and Read with
  model for the rows chosen. Read-only boxes show the page without run buttons.
- **R8** `library.scan(folder)` classifies every PDF as `ready` (`read_strict` passes) or by reason (the same
  reasons as the import's report), incrementally; `library.status` returns counts by reason and a page of files.
- **R9** The proposal reader reads the date forms listed above and a `(Author)` and `[Tag]`s from any name,
  matches authors to identities and aliases, and says where each part came from. It is separate from
  `read_strict`, which does not change.
- **R10** `library.analyze` stores, for each leftover, a proposed name with evidence (source, quote, page), a
  confidence and a state (`proposed`, `accepted`, `edited`, `skipped`); it never changes a file, never sends text
  to a non-local model, never logs page text; it is time-boxed like R2.
- **R11** `library.rename` renames an accepted file in place: same folder, never overwrites, hash unchecked →
  refused, old and new names recorded; `library.undo` renames back when the file still has the new name and the
  recorded hash. A file outside the scanned folder or not in the sidecar is refused.
- **R12** The file route serves a library file only if the sidecar lists it, under the scanned folder, same-origin;
  anything else is 404.
- **R13** `library.import` starts the organized import for the scanned folder; its result and what remains are shown.
- **R14** Every `library.*` and `maintenance.*` method has a `caixa` command; all method names match the web
  server's rule (`^[a-z][a-z.]*[a-zA-Z]$`) and are listed in `tests/test_worker_protocol.py`.
- **R15** Nothing deletes a file except the organized import (D30a) and Remove the PDFs; nothing in this project
  logs or stores page text outside the master and the sidecar.

- **R16** The Maintenance tab has two sections, **Name leftover PDFs** (a folder outside Caixa) and **Improve PDFs
  already in Caixa**. Starting a job never leaves the tab: its progress shows under the button, and the section
  reloads itself when the job ends.
- **R17** `maintenance.groups(task)` (`text`, `summary`, `embed`) lists, per identity, the documents and pages that
  need the task and the time it would take, with the totals and the Workers setting. Every estimate is the measured
  speed divided by the workers.
- **R18** `documents.reprocess` and `documents.embed` take `identities` and `item_ids`, and run with the Workers
  setting. The counts update when a run ends.
- **R19** Summaries are a trial first. `documents.summaries.try` reads at most 100 chosen documents with the model
  chosen for the run (Apple Intelligence or the local endpoint), with the Workers setting, and writes nothing to the
  master. `documents.summaries.keep` saves only `summary` and `summary_model` for the rows kept, without asking the
  model again. `documents.summaries.trials` lists the trials, each with how often the model agreed with the name.
- **R20** The tab never changes a document's identity, name, date, author, tags, type, category or folder. The
  reading that can rename and refile unnamed documents leaves the tab (it stays a command).
- **R21** `library.look` scans a folder and proposes names for its leftovers in one job. `library.proposals` puts
  each proposal in a group: `ready`, `partial` or `none`.
- **R22** A PDF's own properties are evidence. An Author property that names an identity is an author. A creation
  date is used only when nothing else gives a date; it is labelled as when the PDF was made, and is never confident.
- **R23** `library.handoff` renames the ticked files (with any edits), imports the folder's ready files with the
  organized import, scans again, and says what was renamed, imported and left. It refuses without `confirm`.
- **R24** Every new method has a `caixa` command and is in the protocol list. The import's confirmation says truly
  what happens to tags: those a model made are removed; the tags from your file names stay.
- **R25** The strict import also takes `(YYYY-MM)`: a document filed that way keeps its date at month precision. A month written in a leftover's file name (`DetailedBillSep2022`, `Oct-2022`, `2023-05`) is proposed as the first day of that month, `(2022-09-01)`, and the proposal says so.

### Decisions

- **D1 (2026-12-05, the maintainer): the leftovers stay in the folder and are renamed there.** A Library
  workbench proposes names, the owner reviews, files are renamed in place, and the organized import takes them.
  The box only holds trusted documents.
- **D2 (2026-12-05, the maintainer): OCR later makes a searchable PDF that replaces the archived file**, as
  `documents reprocess` does (OCRmyPDF, validated, undoable), not database-only text.
- **D3 (2026-12-05, the maintainer): the model on organized documents is advisory only**: summary, type,
  category; never date, author, identity, tags or filing.
- **D4 (2026-12-05, the maintainer): the panel is a Maintenance tab beside Import; the project is
  Istanbul/PDF-Maintenance.**

- **D5 (2026-12-06, the maintainer): the Maintenance tab never changes a document's identity.** It only adds text
  (OCR), a summary the user kept, and a search index.
- **D6 (2026-12-06, the maintainer): summaries are tried on up to 100 documents first.** The user reviews them, may
  try again with another model (Apple Intelligence first, with several workers, then a local model), and only then
  keeps them. Keeping adds the summary and nothing else.
- **D7 (2026-12-06): estimates divide by the Workers setting**, which every run uses.
- **D8 (2026-12-06): a PDF's properties are weak evidence.** An Author property counts only when it names an
  identity. A creation date counts only when nothing else gives one, and never as confident.
- **D9 (2026-12-06, the maintainer): leftovers are reviewed in one table with the confident ones ticked.** One
  button then renames and imports them.
- **D10 (2026-12-07, the maintainer): a month is a date.** The strict import accepts `(YYYY-MM)`, and a month named in a file name completes to the 1st for the proposal. A day written on the pages does not replace it.

## Acceptance criteria

- [x] **R1/R2:** with the synthetic family imported, the Text card lists the scanned documents with pages and an
  estimate; a run with `max_documents: 1` does one, reports `remaining`, and a second run does the next.
- [x] **R2:** a run with `max_minutes` stops after the document in progress when the limit passes (tested with a
  fake clock), and an unfinished document is read again.
- [x] **R3/R4:** after an advisory run over organized documents, a snapshot of every name field, tag, link and file
  path is identical to before; the summary and type are recorded; the value report counts agreements and lists
  disagreements (a stand-in model that disagrees on purpose).
- [x] **R5/R6:** readiness numbers match the master; the overlay shows the summary with its model's name.
- [x] **R7:** the tab runs Text and Reading from the browser (Playwright, `caixa serve`), and offers nothing when
  read-only.
- [x] **R8:** a folder with qualifying and non-qualifying names is scanned; counts by reason are right; a rescan
  reads only what changed.
- [x] **R9/R10:** the proposal reader gets the listed date forms and parenthesised authors and tags, matches an
  identity by alias, and every proposal carries evidence; no file is changed by analysis.
- [x] **R11/R12:** rename is refused on a clash (it adds ` (2)`), on a changed hash, and outside the folder; undo
  restores the name; the route refuses unlisted paths and other-site requests.
- [x] **R13:** after review and rename, **Import the ready ones** files the renamed PDFs, deletes their originals,
  and the panel shows what is left.
- [x] **R14:** every new method is in the protocol list and has a command; the web-server method-name guard passes.

- [x] **R16-R18:** the Improve section lists who needs OCR by identity, with the time divided by workers. Ticking
  two identities and running does only their documents. The list recounts when the job ends, without going to Jobs.
- [x] **R19/R20:** a summary trial writes nothing to the master. Keeping changes only `summary` and `summary_model`:
  a snapshot of names, dates, authors, tags, type, category, links and paths is unchanged. A second trial with
  another provider covers the same documents.
- [x] **R21-R23:** Look for names on the synthetic leftovers gives ready, partial and none groups. Property evidence
  is never confident. Rename and import files the ticked ones, deletes their originals and shows what is left. Look
  again finds files renamed by hand.

## Testing requirements

Verify commands (a ticket plan's **Verify:** lines copy from here):

- Python, everything: `python -m pytest -q` (runs `tests/` and `tools/chattr/tests/`); one file: `python -m pytest
  tests/test_<name>.py -q`.
- Window: `cd web && npx vitest run` (units and the Playwright end-to-end tests against `caixa serve`);
  one file: `cd web && npx vitest run tests/<name>.test.ts`. After a change to `web/src`: `cd web && npm run
  build` (the bundle `caixa/data/web` is committed).
- Project files: `bora dev lint "Istanbul/PDF-Maintenance"`, then `bora dev status "Istanbul/PDF-Maintenance"`.
- Synthetic data only: `tests/fixtures/` (the family, `organized_family`, `pdf_family`, `bigdocs.py`). A stand-in
  model (`stand_in_documents`) for every model test; a fake clock for time limits.
- A trial on a copy of the real library by the maintainer before any large run; Mac checks (Apple Intelligence,
  Safari) by the maintainer.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification command passed (RED then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] Build tests passed: `python -m pytest -q`, `cd web && npx vitest run`, and `npm run build` after a change to `web/src`
- [ ] Commit message format: `{ticket-id} {task-id}: {title}`, with the `Co-Authored-By` trailer, authored by the
  maintainer's git identity

## Tasks Breakdown

Each item becomes a ticket after approval; its implementation plan is written on the ticket, not here. Items 1 to
4 come first (they pay off at once and answer the value question); 5 to 9 follow.

1. **Maintenance candidates and estimates** (R1, R5): `maintenance.py`, `maintenance.documents`,
   `caixa documents maintenance` (read-only). *Completion tests:* candidates for text and reading, filters,
   estimates from past runs and defaults, readiness, read-only.
2. **Time-boxed jobs** (R2): `max_minutes`, `max_documents`, `filter` on `documents.reprocess` and
   `documents.enrich`; `remaining`, `stopped_by`; resume. *Completion tests:* limit by documents, by minutes (fake
   clock), clean stop, resume, cancel.
3. **Advisory reading and the value report** (R3, R4, R6): `enrich` advisory mode for `named_only`; `maintenance.
   value`; the summary in the overlay and tooltip. *Completion tests:* nothing of the name changes; fields
   recorded; agreement and disagreements; the summary shown, marked as a model's.
4. **The Maintenance tab** (R7, D4): `MaintenancePage.tsx`, the API, locales (English and Chinese), the PDF page's
   Read text and Read with model, tool status, readiness, the value report, rebuilt bundle. *Completion tests:*
   vitest for the page, Playwright for run-for-N, filter, read-only.
5. **Library scan** (R8, D1): `caixa/library/store.py`, `scan.py`, `library.scan`, `library.status`, commands.
   *Completion tests:* classification and reasons, incremental rescan, sidecar owner-only.
6. **The proposal reader** (R9): date forms, `(Author)` and `[Tag]` from any name, identity and alias matching,
   with sources. *Completion tests:* a table of names and their parts (the forms from the 2026-12-04 test, and
   more), strict import unchanged.
7. **Library analysis** (R10): `library.analyze`, text, OCR into the sidecar only, evidence, optional model, quotes
   verified, confidence. *Completion tests:* proposals with evidence for the synthetic leftovers, no file touched, no
   page text in logs, local-only model.
8. **Review and rename in place** (R11, R12): the review UI, `library.rename`, `library.undo`, the file route.
   *Completion tests:* clash, changed hash, outside the folder, undo, route refusals; Playwright review and rename.
9. **Hand-off, documentation** (R13, R14, R15): **Import the ready ones**, commands for every method, the protocol
   list, `Collector.md`, README, `Development.md`, the Completion report. *Completion tests:* the end-to-end loop
   with the synthetic family: scan, analyze, accept, rename, import, what is left.

10. **Per-identity counts and honest estimates** (R17, R18, D7): `maintenance.groups`; reprocess and embed by
    identity. *Completion tests:* the groups; estimates divided by workers; a run limited to the identities chosen.
11. **Summary trials** (R19, R20, D6): `caixa/documents/trials.py`; `documents.summaries.try`, `.trials` and
    `.keep`; the provider chosen per run; advisory reading writes only the summary. *Completion tests:* a trial
    writes nothing; keep writes only the summary; a provider override; agreement per trial.
12. **Look for names in one go** (R21, R22, D8): `library.look`; the groups; property evidence. *Completion tests:*
    look = scan + analyze; the groups; a property author naming an identity; a creation date never confident.
13. **Rename and import** (R23, R24, D9): `library.handoff`; the tags wording. *Completion tests:* edits, rename,
    import, rescan; refusal without confirm.
14. **The new tab** (R16, R20): two sections; inline progress; identity tables; the trial review; the leftover
    steps; locales; the old cards removed. *Completion tests:* vitest for both sections and for read-only.
15. **Browser tests and documentation**: Playwright for the leftover loop and the improve loop; `Collector.md`,
    README, the Completion report.

## Risks and assumptions

- **Replacing archived files with OCR'd ones changes their SHA-256.** Validation and `undo.keep_file` cover it, and
  the document keeps its identity (its source hash); to be tried on a real-box copy before running at scale.
- **Scanning and hashing a very large library is slow.** Incremental, lazy hashing, time-boxed analysis, counts
  first.
- **Model proposals can be wrong.** They are proposals with evidence, reviewed, never applied unreviewed; the
  confidence is Caixa's rule, not the model's own score.
- **The file route reads outside the box.** Limited to files the sidecar lists under the scanned folder, same-origin
  only, read-only.
- **A rename in the folder is outside Caixa's undo of imports.** It has its own record and `library.undo`.
- Assumes the maintainer merges `2026-Istanbul/InterfaceUpdates` into `working` or accepts this project branching
  from it (it holds `organized_only`).

## Open questions

- Should the advisory reading also run on leftovers once they are named, or only on request? (Proposed: only on
  request.)
- Is a summary wanted in the row's tooltip on every row, or only in the overlay? (Proposed: both, tooltip short.)
- Default estimates (6 s/page, 25 s/document) are guesses until real runs exist.
