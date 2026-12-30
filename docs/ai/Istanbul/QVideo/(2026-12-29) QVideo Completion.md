---
hierarchy:
- Istanbul
- QVideo
last_reviewed: 2026-12-29
status: complete
origin_branch: working
execute_branch: 2026-Istanbul/QVideo
---

# QVideo Completion

Focus: qvideo, an open source tool for the short videos people keep: files music videos and home videos into vaults, reads who is in them from their names, and makes pages to find and watch them with nothing running, as qfoto does for photos and qaudio for sound

Verify command (Requirements *Testing requirements*): `(cd tools/qvideo && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy) && node --test 'tools/qvideo/tests/page/*.test.mjs' 'tools/qvideo/tests/browser/*.test.mjs' && PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test`

Its parts, run side by side on 2026-12-29 in the development container, and the pages of qfoto and qaudio, which this project changed too:

| | Passed | Failed |
| --- | --- | --- |
| Caixa, Chattr, qfoto, qaudio and qvideo, Python | 5,218 (75 skipped) | 4, which fail without this project too |
| of these, qvideo | 727 | 0 |
| The window and the pages of a box, in Chromium | 507 | 0 |
| qvideo's page, in Node and Chromium | 159 | 0 |
| qaudio's page, in Node and Chromium | 201 | 0 |
| qfoto's gallery, in Node and Chromium | 125 | 0 |
| Types | none in the three tools | 41 older errors in 16 files of Caixa, none new |

The four: `test_library_analyze` (a scan read by OCR) and two of `test_perf_pdf_ai` need OCR, which the container does not have, and
`test_pdf_family` compares two builds of a made-up PDF byte for byte. Six of the 5,218 (`test_video_lookup`) ran after the others: one of their helpers got another
name while the whole suite was running.

**The first run of all tests together** had 33 failures and 35 errors. Nearly all came from helpers of qvideo's tests that had the names of qfoto's and
qaudio's; the rest were lists in tests that did not know the newest methods, and a correction in qfoto's `database.py` that qaudio and
qvideo lacked. A test now finds such names.

**Speed,** at 50,000 videos in each of two vaults: qvideo's page shows its first stills after 0.35 s (music videos) and 0.14 s (home videos), a list after a change to the query in
15 ms, and every other limit of the Requirements is met, also on a computer six times slower. A box with both draws its pages in 7.1 s the first time and
4.1 s after that; its index grew from 167 to 176 kB.

## What turned out differently from the Requirements

- **The table of what plays where (D14)** was corrected in ticket 5, after films of each kind were played in a browser.
- **Caixa's database needed no migration** for the tags of home videos. What is known of videos is in their vaults, and the answers fit the tables there were.
- **A moved import can be taken back in qvideo itself:** its files go into a folder that is named for it, and nothing is deleted. In Caixa it cannot be undone, as with photos and audio, and that is said before.

**Not tried:** anything on a Mac, in Safari or Firefox; real videos and their names; real Live Photos (the made-up ones carry the mark that a phone writes); the real
sources for artists; moving the videos out of a real photo library. The [testing guide](<(2026-12-29) QVideo Testing guide.md>) leads through all of it. The mirror
waits for its repository and its token.

**The four small bugs** that were found on the way, QVideo-b1 to QVideo-b4, were fixed on 2026-12-30 (tickets 20261230-01 to -04).

---

## Tickets

### 20261229-01-a-place-of-its-own-for-qvideo — A place of its own for qvideo

- **Outcome:** `tools/qvideo/` is a package that installs by itself: `qvideo --version` and `--help` answer with Caixa, Chattr, qfoto and qaudio out of reach. Seven modules are qaudio's but for the name, and a test of Caixa's fails when one is changed without the other. The workflow that mirrors it is there and waits for the repository and its token.
- **Files (mismatch):** prose says ``tools/qvideo/`, `pyproject.toml`, `NOTICE`, `README.md`, `.github/workflows/mirror-qvideo.yml`, `tools/mirror/README.md`, `tests/test_mirror.py`, `tests/test_shared_with_qfoto.py``; git says `.github/workflows/mirror-qvideo.yml, NOTICE, README.md, pyproject.toml, tests/test_mirror.py, tests/test_shared_with_qfoto.py, tools/mirror/README.md, tools/qvideo/.gitignore, tools/qvideo/LICENSE, tools/qvideo/README.md, tools/qvideo/pyproject.toml, tools/qvideo/src/qvideo/__init__.py, tools/qvideo/src/qvideo/__main__.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/errors.py, tools/qvideo/src/qvideo/files.py, tools/qvideo/src/qvideo/helper.py, tools/qvideo/src/qvideo/lock.py, tools/qvideo/src/qvideo/log.py, tools/qvideo/src/qvideo/parallel.py, tools/qvideo/src/qvideo/py.typed, tools/qvideo/src/qvideo/words.py, tools/qvideo/tests/test_cli.py, tools/qvideo/tests/test_parallel.py, tools/qvideo/tests/test_words.py`
- **Errors:** none
- **Verify:** qvideo's tests 15 passed, `mypy` no issues in 10 files; `tests/test_shared_with_qfoto.py` and `tests/test_mirror.py` 41 passed

### 20261229-02-made-up-videos — Made-up videos

- **Outcome:** 37 made-up videos in two folders, each with what qvideo should make of it beside it: every row of D14, every form of name of D16 and D19 and some that mislead, dates in the name, in the file, in both and in neither, people and keywords in XMP and in a file beside, a photo with its clip, a black beginning, a locked, a broken and a bought one. Made in about three seconds, the same on every run. And 50,000 videos for each purpose as plain facts.
- **Files (mismatch):** prose says ``tools/qvideo/tests/` (`video_family.py`, `large_library.py`, `conftest.py`, `test_family.py`)`; git says `tools/qvideo/tests/conftest.py, tools/qvideo/tests/large_library.py, tools/qvideo/tests/test_family.py, tools/qvideo/tests/video_family.py`
- **Errors:** none
- **Verify:** 20 passed; `mypy` no issues

### 20261229-03-purposes-the-database-and-settings — Purposes, the database and settings

- **Outcome:** A vault says what it is for (`entertainment`, `home`), has its settings and its tables, and is not begun where another program keeps its files. The Schema and the Rules are written before the code that follows them: the tables word for word, where every value comes from, how names, dates and tags are read, what plays where, how stills are chosen.
- **Files (mismatch):** prose says ``tools/qvideo/src/qvideo/` (`schema`, `database`, `purposes`, `config`, `vault`, `data/`), `tools/qvideo/docs/`, `tools/qvideo/tests/`, `tests/test_shared_with_qfoto.py``; git says `tests/test_shared_with_qfoto.py, tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/config.py, tools/qvideo/src/qvideo/data/README.txt, tools/qvideo/src/qvideo/data/purposes/entertainment.yaml, tools/qvideo/src/qvideo/data/purposes/home.yaml, tools/qvideo/src/qvideo/data/schema/1.sql, tools/qvideo/src/qvideo/database.py, tools/qvideo/src/qvideo/purposes.py, tools/qvideo/src/qvideo/schema.py, tools/qvideo/src/qvideo/vault.py, tools/qvideo/tests/test_documents.py, tools/qvideo/tests/test_purposes.py, tools/qvideo/tests/test_schema.py, tools/qvideo/tests/test_vault.py`
- **Errors:** none
- **Verify:** 70 passed; `mypy` no issues in 15 files; `tests/test_shared_with_qfoto.py` 13 passed

### 20261229-04-the-index-and-a-bare-page — The index and a bare page

- **Outcome:** The index and a first page, for either purpose, from the folder: artists, years and days, every video as a still beneath headings, one video large with what goes with it. A click plays, the next one follows, and what plays goes on in the corner while one looks further.
- **Files (mismatch):** prose says ``tools/qvideo/src/qvideo/index.py`, `pages.py`, `page/`, `tests/large_vault.py`, `tests/test_index.py`, `tests/page/`, `tests/browser/``; git says `tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/page/address.js, tools/qvideo/src/qvideo/page/core.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/index.html, tools/qvideo/src/qvideo/page/letters.js, tools/qvideo/src/qvideo/page/library.html, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/player.js, tools/qvideo/src/qvideo/page/queue.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/rows.js, tools/qvideo/src/qvideo/page/screen.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/tiles.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/tests/browser/open.mjs, tools/qvideo/tests/browser/page.test.mjs, tools/qvideo/tests/large_vault.py, tools/qvideo/tests/page/address.test.mjs, tools/qvideo/tests/page/load.mjs, tools/qvideo/tests/page/queue.test.mjs, tools/qvideo/tests/page/store.test.mjs, tools/qvideo/tests/test_index.py`
- **Errors:** none
- **Verify:** 78 Python tests, 25 of the page with and without a browser; `mypy` no issues; looked at in light and dark

### 20261229-05-the-speed-trial — The speed trial

- **Outcome:** Every target of R3 is met at 50,000 videos, in a vault of music videos and in one of home videos, without tuning: first stills after 0.16 s (slowed six times 1.2 s), a new list 0.01 s (0.07), an artist, day or person 0.02 s (0.11), a moving picture 0.23 s (0.31), the longest pause while scrolling 0.02 s (0.05). The query and the search are there. A page tries every kind of film in whatever browser opens it: Chromium plays all that the Rules call playable. Of H.265 it plays the sound alone, which the page notices.
- **Files (mismatch):** prose says ``tools/qvideo/src/qvideo/page/query.js`, `search.js`, `tests/speed/measure.mjs`, `tests/kinds_page.py`, `tests/browser/kinds.test.mjs`, the Rules section 10`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/page/query.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/search.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/tests/browser/kinds.test.mjs, tools/qvideo/tests/kinds_page.py, tools/qvideo/tests/page/load.mjs, tools/qvideo/tests/page/query.test.mjs, tools/qvideo/tests/page/search.test.mjs, tools/qvideo/tests/speed/measure.mjs`
- **Errors:** H.264 with 10 bits or 4:2:2 and Matroska were called unplayable; Chromium plays them, so they are now `some`
- **Verify:** `node tests/speed/measure.mjs` with both vaults: no target missed; 31 page tests, 8 in the browser, 78 Python tests

### 20261229-06-what-a-file-is — What a file is

- **Outcome:** qvideo knows what is inside a file (kind, picture, sound, length, size as it is shown), which browsers play it, whether it is protected or breaks off, and its fingerprint, which a corrected date or tag does not change. What is written in it is read in the order of the Schema: date with its time zone, people, nested tags, keywords, place, camera, title, stars. Only those tags are asked for, so nothing about a buyer is ever read.
- **Files (mismatch):** prose says ``tools/qvideo/src/qvideo/film.py`, `ffmpeg.py`, `exiftool.py`, `metadata.py`, `dates.py`, `nested.py`, `data/sources.json`, `tests/test_film.py`, `tests/test_metadata.py``; git says `tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/data/exiftool.config, tools/qvideo/src/qvideo/data/sources.json, tools/qvideo/src/qvideo/dates.py, tools/qvideo/src/qvideo/exiftool.py, tools/qvideo/src/qvideo/ffmpeg.py, tools/qvideo/src/qvideo/film.py, tools/qvideo/src/qvideo/metadata.py, tools/qvideo/src/qvideo/nested.py, tools/qvideo/tests/test_film.py, tools/qvideo/tests/test_metadata.py, tools/qvideo/tests/video_family.py`
- **Errors:** none
- **Verify:** `python -m pytest -q tests`: 139 passed; `mypy` no issues

### 20261229-07-reading-a-name — Reading a name

- **Outcome:** The name of a file gives its artist, guests, title, year and notes, or its date, time, tags and title. What is known of a video is put together from the name, then what is written in it, then its folder, with where each value came from and what was said otherwise.
- **Files (mismatch):** prose says ``called.py`, `known.py`, `names.py`, `answers.py`, `everyone.py`, their tests, the Rules (sections 4 to 6), the Schema (one line), the made-up family (one file).`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/answers.py, tools/qvideo/src/qvideo/called.py, tools/qvideo/src/qvideo/everyone.py, tools/qvideo/src/qvideo/known.py, tools/qvideo/src/qvideo/names.py, tools/qvideo/tests/test_called.py, tools/qvideo/tests/test_known.py, tools/qvideo/tests/test_names.py, tools/qvideo/tests/video_family.py`
- **Errors:** The made-up family said that `[2004] [12] [Ana Cruz] notes.mp4` has no date; by the Requirements (D19) a year in brackets in front is one. The family was corrected.
- **Verify:** 367 tests passed; mypy: no issues in 28 files.

