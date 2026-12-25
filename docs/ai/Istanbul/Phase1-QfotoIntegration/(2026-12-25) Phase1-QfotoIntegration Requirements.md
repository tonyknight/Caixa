---
hierarchy:
- Istanbul
- Phase1-QfotoIntegration
last_reviewed: 2026-12-25
focus: "Photos in Caixa, through qfoto: a draft, waiting for the maintainer's approval"
---

# Phase1-QfotoIntegration Requirements

**Draft of 2026-12-25, not yet approved.** No tickets and no code before the maintainer approves it.

## Overview

A box gets a folder `Photos/`, which is a qfoto library. Caixa's import screen brings photos in, the
box's index leads to the gallery and the gallery leads back. Everyone tagged in the photos is an identity
of the box, with their photos on their page and their face in place of the coloured initials.

qfoto does the photo work and Caixa calls it, as it calls Chattr.

## Goals

- Import photos from Caixa's window: a preview first, progress, cancelling, and undo.
- Bring in a qfoto library that exists already, whole.
- One person, one page, for messages, mail, documents, posts and photos.
- Faces throughout the box, with a way to choose another.
- All of it works from the folder, with nothing running, and in Caixa's window.

## Non-goals

- Accounts, or use from other devices or by other people: that belongs to qfoto.
- Editing photos or their metadata in Caixa. Recognizing faces.
- More than one photo library in a box, or joining the albums of two libraries.
- Finding the same picture in both messages and the library.
- Searching the photos' captions from Caixa's find box. The gallery searches them.
- A page for each day of the whole box (see Open questions).

## Architecture

### Decisions

**The box**

- **D1. `Photos/` is a qfoto Master Folder** (the maintainer, 2026-12-25), one in each box, made by the first
  import. Its gallery is `Photos/index.html`; its library is `Photos/.qfoto/`.
- **D2. The facts about photos are kept once,** in qfoto's database. Caixa's own holds only what is Caixa's:
  the names found in photos, the identity each belongs to, and the face chosen for an identity. So photos
  edited in another program need only a scan by qfoto, and nothing can come to disagree.
- **D3. Caixa uses only what qfoto promises:** `qfoto.commands` and the files described in "Using qfoto from
  another program". What Caixa needs beyond that is added to qfoto as a promise, with a test, and is useful
  to any program. qfoto never imports Caixa.

**Import**

- **D4. An importer named Photos** beside the others, pointed at a folder. The preview is qfoto's dry run: how
  many come in, how many are there already, how many are undated, the first and last date. Copying is the
  default; moving is a choice that says what it means.
- **D5. An existing qfoto library comes in whole** (the maintainer, 2026-12-25). Pointed at a Master Folder with
  a `.qfoto` library, and with no photos in the box yet, Caixa brings in the folder as it is: photos, albums,
  smart albums, thumbnails, faces and maps. Each file is checked against its original; nothing is indexed
  again. Copy is the default. With move, an original goes only once its copy is checked, or, on the same
  disk, the folder is renamed. A library in use by another qfoto is refused with the reason.
  When the box has photos already, the library is taken in as a folder of photos, and the preview says that
  its albums do not come with it.
- **D6. Undo.** qfoto's database, settings, albums and people file join what Caixa keeps before an import. An
  undone import takes its photos, thumbnails and faces out again, and the identities it made. An import that
  moved cannot be undone, as with PDFs, and says so before it begins.
- **D7. Long jobs use Caixa's Workers setting,** every core but one unless changed. Street maps are fetched
  after an import as the library's own setting says.
- **D8. Maintenance.** Settings gets **Scan the photos** (after changes made in another program), **Rebuild the
  photo database** and **Update the maps**, as Caixa jobs with progress and cancelling.

**People**

- **D9. Names in photos are found names,** of a source of their own. One that is the same as an identity's name
  or one of its other names is matched by itself, the owner included. **Any other becomes an identity by
  itself** (the maintainer, 2026-12-25).
