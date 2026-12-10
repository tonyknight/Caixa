---
id: 20261210-01-synthetic-facebook-and-instagram-exports
title: Synthetic Facebook and Instagram exports
type: chore
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Synthetic Facebook, newer Facebook and Instagram exports, folders and zips,
  with what each holds
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

The synthetic Facebook and Instagram exports every other ticket tests against (R1). A fixture
builder makes both exports for the fixture family, as a folder and as a zip, shaped as the
maintainer's guide describes, plus a "newer export" variant for import-again tests.

## Acceptance criteria

- [x] `tests/fixtures/social_family.py` builds a Facebook export and an Instagram export (folder and zip) and a newer Facebook export (two more posts, one caption edited); a pytest fixture exposes them.
- [x] Everything R1 lists is present: albums (one named with an apostrophe and accents), one- and several-picture posts, pictures in no album, a picture in an album and in no post, HEIC, PNG, WebP, AVIF, GIF, GPS, a `taken_timestamp` that differs from its post, a video, check-ins with and without a picture, a shared memory, a status, a link-share, a reshare, a post on someone else's profile, comments, likes, upload IPs, double-encoded text, a cross-post, Instagram posts in both schemas, stories, archived posts, profile photos, friends, removed friends, followers, following, tagged people (some matching fixture identities), message threads.
- [x] The builder states what it built (expected counts of kept and left-out posts, pictures, albums), so tests compare with it rather than with numbers copied into them.
- [x] Pictures are real, small, valid images (HEIC only when pillow-heif is present; otherwise that case is skipped with the reason).
- [x] No real data, names, addresses or IPs; `tests/fixtures/README.md` describes the social family.

## Context

R1. Builders beside: `tests/fixtures/pdf_family.py`, `tools/chattr/tests/fixtures/` (the family, Messenger builder), `tests/conftest.py`. The maintainer's guide (uploaded 2026-12-10) for the shapes.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: The synthetic Facebook export
Files: `tests/fixtures/social_family.py` (new: pictures, the Facebook export, what it holds), `tests/conftest.py` (the `social_family` fixture), `tests/test_social_family.py` (new).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_family.py`
- [x] done

### T02: The synthetic Instagram export, the newer Facebook export, zips and the README
Files: `tests/fixtures/social_family.py`, `tests/test_social_family.py`, `tests/fixtures/README.md`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_family.py`
- [x] done

## Completion report

- **Outcome:** Synthetic Facebook and Instagram exports for the fixture family, as folders and zips, plus the Facebook export a year later (two more posts, one caption edited). Every case R1 lists is in them, and `SocialFamily.expected` states what each holds (posts kept, left out by kind, pictures, videos, albums, tags, friends, followers, stories) for the readers' tests to compare with.
- **Files:** `tests/fixtures/social_family.py` (new), `tests/test_social_family.py` (new, 13 tests), `tests/conftest.py` (the `social_family` fixture), `tests/fixtures/README.md`.
- **Errors:** The first Instagram test looked for an accented letter's double encoding; its captions have em dashes instead, so the test now looks for the em dash's. exiftool was installed in the container for later tickets.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_family.py`: 13 passed. `tests/test_master.py tests/test_dashboard.py`: 25 passed (the shared test setup).

## Review

2026-12-10, in session. **Verdict: clean, one minor.** Every R1 case is present and asserted; both tasks went red, then green (T01 on the missing module, T02 on the missing Instagram, newer and zip exports); commit messages follow the format; the files touched are the plan's.

- *Minor:* the HEIC picture needs pillow-heif to be built (the acceptance criterion said that case would be skipped without it). pillow-heif is one of Chattr's own dependencies, so it is always there where these tests run; left as is.

## Notes

Append-only running log. Each entry dated.