### 20261229-08-import — Import

- **Outcome:** Videos come into a vault by copy or by move, with what lies beside them. All files are looked into first, on every core but one; then room and number are said; then workers bring and check the files, one thread names and records them, and a move removes the originals last. On one disk a move makes a second name instead of a copy, so it takes no room. The same film comes in once: of two in one import the one whose name says more, and the summary names tags that only the other one has. An import that is run again opens only what is new. It can be taken back, into a folder that is named. `qvideo import` does it from the command line.
- **Files (mismatch):** prose says `tools/qvideo/src/qvideo/{source,reading,filing,naming,rows,arrivals,importer,undo,telling,cli}.py, data/schema/1.sql, docs, tests/test_{source,importer,undo,cli}.py`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/arrivals.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/data/schema/1.sql, tools/qvideo/src/qvideo/filing.py, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/naming.py, tools/qvideo/src/qvideo/reading.py, tools/qvideo/src/qvideo/rows.py, tools/qvideo/src/qvideo/source.py, tools/qvideo/src/qvideo/telling.py, tools/qvideo/src/qvideo/undo.py, tools/qvideo/tests/large_vault.py, tools/qvideo/tests/test_cli.py, tools/qvideo/tests/test_importer.py, tools/qvideo/tests/test_known.py, tools/qvideo/tests/test_schema.py, tools/qvideo/tests/test_source.py, tools/qvideo/tests/test_undo.py, tools/qvideo/tests/test_vault.py`
- **Errors:** None left. The Rules said that an import that moved cannot be taken back; as the files go into a folder and nothing is deleted, it can, and the Rules say so now.
- **Verify:** `python -m pytest -q tests -n 3`: all passed; `python -m mypy`: no issues. The import was killed at ten moments, in copies and moves, and ended the same after the next run. 540 small videos on three workers: 9.5 s to copy, 1.1 s again.

### 20261229-09-stills-strips-and-loudness — Stills, strips and loudness

- **Outcome:** After an import each video gets its still, from the picture beside it or from inside, never of a single colour when there is another, and a strip of ten small pictures. One run of FFmpeg takes all of them, using pictures that stand by themselves in the file where that is enough. In entertainment how loud each video is is measured once. Both are done on every core but one, come onto the page every now and then, and go on where they stopped.
- **Files (mismatch):** prose says `tools/qvideo/src/qvideo/{stills,loudness,afterwards,undo,cli}.py, the Rules, tests/test_{stills,loudness}.py`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/afterwards.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/loudness.py, tools/qvideo/src/qvideo/stills.py, tools/qvideo/src/qvideo/undo.py, tools/qvideo/tests/test_loudness.py, tools/qvideo/tests/test_stills.py`
- **Errors:** None left. The first way of taking ten pictures in one run took 3.6 seconds for a video in full HD; it is half a second now.
- **Verify:** `python -m pytest -q tests -n 3`: 409 passed; `python -m mypy`: no issues. The made-up family was brought in with `qvideo import` and looked at in both vaults, light and dark.

### 20261229-10-scan-and-rebuild — Scan and rebuild

- **Outcome:** `qvideo scan` finds what is new, changed, renamed, moved, gone or there again, and files what waited in Unsorted or Undated once its name says enough. `qvideo import FOLDER --in-place` uses a folder where it lies. `qvideo rebuild` makes the database again from the files and what is written beside them. names.yaml is followed by an import and a scan.
- **Files (mismatch):** prose says `src/qvideo/{scan,follow,rebuild,listening}.py new; reading, filing, importer, naming, telling, cli; table cx_left; tests/test_scan.py, tests/test_rebuild.py; Rules section 12, Schema`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/data/schema/1.sql, tools/qvideo/src/qvideo/filing.py, tools/qvideo/src/qvideo/follow.py, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/listening.py, tools/qvideo/src/qvideo/naming.py, tools/qvideo/src/qvideo/reading.py, tools/qvideo/src/qvideo/rebuild.py, tools/qvideo/src/qvideo/scan.py, tools/qvideo/src/qvideo/telling.py, tools/qvideo/tests/test_cli.py, tools/qvideo/tests/test_rebuild.py, tools/qvideo/tests/test_scan.py`
- **Errors:** A file that could not be read and is whole again kept its error, because its contents were the same as before: it is read again now.
- **Verify:** python -m pytest -q tests: 426 passed; python -m mypy: no issues in 44 files. A second scan leaves every row, file and page as it was; after deleting the database a rebuild gives the same rows, for both kinds of vault.

### 20261229-11-browsing-and-search — Browsing and search

- **Outcome:** The page has a search box that suggests artists, people, subjects, videos, fields and values while one types; the counts of every view on the left in orange; genres and decades; what a query finds with its artists and any order; letters to jump along; a dashboard for entertainment; and ten moments of a video when the pointer moves over its still. The first page of home videos has the same figures with a line of the last years for now (ticket 15 finishes it).
- **Files (mismatch):** prose says `tools/qvideo/src/qvideo/page/{values,sort,suggest,box,dashboard}.js new; page, views, grid, store, reading, page.css, pages.py; tests/page/{values,suggest,counts}, tests/browser/{search,side,dashboard}; tests/speed/measure.mjs`; git says `tools/qvideo/src/qvideo/page/box.js, tools/qvideo/src/qvideo/page/dashboard.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/sort.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/suggest.js, tools/qvideo/src/qvideo/page/values.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/tests/browser/dashboard.test.mjs, tools/qvideo/tests/browser/search.test.mjs, tools/qvideo/tests/browser/side.test.mjs, tools/qvideo/tests/page/counts.test.mjs, tools/qvideo/tests/page/search.test.mjs, tools/qvideo/tests/page/suggest.test.mjs, tools/qvideo/tests/page/values.test.mjs, tools/qvideo/tests/speed/measure.mjs`
- **Errors:** The count by SQL showed that titles were no longer searched in the part of a vault where an artist has two videos of one year (from ticket 5): fixed, with a test. The dashboard took 389 ms on a slow computer: the most watched are now picked without sorting all videos, 252 ms.
- **Verify:** 49 page tests, 23 browser tests, 21 Python tests of the page and the scan, mypy clean; speed with 50,000 videos of both kinds: every target of R3 met

### 20261229-12-the-artist-s-page-and-the-player — The artist's page and the player

- **Outcome:** An artist has a page with their videos by year and those as a guest, all played in that order. The player has small pictures along its line, volume, speed, shuffle, repeat, full screen, a small window that stays while one browses, a queue that can be reordered and is there the next time, a menu on every still, the keys of qaudio and F, and the media keys. A video longer than ten minutes goes on where it was left. A window tells everything that is known of a video.
- **Files (mismatch):** prose says `tools/qvideo/src/qvideo/page/{menu,keys,coming,details}.js new; screen, page, grid, views, store, page.css, pages.py; tests/browser/{player,queue,keys,artist}.test.mjs, tests/page/store.test.mjs`; git says `tools/qvideo/src/qvideo/page/coming.js, tools/qvideo/src/qvideo/page/details.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/keys.js, tools/qvideo/src/qvideo/page/menu.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/screen.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/tests/browser/artist.test.mjs, tools/qvideo/tests/browser/keys.test.mjs, tools/qvideo/tests/browser/player.test.mjs, tools/qvideo/tests/browser/queue.test.mjs, tools/qvideo/tests/page/store.test.mjs`
- **Errors:** A class of the slider had the name of the rows of the grid and pushed them apart: renamed. On a telephone the picture was wider than the page and the queue too narrow: fixed. qaudio has the second fault too: recorded in the backlog, not touched.
- **Verify:** 50 page tests, 36 browser tests pass; looked at by day and night and at the width of a telephone

### 20261229-13-playlists-stars-and-plays — Playlists, stars and plays

- **Outcome:** Playlists are JSPF files in Playlists/. An entry is found by its fingerprint, its place, or by what it is called, also by the name of a home video file; what is found gets its fingerprint written into the file, and what is not in the vault is named on the page. They are made, ordered by hand, filled by dragging videos onto them on the left, and saved as a file; a search can be saved as one that keeps itself up to date. What was watched to its half counts as watched. Stars are shown everywhere, and given once a service keeps them (ticket 18).
- **Files (mismatch):** prose says `src/qvideo/playlists.py, scan.py, importer.py, rebuild.py, telling.py, index.py, pages.py; page/lists.js, lines.js, carry.js, asking.js, stars.js, views.js, page.js, coming.js, grid.js, store.js, keys.js, reading.js, page.css; tests/test_playlists.py, tests/page/lists.test.mjs, tests/browser/lists, carry, stars; the Rules, sections 13 and 14`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/page/asking.js, tools/qvideo/src/qvideo/page/carry.js, tools/qvideo/src/qvideo/page/coming.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/keys.js, tools/qvideo/src/qvideo/page/lines.js, tools/qvideo/src/qvideo/page/lists.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/stars.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/src/qvideo/playlists.py, tools/qvideo/src/qvideo/rebuild.py, tools/qvideo/src/qvideo/scan.py, tools/qvideo/src/qvideo/telling.py, tools/qvideo/tests/browser/carry.test.mjs, tools/qvideo/tests/browser/lists.test.mjs, tools/qvideo/tests/browser/open.mjs, tools/qvideo/tests/browser/side.test.mjs, tools/qvideo/tests/browser/stars.test.mjs, tools/qvideo/tests/page/lists.test.mjs, tools/qvideo/tests/test_playlists.py`
- **Errors:** On a phone hidden buttons left the names in a playlist no room; they take none now.
- **Verify:** test_playlists 33 passed; importer, rebuild, scan and undo 41 passed; page tests 58 passed; browser tests lists, carry, stars 14 passed, side, page, search, dashboard, player, queue, keys, artist 36 passed; mypy clean; looked at by day, by night and on a phone.