- **D10. Decisions last.** A new identity whose name is close to another's (`Ana`, `Ana Silva`) is listed in
  Names to match with a one-click merge. A merge, a rename, or an identity deleted or set aside holds at the
  next import: nobody comes back who was taken out.
- **D11. A new identity's category comes from its nested tag** when a level of it is exactly the name of one of
  the box's categories, so `People|Family|Ana Silva` starts in Family. Otherwise it is unsorted, as today.
  A category the owner chose is never changed. *(Proposed.)*
- **D12. Caixa writes qfoto's people file** after every import and every change to people: one name for each
  identity, its other names, the link to its page, and the way back to the box.

**Pages**

- **D13. The left bar and the dashboard.** An entry **Photos** in the index's left bar leads to the gallery. The
  dashboard's sources gain a photo card: how many, which years, how many people.
- **D14. A photo section on an identity's page:** their latest photos as thumbnails, and a link to all of them in
  the gallery. Each opens by its lasting link. The pictures are qfoto's own thumbnails; none is copied.
- **D15. Photos in their calendar,** one entry for each day ("12 photos"), not one for each photo. It leads to
  that person's photos of that day in the gallery.
- **D16. Faces.** Wherever initials are shown for a person, their face is shown if there is one: the tiles, the
  left bar, their page, lists. By itself it is their largest face. With Caixa running, **Choose another**
  on their page shows their faces to pick from, or initials instead. The choice is kept by the photo's
  lasting mark, so it survives scans and rebuilds. A person without a nested tag has no face picture (D25 of
  qfoto) and keeps the initials.
- **D17. A box with photos and nothing else is a whole box.** Today the full index and people's pages are drawn
  only when there are messages. They are drawn for photos too.

**Served by Caixa**

- **D18. Caixa's server serves the gallery** at the same address as the box. The pages under `Photos/` get a
  policy of their own, which lets in qfoto's own scripts and data from `Photos/.qfoto/` and nothing else. The
  policy of the box's other pages does not change.
- **D19. Albums and smart albums can be made and changed there too.** qfoto's own code makes the change, through a
  call it will promise; Caixa passes the request on, with its own checks of who asks. When Caixa is
  read-only, so is the gallery.

### Data model

One migration of Caixa's database:

- `found_names.source` gains `photo_person` (`photo_tag` stays what it is: tags on Facebook posts).
- `faces`: `person_id`, the photo's 16-character mark and the name it has in the photo, or that initials are
  wanted; when it was chosen.

qfoto's schema does not change.

### Key flows

- **Import:** Import ▸ Photos ▸ a folder → preview → run: qfoto takes in → maps → names → identities → people file
  → pages.
- **Bring in a library:** the same screen; Caixa recognizes it and the preview says so → copy and check → scan
  → names and the rest as above.
- **Browse:** index ▸ Photos ▸ the gallery ▸ a person ▸ their page in the box ▸ a photo ▸ the gallery ▸ back to the box.

## Requirements

- **R1. The first photo import** makes `Photos/`, and the box's `README.md` says what it is.
- **R2. Import again** adds only what is new. An interrupted or cancelled import goes on where it stopped.
- **R3. Nothing is lost.** An original is removed only when moving was chosen, and only once its copy is checked.
- **R4. An existing library** arrives with its albums, smart albums, thumbnails, faces and maps, and no photo is
  read again beyond checking the copy.
- **R5. Undo** leaves the box as it was, `Photos/` included.
- **R6. One person, one page.** Merging, renaming, categorizing and deleting work as for any identity, and the
  gallery follows.
- **R7. Every link works** from the folder and served, both ways.
- **R8. Quick.** At 50,000 photos and 500 people, drawing what photos add to the pages takes seconds, not minutes, and
  the index opens as quickly as without faces (pictures load as they come into view).
