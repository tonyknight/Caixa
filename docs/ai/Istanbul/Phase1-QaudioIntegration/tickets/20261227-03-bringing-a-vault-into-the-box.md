---
id: 20261227-03-bringing-a-vault-into-the-box
title: Bringing a vault into the box
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-02-qaudio-brings-a-vault-to-another-place-whole
subtasks: []
plan_status: done
---
## Description

The importer Audio brings a qaudio vault into the box, by its name and its type.

## Acceptance criteria

- [x] Pointed at a vault, the import screen says its name and its type before anything else, and the name can be changed
- [x] The preview says how many artists, albums, songs and playlists there are, the first and last year, and the room it takes in GB; without enough room it still says first what it found
- [x] The vault is in `Audio/<name>/` with everything a person did in it, and the player is at `Audio/index.html`
- [x] A name that is taken is refused with a plain reason; a vault the box has already gets only its new songs
- [x] A folder with several vaults in it brings all of them, each by its name and type
- [x] Stopped or cancelled, the same import goes on from there

## Context

Of the Requirements: D2, D6 to D10, D14, R2 to R5.

## Implementation plan

Status: done
Current task: 

### T01: The importer

- [x] T01
- **Files:** `caixa/collectors/audio.py`, `caixa/collectors/registry.py`, `pyproject.toml`, `caixa/service.py`, `tests/test_audio_import.py`
- **Verify:** `python -m pytest -q tests/test_audio_import.py`
- [x] done
### T02: The screen

- [x] T02
- **Files:** `caixa/service.py`, `web/src/client/pages/ImportPage.tsx`, `web/src/client/pages/AudioStep.tsx`, `api.ts`, `locales.ts`, `web/tests/import-page.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/import-page.test.tsx`
- [x] done
## Completion report

- **Outcome:** Pointed at a qaudio vault, the import says its name and type, what is in it and its years before it asks anything, then takes it in whole as `Audio/<name>/`, with the player above the vaults. A name that is taken is refused; the very vault again brings only its new songs; a folder with several vaults brings all of them; stopped, it goes on. Without enough room it still says first what it found, and whether a move would need none. An importer can now ask by what a source is (`import.ask`), and a preview can speak in sentences.
- **Files:** caixa/collectors/audio.py, base.py, registry.py, caixa/audio/names.py, caixa/service.py, caixa/cli.py, pyproject.toml, web/src/client (ImportPage, OptionsForm, Progress, options-form, api, locales), caixa/data/web, README.md, tests/test_audio_import.py, tests/test_collector_contract.py, tests/conftest.py, web/tests/import-page.test.tsx, options-form.test.ts, fake-api.ts
- **Errors:** None left. While building: an answer to the question before was overwritten by the new default, as the page updates later than it seems; the test for it failed first.
- **Verify:** tests/test_audio_import.py (11) and the tests of the importers, the service and the command line passed; the import page and options form tests passed; no new type errors. Looked at in a browser: a vault of 4,000 songs came in through the window.

## Review

2026-12-27: clean. The import page has no code about audio but its words: what is asked comes from the importer.

## Notes

Append-only running log. Each entry dated.