### 20261229-14-texts-and-pictures-of-artists — Texts and pictures of artists

- **Outcome:** Artists of a vault for entertainment are looked up by their songs and their name; who is right gets about.md and artist.jpg, shown on their page; who has a namesake waits for the owner (qvideo lookup --check); nothing is ever asked for home videos.
- **Files (mismatch):** prose says `src/qvideo/lookup/, about.py, facts.py, describe.py, data/templates/; page/about.js and the page around it; index, scan, importer, rebuild, telling, cli; Rules 15 and 16; tests.`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/about.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/data/templates/artist.html, tools/qvideo/src/qvideo/data/templates/artist.md, tools/qvideo/src/qvideo/describe.py, tools/qvideo/src/qvideo/facts.py, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/lookup/__init__.py, tools/qvideo/src/qvideo/lookup/asking.py, tools/qvideo/src/qvideo/lookup/commons.py, tools/qvideo/src/qvideo/lookup/found.py, tools/qvideo/src/qvideo/lookup/matching.py, tools/qvideo/src/qvideo/lookup/missing.py, tools/qvideo/src/qvideo/lookup/musicbrainz.py, tools/qvideo/src/qvideo/lookup/pictures.py, tools/qvideo/src/qvideo/lookup/texts.py, tools/qvideo/src/qvideo/lookup/wanted.py, tools/qvideo/src/qvideo/lookup/who.py, tools/qvideo/src/qvideo/lookup/wikidata.py, tools/qvideo/src/qvideo/lookup/wikipedia.py, tools/qvideo/src/qvideo/page/about.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/src/qvideo/rebuild.py, tools/qvideo/src/qvideo/scan.py, tools/qvideo/src/qvideo/source.py, tools/qvideo/src/qvideo/stills.py, tools/qvideo/src/qvideo/telling.py, tools/qvideo/src/qvideo/vault.py, tools/qvideo/tests/artists.py, tools/qvideo/tests/browser/about.test.mjs, tools/qvideo/tests/conftest.py, tools/qvideo/tests/large_vault.py, tools/qvideo/tests/made_up_sources.py, tools/qvideo/tests/test_about.py, tools/qvideo/tests/test_asking.py, tools/qvideo/tests/test_describe.py, tools/qvideo/tests/test_lookup.py, tools/qvideo/tests/test_texts.py, tools/qvideo/tests/test_who.py`
- **Errors:** The search left out a leading The, so that an other name was not found; put right in musicbrainz.py. A look-up after an import did not count the files written meanwhile; put right.
- **Verify:** python -m pytest -q tests: 535 passed; mypy clean; page tests 58 passed; browser tests 52 passed.

### 20261229-15-years-days-and-the-first-page-of-home-videos — Years, days and the first page of home videos

- **Outcome:** A year shows its days, those with few videos beside each other, with its months to jump along; a year and a day can be played as a whole; the first page has this day in other years.
- **Files (mismatch):** prose says `page/grid.js, letters.js, views.js, values.js, core.js, page.css; tests/browser/home.test.mjs, tests/page/values.test.mjs.`; git says `tools/qvideo/src/qvideo/page/core.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/letters.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/values.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/tests/browser/home.test.mjs, tools/qvideo/tests/browser/page.test.mjs, tools/qvideo/tests/page/values.test.mjs`
- **Errors:** A browser test took the first tile of the first page for a year; since there is a film of today in the made-up vault it is this day in other years. The test names the years now.
- **Verify:** node --test tests/browser and tests/page: all pass. Speed at 50,000 home videos, fast and slowed six times: first stills 114 and 584 ms, a day after a click 19 and 104 ms, longest pause while scrolling 17 and 33 ms; every target met, for entertainment too.

### 20261229-16-people-and-subjects — People and subjects

- **Outcome:** A tag in a file name is shown and found as a tag until somebody says what it is. qvideo tags goes through those that wait, once each, and writes .qvideo/tags.yaml, which can be written by hand as well. people.json, written by another program, gives names, other names, a page for each and the way back. Both are followed at the next import, scan or rebuild without a file being read again, and what was made one can be two again. People, subjects and unanswered tags have a page each by year; What needs an answer lists new tags and videos without a date. People are found by any of their names.
- **Files (mismatch):** prose says `src/qvideo/tags.py (new), follow.py, rows.py, scan.py, importer.py, undo.py, index.py, telling.py, cli.py, data/schema/1.sql; page/views.js, page.js, store.js, search.js, values.js, suggest.js, about.js, dashboard.js, grid.js, core.js, page.css; Rules section 7 and the Schema; tests/test_tags.py and tests/browser/people.test.mjs (new).`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/(2026-12-29) qvideo Schema.md, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/data/schema/1.sql, tools/qvideo/src/qvideo/follow.py, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/page/about.js, tools/qvideo/src/qvideo/page/core.js, tools/qvideo/src/qvideo/page/dashboard.js, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/search.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/suggest.js, tools/qvideo/src/qvideo/page/values.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/rows.py, tools/qvideo/src/qvideo/scan.py, tools/qvideo/src/qvideo/tags.py, tools/qvideo/src/qvideo/telling.py, tools/qvideo/src/qvideo/undo.py, tools/qvideo/tests/browser/people.test.mjs, tools/qvideo/tests/page/load.mjs, tools/qvideo/tests/page/values.test.mjs, tools/qvideo/tests/test_tags.py`
- **Errors:** The first page of an entertainment vault broke while this was made, as it has no days; the older dashboard tests found it, and it was fixed. A long path in the line with the command ran out of a phone screen; fixed.
- **Verify:** pytest of tags, scan, index, rebuild, undo, importer, cli, schema, names, documents and words: 115 passed. Page tests: 59 passed. Browser tests: 28 (people, home, side, dashboard, search, page), 10 (about, artist, lists) and 22 (player, queue, keys, carry, stars) passed. mypy: no issues in 62 files. Looked at by day, by night and on a phone. The whole Python suite was not run for this ticket.

### 20261229-17-several-vaults-in-one-page — Several vaults in one page

- **Outcome:** Vaults side by side in a folder have one page above them, made when the second one is there and kept up to date by whichever vault changes. It shows each vault with a line of what one goes on with, watched lately or is new, else its artists or years. The left side has each vault with its own views and playlists. A search looks in one vault or in all. Each vault keeps its own queue, shuffle and playlists, so entertainment and home videos never mix; what plays goes on while the other vault is looked at. Only the vault that is looked at is read. A vault taken out of the folder opens by itself.
- **Files (mismatch):** prose says `src/qvideo/library.py (new, the same as in qaudio), index.py, cli.py, pages.py; page/library.js (new), page.js, reading.js, views.js, page.css; Rules section 2; tests/test_library.py, tests/browser/several.test.mjs (new), tests/browser/open.mjs; tests/test_shared_with_qfoto.py of Caixa.`; git says `tests/test_shared_with_qfoto.py, tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/library.py, tools/qvideo/src/qvideo/page/library.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/tests/browser/open.mjs, tools/qvideo/tests/browser/several.test.mjs, tools/qvideo/tests/test_library.py`
- **Errors:** Stars given in one vault could have redrawn the stars of a video playing in the other, when both had the same number; it now looks at the vault too.
- **Verify:** pytest of library, index, cli, documents, words and vault: 41 passed; the shared files in Caixa: 14 passed. Page tests: 59 passed. Browser tests: 24 (several, stars, lists, player, home), 26 (page, people, dashboard, search, artist, keys) and 14 (side, queue, carry) passed. mypy: no issues in 63 files. Looked at by day, by night and on a phone.

### 20261229-18-the-service — The service

- **Outcome:** qvideo serve shows a vault or a library at http://127.0.0.1:8369/, on this computer only, and keeps in the vault what is done on the page: playlists in their own files, stars, what was watched, where a long video was left, who or what a tag is, and pictures of artists. A video opens in the computer's own player from the menu, and from the note that a browser cannot play it. --read-only writes nothing, --stop ends it from any window. Under What needs an answer each tag has the buttons Person, Other and …, with the same as another and no tag; a tag's own page has them too.
- **Files (mismatch):** prose says `tools/qvideo/src/qvideo/{changes,opening,running,serve}.py (new), cli, describe, film, filing, index, naming, pages, playlists, stills; page/{service,portrait,answering}.js (new), asking, page, reading, search, store, suggest, tiles, views and page.css; tests/{test_changes,test_pictures,test_opening,test_serve,test_running,made_up_client}.py, tests/page/service.test.mjs, tests/browser/served.test.mjs; the Rules, sections 7, 10, 13, 14, 16 and the new 17; Caixa's tests/test_shared_with_qfoto.py (running.py is the same in qaudio and qvideo).`; git says `tests/test_shared_with_qfoto.py, tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/changes.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/describe.py, tools/qvideo/src/qvideo/filing.py, tools/qvideo/src/qvideo/film.py, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/naming.py, tools/qvideo/src/qvideo/opening.py, tools/qvideo/src/qvideo/page/answering.js, tools/qvideo/src/qvideo/page/asking.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/portrait.js, tools/qvideo/src/qvideo/page/reading.js, tools/qvideo/src/qvideo/page/search.js, tools/qvideo/src/qvideo/page/service.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/suggest.js, tools/qvideo/src/qvideo/page/tiles.js, tools/qvideo/src/qvideo/page/views.js, tools/qvideo/src/qvideo/pages.py, tools/qvideo/src/qvideo/playlists.py, tools/qvideo/src/qvideo/running.py, tools/qvideo/src/qvideo/serve.py, tools/qvideo/src/qvideo/stills.py, tools/qvideo/tests/browser/served.test.mjs, tools/qvideo/tests/made_up_client.py, tools/qvideo/tests/page/service.test.mjs, tools/qvideo/tests/test_changes.py, tools/qvideo/tests/test_opening.py, tools/qvideo/tests/test_pictures.py, tools/qvideo/tests/test_running.py, tools/qvideo/tests/test_serve.py`
- **Errors:** An artist with a slash in the name had their folder and picture in a wrong place: a name is now made fit for a folder where the folder is made. qaudio has the same small fault for files named after somebody (QVideo-b2 in the backlog); it was left alone.
- **Verify:** pytest: 665 passed (all of qvideo). mypy: no issues in 67 files. Page tests: 63 passed. Browser tests: served 10 passed; lists, stars, carry, player, several 26 passed; page, people, artist, about, side, dashboard 23 passed. Caixa's test_shared_with_qfoto: 15 passed. Looked at by day, by night and on a phone's width.

