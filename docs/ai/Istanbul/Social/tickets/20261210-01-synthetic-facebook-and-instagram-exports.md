---
id: 20261210-01-synthetic-facebook-and-instagram-exports
title: "Synthetic Facebook and Instagram exports"
type: chore
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

The synthetic Facebook and Instagram exports every other ticket tests against (R1). A fixture
builder makes both exports for the fixture family, as a folder and as a zip, shaped as the
maintainer's guide describes, plus a "newer export" variant for import-again tests.

## Acceptance criteria

- [ ] `tests/fixtures/social_family.py` builds a Facebook export and an Instagram export (folder and zip) and a newer Facebook export (two more posts, one caption edited); a pytest fixture exposes them.
- [ ] Everything R1 lists is present: albums (one named with an apostrophe and accents), one- and several-picture posts, pictures in no album, a picture in an album and in no post, HEIC, PNG, WebP, AVIF, GIF, GPS, a `taken_timestamp` that differs from its post, a video, check-ins with and without a picture, a shared memory, a status, a link-share, a reshare, a post on someone else's profile, comments, likes, upload IPs, double-encoded text, a cross-post, Instagram posts in both schemas, stories, archived posts, profile photos, friends, removed friends, followers, following, tagged people (some matching fixture identities), message threads.
- [ ] The builder states what it built (expected counts of kept and left-out posts, pictures, albums), so tests compare with it rather than with numbers copied into them.
- [ ] Pictures are real, small, valid images (HEIC only when pillow-heif is present; otherwise that case is skipped with the reason).
- [ ] No real data, names, addresses or IPs; `tests/fixtures/README.md` describes the social family.

## Context

R1. Builders beside: `tests/fixtures/pdf_family.py`, `tools/chattr/tests/fixtures/` (the family, Messenger builder), `tests/conftest.py`. The maintainer's guide (uploaded 2026-12-10) for the shapes.

## Subtasks

See the implementation plan.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
