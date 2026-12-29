---
hierarchy:
- Istanbul
- Phase1-QfotoIntegration
last_reviewed: 2026-12-29
status: complete
origin_branch: working
execute_branch: 2026-Istanbul/Phase1-QfotoIntegration
---

# Phase1-QfotoIntegration Completion

Focus: Photos in Caixa: import them through qfoto into the box, lead from the box to the gallery and back, match the people in them to identities, and give identities their photos and their face

Verify command (Requirements *Testing requirements*): `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`

Its run on 2026-12-25, in the development container:

| | Passed | Failed |
| --- | --- | --- |
| Caixa and Chattr, Python | 3,478 (75 skipped) | 8: four from this project, since put right, and four that fail without it too |
| The window and the pages, in Chromium | 439 | 0 |
| qfoto, Python | 637 | 0 |
| qfoto's gallery, in Node and Chromium | 124 | 0 |
| Types | none new | 41 older errors in 16 files |

The four that fail without this project: `test_library_analyze` (a scan read by OCR), two of `test_perf_pdf_ai` (OCR is
not installed in the container) and `test_pdf_family` (two builds of a made-up PDF are not byte for byte the same).
After the four were put right, their tests and those beside them ran again (93 passed). On `working`, after the merge
of 2026-12-25, the whole Python suite ran again, qfoto's with it: 3,487 passed, and only the four older ones failed.

**Not tried:** anything on a Mac, in Safari or Firefox, with real photos, or with the real map server.

---

## Since then

Closed on 2026-12-29. After the maintainer had tried it with a real library, three faults were found and put right: the installer accepted
a Python for which qfoto cannot be installed, a library that did not fit on the disk was refused without saying that it had been recognised, and an
update while qfoto was running could break its page.

**Not yet tried by the maintainer:** bringing in the whole real library, of 93 GB, for which there was not enough room; Safari and Firefox.

The checks on 2026-12-29, in the development container:

| | Passed | Failed |
| --- | --- | --- |
| Caixa's whole Python suite | 4,309 (75 skipped) | 4 |
| The window and the pages, in Chromium | 467 | 1, which ran out of time beside other work, and passed three times by itself |
| qfoto, Python | 639 | 0 |
| qfoto's gallery, in Node and Chromium | 124 | 0 |

The four are the same as before: they need text recognition that the container does not have, or compare two builds of a PDF byte for byte.

---

## Tickets

### 20261225-01-qfoto-comes-with-caixa — qfoto comes with Caixa

- **Outcome:** `tools/install.sh`, and the command in the README, install qfoto with Caixa from `tools/qfoto`. A Caixa brought up to date without installing again names the command to run. `caixa doctor` lists qfoto and Chattr with their versions, and says that exiftool is what photos need. A box's README describes `Photos/`; one that Caixa wrote earlier gets the paragraph with its first photos.
- **Files:** `pyproject.toml`, `tools/install.sh`, `README.md`, `caixa/requirements.py`, `caixa/diagnostics.py`, `caixa/revision.py`, `caixa/box.py`, `caixa/photos/__init__.py`; `tests/test_dependencies.py`, `tests/test_diagnostics.py`, `tests/test_photos_box.py`.
- **Errors:** none.
- **Verify:** 24 and 36 passed; mypy: no new errors (41 older ones).

### 20261225-02-the-photos-importer — The Photos importer