### 20261229-19-the-command-and-the-questions — The command and the questions

- **Outcome:** qvideo without a command asks one question after another: bring videos in (copy, move, or use them where they are), open the page, bring a vault up to date, or say who is who; after an import of home videos it asks at once who and what the tags are. Its commands are import, scan, rebuild, lookup, tags and serve. lookup --check also goes through artists that are perhaps one. scan takes a folder with several vaults. Everything can be called from Python (qvideo.commands), with progress, cancelling and a result, and a vault can be copied, moved or removed whole. What another program may rely on is written in Using qvideo from another program.
- **Files (mismatch):** prose says `src/qvideo/{commands,interview,whole,remove,alike,cli}.py; docs/Using qvideo from another program.md; Rules, sections 8 and 12; tests/test_{commands,interview,whole,remove,alike,cli}.py; tests/browser/elsewhere.test.mjs`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/alike.py, tools/qvideo/src/qvideo/cli.py, tools/qvideo/src/qvideo/commands.py, tools/qvideo/src/qvideo/interview.py, tools/qvideo/src/qvideo/remove.py, tools/qvideo/src/qvideo/whole.py, tools/qvideo/tests/browser/elsewhere.test.mjs, tools/qvideo/tests/test_alike.py, tools/qvideo/tests/test_cli.py, tools/qvideo/tests/test_commands.py, tools/qvideo/tests/test_interview.py, tools/qvideo/tests/test_remove.py, tools/qvideo/tests/test_whole.py`
- **Errors:** Found by the tests and corrected: what lies beside a video at the top of a folder that is used where it lies, such as subtitles, was not copied with the vault; a tag answered from Python in small letters was shown so.
- **Verify:** pytest test_cli, test_lookup, test_alike: 22 passed; test_commands, test_interview, test_whole, test_remove, test_documents: 50 passed; elsewhere.test.mjs: 3 passed; mypy: no issues in 72 files; black: clean.

### 20261229-20-every-mode-of-qvideo-end-to-end — Every mode of qvideo, end to end

- **Outcome:** The whole visit passes from the folder, served and served read-only, by day and by night, at five sizes from a telephone to a large screen. Every control has a name, all text stands out, everything is reached by keyboard, and no request leaves the page. Speed at 50,000 videos measured again: every target of R3 met.
- **Files (mismatch):** prose says `tests/browser/modes.test.mjs and access.test.mjs (new); page: page.css, rows.js (Steps), grid.js, tiles.js, player.js, page.js, store.js; index.py; Rules section 10; tests kinds, page, test_index`; git says `tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/src/qvideo/index.py, tools/qvideo/src/qvideo/page/grid.js, tools/qvideo/src/qvideo/page/page.css, tools/qvideo/src/qvideo/page/page.js, tools/qvideo/src/qvideo/page/player.js, tools/qvideo/src/qvideo/page/rows.js, tools/qvideo/src/qvideo/page/store.js, tools/qvideo/src/qvideo/page/tiles.js, tools/qvideo/tests/browser/access.test.mjs, tools/qvideo/tests/browser/kinds.test.mjs, tools/qvideo/tests/browser/modes.test.mjs, tools/qvideo/tests/browser/page.test.mjs, tools/qvideo/tests/test_index.py`
- **Errors:** Found and put right: Full screen was cut off on an upright tablet; on a telephone the button for another player lay on the slider; hundreds of videos were hundreds of stops for Tab (now one, with the arrow keys inside); a playlist did not show that it has the focus; the end of a page lay beneath the small video; a video played without its sound said nothing. One older check of kinds.test.mjs expected a sentence that ticket 12 had changed.
- **Verify:** modes 7 of 7, access 5 of 5, kinds 4 of 4, the other browser tests touched pass; page tests 63 of 63; test_index and test_documents 13 passed; mypy no issues in 72 files; measure.mjs --once at 50,000: all within targets

### 20261229-21-qvideo-s-documentation-and-the-testing-guide — qvideo's documentation and the testing guide

- **Outcome:** qvideo has a README with two pictures of made-up videos, its own way to install it (tools/install.sh, with FFmpeg and exiftool), and a guide for trying it on real videos in nine steps. The note for an heir, the Rules and Using qvideo from another program were there already.
- **Files (mismatch):** prose says `tools/qvideo/README.md, tools/install.sh, docs/artist.jpg, docs/year.jpg, tests/test_documents.py; (2026-12-29) QVideo Testing guide.md`; git says `tools/qvideo/README.md, tools/qvideo/docs/artist.jpg, tools/qvideo/docs/year.jpg, tools/qvideo/tests/test_documents.py, tools/qvideo/tools/install.sh`
- **Errors:** None.
- **Verify:** test_documents.py: 8 passed. It gives every command to the parser, reads every search and finds each field among them, imports a film under each name in the README and compares artist, title, year, day, time and tags, and tries the examples of a playlist, a query, a text and the answers about tags. install.sh --dry-run ran.

### 20261229-22-qvideo-comes-with-caixa — qvideo comes with Caixa

- **Outcome:** Installing Caixa installs qvideo, and `caixa doctor` names it. A box has room for `Video/` beside `Audio/`: its README says what it is (an older box is told with its first video), no undo and no reset touches it, and what is qvideos own (databases, settings, logs, who is who) is served to nobody. What Caixa does with a folder of vaults is written once now, in `caixa/vaults/`: audio is one of it and does what it did, video is the other.
- **Files (mismatch):** prose says `caixa/vaults/__init__.py, caixa/video/__init__.py (new), caixa/audio/{__init__,names,pages}.py, caixa/{box,readme,requirements,revision,diagnostics,undo,service,cli,reset}.py, caixa/photos/__init__.py, pyproject.toml, tools/install.sh, README.md, Development.md, tests/{conftest,test_dependencies,test_video_box}.py`; git says `Development.md, README.md, caixa/audio/__init__.py, caixa/audio/names.py, caixa/audio/pages.py, caixa/box.py, caixa/cli.py, caixa/diagnostics.py, caixa/photos/__init__.py, caixa/readme.py, caixa/requirements.py, caixa/reset.py, caixa/revision.py, caixa/service.py, caixa/undo.py, caixa/vaults/__init__.py, caixa/video/__init__.py, pyproject.toml, tests/conftest.py, tests/test_dependencies.py, tests/test_video_box.py, tools/install.sh`
- **Errors:** None.
- **Verify:** test_video_box, test_audio_box, test_photos_box, test_undo, test_reset, test_dependencies, test_install_script: 58 passed; test_audio_import, _undo, _pages, _upkeep, test_photos_upkeep: 39 passed; mypy 41 errors, as before; install.sh --dry-run names qvideo.

### 20261229-23-bringing-a-vault-or-a-folder-of-videos-in — Bringing a vault or a folder of videos in

- **Outcome:** The importer *Video* takes a folder. A qvideo vault, or a folder with several, comes in whole by its own name and purpose, with stars, plays, playlists and answers. A plain folder becomes a vault (**Music Videos** and **Home Videos** are suggested, and the name follows the first answer until another is typed) or adds to one that the box has. The preview says how many, by whom, from which years, which tags, how much room, what will not play in a browser, what has no date, what stays and why. Stills and loudness are made in the same job. Undo leaves the box as it was; a move cannot be undone and says so first. How far a copy is, is told in bytes.
- **Files (mismatch):** prose says `caixa/vaults/{__init__,names,importer,undo,kinds}.py, caixa/collectors/{audio,video,registry}.py, caixa/audio/{__init__,names,upkeep}.py, caixa/video/__init__.py, caixa/{undo,service}.py, pyproject.toml, README.md, tools/qvideo/src/qvideo/importer.py and its guide for other programs, web/src/client/{api,locales,options-form}.ts, components/Progress.tsx, pages/{ImportPage,JobsPage}.tsx, caixa/data/web, tests/test_video_{import,folder,undo}.py and others`; git says `README.md, caixa/audio/__init__.py, caixa/audio/names.py, caixa/audio/upkeep.py, caixa/collectors/audio.py, caixa/collectors/registry.py, caixa/collectors/video.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, caixa/undo.py, caixa/vaults/__init__.py, caixa/vaults/importer.py, caixa/vaults/kinds.py, caixa/vaults/names.py, caixa/vaults/undo.py, caixa/video/__init__.py, pyproject.toml, tests/conftest.py, tests/test_audio_import.py, tests/test_collector_contract.py, tests/test_video_folder.py, tests/test_video_import.py, tests/test_video_undo.py, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/importer.py, web/src/client/api.ts, web/src/client/components/Progress.tsx, web/src/client/locales.ts, web/src/client/options-form.ts, web/src/client/pages/ImportPage.tsx, web/src/client/pages/JobsPage.tsx, web/tests/import-page.test.tsx, web/tests/jobs-page.test.tsx, web/tests/progress.test.tsx`
- **Errors:** None left. The importer and the undo of audio were moved into the shared part; all of the tests of audio pass as they were (one listed the importers that ask questions, and now has two).
- **Verify:** test_video_import, _folder, _undo, test_collector_contract: 56 passed; test_audio_import, _folder, _many, _undo, _box, _upkeep, test_undo: passed; window tests: 109 passed; tools/qvideo test_importer, test_commands, test_documents: 52 passed; mypy 41 errors in Caixa as before, none in qvideo.

### 20261229-24-qvideo-s-page-in-caixa-s-window — qvideo's page in Caixa's window

- **Outcome:** Caixa serves the page of the videos at its own address, under the policy that qvideo gives it, like that of the audio: one module for both. Stars, plays, playlists, notes and pictures are kept in the vault; read-only, nothing is, but a video that no browser plays still opens in the computers own player, as that writes nothing. Databases, settings and logs are never given.
- **Files (mismatch):** prose says `caixa/vaults/player.py (from caixa/audio/player.py), caixa/service.py, caixa/web.py, tests/test_video_served.py, tests/test_audio_served.py, web/tests/{e2e-video.test,e2e-support}.ts`; git says `caixa/audio/player.py, caixa/service.py, caixa/vaults/player.py, caixa/web.py, tests/test_audio_served.py, tests/test_video_served.py, web/tests/e2e-support.ts, web/tests/e2e-video.test.ts`
- **Errors:** None.
- **Verify:** test_video_served: 8 passed; test_audio_served, test_photos_served: 17 passed; test_web_server: 25 passed; web/tests/e2e-video.test.ts in Chromium: 3 passed (from the folder, served, read-only); mypy 41 errors, as before.

### 20261229-25-videos-in-the-box-s-index — Videos in the box's index

- **Outcome:** The box's first page has a group Video with each vault, one card for all videos with a graph of their years, and videos in Across the years. Artists, titles, people, subjects and days are found from the find box, each with the vault it is in. An artist who is in the audio and in the videos leads from one page to the other, and what qaudio found out about them is taken over, so that nobody is asked twice.
- **Files (mismatch):** prose says `caixa/vaults/{pages,find,artists,kinds,undo,__init__}.py, caixa/audio/{pages,find,__init__}.py, caixa/video/{find,__init__}.py, caixa/{dashboard,service,undo}.py, caixa/documents/view.py, caixa/collectors/chattr.py; Chattr's index.html, find.js and find.py; `found_out` in qaudio, `learn` in qvideo and both guides; tests/test_video_{pages,artists}.py, tests/fixtures/index_page.py, web/tests/e2e-video.test.ts.`; git says `caixa/audio/__init__.py, caixa/audio/find.py, caixa/audio/pages.py, caixa/collectors/chattr.py, caixa/dashboard.py, caixa/documents/view.py, caixa/service.py, caixa/undo.py, caixa/vaults/__init__.py, caixa/vaults/artists.py, caixa/vaults/find.py, caixa/vaults/kinds.py, caixa/vaults/pages.py, caixa/vaults/undo.py, caixa/video/__init__.py, caixa/video/find.py, tests/fixtures/index_page.py, tests/test_audio_find.py, tests/test_audio_pages.py, tests/test_audio_undo.py, tests/test_video_artists.py, tests/test_video_pages.py, tests/test_worker_protocol.py, tools/chattr/src/chattr/find.py, tools/chattr/src/chattr/templates/find.js, tools/chattr/src/chattr/templates/index.html, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/answers.py, tools/qaudio/src/qaudio/commands.py, tools/qaudio/src/qaudio/page/about.js, tools/qaudio/tests/browser/elsewhere.test.mjs, tools/qaudio/tests/test_describe.py, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/answers.py, tools/qvideo/src/qvideo/commands.py, tools/qvideo/src/qvideo/lookup/given.py, tools/qvideo/src/qvideo/lookup/pictures.py, tools/qvideo/src/qvideo/page/about.js, tools/qvideo/tests/browser/elsewhere.test.mjs, tools/qvideo/tests/test_describe.py, tools/qvideo/tests/test_importer.py, web/tests/e2e-support.ts, web/tests/e2e-video.test.ts`
- **Errors:** A box with nothing but videos had no index after an import, as only photos and audio counted for it: put right here, and the tests of the undo hold it. A slip of ticket 24 was found: the helper of the audio's browser test had been given a purpose that qaudio does not know, so that test could not run; it had not been run then. Put right, 10 of 10 pass. The audio's undo test failed once under load, because artists are looked up beside just after an import and hold the vault for a moment: it now tries again as the page is told to, and must still succeed.
- **Verify:** Caixa: test_video_pages, test_video_artists, test_video_undo 12 passed; audio pages, find, undo, only, photos only 26 passed; dashboard, social find and dashboard 16; worker protocol 38; mypy 41 as before. Chattr 102 passed. qaudio 54, qvideo 34 and importer passed, mypy clean in both. Browser: video 10, audio 10, box scripts 5, links elsewhere 3 and 3 passed.

