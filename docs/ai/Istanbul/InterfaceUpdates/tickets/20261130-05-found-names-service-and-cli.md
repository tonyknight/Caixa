---
id: 20261130-05-found-names-service-and-cli
title: 'Found names: service and CLI'
type: feature
priority: high
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Found names listed with best matches; match, new, tag, undo in the service
  and CLI
parent:
depends_on:
- 20261130-03-authors-as-identities
- 20261130-04-tags-in-file-names-linked-to-identities
subtasks: []
plan_status: done
---
## Description

The service methods and CLI for found names: list them with their best match and why; match,
make a new identity, keep as a tag, undo; and apply the decisions at the next import.

## Acceptance criteria

- [x] `identities.names` lists pending found names by source, with item counts, the best match and its reason (same normalized name, an alias, a company suffix removed, names that occur together).
- [x] `identities.match`, `identities.new` (with a kind), `identities.tag` and `identities.undo` work and link or unlink the items at once.
- [x] `caixa identities names|match|new|tag` do the same from the command line.
- [x] A decision is remembered: the next import applies it, and a name kept as a tag is not offered again.

## Context

Requirements: R10, D9. `caixa/service.py`, `caixa/cli.py`, new `caixa/identities/`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design (`caixa/identities/names.py`, new):**

- **`list_names(master, source=None, status="pending")`** returns each found name: id, name,
  source, status, item count, the identity it is matched to, and its **best match** with a
  reason. The best match is the first that applies:
  1. the same name, or one of an identity's names (aliases), with case, spacing and accents
     aside: "the same name";
  2. the same once a company suffix is taken off either side (SA, S.A., Lda, Ltd, Ltda, Inc,
     LLC, N.A., GmbH, plc, Co, Corp): "the same name without “SA”";
  3. every word of one is in the other (`Banco Atl` / `Banco Atlântico`, `Ana` / `Ana Costa`):
     "close to it";
  4. the identity linked most often to the same items: "with it on N items".

  Ordered by item count, most first. The owner is never a best match for a tag.
- **Decisions** return the files moved:
  - `decide_match(box, master, found_id, person_id)`: an author goes through `authors.match`
    (refiling); a tag becomes `matched`, with the name as an alias of the identity;
  - `decide_new(box, master, found_id, kind)`: an identity is made with the found name and
    kind, then matched;
  - `decide_tag(master, found_id)`: the name is kept as a tag (`tag`); it is not offered again,
    and an author keeps no identity;
  - `decide_undo(master, found_id)`: back to `pending`, unlinking an author from the identity
    (its files stay where the match put them; the import's undo puts them back).
- **Service** (`caixa/service.py`): `identities.names` (read), `identities.match`,
  `identities.new`, `identities.tag` and `identities.undo` (writes). After a decision the
  document pages are drawn, or wait for **Update the pages** in the window (`batch_pages`), as
  corrections do. Moves are noted for undo.
- **CLI** (`caixa/cli.py`):
  - `caixa identities names [--source author|filename_tag] [--all]`;
  - `caixa identities match FOUND PERSON` (PERSON is an id or a name);
  - `caixa identities new FOUND [--kind person|business|organization]`;
  - `caixa identities tag FOUND`;
  - `caixa identities undo FOUND`.

### T01: Found names, their best matches and the decisions

- Files: new `caixa/identities/names.py`; new `tests/test_identities_names.py`.
- RED: there is no `list_names` and no decisions.
- GREEN: as designed, on the organized fixtures read by the stand-in model:
  - with an identity `João Pedro Costa`, the pending `João Costa` is offered it ("close to it");
  - a tag `Banco Atlântico SA` is offered `Banco Atlântico` ("without “SA”");
  - deciding new, tag and undo change the status, and a draw after `tag` does not make it
    pending again.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_names.py
  tests/test_identities_authors.py tests/test_identities_tags.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: The service methods and the CLI

- Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_identities_names.py`.
- RED: `identities.names` is an unknown method; `caixa identities` is not a command.
- GREEN: the methods and commands. Through the service, matching `João Costa` moves the letter
  and links it after the draw. The CLI lists names with their best match and decides by id, and
  `match` takes a person by name.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_names.py
  tests/test_cli_commands.py tests/test_worker_protocol.py`, then mypy.
- [x] done
## Completion report

- **Outcome:**
  - **`identities.names.list_names`** gives each found name with its item count, the identity it
    is matched to, and, while pending, its best match with a reason: the same name, the same
    without a company suffix, close to it (every word begins a word of the other), or the
    identity linked to the same items. The owner is never offered for a tag.
  - **Decisions:** `decide_match` (an author refiled through `authors.match`; a tag becomes an
    alias of the identity), `decide_new` (with its kind), `decide_tag` (not offered again), and
    `decide_undo`.
  - **Service:** `identities.names`, `.match`, `.new`, `.tag`, `.undo`. The document pages are
    drawn after a decision, or wait for **Update the pages** in the window. Moves are noted for
    undo.
  - **CLI:** `caixa identities names [--source …] [--all]`, `match FOUND PERSON` (a number or a
    name), `new FOUND [--kind …]`, `tag FOUND`, `undo FOUND`.
  - **Remembered:** a name kept as a tag is skipped by `sync_authors` and `sync_tags`, and a
    matched name is an alias, so the next import applies the decision by itself.
- **Files:** new `caixa/identities/names.py`; `caixa/service.py`, `caixa/cli.py`; new
  `tests/test_identities_names.py` (9 tests); `tests/test_worker_protocol.py` (the new methods
  in its lists).
- **Errors:**
  - Two decisions return nothing, so the decision callable's type is
    `Optional[list]`. mypy caught it before the commit.
  - The protocol test lists every method and every write. The five new methods were added to
    it.
- **Undo, as built:** undoing an author's match unlinks the author and removes the alias. The
  files stay where the match put them. An author renamed to an identity's name is linked again at
  the next draw, because its name now is the identity's. To keep it apart, keep it as a tag.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_names.py
  tests/test_identities_authors.py tests/test_identities_tags.py tests/test_cli_commands.py
  tests/test_worker_protocol.py`: all passed (18, 67, 40 across the runs). mypy: 8 errors, the
  baseline.
- **Review:** clean.

## Notes

Append-only running log. Each entry dated.