- **Outcome:** Photos are an importer like the others: a folder is looked at (qfoto's dry run), then copied or moved into `Photos/` by date, with progress, a Stop that leaves the library whole, the box's Workers setting, and street maps after. The Import screen speaks of photos and folders, not of exports and conversations, in both languages.
- **Files:** `caixa/collectors/photos.py`, `registry.py`, `pyproject.toml`, `README.md`; in qfoto `commands.about`, `Outcome.taken`, and exiftool is looked for before a library is made; the window (`ImportPage.tsx`, `Progress.tsx`, `locales.ts`); tests.
- **Errors:** `pnpm check-types` does not pass: 42 errors, all in the window's test files, the same 42 as before this ticket (compared with the commit before it); none in `web/src`. Left as they are.
- **Verify:** photos import 10 passed; importer contract and command line 52 passed; qfoto's commands, documents and intake 90 passed, commands and command line again after the last change 24 passed; window 60 passed; mypy: Caixa 41 older errors, none new; qfoto none. Not tried with real photos or real maps (the tests have no network).

### 20261225-03-undo-of-a-photo-import — Undo of a photo import

- **Outcome:** An import of photos is undone like any other. qfoto keeps what its library knows before the import, notes what came in, and puts it back; the photos that came in are deleted and nothing else is. The first import undone leaves no `Photos/`. An import that moved says it cannot be undone: in the option, in the preview and in Jobs.
- **Files:** in qfoto `keeping.py`, three calls in `commands.py` and the guide; in Caixa `undo.py`, `photos/__init__.py`, `service.py`; the window's Jobs page; tests in both.
- **Errors:** Two ways to lose files were found and closed. (1) Undoing any import deleted whatever a person had put into `Photos/` since: `Photos/` is no longer swept. (2) An import that deletes originals, stopped half-way, could be undone, which would have deleted the only copies. The import of organized PDFs had this already; both are now barred before they begin, and allowed again only if no original was deleted.
- **Verify:** qfoto keeping, commands, documents, rebuild 37 passed; undo of photos, undo, organized PDFs 29 passed, and 16 again after the last change; window 41 passed; types as before in all three.

### 20261225-04-bringing-in-an-existing-library-whole — Bringing in an existing library whole

- **Outcome:** Pointed at a folder with a qfoto library, and with no photos in the box yet, Caixa brings it in as it is: photos, albums, smart albums, thumbnails, faces and maps, every file checked, none read again. The preview says what comes along and the room it takes. A move renames the folder on the same disk, or deletes each original after its copy was checked. In a box that has photos it is taken in as a folder of photos, and the preview says that its albums stay behind.
- **Files:** in qfoto `copying.py` (new), `keeping.py`, `library.py`, `commands.py` and the guide; in Caixa `collectors/photos.py`, `photos/__init__.py`; tests in both.
- **Errors:** The first version compared originals with their copies after the gallery had been drawn anew, and so left `index.html` behind in a move; what was checked is now noted before. Hidden files outside `.qfoto` are not copied (qfoto looks at none), so a move to another disk leaves them where they were; the guide's text says "hidden files" nowhere else, the module does.
- **Verify:** qfoto copying, keeping, documents 24 passed; photos library, import and undo 25 passed; types as before in both.

### 20261225-05-the-gallery-in-caixa-s-window — The gallery in Caixa's window

- **Outcome:** The gallery opens at Caixa's own address, `/box/Photos/index.html`, and works there: photos, a person, a search, a photo at full size and the map. Its page has a policy of its own. Albums and smart albums are made and changed there; read-only, everything is shown and nothing can be changed.
- **Files:** in qfoto `serve.py`, `commands.py` (`gallery_page`, `change_albums`) and the guide; in Caixa `web.py`, `service.py` (`photos.change`), `photos/__init__.py`; `tests/test_photos_served.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The acceptance criterion names `.qfoto/gallery/` alone. The street maps are scripts too and lie in `.qfoto/map-cache/`, so the policy lets in both, as `qfoto serve` does and as D18 says ("from `Photos/.qfoto/`"). The library's database, settings and logs were reachable at Caixa's address (from this computer only); they are refused now. The check that keeps `.caixa` private did not mind capitals on disks that ignore them; it does now.
- **Verify:** qfoto commands, serve, documents 48 passed, and its whole suite 635 passed at ticket 04's end; Caixa's server and the gallery 34 passed; in a real browser 2 passed, with no error and nothing refused; types as before in both.

### 20261225-06-the-left-bar-the-dashboard-card-and-the-way-back — The left bar, the dashboard card and the way back

- **Outcome:** The left bar has an entry **Photos** with its count, beside Group Texts and Mail, on every page that carries the bar. The dashboard has a photo card (how many, which years, how many people, how many videos), and photos are in its timeline and its table of sources. The gallery leads back to the box by its name. All of it comes with the first import and goes with its undo.
- **Files:** `caixa/photos/pages.py` (new), `caixa/dashboard.py`, `caixa/documents/view.py`, `caixa/documents/pages.py`' small index, `caixa/service.py`; Chattr's `sidebar.html`, `sidebar.css`, `index.html`; qfoto's `about` (`bytes`, `months`, `page`) and `read_people`; `tests/test_photos_in_the_box.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The entry was first drawn further left than its neighbours; seen on a picture of the page and put right.
- **Verify:** Caixa 30 passed, Chattr's pages 54 passed, qfoto 21 passed; in a browser 3 passed, with the way back and forth; types as before.

### 20261225-07-scan-rebuild-and-maps-in-settings — Scan, rebuild and maps in Settings

- **Outcome:** Settings has a card **Photos** with Scan the photos, Rebuild the photo database and Update the maps, each with a line on when to use it. Each is a job of Caixa's: it says where it is, can be stopped, and uses the Workers setting. Jobs says what a scan found (new, changed, moved, found again, no longer there). After a scan or a rebuild the box's index follows. The box's page counts its photos.
- **Files:** `caixa/photos/upkeep.py` (new), `caixa/service.py`; in the window `PhotosSection.tsx` (new), `SettingsPage.tsx`, `JobsPage.tsx`, `BoxPage.tsx`, `store.ts`, `api.ts`, `locales.ts`; `tests/test_photos_upkeep.py`, `web/tests/photos-section.test.tsx`.
- **Errors:** A step that ended in one go (a small folder) hid the change to the next step, so thumbnails were still called looking; the rule now sees it, for imports as well.
- **Verify:** 6 upkeep and 10 import tests passed; the window's 5 files 88 passed (one found an unused text at first, put right); types: the same older errors, none new.

### 20261225-08-names-in-photos-become-identities — Names in photos become identities

- **Outcome:** Everyone tagged in the photos is an identity of the box. A name the box knows, by the identity's name or another of its names, is matched, the owner's too; any other becomes an identity, in the category its nested tag names. A new one whose name is close to another's waits in Names to match under **People in photos**, with how many photos and a link to them: **Merge into …** joins the two in one click, **Keep apart** leaves both, and either can be undone. Decisions hold at the next import and after a reset; nobody who was removed comes back. The gallery shows the box's names, and leads to a person's page once there is one.
- **Files:** `caixa/photos/people.py` (new), `caixa/identities/names.py`, `caixa/schema.py` (version 12), `caixa/service.py`, `caixa/dashboard.py`, `caixa/cli.py`, `caixa/reset.py`; `SettingsPage.tsx`, `locales.ts`; Chattr's `index.html` and `index.js`; qfoto's `commands.py` and its guide (`Someone.tags`, a new promise); `tests/test_photos_people.py`, `tests/test_photos_names.py`, `tests/fixtures/tagged_photos.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** The first rule for close names asked again about "Ana Silva" after "Ana" had been answered; a name the owner has settled no longer counts as close to anything.
- **Verify:** 7 tests of close names, 14 of people, and those of names, dashboard and PDF names passed; qfoto's commands 13; Chattr's pages 54; in a browser 4 (photos) and 6 (names); types: the same older errors, none new.

### 20261225-09-the-photo-section-and-the-calendar-on-identity — The photo section and the calendar on identity pages

- **Outcome:** A person's page shows their latest 12 photos, as qfoto's own thumbnails, with a link to all of them in the gallery; each opens the photo there. Every day they were photographed is one entry of the page ("2 photos and 1 video"), which leads to that day's photos of them; photos without a date stand under No date. Counts, years, sources and the calendar include the photos, on the page and on the tile, and the page's filters act on them. Someone who is only in the photos has a page and a tile, the owner too. Pages are drawn at the end of an import, a scan and a rebuild.
- **Files:** `caixa/photos/people.py` (`on_pages`), `caixa/documents/people.py`, `caixa/dashboard.py`, `caixa/service.py`; Chattr's `pages.py`, `page.html`, `person.js`, `tiles.html`, `base.html`; qfoto's `commands.py` and its guide (`appearances`, `Photo.small`, new promises); `tests/test_photos_pages.py`, `tests/fixtures/tagged_photos.py`, `tools/chattr/tests/test_extra_people.py`, `tools/qfoto/tests/test_commands.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** A page's dates named only its messages, not its documents; they now cover every entry, photos included.
- **Verify:** 6 tests of the pages, 77 Chattr, 14 qfoto, 53 and 45 beside them passed; 5 in a browser; 15,120 photos and 5,040 videos over 5,040 days drawn within the test's 15 seconds; with 50,000 photos of 300 people qfoto answers in 0.4 s; types: the same older errors, none new.

### 20261225-10-a-box-with-only-photos — A box with only photos

- **Outcome:** Photos alone make a whole box: the dashboard, the tiles, the left bar with the categories, the find box, Names to match, and a page for everyone in the photos. Renames, merges and categories work there as in any box. Messages or documents imported later join what is there. A box with only documents, or only social posts, keeps its small index; photos give it the whole one, and undoing them gives the small one back.
- **Files:** `caixa/collectors/chattr.py`, `caixa/service.py`, `caixa/undo.py`; Chattr's `commands.py` (`publish(even_empty=True)`); `tests/test_photos_only.py`, `tests/test_photos_people.py`, `tests/test_photos_upkeep.py`, `tools/chattr/tests/test_extra_people.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** Undoing the first import that draws the whole index, over a box that had the small one, left the whole index behind, leading to pages that were gone. It was so before photos too, for messages imported after documents; both are put right.
- **Verify:** 5 tests of a box of photos alone passed, and 79 beside them (the box's pages, undo, reset, documents, social, upkeep, people); Chattr 70; 6 in a browser; types: the same older errors, none new.

### 20261225-11-faces-in-place-of-initials — Faces in place of initials

- **Outcome:** Wherever a person's initials are drawn, their largest face stands over them: the tiles, the left bar of their page, the Friends and Followers pages, and the documents' page by people. The pictures are qfoto's own, linked where the library keeps them. They load as they come into view: the dashboard asks for none. Someone without a face, and one whose picture is gone, shows the initials as before.
- **Files:** `caixa/photos/people.py` (`faces`), `caixa/dashboard.py`, `caixa/social/pages.py`, `person.html`, `social.js`, `caixa/documents/pages.py`, `view.py`, `documents.html`, `documents-index.js`; Chattr's `pages.py`, `tiles.html`, `tiles.css`, `page.html`, `index.js`, `person.js`; `tests/test_photos_faces.py`, `tests/fixtures/tagged_photos.py`, `tools/chattr/tests/test_extra_people.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** A picture that was gone showed the browser's mark for a broken one beside the initials; it is now taken away.
- **Verify:** 4 tests of faces, 72 Chattr, and those of the pages beside them passed; 7 in a browser, light and dark; types: the same older errors, none new.

### 20261225-12-choose-another-face — Choose another face

- **Outcome:** With Caixa running, a person's page has **Choose another face**: all their faces, the largest first, 48 at a time, with **Largest face** and **Initials instead** above them. The face changes on that page at once, and everywhere else with **Update the pages**. The choice is kept by the photo's lasting mark and the name it has there, so it holds when the photo is renamed or moved, scanned, or the photo database is made again; it goes with a rename and a merge (whoever stays keeps their own choice), and outlives a reset, unless the names are to be forgotten too. A chosen face that is gone gives way to the largest until it is back.
- **Files:** `caixa/schema.py` (version 13, `faces`), `caixa/master.py`, `caixa/owner.py`, `caixa/photos/people.py`, `caixa/service.py` (`photos.faces`, `photos.face.choose`); Chattr's `person.js`, `page.html`; qfoto's `commands.py` and its guide (`people(faces=)`, `Face.mark`, `Face.name`, new promises); `tests/test_photos_faces.py`, `tests/test_owner.py`, `tools/qfoto/tests/test_commands.py`, `web/tests/e2e-photos.test.ts`.
- **Errors:** None that outlived their task.
- **Verify:** 8 tests of faces, 49 of the box's database, owner's file and reset, 72 Chattr and 14 qfoto passed; 8 in a browser, the new one by keyboard; types: the same older errors, none new.

### 20261225-13-every-mode-end-to-end — Every mode, end to end

- **Outcome:** Every link of a box with photos leads somewhere, from the folder, served, and served read-only. The way from the index to the gallery, a person, a photo and back goes by keyboard alone, light and dark, wide and narrow. At 50,000 photos of 500 people, drawing everything takes about 9 seconds the first time and 6 after that, and faces add about 10 ms to opening the index.
- **Files:** `tests/test_photos_links.py`, `tests/test_photos_many.py`, `tests/fixtures/served_box.py`, `tests/test_photos_served.py`, `web/tests/e2e-photos.test.ts`; Chattr's `index.html`, `page.html`, `person.js`.
- **Errors:** Four older ones, on pages photos are now on, all fixed. In a narrow window the index was more than three times as wide as the window, and a person's page kept its two columns, with a sliver left for what is on it. On a person's page the initials took the grey of the text beside them. A month without anything was a button without a name.
- **Verify:** 4 tests of links and 9 of the served gallery, 72 Chattr, the scale test (`-m slow`) and 13 in a browser passed; types: the same older errors, none new.

### 20261225-14-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- **Outcome:** *Photos and videos* is a chapter of the user's guide (`docs/Documentation/Collector.md`), and the README, `Development.md`, qfoto's guide for other programs and the briefing are up to date. The project's tests have run once as a whole; what they found is put right. The completion report has a guide for trying it with real photos.
- **Files:** `docs/Documentation/Collector.md`, `README.md`, `Development.md`, the briefing, the completion report; `caixa/photos/__init__.py` (`when_free`), `caixa/collectors/photos.py`, `caixa/photos/upkeep.py`, `caixa/service.py`; `tests/test_photos_upkeep.py`, `tests/test_photos_names.py`, `tests/test_worker_protocol.py`, `tests/test_perf_migrations.py`.
- **Errors:** The full run found four things of this project that the tickets' own tests had not. Three were tests that list what Caixa has (its calls, its database version), not brought up to date. The fourth was real: an import, scan or rebuild that began in the moment a rename or a change to an album had the library gave up at once; it now waits up to ten seconds.
- **Verify:** Python 3,478 passed, 8 failed, 75 skipped; the four of this project pass since, with 93 beside them. The other four fail without this project too (OCR is not installed here, and a PDF that is not byte for byte the same). Window 439 passed; qfoto 637, and its gallery 124; types: the same 41 older errors, none new.

### 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto — tools/install.sh accepts Python 3.15, which qfoto cannot be installed with

- **Outcome:** `tools/install.sh` chooses a Python from 3.10 to 3.14 by itself, has Homebrew install 3.14 when there is none, and otherwise says what is wrong before it installs anything. A `.venv` made with another Python is left alone, with the command that removes it.
- **Files:** `tools/install.sh`, `README.md`, `tests/test_install_script.py` (new)
- **Errors:** A `python3` that does not run (a Mac without Apple's command-line tools) stopped the script without a word; found on reading it through, now covered by a test.
- **Verify:** 21 tests passed (11 of the first 13 failed before the change); the script ran for real in a fresh copy on Linux with Python 3.13. Not tried on a Mac.

### 20261227-01-a-qfoto-library-that-is-refused-for-want-of-room — A qfoto library that is refused for want of room is not said to be recognised

- **Outcome:** Without room for a copy, the preview still says that the folder is a qfoto library, how many photos it has and what comes with it, and then why it cannot come: how much it needs and how much is free, in GB. When library and box are on the same disk it adds that to move it into the box needs no room. An import started all the same is refused in the same way, and nothing is written.
- **Files:** In qfoto: copying.py (a dry run tells `needed` and `free`, and no longer fails for want of room), files.py and interview.py (sizes in words, in one place), the guide for other programs, test_copying.py. In Caixa: caixa/collectors/photos.py, docs/Documentation/Collector.md, tests/test_photos_library.py.
- **Errors:** None.
- **Verify:** Both new tests failed before the change with the message that was reported, and pass after it. All tests of qfoto and of photos in the box: 733 passed. Types: no new errors. Looked at in the window, with a made-up library, 93.3 GB pretended and 70.6 GB free.

### 20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated — qfoto's page can break when qfoto is updated while it is running

- **Outcome:** qfoto reads the files of its page once, as it starts, so what it writes is of one version even when it is updated meanwhile.
- **Files:** tools/qfoto: index.py, tests/test_index.py
- **Errors:** None. The new test failed before the change: the fault was real, not only read in the code.
- **Verify:** qfoto: 639 tests and 124 page and browser tests pass, and mypy finds nothing. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

---

## Errors and deviations

- **20261225-01-qfoto-comes-with-caixa**: none.
- **20261225-02-the-photos-importer**: `pnpm check-types` does not pass: 42 errors, all in the window's test files, the same 42 as before this ticket (compared with the commit before it); none in `web/src`. Left as they are.
- **20261225-03-undo-of-a-photo-import**: Two ways to lose files were found and closed. (1) Undoing any import deleted whatever a person had put into `Photos/` since: `Photos/` is no longer swept. (2) An import that deletes originals, stopped half-way, could be undone, which would have deleted the only copies. The import of organized PDFs had this already; both are now barred before they begin, and allowed again only if no original was deleted.
- **20261225-04-bringing-in-an-existing-library-whole**: The first version compared originals with their copies after the gallery had been drawn anew, and so left `index.html` behind in a move; what was checked is now noted before. Hidden files outside `.qfoto` are not copied (qfoto looks at none), so a move to another disk leaves them where they were; the guide's text says "hidden files" nowhere else, the module does.
- **20261225-05-the-gallery-in-caixa-s-window**: The acceptance criterion names `.qfoto/gallery/` alone. The street maps are scripts too and lie in `.qfoto/map-cache/`, so the policy lets in both, as `qfoto serve` does and as D18 says ("from `Photos/.qfoto/`"). The library's database, settings and logs were reachable at Caixa's address (from this computer only); they are refused now. The check that keeps `.caixa` private did not mind capitals on disks that ignore them; it does now.
- **20261225-06-the-left-bar-the-dashboard-card-and-the-way-back**: The entry was first drawn further left than its neighbours; seen on a picture of the page and put right.
- **20261225-07-scan-rebuild-and-maps-in-settings**: A step that ended in one go (a small folder) hid the change to the next step, so thumbnails were still called looking; the rule now sees it, for imports as well.
- **20261225-08-names-in-photos-become-identities**: The first rule for close names asked again about "Ana Silva" after "Ana" had been answered; a name the owner has settled no longer counts as close to anything.
- **20261225-09-the-photo-section-and-the-calendar-on-identity**: A page's dates named only its messages, not its documents; they now cover every entry, photos included.
- **20261225-10-a-box-with-only-photos**: Undoing the first import that draws the whole index, over a box that had the small one, left the whole index behind, leading to pages that were gone. It was so before photos too, for messages imported after documents; both are put right.
- **20261225-11-faces-in-place-of-initials**: A picture that was gone showed the browser's mark for a broken one beside the initials; it is now taken away.
- **20261225-12-choose-another-face**: None that outlived their task.
- **20261225-13-every-mode-end-to-end**: Four older ones, on pages photos are now on, all fixed. In a narrow window the index was more than three times as wide as the window, and a person's page kept its two columns, with a sliver left for what is on it. On a person's page the initials took the grey of the text beside them. A month without anything was a button without a name.
- **20261225-14-documentation-testing-guide-and-completion-report**: The full run found four things of this project that the tickets' own tests had not. Three were tests that list what Caixa has (its calls, its database version), not brought up to date. The fourth was real: an import, scan or rebuild that began in the moment a rename or a change to an album had the library gave up at once; it now waits up to ten seconds.
- **20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto**: A `python3` that does not run (a Mac without Apple's command-line tools) stopped the script without a word; found on reading it through, now covered by a test.
- **20261227-01-a-qfoto-library-that-is-refused-for-want-of-room**: None.
- **20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated**: None. The new test failed before the change: the fault was real, not only read in the code.

---

## Bugs found

Older than this project, and put right in it:

- **Files could be lost.** An import of organized PDFs that moves its files, stopped half-way, could be undone, which
  deleted the only copies (ticket 03).
- Undoing the first import that draws the whole index, over a box with the small one, left the whole index behind (10).
- The check that keeps `.caixa` private did not mind capitals, on disks that do not tell them apart (05).
- In a narrow window the index was far wider than the window, and an identity's page kept two columns (13).

Seen and left as they are: `pnpm check-types` fails in the window's test files (42 errors); white on Nord's blue and the
orange counts in the dark are a little under the usual contrast.

From the bug backlog, all fixed:

- **Phase1-QfotoIntegration-b1** (fixed, high): tools/install.sh accepts Python 3.15, which qfoto cannot be installed with — ticket 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto
- **Phase1-QfotoIntegration-b2** (fixed, medium): A qfoto library that is refused for want of room is not said to be recognised — ticket 20261227-01-a-qfoto-library-that-is-refused-for-want-of-room
- **Phase1-QfotoIntegration-b3** (fixed, medium): qfoto's page can break when qfoto is updated while it is running — ticket 20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated

---

## Trying it with your real photos

This project was built and tested on made-up photos, in Chromium, on Linux. Your library, on your Mac and in
Safari, is the test that matters. In the order that finds problems soonest:

1. **Bring Caixa up to date.** Switch to `2026-Istanbul/Phase1-QfotoIntegration` and run `tools/install.sh` again: it
   installs qfoto with Caixa. `caixa doctor` should list qfoto and exiftool.
2. **A small folder into a new box.** Make a box, and import a folder of some hundred photos with people tagged in
   them. The preview's count should be what you expect. Then open the box: *Photos* in the left bar, a person, their
   page, a photo, and back. Do the same in Safari from the folder, with Caixa stopped.
3. **Undo that import.** `Photos/` should be gone, and the box as it was.
4. **Your qfoto library, whole.** In a box without photos, import the library's own folder, **as a copy**. It takes as
   much room as the library. The preview should say that it comes in whole, with your albums. Note how long it takes,
   and how busy the processors are.
5. **The people.** In a box with messages: did the names in your photos join the right identities? Look at **Names to
   match** for the close ones, and at the categories that came from your nested tags. Merge two people, press *Update
   the pages*, and see that the gallery has them as one.
6. **The faces.** Look through *All*. Where a face is a poor one, use *Choose another face* on that person's page, then
   *Update the pages*.
7. **Albums.** In the gallery inside Caixa, make a smart album and change it. Then open the gallery from the folder: it
   should be there.
8. **Change something outside.** Edit a caption or a tag in your photo program, on a photo in `Photos/`, then *Scan the
   photos* in Settings.

Leave *Move the photos into the box* for last, on a folder you have another copy of: it deletes the originals, and
cannot be undone.

Worth reporting: a photo in the wrong month, or missing from the count; a name that joined the wrong identity; a face
that is not theirs; a page that looks wrong in Safari; a step that seems to stand still; and any error, with `caixa
doctor`'s report.

---

## Ticket by ticket

What each ticket was to do, to look at by hand.

### 20261225-01-qfoto-comes-with-caixa — qfoto comes with Caixa

- Try: `tools/install.sh` and `pyproject.toml` install qfoto with Caixa, and a test holds them to it.
- Try: A new box's README describes `Photos/`; a box made before gets it with its first photo import.
- Try: `caixa doctor` lists qfoto, and exiftool as what photos need.

### 20261225-02-the-photos-importer — The Photos importer

- Try: Preview from qfoto's dry run: how many come in, are there already, are undated; first and last date.
- Try: Copy is the default; move says what it means and removes an original only once its copy is checked.
- Try: Progress and cancelling; an interrupted import goes on where it stopped; the Workers setting is used.
- Try: Street maps follow as the library's setting says; without a network the import still succeeds.
- Try: It is in Caixa's Import screen.
- Try: Without exiftool or qfoto it says how to get them, before anything begins.

### 20261225-03-undo-of-a-photo-import — Undo of a photo import

- Try: qfoto's database, settings, albums and people file are kept before an import and put back.
- Try: Photos, thumbnails and faces the import brought are gone; what was there before is untouched and the gallery is right.
- Try: The first import undone leaves no `Photos/`.
- Try: An import that moved originals cannot be undone, says so before it begins and in the jobs list.

### 20261225-04-bringing-in-an-existing-library-whole — Bringing in an existing library whole

- Try: The preview recognizes the library and says what comes with it and how much room it takes.
- Try: Copy: every file is checked; albums, smart albums, thumbnails, faces and maps are there; no photo is read again by qfoto.
- Try: Move: an original goes only once its copy is checked, or the folder is renamed on the same disk.
- Try: A library in use is refused with the reason; interrupted, it goes on where it stopped or leaves the box as it was.
- Try: A box that has photos takes the library in as a folder of photos, and the preview says that its albums stay behind.

### 20261225-05-the-gallery-in-caixa-s-window — The gallery in Caixa's window

- Try: The gallery opens and works at Caixa's address: photos, map, search, detail view; nothing is refused by the policy.
- Try: Scripts are let in from `Photos/.qfoto/gallery/` only, and only for the gallery's page; the policy of every other page is unchanged.
- Try: Albums and smart albums can be made and changed, through a call qfoto promises, with Caixa's own checks of who asks.
- Try: Read-only: the gallery shows everything and changes nothing.

### 20261225-06-the-left-bar-the-dashboard-card-and-the-way-back — The left bar, the dashboard card and the way back

- Try: Photos is an entry of the left bar on every page that has one, with its count.
- Try: The dashboard's sources have a photo card: how many, which years, how many people.
- Try: The gallery leads back to the box, from the folder and served.
- Try: They appear after the first import and go with its undo.

### 20261225-07-scan-rebuild-and-maps-in-settings — Scan, rebuild and maps in Settings

- Try: Settings has Scan the photos, Rebuild the photo database and Update the maps, each a job with progress and cancelling.
- Try: They are there only when the box has photos, and not in read-only.
- Try: The box's pages follow what a scan found.

### 20261225-08-names-in-photos-become-identities — Names in photos become identities

- Try: A name that is an identity's, or one of its other names, is matched by itself, the owner's included; any other becomes an identity.
- Try: A new identity whose name is close to another's is listed in Names to match, with a merge in one click.
- Try: Its category comes from the nested tag when a level is a category's name; a category the owner chose is kept.
- Try: Merged, renamed, deleted or set aside: it holds at the next import, and the gallery follows.
- Try: The people file is written after every import and every change to people.

### 20261225-09-the-photo-section-and-the-calendar-on-identity — The photo section and the calendar on identity pages

- Try: The latest photos as thumbnails, and a link to all of them in the gallery; each opens by its lasting link; no picture is copied.
- Try: The calendar and the list of days have one entry for each day, leading to that day's photos of them in the gallery.
- Try: The tile's and the page's counts and dates include photos.
- Try: The page is drawn quickly for someone in thousands of photos.

### 20261225-10-a-box-with-only-photos — A box with only photos

- Try: The index has the dashboard, tiles, left bar, find box and settings that a box with messages has.
- Try: People's pages are drawn, and followed by renames and merges.
- Try: A box with only documents or only social posts stays as it is today.

### 20261225-11-faces-in-place-of-initials — Faces in place of initials

- Try: Tiles, the left bar, pages, and lists of people show the largest face; without one, the initials as today.
- Try: Pictures load as they come into view; the index opens as quickly as without.
- Try: A face that is gone shows the initials, not a broken picture.
- Try: Names are read aloud; light and dark both look right.

### 20261225-12-choose-another-face — Choose another face

- Try: With Caixa running, Choose another on a person's page shows their faces, or initials instead.
- Try: The choice is kept by the photo's lasting mark and survives a scan, a rebuild and a merge.
- Try: Not offered from the folder or in read-only.

### 20261225-13-every-mode-end-to-end — Every mode, end to end

- Try: Index, gallery, person, photo and back, without a broken link, from the folder and served.
- Try: Light and dark, narrow, keyboard alone, and an accessibility check.
- Try: At 50,000 photos and 500 people, what photos add to drawing the pages takes seconds.

### 20261225-14-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- Try: Caixa's README and `Development.md`, and qfoto's guide for other programs, are up to date.
- Try: A testing guide for the maintainer's own photos.
- Try: The project verify command has run once, and the completion report is written.

### 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto — tools/install.sh accepts Python 3.15, which qfoto cannot be installed with

- Try: With no `--python`, a Python from 3.10 to 3.14 is chosen by itself, and Homebrew installs 3.14 when there is none
- Try: Where none will do, the script says so before it installs anything
- Try: A `.venv` made with another Python is left alone, and the script says how to remove it
- Try: The newest Python is the same in Caixa's script, qfoto's script and the README

### 20261227-01-a-qfoto-library-that-is-refused-for-want-of-room — A qfoto library that is refused for want of room is not said to be recognised

- Try: Without room the preview still says first that the folder is a qfoto library and what comes with it, and then why it cannot come
- Try: Sizes are in GB (or MB), for the library and for what is free
- Try: When both are on one disk, it says that to move the library into the box needs no room; when they are not, or Move is chosen, it does not
- Try: An import that is started all the same says it in the same way, and nothing is written

### 20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated — qfoto's page can break when qfoto is updated while it is running

- Try: When qfoto's files are replaced while it runs, all of the page it writes is of the version that runs.
- Try: The page is otherwise the same, byte for byte.

---

## Backlog

- Accounts, or use from other devices or by other people: that belongs to qfoto.
- Editing photos or their metadata in Caixa. Recognizing faces.
- More than one photo library in a box, or joining the albums of two libraries.
- Finding the same picture in both messages and the library.
- Searching the photos' captions from Caixa's find box. The gallery searches them.
- A page for each day of the whole box: a project of its own.