### 20261229-26-tags-become-identities — Tags become identities

- **Outcome:** Whoever is in the home videos is known in the box. A tag that is the name, or another name, of an identity is matched by itself, the box owner included; someone whom a file names in a field for people becomes an identity by itself; every other tag stands once in Names to match, with how many videos have it, a still and a link to them, and is answered there: this person, a new person, or a subject. Each answer can be taken back. What is answered on the page of the videos is known in the box as well, and what is answered in one vault holds in the others. A merge, a new name, and an identity deleted or set aside hold at the next import, after a reset and after an undo. No artist becomes an identity or is matched to one. An import says how many names wait.
- **Files (mismatch):** prose says `caixa/video/people.py, caixa/identities/{media,names}.py, caixa/photos/people.py (what photos and videos do alike is shared), caixa/service.py, caixa/cli.py, caixa/video/__init__.py; Names to match in tools/chattr/src/chattr/templates/index.{js,html}; tools/qvideo: say(unanswered=), read_people, tag_key, and its guide; tests/test_video_people.py, tests/fixtures/home_videos.py, web/tests/e2e-video.test.ts`; git says `caixa/cli.py, caixa/dashboard.py, caixa/identities/media.py, caixa/identities/names.py, caixa/photos/people.py, caixa/service.py, caixa/video/__init__.py, caixa/video/people.py, tests/fixtures/home_videos.py, tests/test_photos_names.py, tests/test_video_artists.py, tests/test_video_pages.py, tests/test_video_people.py, tools/chattr/src/chattr/templates/index.html, tools/chattr/src/chattr/templates/index.js, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/commands.py, tools/qvideo/src/qvideo/tags.py, tools/qvideo/tests/test_commands.py, web/tests/e2e-video.test.ts`
- **Errors:** Found and put right on the way: a box with videos and no audio did not follow its vaults after a reset; two follow-ups at the same moment could leave the older name of a person in a vault. The Requirements foresaw a migration of the database of the box: none is needed, as found names have known a source for tags of videos since version 8, and a subject is a name kept without an identity.
- **Verify:** tests/test_video_people.py: 14 passed. Photos (people, names), reset, dashboard, audio (only, undo), video (box, import, undo, artists, pages): 73 passed. Identities, command line, worker protocol: passed. In the browser: e2e-video 11 and e2e-names 6 passed. Chattr (index, render, find): 139 passed. qvideo (tags, commands, documents, changes) passed, mypy clean. Type check of Caixa: 41 as before. With 50,000 home videos and 487 tags: 0.24 s to take, 0.32 s to write, 0.3 s to show.

### 20261229-27-a-person-s-videos — A person's videos

- **Outcome:** The home videos that someone is in stand on their page beside their photos: a row of the latest, with a link to all of them, and one entry for each day, which leads to their videos of that day on the page that plays them. Their calendar, their tile and the counts have them too. Someone who is only in videos has a page, the owner of the box included. With several vaults each has a row of its own, as each has a page of its own. Nothing is copied. Artists are on none of these pages.
- **Files (mismatch):** prose says `tools/qvideo: appearances(), its guide and tests; caixa/video/people.py (on_pages), caixa/documents/people.py, caixa/dashboard.py, caixa/service.py, caixa/cli.py; tools/chattr/src/chattr/pages.py and templates/{page,base}.html; tests/test_video_person.py, tests/test_video_people.py, web/tests/e2e-video.test.ts`; git says `caixa/cli.py, caixa/dashboard.py, caixa/documents/people.py, caixa/service.py, caixa/video/people.py, tests/test_video_people.py, tests/test_video_person.py, tools/chattr/src/chattr/pages.py, tools/chattr/src/chattr/templates/base.html, tools/chattr/src/chattr/templates/page.html, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/commands.py, tools/qvideo/tests/test_commands.py, web/tests/e2e-video.test.ts`
- **Errors:** The command `caixa identities match, new, tag, undo` ended before the pages of people in photos and videos were drawn, so they were left as they were until the next change. It waits for them now. Found by an import in the next test that failed.
- **Verify:** tests/test_video_person.py 6 and tests/test_video_people.py 14 passed; photos (pages, names, only), identities, command line, dashboard, reset, box and pages of videos passed. In the browser: e2e-video 15 passed, the page of a person among them from the folder, served and read-only, light and dark, wide and narrow. Chattr (index, render, pages, find) 153 passed; qvideo (commands, documents) 29 passed, mypy clean; type check of Caixa 41 as before. 5,040 days of one person are drawn within the 15 seconds that the test allows.

### 20261229-28-the-vaults-of-videos-in-settings — The vaults of videos in Settings

- **Outcome:** Settings has a card Video beside the one for Audio. It lists each vault with its name, its purpose, what is in it and how much room it takes, and offers Scan, Rebuild the database and, for entertainment, Look up artists. They are jobs with progress that can be stopped; a scan or a rebuild also makes the pictures of new videos, and the index, the pages of people and the links follow. Artists are looked up beside the other jobs: it begins by itself after a plain folder of entertainment came in, steps aside for a job with the videos but not for one with the audio, and goes on when the box is opened again in the window. Nobody is ever asked about home videos: there is no such button for them, and the service refuses it. What did this for audio is in caixa/vaults now, for both.
- **Files (mismatch):** prose says `caixa/vaults/upkeep.py (new), caixa/vaults/{__init__,kinds,importer}.py, caixa/audio/{__init__,upkeep}.py, caixa/video/__init__.py, caixa/collectors/video.py, caixa/service.py, caixa/cli.py; web/src/client/pages/{VaultsSection (was AudioSection),SettingsPage,JobsPage,BoxPage}.tsx, api.ts, store.ts, locales.ts, Toasts.tsx; tests/test_video_upkeep.py, tests/test_video_lookup.py and tests/fixtures/video_sources.py (new), tests/test_worker_protocol.py, tests/test_audio_only.py, web/tests/video-section.test.tsx (new) and others`; git says `caixa/audio/__init__.py, caixa/audio/upkeep.py, caixa/cli.py, caixa/collectors/video.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, caixa/vaults/__init__.py, caixa/vaults/importer.py, caixa/vaults/kinds.py, caixa/vaults/upkeep.py, caixa/video/__init__.py, tests/fixtures/video_sources.py, tests/test_audio_only.py, tests/test_video_lookup.py, tests/test_video_upkeep.py, tests/test_worker_protocol.py, web/src/client/Toasts.tsx, web/src/client/api.ts, web/src/client/locales.ts, web/src/client/pages/AudioSection.tsx, web/src/client/pages/BoxPage.tsx, web/src/client/pages/JobsPage.tsx, web/src/client/pages/SettingsPage.tsx, web/src/client/pages/VaultsSection.tsx, web/src/client/store.ts, web/tests/audio-section.test.tsx, web/tests/e2e-video.test.ts, web/tests/jobs-page.test.tsx, web/tests/page.test.tsx, web/tests/store.test.ts, web/tests/video-section.test.tsx`
- **Errors:** The check that no words of the window are unused had failed since the import of videos (20261229-23), because it did not know the words for videos; its rule knows them now. QVideo-b3 was recorded: the import command says nothing of looking up, and running an import again waits for it. It is so for audio too and was left as it is.
- **Verify:** tests/test_video_upkeep.py 8, tests/test_video_lookup.py 6, tests/test_audio_upkeep.py 6 and tests/test_audio_lookup.py 10 passed, those of audio without a change; box, undo, import, served, artists, reset, command line and worker protocol passed. The window: 348 tests, and in the browser the vaults of both in Settings. Its types are clean; the type check of Caixa has 41 findings as before.

### 20261229-29-a-box-with-only-video — A box with only video

