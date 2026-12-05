---
hierarchy:
- Istanbul
- PDF-Maintenance
last_reviewed: 2026-12-05
worktree: false
origin_branch: working
focus: "OCR and local-model reading done later, on request, outside the import; and a library workbench to name the PDFs an organized import leaves behind"
---

# PDF-Maintenance

## Background

PDFs reached Caixa first by an import that did everything at once: file by what the name and properties said,
OCR the scans, read each document with a local model, reconcile, name and file. Testing on a real library
(2026-12-02 to 2026-12-05) showed that did too much for too little: guessed authors made wrong identities, the
model's tags were noise, its summary was shown nowhere, and OCR and the model made every import slow.

What worked was the opposite: **PDFs the owner has already named** `(YYYY) or (YYYY-MM-DD) … (Author) … [Tags]`.
The organized import (`organized_only`, InterfaceUpdates D30a) files them by their names alone, with no OCR and no
model, and deletes each original once it is filed. A library therefore shrinks to the PDFs that are *not* named
correctly.

Two questions follow, and this project answers them:

1. **OCR and the local model are still wanted** (search by content, summaries, Phase 2's personal model) **but not
   in the way of an import.** They should run later, on request, in time-boxed batches, with the owner able to see
   what is waiting, what it would cost, and what each gave.
2. **The leftovers need names.** Caixa should help name them in their folder, as proposals a person reviews, and
   then the organized import takes them.

The earlier PDF projects are `Phase 1.5 - PDF` (the import, OCR, validation, the model, reconciliation, search,
Ask) and `InterfaceUpdates` (identities, the PDF page, bulk correction, Ungroup, the organized-only import, Remove
the PDFs). This project builds on their code; it does not replace it.

## Goals

- Show, for the documents in a box, what OCR and a model could still add (candidates, pages, an estimated time) and
  run either on request, time-boxed and resumable.
- Keep OCR's result a searchable PDF that replaces the archived file, validated and undoable (as `documents
  reprocess` does).
- Read organized documents with the model as an **advisory** only: a summary, a type, a category; never the date,
  the author, the identity, the tags or the filing, which are the name's.
- Measure what the model is worth: how often it agrees with a name, so the owner can decide whether to run it.
- Show Phase 2 readiness: how many documents have text, summaries and embeddings.
- Give the owner a **library workbench**: scan a folder, see which PDFs qualify for the organized import and why the
  others do not, have Caixa propose names for the others from their text and clues, review and rename them in the
  folder, and then import.
- Everything the window does is also a `caixa` command.

## Non-goals

- No change to the organized import's rules (D30a): only `(YYYY)` or `(YYYY-MM-DD)` first and an author in
  brackets, no OCR, no model, originals deleted once filed.
- No model tags, no model-made identities, no applying the model's date or author to a named document.
- No renaming without review, and no deleting files other than the organized import's originals.
- Not embeddings of leftovers, financial extraction or other formats (each its own collector).
- The personal model, search index and Ask of Stage 2 themselves; this project prepares their data.

## Target users

The owner of a box with thousands of PDFs, some named well, many not; comfortable naming files and running a
background job overnight, not comfortable with a model changing their records.

## User stories

- As the owner, I want to see how many of my documents are scans, how long reading them would take, and run an
  hour of it tonight, so that my scans can be found by their words without waiting on an import.
- As the owner, I want a model to summarise my organized documents without ever touching their names, tags or
  identities, and to be told how often it agrees with my names, so that I can decide whether it is worth running.
- As the owner, I want to point Caixa at the folder of PDFs the organized import left behind, see why each was left,
  have names proposed with the evidence for each, accept or edit them, and import the result, so that the library
  empties.
- As the owner, I want to undo a rename in the folder, so that a wrong proposal costs nothing.

## Constraints

- Local first: documents are only read by a model on this computer (`caixa.documents.enrich.provider`).
- Page text is never written to logs; working data is readable only by its owner.
- Long jobs use as many workers as the Workers setting, with serial writes on one thread (AGENTS.md, Long jobs).
- No real personal data in tests: the synthetic fixture family only.
- Tests that pin an earlier decision change only with the maintainer's agreement (D18).

## Success criteria

- A box's maintenance page lists its OCR and reading candidates with counts and estimates, and a run "for N minutes"
  stops cleanly and resumes.
- Running the advisory reading over organized documents changes no name, tag, date, author, identity or file, and
  reports its agreement with the names.
- A folder can be scanned, proposals reviewed, files renamed (and renamed back), and the ready ones imported, in the
  window and from the command line, with the synthetic family.
- The maintainer's trial on a copy of the real library works at scale.
