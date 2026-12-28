---
id: 20261228-01-audio-across-the-years-in-one-card
title: Audio across the years, in one card
type: feature
priority: medium
status: done
created: 2026-12-28
updated: 2026-12-28
closed: 2026-12-28
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Asked for by the maintainer on 2026-12-28: audio has years, so it belongs in *Across the years*; the card of a vault looks odd without a graph; and more audio will come, so all of it is to be one card, *Audio*, and not one for each vault such as *Music*. This changes D16.

## Acceptance criteria

- [x] *Across the years* has audio as one source, with a colour that can be told from the others
- [x] The dashboard has one card, *Audio*, with a graph of its years, for all vaults of whatever type
- [x] The card leads to the player: to the vault when there is one, to all of them when there are several
- [x] A song or an episode without a date is counted, and is in no year

## Context

D16 of the Requirements, 20261227-07. `caixa/audio/pages.py` (`sources`), `qaudio.commands.about`, Chattr's dashboard (`pages.py` `_overview`, `index.html`). The day of a recording is the one qaudio files it by (`cx_date`).

## Implementation plan

Status: done
Current task: 

### T01: One source for all vaults, with its months

- [x] T01
- **Files:** `tools/qaudio/src/qaudio/commands.py`, `caixa/audio/pages.py`, `tools/chattr/src/chattr/templates/index.html`, `tools/qaudio/tests/test_commands.py`, `tests/test_audio_pages.py`, `tests/test_audio_only.py`, `tests/test_audio_many.py`, documentation
- **Verify:** `python -m pytest -q tests/test_audio_pages.py tests/test_audio_only.py tests/test_audio_many.py tests/test_dashboard.py`; in `tools/qaudio`, `python -m pytest -q tests/test_commands.py`
- [x] done

## Completion report

- **Outcome:** The dashboard has one card, Audio, for all vaults, with a graph of its years, and Across the years has audio as one source in a red of its own (Nord 11; the colour before could not be told from that of Facebook). The card leads to the vault, or to all of them when there are several. The years of the whole box now begin with its oldest song.
- **Files:** `qaudio.commands.About.months`, `caixa/audio/pages.py` (`sources`), Chattr's `index.html`, their tests, Collector.md, the guide for other programs, D2 and D16 of the Requirements, the testing guide.
- **Errors:** None.
- **Verify:** `test_audio_*.py`, the dashboard, social, photo and people tests (96), Chattr's page tests (248), qaudio's `test_commands.py` and `test_documents.py` (28) and `e2e-audio.test.ts` (10) passed; 100,000 songs in five vaults: the first drawing takes 4.0 s; mypy as before; looked at by day and by night, with one vault and with two.

## Review

2026-12-28: clean.

## Notes

Append-only running log. Each entry dated.