- **R9. Look and access.** Nord, light and dark, by keyboard alone, with names read aloud for faces.
- **R10. Read-only** shows everything and changes nothing.
- **R11. qfoto alone stays as it is:** all that is added to it works without Caixa, and is documented.
- **R12. Installing Caixa installs qfoto.** exiftool, optional for Caixa so far, is needed for photos: the
  import says how to get it when it is missing, before anything begins.
- **R13. Documentation:** Caixa's README, `Development.md`, qfoto's guide for other programs, a testing guide for the
  maintainer, the completion report.

## Acceptance criteria

- The maintainer's own library of 54,028 photos comes into a box whole, and its gallery opens from the box.
- A person of the messages who is tagged in photos has one page, with both, and their face.
- A new folder of photos is imported and undone, and the box is as it was.
- A box with only photos has the full index, tiles with faces, and people's pages.
- From the folder with nothing running: index → gallery → person → photo → back, without a broken link.

## Testing requirements

- **For a ticket:** its own tests and those of the files it changes, run once when it is done:
  `PYTHONUNBUFFERED=1 python -m pytest -q <files>`; `pnpm --dir web exec vitest run <files>` when the window or a
  page changes; `python -m mypy --python-version 3.12 caixa` (no new errors); in `tools/qfoto`,
  `python -m pytest -q tests && python -m mypy` when qfoto changes.
- **New tests:** `tests/test_photos_*.py` and `web/tests/e2e-photos.test.ts`.
- **Project verify command**, once, at the end:
  `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`.
  Four older tests about scans and PDFs fail in the development container without this project too.
- **Fixtures:** the synthetic family only.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests pass; mypy shows no new errors
- [ ] For a ticket that changes a screen, its screenshots were looked at
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] The author and committer are the maintainer; AI assistance is credited with a `Co-Authored-By` trailer
- [ ] No personal data, real photos, secrets or generated databases staged
- Commit message: `{ticket-id} {task-id}: {title}`

## Tasks Breakdown

**Stage 1. The way in** — at its end: import photos in Caixa, open the gallery from the index, come back.

1. **qfoto comes with Caixa:** installed with it, exiftool checked for, `Photos/` in the box and its README (D1, R12).
2. **The Photos importer:** preview, copy or move, progress, cancelling, workers, maps (D4, D7, R1 to R3).
3. **Undo of a photo import** (D6, R5).
4. **Bringing in an existing library whole** (D5, R4).
5. **The gallery in Caixa's window:** its policy, albums and smart albums, read-only (D18, D19).
6. **The left bar, the dashboard card and the way back** (D13).
7. **Scan, rebuild and maps in Settings** (D8).

**Stage 2. People** — at its end: a person's page shows their photos.

8. **Names in photos become identities:** the migration, matching, new identities, categories, the people file (D9 to D12).
9. **The photo section and the calendar** on identity pages (D14, D15).
10. **A box with only photos** (D17).

**Stage 3. Faces** — at its end: the box shows faces.

11. **Faces in place of initials** in tiles, the left bar, pages and lists (D16).
12. **Choose another face** (D16).

**Stage 4. To the end**

13. **Every mode, end to end,** and at 50,000 photos (R7 to R10).
14. **Documentation, testing guide and completion report** (R13).

## Risks and assumptions

- **Many new identities at once.** A library with hundreds of names brings hundreds of tiles. Categories from the tags
  (D11) and the list of close names (D10) keep that in hand.
- **Drawing people's pages without messages** (D17) has not been done before in Chattr, which draws them. How
  much it takes is found out in ticket 10.
- **Room.** Copying needs room for a second copy of the photos. The preview says how much.
- This branch starts from qfoto's, which is merged into `working` first.

## Open questions

- **Categories from the nested tags (D11):** proposed as above.
- **A day of the whole box.** Stage 4 of the plan of 2026-12-24 had a day with its photos, messages and posts together.
  With D15 a day on a person's page already has them together. Proposed: a day of the whole box is a new kind
  of page, and a project of its own.
