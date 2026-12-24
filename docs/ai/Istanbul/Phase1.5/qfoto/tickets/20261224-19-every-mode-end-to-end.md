---
id: 20261224-19-every-mode-end-to-end
title: Every mode, end to end
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-11-scan-and-rebuild
- 20261224-14-the-metadata-panel-and-the-detail-view
- 20261224-15-smart-albums-and-albums
- 20261224-16-the-map
- 20261224-17-serving-and-making-albums
- 20261224-18-what-caixa-will-use
subtasks: []
---
## Description

From a folder of made-up photos to the finished gallery, in every way it can be opened, and the speed
targets once more.

## Acceptance criteria

- [ ] Import, scan and the whole gallery, from the folder and served, in light and dark, with no error and no request to anywhere else.
- [ ] Everything can be done by keyboard, with the focus always visible, and named for a screen reader.
- [ ] It fits a small laptop's width.
- [ ] Without scripts, `index.html` says what the folder is, how it is arranged and where the database is.
- [ ] All speed targets are met at 200,000 photos.
- [ ] Each acceptance criterion in the Requirements is matched to a passing test, listed here.

## Context

R15, and all acceptance criteria.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

The gallery as every reader meets it: from the folder and served, light and dark, on a small laptop, and
by keyboard and screen reader alone; then the whole list of acceptance criteria, each with its test.

### T01: For the keyboard and the screen reader

Files: `tests/browser/access.test.mjs`, `src/qfoto/gallery/*.js`, `gallery.css`

In every view, light and dark: each control has a name and a role, text stands out enough (4.5 to 1, or
3 to 1 when large; controls and the focus 3 to 1), the focus is always seen, and Tab goes through the
page in its order without being caught. The whole of a visit is done with the keys alone. An outside
checker (axe-core, not added to the repository) is run over the same views once.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [x] done

### T02: Every mode, end to end

Files: `tests/browser/modes.test.mjs`

From a folder of made-up photos, with the `qfoto` command: import, open, scan, open again. One walk
through all the gallery does, from the folder, served and served read-only, each in light and dark and at
the width of a small laptop and of a large screen: no error, no request to anywhere else, nothing cut off
at the side. With the network off, and with no scripts.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [x] done

### T03: Speed once more, and every acceptance criterion

Files: this ticket

The speed targets at 200,000 photos, now that everything is there. Each acceptance criterion of the
Requirements with the test that shows it, in the notes below; what has none gets one.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