- **Outcome:** A box with videos and nothing else is a whole box: its index has the left bar, the dashboard with the years of the videos, and the find box, and is not called empty. With home videos everyone in them has a tile, a page and is found; with entertainment alone there is nobody. Messages that come later join it, an undo leaves nothing behind, a reset keeps the vaults and the way to them, and a vault that cannot be read is said to be there. No code had to change: what audio alone needed serves both kinds since the tickets before.
- **Files (mismatch):** prose says `tests/test_video_only.py (new), web/tests/box-page.test.tsx`; git says `tests/test_video_only.py, web/tests/box-page.test.tsx`
- **Errors:** None.
- **Verify:** tests/test_video_only.py 5, tests/test_photos_only.py and tests/test_audio_only.py passed (14 together); the box page of the window 16 passed. Looked at such a box in a browser from the folder: dashboard, left bar and find box are right, and nothing was refused.

### 20261229-30-qfoto-the-clip-of-a-live-photo-belongs-to-its — qfoto: the clip of a Live Photo belongs to its photo

- **Outcome:** The clip of a Live Photo belongs to its photo. It is known by the mark the phone wrote into both (which a conversion of a HEIC to JPEG keeps), else by one name in one folder, at most four seconds apart, and no more than four seconds long; in doubt it is a video. The photo has a small sign, and a button and the key L play the clip in its place. A clip is in no list and no count; the summary of an import says how many there are, in Caixa too. An import takes photos first and then videos, so that the photo is known when its clip comes. A library made before learns its clips at the next import or scan by reading only its videos and the photos taken about when a short one was. When it is only looked at, an older library is read through a copy in memory that is brought up to date, and its file stays as it is.
- **Files (mismatch):** prose says `tools/qfoto: live.py and data/schema/4.sql (new), intake, scan, rebuild, keeping, thumbnails, index, commands, cli, database, exiftool, metadata, rows, schema, the gallery, README, Rules, Schema, the guide for other programs; caixa/collectors/photos.py; the twins of Rules and Schema in Phase1.5/qfoto; tests/test_live.py (new) and changed tests`; git says `caixa/collectors/photos.py, tests/test_photos_import.py, tools/qfoto/README.md, tools/qfoto/docs/(2026-12-24) qfoto Rules.md, tools/qfoto/docs/(2026-12-24) qfoto Schema.md, tools/qfoto/docs/Using qfoto from another program.md, tools/qfoto/src/qfoto/cli.py, tools/qfoto/src/qfoto/commands.py, tools/qfoto/src/qfoto/data/schema/4.sql, tools/qfoto/src/qfoto/database.py, tools/qfoto/src/qfoto/exiftool.py, tools/qfoto/src/qfoto/gallery/about.js, tools/qfoto/src/qfoto/gallery/detail.js, tools/qfoto/src/qfoto/gallery/gallery.css, tools/qfoto/src/qfoto/gallery/gallery.js, tools/qfoto/src/qfoto/gallery/grid.js, tools/qfoto/src/qfoto/gallery/store.js, tools/qfoto/src/qfoto/index.py, tools/qfoto/src/qfoto/intake.py, tools/qfoto/src/qfoto/keeping.py, tools/qfoto/src/qfoto/live.py, tools/qfoto/src/qfoto/metadata.py, tools/qfoto/src/qfoto/rebuild.py, tools/qfoto/src/qfoto/rows.py, tools/qfoto/src/qfoto/scan.py, tools/qfoto/src/qfoto/schema.py, tools/qfoto/src/qfoto/thumbnails.py, tools/qfoto/tests/browser/detail.test.mjs, tools/qfoto/tests/browser/info.test.mjs, tools/qfoto/tests/dump.py, tools/qfoto/tests/gallery/load.mjs, tools/qfoto/tests/photo_family.py, tools/qfoto/tests/photos/all tags.json, tools/qfoto/tests/test_commands.py, tools/qfoto/tests/test_intake.py, tools/qfoto/tests/test_live.py, tools/qfoto/tests/test_rebuild.py, tools/qfoto/tests/test_schema.py`
- **Errors:** The first version made a picture for a clip at an import and none at a rebuild, so that the two databases differed: a clip has none now, as it is seen as its photo. A tie that only the name said would have been lost by a rebuild: those are kept in .qfoto/data/clips.json.
- **Verify:** qfoto: test_live 24, and all of test_commands, intake, rebuild, keeping, scan, index, cli (191 together), 67_tags, documents, schema, serve, thumbnails, albums, people, metadata, interview (246 together) passed; page tests and grid, panel, serve in a browser 63, detail and info 14 passed; mypy clean. Caixa: all 95 tests about photos passed, and test_photos_import 11 with the new one; mypy 41 as before. Looked at the sign and a playing clip in light and dark.

### 20261229-31-qfoto-a-setting-for-videos-and-giving-them-away — qfoto: a setting for videos, and giving them away

- **Outcome:** qfoto has a setting `videos`, true unless its owner says otherwise. Without it an import only looks at a video where it is, to see whether it is the clip of a photo that is there; the rest stays, is not even copied, and the summary says how many. A scan and a rebuild do the same in the Master Folder. It can be said for one import too. For another program: `videos` hands over what is known of each video and which albums have some, `let_go` forgets those whose file has gone, and an undo of an earlier import does not bring those back.
- **Files (mismatch):** prose says `tools/qfoto: giving.py (new), config, intake, scan, live, rebuild, keeping, commands, cli; README, Rules, Schema, the guide for other programs; the twins in Phase1.5/qfoto; tests/test_no_videos.py and test_giving.py (new); Backlog_Bugs.md (QVideo-b4)`; git says `tools/qfoto/README.md, tools/qfoto/docs/(2026-12-24) qfoto Rules.md, tools/qfoto/docs/(2026-12-24) qfoto Schema.md, tools/qfoto/docs/Using qfoto from another program.md, tools/qfoto/src/qfoto/cli.py, tools/qfoto/src/qfoto/commands.py, tools/qfoto/src/qfoto/config.py, tools/qfoto/src/qfoto/giving.py, tools/qfoto/src/qfoto/intake.py, tools/qfoto/src/qfoto/keeping.py, tools/qfoto/src/qfoto/live.py, tools/qfoto/src/qfoto/rebuild.py, tools/qfoto/src/qfoto/scan.py, tools/qfoto/tests/photo_family.py, tools/qfoto/tests/test_giving.py, tools/qfoto/tests/test_no_videos.py`
- **Errors:** Found: a video whose camera clock was never set is filed under 1904 (QVideo-b4, in the backlog, not fixed here). A dry run got the setting twice; put right.
- **Verify:** test_no_videos 8 and test_giving 3; test_config, intake, scan, live, keeping, rebuild, commands, cli, library 217 with one failing (calls not yet written down), then with the documents 99 of commands, documents, schema, no_videos, giving, config, keeping, copying, interview passed; mypy clean. Caixa: test_photos_import, undo, library 27 passed.

### 20261229-32-the-videos-of-the-photo-library-move-to-video — The videos of the photo library move to `Video/`

- **Outcome:** Settings > Photos has Move the videos to Video. It first says how many videos will move and how large they are, which albums have some, how many clips of Live Photos stay, and that it cannot be undone. Then the videos move to the home videos with all that was known of them, each album that had some gets a playlist of its name, the photo library takes in no more videos, and both pages and the box follow. An import of a folder of photos and videos now sends the photos to Photos/ and the videos to Video/, says so before and after, and one undo takes both out. A whole qfoto library that comes in brings its videos the same way.
- **Files (mismatch):** prose says `Caixa: caixa/photos/videos.py (new), caixa/collectors/photos.py, caixa/vaults/{importer,undo}.py, caixa/undo.py, caixa/service.py, caixa/photos/{__init__,upkeep}.py, caixa/identities/media.py, caixa/video/people.py; the window: VideosMove.tsx (new), PhotosSection, JobsPage, BoxPage, both languages. qvideo: take_in(only=), add_playlist, Video.file. qfoto: a duplicate and a shared sidecar are told right when videos are left, NO_VIDEOS for other programs. Tests: test_photos_videos, test_photos_and_videos, test_given_files, e2e-videos-move, the fixture photos_and_videos.`; git says `caixa/collectors/base.py, caixa/collectors/photos.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/identities/media.py, caixa/photos/__init__.py, caixa/photos/upkeep.py, caixa/photos/videos.py, caixa/service.py, caixa/undo.py, caixa/vaults/importer.py, caixa/vaults/undo.py, caixa/video/people.py, tests/conftest.py, tests/fixtures/photos_and_videos.py, tests/test_photos_and_videos.py, tests/test_photos_import.py, tests/test_photos_library.py, tests/test_photos_links.py, tests/test_photos_upkeep.py, tests/test_photos_videos.py, tools/qfoto/docs/(2026-12-24) qfoto Rules.md, tools/qfoto/docs/Using qfoto from another program.md, tools/qfoto/src/qfoto/commands.py, tools/qfoto/src/qfoto/intake.py, tools/qfoto/tests/test_no_videos.py, tools/qvideo/docs/(2026-12-29) qvideo Rules.md, tools/qvideo/docs/Using qvideo from another program.md, tools/qvideo/src/qvideo/commands.py, tools/qvideo/src/qvideo/importer.py, tools/qvideo/src/qvideo/playlists.py, tools/qvideo/src/qvideo/source.py, tools/qvideo/tests/test_given_files.py, web/src/client/api.ts, web/src/client/locales.ts, web/src/client/pages/BoxPage.tsx, web/src/client/pages/JobsPage.tsx, web/src/client/pages/PhotosSection.tsx, web/src/client/pages/SettingsPage.tsx, web/src/client/pages/VideosMove.tsx, web/tests/e2e-support.ts, web/tests/e2e-videos-move.test.ts, web/tests/jobs-page.test.tsx, web/tests/photos-section.test.tsx`
- **Errors:** Killed between two files, the step left the sidecar of a video in both places when it went on: a duplicate now takes what lies beside it along when it is just the same, and stays when it is not. The checker of links took the address of the video page for a place on it.
- **Verify:** Killed at 13 points of the step and started again it ended the same each time, and at every one each video was in one of the two places. Photo, video and undo tests of Caixa: 225 passed, 3 failing for the checker of links, which was corrected and passes (4). Tests of the move and of the one import: passed after the last change. Window: 355 passed, and the move from Settings in a real browser. qfoto 127 and qvideo 90 of the neighbouring tests passed. mypy: qvideo and qfoto clean, Caixa at its 41 from before.

### 20261229-33-every-mode-of-video-in-caixa-end-to-end — Every mode of video in Caixa, end to end

