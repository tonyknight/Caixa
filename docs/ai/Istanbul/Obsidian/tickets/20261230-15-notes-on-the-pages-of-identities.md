---
id: 20261230-15-notes-on-the-pages-of-identities
title: Notes on the pages of identities
type: feature
priority: medium
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on:
- 20261230-06-import-from-a-folder
subtasks: []
plan_status: done
---
## Description

**Identities** (R11; D33, D34).

The numbers are those of the Requirements.

## Acceptance criteria

- [x] A link counts for an identity when the name of the note it leads to is exactly the identity's name or one of its other names, capitals and accents aside: in the text and in the properties, whether that note was written or not
- [x] Telephone numbers, addresses and user names never count, and a name that two identities share counts for neither
- [x] Names to match, the list of identities, and what an import made by itself are the same before and after an import of notes
- [x] An identity's page lists the notes about them under Obsidian, the note with their own name first and then the newest, and their tile counts them; an identity that only notes speak of has a page too
- [x] The reader leads from the note with an identity's name to their page, and so does a link to a note of that name that was never written
- [x] When an identity is made, renamed, merged or removed, both follow with the other pages, and no note is read for it
- [x] After an import that changes nothing about an identity only the first page is drawn; changes to people that waited are drawn, and not lost
- [x] The preview says which identities are linked to

## Implementation plan

Status: done
Current task: 

The links are in the database with the name of the note each leads to (`note_links.name`). `caixa/obsidian/people.py` compares these with the identities, keeps what it finds in `item_people` (`mentioned`; `named` for the note with their own name), gives the pages of identities their list, and writes the small data file from which the reader leads back.

### T01: Whose a link is

Files: `caixa/obsidian/people.py` (new), `caixa/obsidian/store.py`, `caixa/obsidian/importing.py`, `caixa/identities/names.py`, `caixa/identities/cleanup.py`, `tests/test_obsidian_people.py` (new)

`link` brings `item_people` up to date from the database alone. A link from a note never keeps an identity that an import made by itself.

Verify: `python -m pytest -q tests/test_obsidian_people.py`

- [x] done

### T02: The pages of identities, and when they are drawn

Files: `caixa/documents/people.py`, `caixa/collectors/chattr.py`, `caixa/collectors/base.py`, `caixa/collectors/obsidian.py`, `caixa/service.py`

`on_pages` gives the notes as a group of links. An import whose notes about someone are others than before leaves a change waiting, and the service draws it.

Verify: `python -m pytest -q tests/test_obsidian_people.py tests/test_video_people.py tests/test_photos_in_the_box.py`

- [x] done

### T03: From the reader to the page, and the preview

Files: `caixa/obsidian/people.py`, `caixa/obsidian/reader.py`, `caixa/obsidian/page/*.js`, `reader.css`, `caixa/collectors/obsidian.py`, `web/tests/e2e-obsidian-people.test.ts` (new)

A data file `people.js` with the names that are somebody's and the address of their page; a line on their note, and a way for links to notes that were never written.

Verify: `pnpm --dir web exec vitest run tests/e2e-obsidian-people.test.ts`

- [x] done

## Completion report

- **Outcome:** The notes that link to an identity are on that identity's page, under *Obsidian*, each at its day, with a way at the top of the page to the note that has their name. That note leads back to the page, and so does a link to a note of that name that was never written. Whose a link is comes from the links the database keeps, so a change to an identity reads no note: 0.07 s for the links of 10,000 notes. Nothing is asked and nobody is made of a note. The preview says which identities the notes are about.

Two things beyond the letter of the Requirements: whoever is renamed or merged keeps the name that notes link to as one of their other names (what is written in the notes does not change with it), and a link from a note does not keep an identity that an import made by itself.
- **Files:** `caixa/obsidian/people.py` (new), `store.py`, `links.py`, `reader.py`, `importing.py`, `pages.py`, `page/note.js`, `page/page.js`, `page/vault.js`, `page/reader.css`; `caixa/collectors/base.py`, `chattr.py`, `obsidian.py`; `caixa/documents/people.py`; `caixa/identities/names.py`, `cleanup.py`; `caixa/master.py`; `caixa/service.py`; Chattr's `pages.py`, `templates/page.html`; `tests/test_obsidian_people.py` (new), `web/tests/e2e-obsidian-people.test.ts` (new), `tests/fixtures/note_box.py`, `tests/test_obsidian_earlier.py`, `tests/test_obsidian_reader.py`
- **Errors:** The first version needed the packages that read notes for every import of the module (found by the test that runs without them); it dated notes twice on the page; and after a merge the notes of the one who was merged were nobody's.
- **Verify:** Identities and notes 13 passed; notes' import, undo, reader, earlier versions, reset, protocol 120 passed; first page and videos 24, reader, store, update 56; identities, merging, joining, documents, social, photos 104; Chattr's pages 112; in a browser 3 passed, and the reader's 15; mypy 41 as before; black clean. With 10,000 notes and 500 identities: links matched 0.07 s, pages' lists 0.01, ways back 0.08.

### Review

2026-12-30: Clean. Screenshots of the page, the note and a link to a note never written were looked at.

## Notes

Append-only running log. Each entry dated.