- **Outcome:** In a box with a chat, photos, songs, music videos and home videos every link that can be come to from the index leads to something that is there: from the folder, served and read-only. In a browser the way goes from the index to a person, a video of theirs, back to their page, a photo and the box, and nothing is refused or missing. With 50,000 videos in each of two vaults the index is 9 kB larger and opens as quickly as without them.
- **Files (mismatch):** prose says `tests/fixtures/links.py (the walker, now shared), tests/test_photos_links.py, tests/test_video_links.py, tests/test_video_many.py (slow), web/tests/e2e-video-way.test.ts, web/tests/e2e-support.ts. No code of Caixa had to change.`; git says `tests/fixtures/links.py, tests/test_photos_links.py, tests/test_video_links.py, tests/test_video_many.py, web/tests/e2e-support.ts, web/tests/e2e-video-way.test.ts`
- **Errors:** None in Caixa.
- **Verify:** test_video_links and test_photos_links: 9 passed. e2e-video-way: 3 passed (folder, served, read-only). test_video_many: passed; the first drawing 6.6 s, drawing again 3.8 s, what the find box is told 2.0 s. The index in Chromium, the median of 7: from the folder 55 ms with the 100,000 videos and 53 ms without; served 67 ms and 65 ms. The first result of the find box after 0.2 s, the page of the home videos whole after 0.25 s.

### 20261229-34-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report for QVideo

- **Outcome:** README, the collector guide and Development.md say where videos go now, what the two kinds of vaults are, who is in them, how to look after them, and how the videos of an older photo library move. The testing guide has a part about Caixa. Every command in them was run in a made-up box. The first run of all tests together showed that helpers of qvideo had names that qfoto and qaudio have too: those got names of their own, and a test now finds such a thing at once. qfoto can read an older library without changing it; qaudio and qvideo can now, too.
- **Files (mismatch):** prose says `README.md, Development.md, docs/Documentation/Collector.md, the testing guide; caixa/collectors/photos.py (a capital letter); tools/qaudio and tools/qvideo database.py; tests of qvideo (inside_vaults.py, looked_up.py, video_lists.py, large_video_vault.py, made_up_video_client.py, made_up_video_sources.py), tests/test_shared_with_qfoto.py, test_worker_protocol.py, test_audio_import.py, test_video_lookup.py, test_video_many.py`; git says `Development.md, README.md, caixa/collectors/photos.py, docs/Documentation/Collector.md, tests/fixtures/video_sources.py, tests/test_audio_import.py, tests/test_shared_with_qfoto.py, tests/test_video_lookup.py, tests/test_video_many.py, tests/test_worker_protocol.py, tools/qaudio/src/qaudio/database.py, tools/qaudio/tests/test_schema.py, tools/qvideo/README.md, tools/qvideo/src/qvideo/database.py, tools/qvideo/tests/artists.py, tools/qvideo/tests/browser/open.mjs, tools/qvideo/tests/inside_vaults.py, tools/qvideo/tests/large_video_vault.py, tools/qvideo/tests/looked_up.py, tools/qvideo/tests/made_up_video_client.py, tools/qvideo/tests/made_up_video_sources.py, tools/qvideo/tests/page/counts.test.mjs, tools/qvideo/tests/page/store.test.mjs, tools/qvideo/tests/speed/measure.mjs, tools/qvideo/tests/test_about.py, tools/qvideo/tests/test_asking.py, tools/qvideo/tests/test_changes.py, tools/qvideo/tests/test_commands.py, tools/qvideo/tests/test_describe.py, tools/qvideo/tests/test_given_files.py, tools/qvideo/tests/test_importer.py, tools/qvideo/tests/test_index.py, tools/qvideo/tests/test_lookup.py, tools/qvideo/tests/test_loudness.py, tools/qvideo/tests/test_opening.py, tools/qvideo/tests/test_pictures.py, tools/qvideo/tests/test_playlists.py, tools/qvideo/tests/test_rebuild.py, tools/qvideo/tests/test_scan.py, tools/qvideo/tests/test_serve.py, tools/qvideo/tests/test_stills.py, tools/qvideo/tests/test_tags.py, tools/qvideo/tests/test_texts.py, tools/qvideo/tests/test_undo.py, tools/qvideo/tests/test_who.py, tools/qvideo/tests/video_lists.py`
- **Errors:** The first whole run had 33 failures and 35 errors, all but four from names shared between the tools or from lists in tests that did not know the newest methods. After the correction: only the four known ones.
- **Verify:** Whole Python suite: 5212 passed, 4 known failures, and the 6 of test_video_lookup.py run after it. Window: 507 passed. Pages in Node and Chromium: qvideo 63 and 96, qaudio 75 and 126, qfoto 38 and 87, none failed. mypy clean for qvideo, qaudio, qfoto; Caixa 41 as before. Speed at 50,000 videos in each vault: within all limits.

---

## Errors and deviations

- **20261229-05-the-speed-trial**: H.264 with 10 bits or 4:2:2 and Matroska were called unplayable; Chromium plays them, so they are now `some`
- **20261229-07-reading-a-name**: The made-up family said that `[2004] [12] [Ana Cruz] notes.mp4` has no date; by the Requirements (D19) a year in brackets in front is one. The family was corrected.
- **20261229-08-import**: None left. The Rules said that an import that moved cannot be taken back; as the files go into a folder and nothing is deleted, it can, and the Rules say so now.
- **20261229-09-stills-strips-and-loudness**: None left. The first way of taking ten pictures in one run took 3.6 seconds for a video in full HD; it is half a second now.
- **20261229-10-scan-and-rebuild**: A file that could not be read and is whole again kept its error, because its contents were the same as before: it is read again now.
- **20261229-11-browsing-and-search**: The count by SQL showed that titles were no longer searched in the part of a vault where an artist has two videos of one year (from ticket 5): fixed, with a test. The dashboard took 389 ms on a slow computer: the most watched are now picked without sorting all videos, 252 ms.
- **20261229-12-the-artist-s-page-and-the-player**: A class of the slider had the name of the rows of the grid and pushed them apart: renamed. On a telephone the picture was wider than the page and the queue too narrow: fixed. qaudio has the second fault too: recorded in the backlog, not touched.
- **20261229-13-playlists-stars-and-plays**: On a phone hidden buttons left the names in a playlist no room; they take none now.
- **20261229-14-texts-and-pictures-of-artists**: The search left out a leading The, so that an other name was not found; put right in musicbrainz.py. A look-up after an import did not count the files written meanwhile; put right.
- **20261229-15-years-days-and-the-first-page-of-home-videos**: A browser test took the first tile of the first page for a year; since there is a film of today in the made-up vault it is this day in other years. The test names the years now.
- **20261229-16-people-and-subjects**: The first page of an entertainment vault broke while this was made, as it has no days; the older dashboard tests found it, and it was fixed. A long path in the line with the command ran out of a phone screen; fixed.
- **20261229-17-several-vaults-in-one-page**: Stars given in one vault could have redrawn the stars of a video playing in the other, when both had the same number; it now looks at the vault too.
- **20261229-18-the-service**: An artist with a slash in the name had their folder and picture in a wrong place: a name is now made fit for a folder where the folder is made. qaudio has the same small fault for files named after somebody (QVideo-b2 in the backlog); it was left alone.
- **20261229-19-the-command-and-the-questions**: Found by the tests and corrected: what lies beside a video at the top of a folder that is used where it lies, such as subtitles, was not copied with the vault; a tag answered from Python in small letters was shown so.
- **20261229-20-every-mode-of-qvideo-end-to-end**: Found and put right: Full screen was cut off on an upright tablet; on a telephone the button for another player lay on the slider; hundreds of videos were hundreds of stops for Tab (now one, with the arrow keys inside); a playlist did not show that it has the focus; the end of a page lay beneath the small video; a video played without its sound said nothing. One older check of kinds.test.mjs expected a sentence that ticket 12 had changed.
- **20261229-21-qvideo-s-documentation-and-the-testing-guide**: None.
- **20261229-22-qvideo-comes-with-caixa**: None.
- **20261229-23-bringing-a-vault-or-a-folder-of-videos-in**: None left. The importer and the undo of audio were moved into the shared part; all of the tests of audio pass as they were (one listed the importers that ask questions, and now has two).
- **20261229-24-qvideo-s-page-in-caixa-s-window**: None.
- **20261229-25-videos-in-the-box-s-index**: A box with nothing but videos had no index after an import, as only photos and audio counted for it: put right here, and the tests of the undo hold it. A slip of ticket 24 was found: the helper of the audio's browser test had been given a purpose that qaudio does not know, so that test could not run; it had not been run then. Put right, 10 of 10 pass. The audio's undo test failed once under load, because artists are looked up beside just after an import and hold the vault for a moment: it now tries again as the page is told to, and must still succeed.
- **20261229-26-tags-become-identities**: Found and put right on the way: a box with videos and no audio did not follow its vaults after a reset; two follow-ups at the same moment could leave the older name of a person in a vault. The Requirements foresaw a migration of the database of the box: none is needed, as found names have known a source for tags of videos since version 8, and a subject is a name kept without an identity.
- **20261229-27-a-person-s-videos**: The command `caixa identities match, new, tag, undo` ended before the pages of people in photos and videos were drawn, so they were left as they were until the next change. It waits for them now. Found by an import in the next test that failed.
- **20261229-28-the-vaults-of-videos-in-settings**: The check that no words of the window are unused had failed since the import of videos (20261229-23), because it did not know the words for videos; its rule knows them now. QVideo-b3 was recorded: the import command says nothing of looking up, and running an import again waits for it. It is so for audio too and was left as it is.
- **20261229-29-a-box-with-only-video**: None.
- **20261229-30-qfoto-the-clip-of-a-live-photo-belongs-to-its**: The first version made a picture for a clip at an import and none at a rebuild, so that the two databases differed: a clip has none now, as it is seen as its photo. A tie that only the name said would have been lost by a rebuild: those are kept in .qfoto/data/clips.json.
- **20261229-31-qfoto-a-setting-for-videos-and-giving-them-away**: Found: a video whose camera clock was never set is filed under 1904 (QVideo-b4, in the backlog, not fixed here). A dry run got the setting twice; put right.
- **20261229-32-the-videos-of-the-photo-library-move-to-video**: Killed between two files, the step left the sidecar of a video in both places when it went on: a duplicate now takes what lies beside it along when it is just the same, and stays when it is not. The checker of links took the address of the video page for a place on it.
- **20261229-33-every-mode-of-video-in-caixa-end-to-end**: None in Caixa.
- **20261229-34-documentation-testing-guide-and-completion-report**: The first whole run had 33 failures and 35 errors, all but four from names shared between the tools or from lists in tests that did not know the newest methods. After the correction: only the four known ones.

---

## Bugs found

- **QVideo-b1** (open, low): qaudio: the queue is too narrow on a telephone
- **QVideo-b2** (open, low): qaudio: a picture or a text of someone without a folder loses the part of the name before a slash
- **QVideo-b3** (open, low): The import command says nothing of looking up, and running an import again waits for it
- **QVideo-b4** (open, low): qfoto files a video whose camera clock was never set under 1904

---

## Testing guide for human testers

Run `(not named in Requirements)` first and confirm it passes, then walk through each
ticket below by hand.

### 20261229-01-a-place-of-its-own-for-qvideo — A place of its own for qvideo

- Try: `tools/qvideo/` installs by itself and `qvideo --version` answers, without Caixa, Chattr, qfoto or qaudio.
- Try: What is the same in the three tools but for the name is listed in a test, which fails when only one is changed.
- Try: `NOTICE`, licence and a first README.
- Try: A workflow mirrors it as qaudio's is; without its token it only says so on this branch.

### 20261229-02-made-up-videos — Made-up videos

- Try: Every row of D14 is there, each a few seconds long and made by a script.
- Try: Names in every form of D16 and D19, and names that try to mislead.
- Try: Dates in the name, in the file, in both and in neither; people and keywords in XMP; a Live Photo and its clip; a black beginning; a broken file.
- Try: 50,000 videos in each of two vaults, on demand, which share a few files.

### 20261229-03-purposes-the-database-and-settings — Purposes, the database and settings

- Try: A vault says what it is for in `.qvideo/purpose.yaml`; `entertainment` and `home` come with qvideo.
- Try: The database has versions that only go forward, and one qvideo at a time uses a vault.
- Try: The Schema and the Rules are in `tools/qvideo/docs/`, and a test holds them to the code.
- Try: Nothing is written into a folder that another program keeps, without being asked.

### 20261229-04-the-index-and-a-bare-page — The index and a bare page

- Try: `index.html` opens from the folder with nothing running and shows the videos of either purpose.
- Try: Browsing changes what is shown and the address, never the page.
- Try: A click plays a video, and the next one follows.

### 20261229-05-the-speed-trial — The speed trial

- Try: Each target of R3 is measured, and met or tuned until it is.
- Try: Which videos of D14 Chromium plays is found by trying, and what cannot be tried here is on the maintainer's list.

### 20261229-06-what-a-file-is — What a file is

- Try: Kind, picture, sound, length and size of every made-up video are read.
- Try: A corrected date or tag in an MP4 or MOV does not change its fingerprint; a changed picture does.
- Try: Date with time zone, people, keywords, place, camera and title are read as qfoto reads them.
- Try: A protected file is recognized, and what a shop wrote about the buyer is never kept.

### 20261229-07-reading-a-name — Reading a name

- Try: A table of examples gives exactly the artist, guests, title, year and note, or the date, time, tags and title that it says.
- Try: No date, year or number becomes a tag.
- Try: Names are brought together as in qaudio, and the answers in `names.yaml` are followed.
- Try: The order in which a date is looked for is that of D21.

### 20261229-08-import — Import

- Try: The files in the vault have the bytes and the names of their originals.
- Try: An import that is stopped at any moment and run again neither loses nor doubles a video.
- Try: The same video twice is taken once, and the summary says so.
- Try: How much room is needed is said beforehand, and `--dry-run` writes nothing.
- Try: An import can be taken out again without touching anything else.

### 20261229-09-stills-strips-and-loudness — Stills, strips and loudness

- Try: A black beginning is not taken for the still, and a picture beside the video is used before one from it.
- Try: Stills are made on every core but one, after one can already watch, and go on where they stopped.
- Try: What cannot be decoded gets a plain tile with its name.
- Try: Home videos are played as they are.

### 20261229-10-scan-and-rebuild — Scan and rebuild

- Try: A file that was renamed, moved, added or taken away is found, and keeps its stars, plays and playlists.
- Try: What waits in `Unsorted/` or `Undated/` is filed once its name says enough; nothing else is moved.
- Try: A second scan writes nothing.
- Try: After deleting the database, `rebuild` brings everything back.

### 20261229-11-browsing-and-search — Browsing and search

- Try: Artists, titles, decades, genres and playlists on the left, each with how many there are.
- Try: The query of the Requirements works, and each result matches a separate count.
- Try: The first page is a dashboard, and all of it leads to what it speaks of.

### 20261229-12-the-artist-s-page-and-the-player — The artist's page and the player

- Try: An artist's page shows their videos by year and those they are a guest on, and plays them in that order.
- Try: Browsing goes on while the video plays in a small window.
- Try: A video that this browser cannot play says so in one sentence, and is passed over in a queue.
- Try: A long video goes on where it was left.

### 20261229-13-playlists-stars-and-plays — Playlists, stars and plays

- Try: A playlist written by hand is found, and what is not in the vault is named, not dropped.
- Try: Videos are dragged onto a playlist on the left.
- Try: A playlist made from the folder can be saved as a file.

### 20261229-14-texts-and-pictures-of-artists — Texts and pictures of artists

- Try: The right text and picture for every artist who can be told apart, and none for two who share a name.
- Try: `about.md` and the owner's own picture are never replaced.
- Try: Nothing is ever asked for a vault of home videos.

### 20261229-15-years-days-and-the-first-page-of-home-videos — Years, days and the first page of home videos

- Try: A year shows its days, a day its videos in their order.
- Try: The first page has the years, this day in other years, who is in most of them, and what is new.
- Try: The targets of R3 are met here as well.

### 20261229-16-people-and-subjects — People and subjects

- Try: A tag in a name is asked about once; until then it is shown and found as a tag.
- Try: The answers are in `.qvideo/tags.yaml`, which can be written by hand.
- Try: A person and a subject have a page each, by year.
- Try: A people file, written by another program, gives names, other names, links and the way back.

### 20261229-17-several-vaults-in-one-page — Several vaults in one page

- Try: Search in one vault or in all.
- Try: The queue and shuffle never mix entertainment with home videos.
- Try: A vault taken out of the library opens by itself.

### 20261229-18-the-service — The service

- Try: Playlists, stars, plays, places, answers and pictures of artists are kept in the vault.
- Try: A video of the vault, and nothing else, opens in the computer's own player.
- Try: A file of several gigabytes can be jumped in.
- Try: `--read-only` writes nothing, and `--stop` ends it from any window.

### 20261229-19-the-command-and-the-questions — The command and the questions

- Try: `import`, `scan`, `rebuild`, `lookup`, `tags` and `serve` each say in plain words what they did.
- Try: `qvideo` without a command asks one question after another.
- Try: Everything can be called from Python, with progress, cancelling and a result.
- Try: A vault can be copied or moved whole.

### 20261229-20-every-mode-of-qvideo-end-to-end — Every mode of qvideo, end to end

- Try: The page's tests pass from the folder and served.
- Try: No control is without a name, and everything can be reached by keyboard.
- Try: No request leaves the page.

### 20261229-21-qvideo-s-documentation-and-the-testing-guide — qvideo's documentation and the testing guide

- Try: A README, the note for an heir, how names are read with examples, and "Using qvideo from another program".
- Try: A testing guide for the maintainer's real videos.
- Try: The commands in the documents were run.

### 20261229-22-qvideo-comes-with-caixa — qvideo comes with Caixa

- Try: Installing Caixa installs qvideo, and `caixa doctor` names it.
- Try: The box's `README.md` says what `Video/` is.
- Try: Reset leaves `Video/` as it is.

### 20261229-23-bringing-a-vault-or-a-folder-of-videos-in — Bringing a vault or a folder of videos in

- Try: A vault comes in whole, by its own name and purpose.
- Try: A plain folder becomes a vault, or is added to one, after two questions.
- Try: The preview says what a person needs to know, the room included.
- Try: Undo leaves the box as it was.

### 20261229-24-qvideo-s-page-in-caixa-s-window — qvideo's page in Caixa's window

- Try: The page plays from Caixa's window, under a policy of its own.
- Try: What is done in it is kept in the vault, and nothing when Caixa is read-only.
- Try: Databases, settings and logs are never served.

### 20261229-25-videos-in-the-box-s-index — Videos in the box's index

- Try: A group *Video* with each vault, one card with a graph of its years, and one source in *Across the years*.
- Try: Artists, titles, people, subjects and days are found from the first page.
- Try: An artist who is in the audio too is linked both ways.

### 20261229-26-tags-become-identities — Tags become identities

- Try: A tag that is the name, or another name, of an identity is matched by itself.
- Try: Every other is listed once: this person, a new person, or a subject.
- Try: A merge, a rename, or an identity deleted or set aside holds at the next import.
- Try: No artist becomes an identity or is matched to one.

### 20261229-27-a-person-s-videos — A person's videos

- Try: Videos stand beside the photos on an identity's page, and lead to the page that plays them.
- Try: The calendar has one entry for each day.

### 20261229-28-the-vaults-of-videos-in-settings — The vaults of videos in Settings

- Try: Each vault is listed with its name, purpose and size.
- Try: Scan, rebuild and look up run with progress and can be stopped; looking up runs beside the others.

### 20261229-29-a-box-with-only-video — A box with only video

- Try: The index, the people's pages and the find box are drawn for a box with only video.

### 20261229-30-qfoto-the-clip-of-a-live-photo-belongs-to-its — qfoto: the clip of a Live Photo belongs to its photo

- Try: A clip is tied to its photo by the mark that the phone wrote into both, else by the second rule of D41; in doubt it is a video.
- Try: The photo has a small sign in the gallery and plays its clip when asked.
- Try: A clip is not counted as a video.

### 20261229-31-qfoto-a-setting-for-videos-and-giving-them-away — qfoto: a setting for videos, and giving them away

- Try: With the setting off, videos in a folder are left where they are, and the summary says so.
- Try: What is known of a video is handed over with it: date, people, keywords, captions, place, albums.
- Try: For whoever changes nothing, qfoto goes on as before.

### 20261229-32-the-videos-of-the-photo-library-move-to-video — The videos of the photo library move to `Video/`

- Try: What would happen is said first: how many move, how many clips stay, which albums have videos.
- Try: Every video is in one of the two places at every moment, and what was known of it is known afterwards.
- Try: Stopped at each step in turn and started again, it ends the same.
- Try: The undo of an earlier photo import takes no moved video with it.
- Try: One import of a mixed folder sends photos to `Photos/` and videos to `Video/`, and one undo takes both out.

### 20261229-33-every-mode-of-video-in-caixa-end-to-end — Every mode of video in Caixa, end to end

- Try: Index, video, person, their page, photo, back: without a broken link, from the folder and served.
- Try: With 50,000 videos in each of two vaults, the box's index opens as quickly as without them.

### 20261229-34-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report for QVideo

- Try: The documents say what is true, and their commands were run.
- Try: The project verify command was run once.
- Try: The completion report is written.

---

## Backlog

In this version:

- A map of home videos. Where one was taken is kept in the database, so that a map can come later.
- Showing subtitles. A subtitle file beside a video comes along with it.
- Playing on other devices, or for other people, over the network.
- Playlists that reach over several vaults.
- Importing from qvideo's own page: it is a command, and a screen in Caixa.

Not at all:

- Converting, cutting, joining, editing or renaming videos, or changing what is written in them (M).
- Series, seasons, episodes and feature films (M): nothing is made for them. A long video is not refused.
- Recognizing faces or voices, or guessing who is in a video.
- Streaming services, downloading videos, or removing copy protection.


