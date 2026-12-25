---
hierarchy:
- Istanbul
- Phase1.5
- qfoto
last_reviewed: 2026-12-25
status: complete
origin_branch: working
execute_branch: working
---

# qfoto Completion

Focus: qfoto, an open source photo tool: organizes photos into a dated Master Folder, indexes all their metadata into a readable SQLite database kept beside them, and serves a web gallery; it runs on its own, or Caixa calls it to import photos, as it calls Chattr for messages

Verify command (Requirements *Testing requirements*): **`(not named in Requirements)`**

---

## Tickets

### 20261224-01-a-place-of-its-own-for-qfoto — A place of its own for qfoto

- **Outcome:** `tools/qfoto/` holds the qfoto repository's own first commit (`fda79ee`, README and licence unchanged) with its history joined to Caixa's, and an installable package beside it: the `qfoto` command answers `--version` and `--help`. The mirror's dry run is a fast-forward of the qfoto repository; nothing was pushed there.
- **Files:** `tools/qfoto/pyproject.toml`, `.gitignore`, `src/qfoto/` (`__init__`, `__main__`, `cli`, `py.typed`), `tests/test_cli.py`; `pyproject.toml` (`testpaths`), `NOTICE`, `Development.md`.
- **Errors:** `git subtree add` makes its commit without the repository's hook, and took the container's own identity; corrected before anything was pushed, and the checkout's identity set to the maintainer's.
- **Verify:** `python -m pytest -q tests`: 4 passed; `python -m mypy`: no issues; in Caixa's environment, qfoto's tests with `tests/test_dependencies.py` and `tests/test_mirror.py`: 23 passed; mirror dry run: "would push 1 commit(s)".

### 20261224-02-made-up-photos-a-small-family-and-a-very-large — Made-up photos: a small family and a very large library

- **Outcome:** `tests/photos/family.json` lists 57 made-up files, what each says, and where it must end; `tests/photo_family.py` draws them in about 2 s: JPEG, HEIC (one turned as phones turn them), PNG, WebP, GIF, TIFF, camera RAW (DNG, with and without a full-size JPEG inside, and one beside its JPEG) and videos. One photo has all 67 tags. The same face is in the same place at all eight orientations. `tests/big_library.py` makes a library of any size: 200,000 photos in 69 s, 297 MB on disk because the drawn pictures are linked.
- **Files:** `tests/photos/family.json`, `flat.heic`, `turned.heic`, `tests/photo_family.py`, `tests/big_library.py`, `tests/conftest.py`, `tests/test_photo_family.py`, `tests/test_big_library.py`.
- **Errors:** the HEIC writer drops the turn phones put in the file, so the script writes that property itself; without it, the family would have hidden the very case that goes wrong with real phones.
- **Verify:** `python -m pytest -q tests`: 55 passed; `python -m mypy`: no issues.

### 20261224-03-the-database-and-the-settings — The database and the settings

- **Outcome:** A library can be made, opened to work on and opened to look at. Its database is the Schema's at version 3, word for word (a test compares them), and older versions are brought up in one transaction each. `library.yaml` holds every setting with what it means, keeps what other programs wrote, and names a setting that is wrong. A second qfoto is told so; a crash leaves no lock and loses nothing; when qfoto is done the database is one ordinary file that opens from a read-only folder.
- **Files:** `src/qfoto/schema.py`, `data/schema/*.sql`, `config.py`, `months.py`, `files.py`, `errors.py`, `lock.py`, `database.py`, `library.py`; `tests/test_schema.py`, `test_config.py`, `test_library.py`.
- **Errors:** YAML's "block or flow as it fits" put each setting in braces; each value is now written on its own.
- **Verify:** `python -m pytest -q tests`: 40 passed; `python -m mypy`: no issues.

### 20261224-04-the-index-and-a-bare-gallery — The index and a bare gallery

- **Outcome:** `qfoto.index.write` makes the gallery's files: the photos in pieces of 5,000 (22.6 MB in all for 200,000 photos), full metadata in pieces of 100, and `index.html` at the root, which explains the folder when scripts are off. Writing 200,000 photos takes 7 s, and 0.1 s when one changed; a file that would be the same is not written. The page opens from the folder, shows the photos at their own proportions, newest or oldest first, with a slider for size, and keeps about 100 photos in the page wherever it is scrolled. Nord, light and dark.
- **Files:** `src/qfoto/words.py`, `index.py`, `thumbnails.py` (the two sizes only), `src/qfoto/gallery/` (`index.html`, `core.js`, `store.js`, `layout.js`, `grid.js`, `gallery.js`, `gallery.css`); `tests/test_index.py`, `tests/photos/words.json`, `tests/gallery/`, `tests/browser/`, `tests/big_library.py`.
- **Errors:** browsers stop short of a page tall enough for 200,000 large photos, so beyond 8 million pixels the page is shorter than its photos and the grid keeps the difference (tested at 33 million). Photos on their way showed the browser's broken-picture frame; now they appear only when they are there. Lines were always lower than the size asked for; they now go to whichever side is nearer.
- **Verify:** `python -m pytest -q tests`: 76 passed; `python -m mypy`: no issues; `node --test` for `tests/gallery` and `tests/browser`: 13 passed; screenshots in light and dark looked at.

### 20261224-05-the-speed-trial — The speed trial

- **Outcome:** measured with 200,000 made-up photos in Chromium in the development container, from the folder (the middle of three tries, in milliseconds):
- **Files:** `tests/speed/measure.mjs`, `tests/speed/thumbnails.py`, `tests/speed/thumbnails.mjs`, `tests/test_speed.py` (`pytest -m slow`; `QFOTO_BIG_LIBRARY` names a library made earlier), `src/qfoto/gallery/grid.js`.
- **Errors:** what the tuning changed, and what each step gained: thumbnails are now asked for while scrolling at any speed a person can follow (12 screens a second: from all blank to none); a few in each frame, nearest first (pauses after a change of speed); places that leave the screen are kept and used again (longest pause in flicks from about 180 to 130 ms, slowed); the browser is asked once a frame where the page is, before anything changes (scripts from 20 to 6 ms a frame, slowed); large thumbnails come two at a time and stop when the page moves. Adding photos beyond the screen more slowly gained nothing and was taken out again.
- **Verify:** `pytest -m slow tests/test_speed.py`: 1 passed; `node --test`: 13 passed.

### 20261224-06-dates-names-and-collisions — Dates, names and collisions

- **Outcome:** `dates.parse` reads every date and keeps how much of it is known; `naming.folder` and `naming.name` say where a photo goes and what it is called; `naming.place` puts a file under the first free name in one step that never replaces anything, on disks with or without links.
- **Files:** `src/qfoto/dates.py`, `naming.py`; `tests/photos/dates.json` (39 dates), `names.json` (20 names), `tests/test_dates.py`, `test_naming.py`.
- **Errors:** none left. Settled on the way, and not said in the Rules: a day whose time is blank keeps the day; an impossible offset is dropped and the date kept; a time without seconds gives `(2019-07-04) 18-30 <original name>`; a name that would be longer than 255 bytes is cut; a partly dated name is not given its date twice.
- **Verify:** `python -m pytest -q tests`: 109 passed; `python -m mypy`: no issues.

### 20261224-07-import-copy-move-duplicates-and-the-log — Import: copy, move, duplicates and the log

- **Outcome:** `qfoto import <folder> --to <Master Folder> [--move] [--dry-run] [--workers N]`. Photos are copied into `.qfoto/incoming/`, checked by their hash and read there by several workers, each with one running exiftool; one thread gives them their names, writes the rows, removes originals in a move, and logs. Run again it adds nothing. A move asks first.
- **Files:** `src/qfoto/exiftool.py`, `metadata.py` (dates), `kinds.py`, `source.py`, `intake.py`, `rows.py`, `log.py`, `parallel.py`, `cli.py`, `library.py`, `data/cx_value_sources.json`; `tests/test_exiftool.py`, `test_metadata.py`, `test_source.py`, `test_intake.py`, `test_cli.py`; the Rules, section 5.
- **Errors:** stopped between a photo's rows and the removal of its original, a move left the sidecar behind: sidecars now go first, and go too when the photo is found to be there already. A photo that says another original than its own hash was taken in twice: photos are now recognized by either.
- **Verify:** `python -m pytest -q tests`: 189 passed; `python -m mypy`: no issues. Stopped by `os._exit` before and after each of nine steps, copying and moving (36 cases), then run again: the same files, rows and source as when not stopped.

### 20261224-08-jpegs-from-heic-raw-and-tiff — JPEGs from HEIC, RAW and TIFF

- **Outcome:** HEIC, RAW and TIFF come in as a JPEG: full size, upright, quality 95 with every pixel's own colour (4:4:4), the photo's profile, everything exiftool can carry over, and the source's fingerprint in its XMP. A RAW gives the very bytes of its camera's full-size JPEG when that is upright; else it is turned; without one, rawpy develops it; without rawpy it is left and said. Marked faces turn with the picture. Originals are never removed, and the summary counts them and says where they are.
- **Files:** `src/qfoto/pictures.py`, `regions.py`, `convert.py`, `data/exiftool.config`, `exiftool.py`, `intake.py`, `metadata.py`, `data/cx_value_sources.json`; `tests/test_pictures.py`, `test_regions.py`, `test_convert.py`.
- **Errors:** exiftool tells how many files it updated where it tells its errors; only real errors count now. A RAW held on its side was taken for one its camera had turned: the RAW's own stored size now decides.
- **Verify:** `python -m pytest -q tests`: 231 passed; `python -m mypy`: no issues.

### 20261224-09-reading-all-the-metadata — Reading all the metadata

- **Outcome:** an import reads everything the Schema lists into the database: values by their order, each with its source, and those that disagreed beside them; keywords, tags of six programs, people and face regions; from the photo, its sidecars and videos. Which tag feeds which column is data.
- **Files:** `src/qfoto/metadata.py`, `nested.py`, `regions.py`, `rows.py`, `intake.py`, `exiftool.py`, `data/cx_value_sources.json`; `tests/test_metadata.py`, `test_nested.py`, `test_67_tags.py`, `dump.py`, `photos/all tags.json`.
- **Errors:** photo sizes were asked for by a name exiftool did not give; reading the expected rows showed it. A name that a second program gives the same face was lost; it is a conflict now.
- **Verify:** `python -m pytest -q tests`: 335 passed; `python -m mypy`: no issues. For each of the 67 tags, changing it in the photo changes the rows.

### 20261224-10-thumbnails-video-stills-and-face-pictures — Thumbnails, video stills and face pictures

- **Outcome:** each photo and video gets its two thumbnails while it is taken in: upright, in sRGB, with nothing else in them. A video's comes from FFmpeg; without it the video waits, and that is said once. Up to twelve faces for each name are cut from the full-size photo into `.qfoto/faces/`, listed in `faces.json`. An import now also brings the gallery's files up to date.
- **Files:** `src/qfoto/thumbnails.py`, `video.py`, `faces.py`, `pictures.py`, `convert.py`, `rows.py`, `intake.py`, `index.py`, `exiftool.py`, `cli.py`, `gallery/store.js`, `gallery/grid.js`; `tests/test_thumbnails.py`, `test_faces.py`, `test_intake.py`, `gallery/store.test.mjs`.
- **Errors:** the colour profile made by Pillow carries the time, so thumbnails differed from run to run: its time is fixed now. Stopped after the photos were in but before the faces or the gallery, a second import did not make up for it: it does now, and both are among the steps where the test stops an import.
- **Verify:** `python -m pytest -q tests`: 384 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 14 passed. Faces from all eight orientations and a converted HEIC looked at: upright, in place.

### 20261224-11-scan-and-rebuild — Scan and rebuild

- **Outcome:** `qfoto scan` brings a library in step with its files: edited, moved, renamed, new, missing and found again, each as in the Rules, section 6. A photo in `Undated/` that has gained a date is filed, with its sidecars, thumbnails and albums. `qfoto scan` in a folder with no library makes one of the photos there and moves none. `qfoto rebuild` makes the database again from the files; the one there was stays until the new one is complete. A lost or broken database is said in plain words, with that command.
- **Files:** `src/qfoto/scan.py`, `rebuild.py`, `library.py`, `rows.py`, `thumbnails.py`, `faces.py`, `convert.py`, `metadata.py`, `intake.py`, `cli.py`; `tests/test_scan.py`, `test_rebuild.py`, `test_intake.py`, `test_cli.py`; the Schema (2, 5.2).
- **Errors:** when the first photo of an import failed at its rows, the import's own row went with it and every later photo failed: fixed, with a test. Faces of the same size were chosen by the photo's number, so a rebuilt library could choose others: now by fingerprint.
- **Verify:** `python -m pytest -q tests`: 420 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 14 passed. A scan of 6,000 files with nothing changed takes 0.3 s.

### 20261224-12-the-query — The query

- **Outcome:** one script reads and writes the query; another finds its photos, each part worked out once and kept; a third suggests fields and values as a query is typed. Tags, places and cameras are trees, each entry with the shortest query that finds exactly its photos.
- **Files:** `src/qfoto/gallery/query.js`, `search.js`, `tree.js`, `suggest.js`, `store.js`, `src/qfoto/index.py`; `tests/photos/queries.json`, `tests/gallery/query.test.mjs`, `search.test.mjs`, `suggest.test.mjs`, `tests/speed/query.mjs`; the Requirements (The query).
- **Errors:** none that lasted.
- **Verify:** `node --test` (gallery and browser): 26 passed; `python -m pytest -q tests/test_index.py tests/test_big_library.py`: 23 passed; `python -m mypy`: no issues. At 200,000 photos, with nothing kept: a word in 26 ms, two words and a `-` in 57 ms, a person, tag, place or date in 2 to 6 ms (target 100 ms); the counts of all people, tags, places and cameras together in 16 ms. The slowed measurement in the browser is part of ticket 13.

### 20261224-13-the-left-panel-the-search-box-and-the-address — The left panel, the search box and the address

- **Outcome:** the left panel narrows the gallery by dates, people, tags, places, cameras and kind, with counts that follow the query; the search box holds the query as parts that can be removed or changed, and suggests; everything shown is in the address.
- **Files:** `src/qfoto/gallery/address.js`, `box.js`, `panel.js`, `gallery.js`, `gallery.css`, `grid.js`, `layout.js`, `search.js`, `store.js`, `src/qfoto/index.py` (its form is now version 3); `tests/browser/search.test.mjs`, `panel.test.mjs`, `tests/speed/measure.mjs`, `query.mjs`.
- **Errors:** three things made the slowed computer miss its target, and were changed: photos were put in order by comparing them one by one, captions were joined in the browser, and what is above and below the screen was drawn at once.
- **Verify:** `node --test` (gallery and browser): 39 passed; `python -m pytest -q tests/test_index.py`: 21 passed; `python -m mypy`: no issues. Screenshots light, dark, and at 390, 700 and 1280 pixels looked at. Speed at 200,000 photos in milliseconds, fast and slowed six times: first photos 366 and 1536 (targets 1000, 3000; 435 and 1946 at the speed trial), scrolling 17 and 83 (50, 150), a jump 134 and 259 (300, 900), a change of the query 30 and 271 (100, 300).

### 20261224-14-the-metadata-panel-and-the-detail-view — The metadata panel and the detail view

- **Outcome:** the panel on the right says in plain words everything the database holds about the chosen photo, with links to the photos that share a value and a note where sources disagreed; the detail view shows a photo at full size, with every key of R12.
- **Files:** `src/qfoto/gallery/about.js`, `info.js`, `detail.js`, `gallery.js`, `grid.js`, `tree.js`, `core.js`, `gallery.css`, `src/qfoto/index.py` (its form is now version 4); `tests/gallery/about.test.mjs`, `tests/browser/info.test.mjs`, `detail.test.mjs`, `open.mjs`, `tests/speed/measure.mjs`.
- **Errors:** the frame around a chosen photo took the second of two clicks, so that a double click did nothing; found by the browser tests, and every click is now the photo's own.
- **Verify:** `python -m pytest -q tests`: 422 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 55 passed. Screenshots light and dark looked at, with a photo and with a video. Speed in milliseconds, fast and slowed six times: first photos 320 and 1277 (targets 1000, 3000), scrolling 17 and 50 (50, 150), a jump 133 and 195 (300, 900), a change of the query 26 and 150 (100, 300), the next photo 10 and 53 (100, 300).

### 20261224-15-smart-albums-and-albums — Smart albums and albums

- **Outcome:** smart albums and albums, in folders, are made and changed with Python calls (`album_changes`; the served gallery uses them in ticket 17). Each change is at once in the database, in `.qfoto/albums.yaml` and in the gallery, where they are the first two sections of the left panel. A rebuild brings all of them back.
- **Files:** `src/qfoto/albums.py`, `album_changes.py`, `index.py`, `rebuild.py`, `scan.py`, `intake.py`, `cli.py`; `src/qfoto/gallery/albums.js`, `search.js`, `suggest.js`, `panel.js`, `info.js`, `about.js`, `gallery.js`, `gallery.css`; `tests/test_albums.py`, `tests/gallery/albums.test.mjs`, `tests/browser/albums.test.mjs`, `tests/speed/measure.mjs`.
- **Errors:** none left. Redrawing the panel for every count would have held up a filtered gallery; only the number itself is written now.
- **Verify:** `python -m pytest -q tests` and `python -m mypy`: all passed; `node --test` (gallery and browser): 63 passed. At 200,000 photos, while thirty smart albums are counted, the longest pause in scrolling is 17 ms, and 67 ms slowed six times (targets 50 and 150); all are counted in 0.3 and 1.6 s. Screenshots looked at.

### 20261224-16-the-map — The map

- **Outcome:** The gallery has a map (button **Map**, or `#view=map` in the address). It shows the photos of the current query that have a position and says how many have none, with a link to those. Photos near each other are one mark with a number, which opens as the map comes closer; a click on a mark, or **Show these**, narrows the gallery by `area:`. Moving it by pointer, wheel, two fingers, keys and buttons all work, and it stays where it was when one comes back. A photo's information has a small map of its own. The map's data comes with qfoto (4.5 MB, 277 files, copied into a library once), so it works from the folder with the network off. `python -m qfoto.world <folder>` makes it again from Natural Earth's files.
- **Files:** `src/qfoto/world.py`, `src/qfoto/gallery/world/`, `src/qfoto/gallery/{marks,chart,map,gallery,info,store}.js`, `gallery.css`, `src/qfoto/index.py`, `tests/test_world.py`, `tests/gallery/marks.test.mjs`, `tests/browser/map.test.mjs`, `tests/speed/measure.mjs`. The plan's `tests/gallery/world.test.mjs` became part of `marks.test.mjs`.
- **Errors:** Cut areas of land lost their closing side, which showed as false diagonal coasts (tested now). Positions kept in 32 bits missed photos at the edge of an `area:` (64 bits now). A link of the left panel led from the map back to the photos (tested now). The first version held up a slow computer for 283 ms while coming closer: the map is now cut into smaller squares, drawn larger than the screen and moved by the browser, and its names are written over several frames.
- **Verify:** `python -m pytest -q tests` 449 passed; `python -m mypy` no issues in 35 files; `node --test` gallery and browser 76 passed; screenshots light and dark looked at. `node tests/speed/measure.mjs` with 200,000 photos (112,245 with a position), fast / slowed 6 times, two runs: longest pause while the map moves 17 / 83 to 133 ms, while it comes closer 50 / 100 to 150 ms (targets 50 / 150); opened in 0.3 / 2.2 to 2.6 s. All other targets are met.

### 20261224-17-serving-and-making-albums — Serving, and making albums

- **Outcome:** `qfoto serve <Master Folder>` serves the gallery to a browser on this computer, always at `http://127.0.0.1:8367/` unless that is in use (`--port`, `--open`, `--read-only`). There, **Save** in the search box keeps a query as a smart album; **+** makes an album or a folder; **…** beside an entry changes its name, query, description, folder and place, or removes it; several photos are selected (⌘ or Ctrl, Shift, ⌘A, X) and put in an album or taken out. What is shown follows: an album renamed while it is looked at is still looked at. From the folder and with `--read-only` nothing of this is offered, and all albums work.
- **Files:** `src/qfoto/serve.py`, `src/qfoto/album_changes.py`, `src/qfoto/{cli,index,errors,lock}.py`, `src/qfoto/gallery/changes.js`, `gallery/{core,grid,gallery,albums,panel,box,info}.js`, `gallery.css`, `tests/test_serve.py`, `tests/test_albums.py`, `tests/browser/{serve.test,open}.mjs`.
- **Errors:** A gallery made by another version of qfoto was only partly made anew: the full metadata stayed as it was (all of it is now, tested). The window that removes a smart album failed on its count of photos (tested now). The message about a change covered the bar of selected photos.
- **Verify:** `python -m pytest -q tests` 477 passed; `python -m mypy` no issues in 36 files; `node --test` gallery and browser 87 passed; screenshots light and dark looked at. With 200,000 photos: first photos at 0.7 s (1.4 s slowed 6 times), a change in 0.3 to 0.4 s, an album of all 200,000 photos in 4.4 s.

### 20261224-18-what-caixa-will-use — What Caixa will use

- **Outcome:** Another program can build on qfoto without knowing its insides. `index.html#photo=<16 characters>` opens the photo after an edit, a move, a rename and a lost database, from the folder and served. `.qfoto/people.yaml` makes several names one person everywhere in the gallery, links to their page, and gives the way back. `qfoto.commands` has every command as a Python call, and also who is in the photos, with their faces and photos. A small program in the tests uses only these, and a browser walks from its pages to the gallery and back.
- **Files:** `src/qfoto/people.py`, `originals.py`, `commands.py`, `index.py`, `scan.py`, `rebuild.py`, `config.py`, `library.py`, `serve.py`; `gallery/people.js` and the scripts that show names; `docs/Using qfoto from another program.md`; `tests/test_people.py`, `test_commands.py`, `another_program.py`, `test_rebuild.py`; `tests/gallery/people.test.mjs`; `tests/browser/{people,link,box}.test.mjs`.
- **Errors:** The original fingerprint of a photo edited by another program was only in the database, so its link would not have survived a lost one. Those few are now also in `.qfoto/data/originals.json` (Rules, section 6). A new library with a setting that does not exist left an empty `.qfoto` behind; settings are now checked first.
- **Verify:** `python -m pytest -q tests` 520 passed; `python -m mypy` no issues in 39 files; `node --test` gallery and browser 104 passed. With 200,000 photos: everyone in the photos in 0.6 s, writing the people file in 0.14 s.

### 20261224-19-every-mode-end-to-end — Every mode, end to end

- **Outcome:** The gallery is tested in every way it can be opened: from the folder with the network off, served, and served read-only, each light and dark, from a phone's width to a large screen; and by keyboard and screen reader alone. Every acceptance criterion of the Requirements is matched to its tests in the table above. All speed targets are met at 200,000 photos.
- **Files:** `tests/browser/access.test.mjs`, `tests/browser/modes.test.mjs`, `tests/test_rebuild.py`; `src/qfoto/gallery/grid.js`, `gallery.js`, `map.js`, `chart.js`, `gallery.css`.
- **Errors:** Found and put right: white text on the blue by day stood out 4.0 to 1 instead of 4.5 (the blue is a little deeper now), counts were faint, some buttons were under 24 pixels; elements kept for reuse were still read out by a screen reader, in no order, and Tab could lead to a photo off the screen; the focus could stay on an element that had become another photo; in a narrow window a panel stayed over the photos after a choice; the map was drawn twice in one frame and as two layers (its longest pause was 50 to 83 ms, now 17).
- **Verify:** `python -m pytest -q tests`: 523 passed; `python -m mypy`: no issues in 39 files; `node --test` (gallery and browser): 118 passed; `pytest -m slow tests/test_speed.py`: 1 passed; axe-core 4.14 over eleven views, light and dark: no violations. Screenshots light and dark looked at.

### 20261224-20-documentation-the-mirror-and-the-completion-report — Documentation, the mirror and the completion report

- **Outcome:** Someone new gets from qfoto's README to a gallery, with the two pictures, every command, the search by example, what qfoto never does and who can open a served gallery; its commands, searches and links are followed by a test. Whoever finds a library finds `.qfoto/README.txt`, in plain text, with questions for the database that a test asks too. qfoto's repository gets the Rules and the Schema word for word. `mirror-qfoto.yml` publishes `tools/qfoto/` as Chattr's is published; a dry run against the real repository is a fast-forward, and nothing was pushed there. Caixa's README and `Development.md` tell where qfoto stands. The maintainer's testing guide is in the Completion document. After an import, scan or rebuild, qfoto says where the gallery is.
- **Files:** `tools/qfoto/README.md`, `tools/qfoto/docs/`, `src/qfoto/data/README.txt`, `src/qfoto/index.py`, `src/qfoto/cli.py`, `src/qfoto/gallery/chart.js`, `gallery/map.js`; `tests/test_documents.py`, `tests/needed.py`; `.github/workflows/mirror-qfoto.yml`, `tools/mirror/`, `tests/test_mirror.py`; `README.md`, `Development.md`; the Completion document.
- **Errors:** The project's verify command found what the tickets' own runs had not. The map threw an error when its window changed size within a moment of it moving (tested now). A helper of qfoto's tests was imported from `conftest`, which beside Chattr's tests is another file; three tests failed without the optional rawpy, where they should have skipped or counted for themselves; one click in a browser test could come in the very frame the panel was drawn anew. On a slowed computer the map coming closer took 167 ms in one run against a target of 150: it is now drawn no larger than the screen while it comes closer, and its names go straight onto it, which brings the slow frames down by about 15%. The made-up camera RAW said its colours the wrong way round, and a test had looked away; the photo is right now, and the test looks at the colours of a developed RAW.
- **Verify:** the project verify command: qfoto 533 passed, `mypy` no issues in 39 files; `node --test` (gallery and browser) 119 passed; Caixa's whole suite, qfoto's and Chattr's with it, 3,274 passed, 4 failed. The four are about scans and PDFs and fail in the same way on `working` without this branch (two of them because OCRmyPDF is not installed in the container), so the command as a whole does not end green here. `pytest -m slow tests/test_speed.py`: 1 passed; all targets met at 200,000 photos, the map coming closer at 17 ms and 133 slowed six times.

### 20261224-21-exiftool-goes-on-when-qfoto-is-killed — exiftool goes on when qfoto is killed

- **Outcome:** each exiftool looks every second whether the qfoto that started it is still there, and ends when it is not.
- **Files:** `src/qfoto/data/exiftool.config`, `tests/test_exiftool.py`.
- **Errors:** the fault itself; it had been slowing this computer while other tickets were built and measured.
- **Verify:** `python -m pytest -q tests`: 422 passed; `python -m mypy`: no issues; no exiftool left afterwards (before: 700 after some hours of work). The new tests failed before the change, for `SIGKILL` and `SIGTERM` both.

### 20261224-22-a-library-that-another-program-made-is-left-alone — A library that another program made is left alone

- **Outcome:** Before anything is written, a lock too, qfoto reads from the library's database which program made it. A library of another program, or a `.qfoto` folder with something in it and no settings, is refused by `import`, its dry run, `scan`, `rebuild` and `serve`, in words that say what to do; nothing in it changes. A library that qfoto had only begun when it was stopped, which could not be begun again before, now is. One that lost its settings says so.
- **Files:** `src/qfoto/library.py`, `intake.py`, `cli.py`; `tests/test_library.py`; the Rules, section 5; qfoto's README.
- **Errors:** the fault itself: a new library was made among another program's files, and tables added to its database. Found by asking, before the maintainer's trial, what happens in a folder that such a program already keeps.
- **Verify:** `python -m pytest -q tests`: 562 passed; `python -m mypy`: no issues in 39 files; `node --test` (gallery and browser): 119 passed. Of the new tests, 21 failed before the change. The other's folder is compared byte for byte before and after each command, with a database left in SQLite's write-ahead mode too.

### 20261224-23-long-jobs-use-every-core-but-one — Long jobs use every core but one

- **Outcome:** qfoto's import, scan and rebuild use one worker for each processor core but one, with no upper limit and at least one, unless `--workers` says otherwise; `--help` says how many that is on this computer. Caixa's Workers setting begins at the same number and can be set to all the cores. The rule is in `AGENTS.md`.
- **Files:** qfoto's `parallel.py`, `cli.py`, `tests/test_parallel.py`, `tests/big_library.py`; Caixa's `parallel.py`, `settings.py`, `collectors/pdfImport.py`, `collectors/social.py`, `tests/test_mail_service.py`; `AGENTS.md`; the Requirements, D23.
- **Errors:** none.
- **Verify:** qfoto: 569 passed, mypy clean. Caixa, the 62 test files that touch workers or settings: 942 passed, 3 failed, the same that fail on `working` without this branch. An import of 240 photos of 12 megapixels on 4 cores: 40 s with one worker, 21 with two, 15 with the usual three.

### 20261224-24-qfoto-asks-step-by-step — qfoto asks step by step

- **Outcome:** `qfoto` alone, in a terminal, asks what to do: import, open the gallery, make albums, bring a library up to date. An import asks for the library, the photos, copy or move, and a new library's settings; it then says how many photos there are, how much there is to copy and the room for it, and starts when told to. `./tools/install.sh` sets qfoto up in `.venv` inside its checkout, as Caixa's does, with a Python that pi-heif has a package for.
- **Files:** `src/qfoto/interview.py`, `src/qfoto/cli.py`, `src/qfoto/library.py`, `tools/install.sh`, `README.md`, `tests/test_interview.py`, `tests/test_install.py`; the Requirements (D28), the testing guide.
- **Errors:** `brew install python` now brings 3.15, for which pi-heif has no ready-made package, so qfoto could not be installed with it. The installer and the README ask for 3.14.
- **Verify:** `python -m pytest -q tests`: 592 passed; `python -m mypy`: no issues in 40 files. The interview was also answered in a real terminal, and the installer run from a fresh clone, twice, and refused an environment of Python 3.15.

### 20261224-25-only-what-concerns-photos-is-told — Only what concerns photos is told

- **Outcome:** nothing is said any more of files that are no photos or videos, before an import, after one, or by a scan; the log still lists them. What concerns photos is said with its reason: a photo or video qfoto cannot take in, a RAW whose JPEG is taken in, another program's photo library, a file that cannot be opened.
- **Files:** `src/qfoto/source.py`, `scan.py`, `cli.py`, `interview.py`; `tests/test_source.py`, `test_cli.py`, `test_interview.py`; the Rules, section 5.
- **Errors:** none.
- **Verify:** `python -m pytest -q tests`: 595 passed; `python -m mypy`: no issues in 40 files.

### 20261224-26-every-core-but-one-is-really-at-work — Every core but one is really at work

- **Outcome:** in a long job each worker is a process of its own, with its own exiftool, for imports, scans, thumbnails and faces. With 13 workers in a stand-in for many cores, the program that saves went from 94% of one core to 7%. A slow file has eight pieces of work for each worker behind it before anyone waits. Ctrl-C stops an import of 12-megapixel photos in 1.7 seconds, not 19, and keeps what was ready. A photo that ends its process fails alone. The messages are in plain English.
- **Files:** `src/qfoto/helper.py` (new), `parallel.py`, `intake.py`, `scan.py`, `thumbnails.py`, `faces.py`, `exiftool.py`, `video.py`, `cli.py`, `interview.py`; `tests/test_workers.py` (new).
- **Errors:** none left. Three tests stopped work that could now be over before they said so; they slow it down first.
- **Verify:** `python -m pytest -q tests`: 606 passed; `python -m mypy`: no issues in 41 files.

### 20261224-27-street-maps-of-where-the-photos-were-taken — Street maps of where the photos were taken

- **Outcome:** Wherever a photo has a position, the gallery can show streets, buildings, parks, water and the names of the streets, from the folder and without a network. `qfoto maps FOLDER`, or the menu, asks for them; import, scan and rebuild then download what is missing, and `rebuild --maps` downloads all of them again. They are kept in `.qfoto/map-cache/`. A photo's own small map opens on its street.
- **Files:** `pmtiles.py` and `streets.py` (new), `cli.py`, `commands.py`, `config.py`, `index.py`, `interview.py`, `serve.py`, `gallery/chart.js`, `gallery/map.js`, `gallery/gallery.css`, the README, the Schema and "Using qfoto from another program".
- **Errors:** The browser tests found two in the drawing: street names that never came when the map rested before its street file had arrived, and a complaint on a slow start, from the correction of the first. Both are corrected. The archive's directories were read one at a time (28 s for 310 pieces, now 20 s with three workers, and the same pieces).
- **Verify:** `python -m pytest -q tests`: 618 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 123 passed. With the live server and 64 made-up photos in 16 places: 310 pieces, 12 MB. By place: Tokyo 1.6 MB, New York 1.1, Lisbon 1.0, Faro 0.4, a Swiss valley 0.3, Yellowstone 0.1. Not tried: a library with thousands of places, a Mac, Safari and Firefox.

### 20261224-28-street-maps-come-by-themselves — Street maps come by themselves

- **Outcome:** An import, a scan and a rebuild download the street maps that are missing, without being asked, also in libraries made before. `qfoto maps --off`, the menu or `library.yaml` turns them off. Without a network one line says that the next import or scan will try again.
- **Files:** `config.py`, `streets.py`, `pmtiles.py`, `cli.py`, `interview.py`, the README, the Schema, "Using qfoto from another program", and the tests.
- **Errors:** none left.
- **Verify:** `python -m pytest -q tests`: 618 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 123 passed. With the live server: an import of 40 made-up photos brought 24 pieces, and a scan of a library without the setting brought them too.

### 20261225-01-faces-as-the-other-apps-have-them — Faces as the other apps have them

- **Outcome:** Every named face whose photo has a nested tag ending in that name is cut out, 20% larger than it is marked, into the folders of that tag under `.qfoto/faces/`, with the photo's name in the library. Without such a tag there is no picture. The detail view draws a box with the name around each face; the **Faces** button or B shows and hides them, and the choice is remembered. Faces are taken as marked on the photo as it is seen. The next scan or import of an older library removes the earlier pictures and makes the new ones.
- **Files:** `faces.py`, `regions.py`, `convert.py`, `naming.py`, `index.py`, `intake.py`, `scan.py`, `rebuild.py`, `commands.py`, `gallery/detail.js`, `gallery.js`, `gallery.css`, the Schema, the README, "Using qfoto from another program", and the tests.
- **Errors:** found and put right on the way: a scan after an update left the details of unchanged photos in the earlier form; they are written again now.
- **Verify:** `python -m pytest -q tests`: 616 passed; `python -m mypy`: no issues in 43 files; `node --test` on the gallery: 124 passed. 480 faces of 240 photos of 12 megapixels were cut in 6 s by 3 workers.

---

## Errors and deviations

- **20261224-01-a-place-of-its-own-for-qfoto**: `git subtree add` makes its commit without the repository's hook, and took the container's own identity; corrected before anything was pushed, and the checkout's identity set to the maintainer's.
- **20261224-02-made-up-photos-a-small-family-and-a-very-large**: the HEIC writer drops the turn phones put in the file, so the script writes that property itself; without it, the family would have hidden the very case that goes wrong with real phones.
- **20261224-03-the-database-and-the-settings**: YAML's "block or flow as it fits" put each setting in braces; each value is now written on its own.
- **20261224-04-the-index-and-a-bare-gallery**: browsers stop short of a page tall enough for 200,000 large photos, so beyond 8 million pixels the page is shorter than its photos and the grid keeps the difference (tested at 33 million). Photos on their way showed the browser's broken-picture frame; now they appear only when they are there. Lines were always lower than the size asked for; they now go to whichever side is nearer.
- **20261224-05-the-speed-trial**: what the tuning changed, and what each step gained: thumbnails are now asked for while scrolling at any speed a person can follow (12 screens a second: from all blank to none); a few in each frame, nearest first (pauses after a change of speed); places that leave the screen are kept and used again (longest pause in flicks from about 180 to 130 ms, slowed); the browser is asked once a frame where the page is, before anything changes (scripts from 20 to 6 ms a frame, slowed); large thumbnails come two at a time and stop when the page moves. Adding photos beyond the screen more slowly gained nothing and was taken out again.
- **20261224-06-dates-names-and-collisions**: none left. Settled on the way, and not said in the Rules: a day whose time is blank keeps the day; an impossible offset is dropped and the date kept; a time without seconds gives `(2019-07-04) 18-30 <original name>`; a name that would be longer than 255 bytes is cut; a partly dated name is not given its date twice.
- **20261224-07-import-copy-move-duplicates-and-the-log**: stopped between a photo's rows and the removal of its original, a move left the sidecar behind: sidecars now go first, and go too when the photo is found to be there already. A photo that says another original than its own hash was taken in twice: photos are now recognized by either.
- **20261224-08-jpegs-from-heic-raw-and-tiff**: exiftool tells how many files it updated where it tells its errors; only real errors count now. A RAW held on its side was taken for one its camera had turned: the RAW's own stored size now decides.
- **20261224-09-reading-all-the-metadata**: photo sizes were asked for by a name exiftool did not give; reading the expected rows showed it. A name that a second program gives the same face was lost; it is a conflict now.
- **20261224-10-thumbnails-video-stills-and-face-pictures**: the colour profile made by Pillow carries the time, so thumbnails differed from run to run: its time is fixed now. Stopped after the photos were in but before the faces or the gallery, a second import did not make up for it: it does now, and both are among the steps where the test stops an import.
- **20261224-11-scan-and-rebuild**: when the first photo of an import failed at its rows, the import's own row went with it and every later photo failed: fixed, with a test. Faces of the same size were chosen by the photo's number, so a rebuilt library could choose others: now by fingerprint.
- **20261224-12-the-query**: none that lasted.
- **20261224-13-the-left-panel-the-search-box-and-the-address**: three things made the slowed computer miss its target, and were changed: photos were put in order by comparing them one by one, captions were joined in the browser, and what is above and below the screen was drawn at once.
- **20261224-14-the-metadata-panel-and-the-detail-view**: the frame around a chosen photo took the second of two clicks, so that a double click did nothing; found by the browser tests, and every click is now the photo's own.
- **20261224-15-smart-albums-and-albums**: none left. Redrawing the panel for every count would have held up a filtered gallery; only the number itself is written now.
- **20261224-16-the-map**: Cut areas of land lost their closing side, which showed as false diagonal coasts (tested now). Positions kept in 32 bits missed photos at the edge of an `area:` (64 bits now). A link of the left panel led from the map back to the photos (tested now). The first version held up a slow computer for 283 ms while coming closer: the map is now cut into smaller squares, drawn larger than the screen and moved by the browser, and its names are written over several frames.
- **20261224-17-serving-and-making-albums**: A gallery made by another version of qfoto was only partly made anew: the full metadata stayed as it was (all of it is now, tested). The window that removes a smart album failed on its count of photos (tested now). The message about a change covered the bar of selected photos.
- **20261224-18-what-caixa-will-use**: The original fingerprint of a photo edited by another program was only in the database, so its link would not have survived a lost one. Those few are now also in `.qfoto/data/originals.json` (Rules, section 6). A new library with a setting that does not exist left an empty `.qfoto` behind; settings are now checked first.
- **20261224-19-every-mode-end-to-end**: Found and put right: white text on the blue by day stood out 4.0 to 1 instead of 4.5 (the blue is a little deeper now), counts were faint, some buttons were under 24 pixels; elements kept for reuse were still read out by a screen reader, in no order, and Tab could lead to a photo off the screen; the focus could stay on an element that had become another photo; in a narrow window a panel stayed over the photos after a choice; the map was drawn twice in one frame and as two layers (its longest pause was 50 to 83 ms, now 17).
- **20261224-20-documentation-the-mirror-and-the-completion-report**: The project's verify command found what the tickets' own runs had not. The map threw an error when its window changed size within a moment of it moving (tested now). A helper of qfoto's tests was imported from `conftest`, which beside Chattr's tests is another file; three tests failed without the optional rawpy, where they should have skipped or counted for themselves; one click in a browser test could come in the very frame the panel was drawn anew. On a slowed computer the map coming closer took 167 ms in one run against a target of 150: it is now drawn no larger than the screen while it comes closer, and its names go straight onto it, which brings the slow frames down by about 15%. The made-up camera RAW said its colours the wrong way round, and a test had looked away; the photo is right now, and the test looks at the colours of a developed RAW.
- **20261224-21-exiftool-goes-on-when-qfoto-is-killed**: the fault itself; it had been slowing this computer while other tickets were built and measured.
- **20261224-22-a-library-that-another-program-made-is-left-alone**: the fault itself: a new library was made among another program's files, and tables added to its database. Found by asking, before the maintainer's trial, what happens in a folder that such a program already keeps.
- **20261224-23-long-jobs-use-every-core-but-one**: none.
- **20261224-24-qfoto-asks-step-by-step**: `brew install python` now brings 3.15, for which pi-heif has no ready-made package, so qfoto could not be installed with it. The installer and the README ask for 3.14.
- **20261224-25-only-what-concerns-photos-is-told**: none.
- **20261224-26-every-core-but-one-is-really-at-work**: none left. Three tests stopped work that could now be over before they said so; they slow it down first.
- **20261224-27-street-maps-of-where-the-photos-were-taken**: The browser tests found two in the drawing: street names that never came when the map rested before its street file had arrived, and a complaint on a slow start, from the correction of the first. Both are corrected. The archive's directories were read one at a time (28 s for 310 pieces, now 20 s with three workers, and the same pieces).
- **20261224-28-street-maps-come-by-themselves**: none left.
- **20261225-01-faces-as-the-other-apps-have-them**: found and put right on the way: a scan after an update left the details of unchanged photos in the earlier form; they are written again now.

---

## Bugs found

None recorded.

---

## Testing guide for human testers

Run `(not named in Requirements)` first and confirm it passes, then walk through each
ticket below by hand.

### 20261224-01-a-place-of-its-own-for-qfoto — A place of its own for qfoto

- Try: `git subtree add` brought in the qfoto repository's commit (README and MIT licence), unchanged, from a clone with its whole history.
- Try: `tools/mirror/mirror-chattr.sh --prefix tools/qfoto --dry-run` against the qfoto repository reports a fast-forward; nothing is pushed.
- Try: `pip install -e tools/qfoto` works in an environment without Caixa and Chattr, and `qfoto --version` and `qfoto --help` answer.
- Try: Its tests run on their own and in Caixa's suite (`testpaths`); mypy is strict and clean.
- Try: `NOTICE` names qfoto, its licence and what it installs.

### 20261224-02-made-up-photos-a-small-family-and-a-very-large — Made-up photos: a small family and a very large library

- Try: The small family has JPEG, HEIC, PNG, WebP, GIF, TIFF and RAW files, and videos; what the container cannot make is said, and how it is stood in for.
- Try: Between them they hold all 67 tags in EXIF, IPTC and XMP, sidecars, nested tags in every scheme, conflicting captions, a named face at each of the eight orientations, places with and without a position, duplicates, and full, partial, missing and impossible dates.
- Try: An expected-results file lists each photo's folder, name and values.
- Try: The very large library has 200,000 photos in the database's form, with thumbnails, made in a few minutes and never committed.
- Try: The same script gives the same files every time; no real person, photo or place of a real life is in them.

### 20261224-03-the-database-and-the-settings — The database and the settings

- Try: The Schema's conformance checks 1 to 12 pass.
- Try: A version 1 and a version 2 database are brought to version 3 with nothing lost.
- Try: Every key of `library.yaml` is read and written back, with the comments that explain them.
- Try: A second qfoto on the same library says so and stops; a lock left by one that crashed does not block the next.
- Try: When qfoto is done, the database is one file that opens from a read-only folder.
- Try: A Python whose SQLite is older than 3.37 is told so in plain words.

### 20261224-04-the-index-and-a-bare-gallery — The index and a bare gallery

- Try: `index.html` at the root of the Master Folder opens from the folder and shows the photos at their own proportions, newest first, with a slider for their size.
- Try: Only the photos near the screen are in the page, wherever it is scrolled.
- Try: A photo's full metadata is not in the index, but in pieces loaded when asked for.
- Try: Writing the index again after a small change rewrites only the pieces that changed.
- Try: Nord, light and dark.
- Try: The page asks for nothing outside the folder.

### 20261224-05-the-speed-trial — The speed trial

- Try: The measurements of R4 are a test that can be run again, and its results are written on this ticket.
- Try: Small thumbnails of at least two sizes and qualities are compared for speed, sharpness on a high-resolution screen, and space.
- Try: Each tuning step is noted with what it gained.
- Try: The targets in R4 and the thumbnail specification in the Rules are updated to what was agreed.
- Try: The maintainer has tried it on a Mac, in Safari too, and said to go on.

### 20261224-06-dates-names-and-collisions — Dates, names and collisions

- Try: The parser passes its table of at least 20 date strings, valid and invalid.
- Try: Every naming case in the Rules, section 10, passes, partial dates included.
- Try: The results are the same under other system languages and time zones.
- Try: 50 files with one name and 10 workers: none lost, none overwritten.
- Try: Names that differ only in case do not overwrite each other on a disk that ignores case.

### 20261224-07-import-copy-move-duplicates-and-the-log — Import: copy, move, duplicates and the log

- Try: The small family ends in exactly the folders and names its expected results list.
- Try: After a copy, the source is byte for byte what it was.
- Try: After a move, only what the library holds byte for byte is gone from the source; sidecars go with their photos.
- Try: Importing again adds nothing, also after a photo in the library was edited.
- Try: Stopped at each step in turn and run again, it ends as if it had not been stopped.
- Try: `--dry-run` says what would happen and writes nothing.
- Try: Every file is transferred, skipped with a reason or failed with an error, in the summary and in the CSV log.
- Try: exiftool is started once for each worker, not once for each photo; when it is missing, that is said once, with how to install it.

### 20261224-08-jpegs-from-heic-raw-and-tiff — JPEGs from HEIC, RAW and TIFF

- Try: Each converted photo is full size, upright, quality 95, with its own colour profile, its metadata and the source's fingerprint.
- Try: A RAW gives its camera's full-size JPEG when it has one, else is developed by `rawpy`, else is left and reported.
- Try: Of a RAW and JPEG pair, only the JPEG is taken, and the RAW is reported as left.
- Try: No original of a converted photo is ever removed, also in a move; the summary says how many and where.
- Try: The same HEIC taken in again is recognized.
- Try: Faces marked in a turned photo are in the right place in the JPEG.

### 20261224-09-reading-all-the-metadata — Reading all the metadata

- Try: Conformance check 13 passes: all 67 tags, a photo with only XMP, and one with a sidecar.
- Try: Each value's source is recorded, and values that disagreed are kept.
- Try: Which tag feeds which column is data (`cx_value_sources.json`), and every `cx_` column is in it.
- Try: A video dated only in UTC uses the zone in the video, else the library's.
- Try: A photo that cannot be read is reported, and the others are read.

### 20261224-10-thumbnails-video-stills-and-face-pictures — Thumbnails, video stills and face pictures

- Try: The thumbnail cases in the Rules, section 10, pass; no thumbnail carries metadata.
- Try: A named face at each of the eight orientations gives an upright picture of that face, also from a converted photo.
- Try: Up to 12 of the largest faces for each person, cut from the full-size photo with some space around them.
- Try: A person with no marked face has none, and nothing is guessed.
- Try: Without FFmpeg, a video has a plain tile, and that is said once.
- Try: Deleting the thumbnails or faces and scanning makes them again.

### 20261224-11-scan-and-rebuild — Scan and rebuild

- Try: Every row of the scan table in the Rules, section 6, has a test.
- Try: A photo in `Undated/` given a date by exiftool is in its dated folder after a scan, with the same link, in the same albums; nothing else is moved.
- Try: In a folder qfoto did not make, no file is moved unless `file_undated` is on.
- Try: A second scan with nothing changed writes nothing.
- Try: With the drive missing, nothing is deleted.
- Try: `rebuild` gives the same canonical dump, and keeps the old database until the new one is complete.

### 20261224-12-the-query — The query

- Try: One file of queries and expected photos covers every row of the query table and the notes under it.
- Try: Each result matches a separate count over the same photos.
- Try: Capitals and accents make no difference.
- Try: A query that cannot be read says which part, and changes nothing.
- Try: Reading a query and writing it again gives the same query.
- Try: The query targets of R4 are met, captions included.

### 20261224-13-the-left-panel-the-search-box-and-the-address — The left panel, the search box and the address

- Try: Dates, people, tags as a tree, places, cameras by maker and model, photos and videos, and undated, each folding, each hidden when empty.
- Try: A click writes the query and ⌘-click or Ctrl-click adds to it, and what is found matches the count shown.
- Try: Counts follow the current query.
- Try: Each part of the query can be removed from the search box; fields and values are suggested.
- Try: Back, forward, reloading and opening the address again show the same photos.
- Try: Both panels can be hidden, and the gallery remembers.
- Try: Speed measured again, and no target is lost.

### 20261224-14-the-metadata-panel-and-the-detail-view — The metadata panel and the detail view

- Try: Every value the Schema holds for a photo can be seen, in plain words; values the query knows lead to the photos that share them.
- Try: Where sources disagreed, it says so and shows the others.
- Try: The detail view shows the large thumbnail at once and then the file itself, with its neighbours made ready.
- Try: Every key in R12 works, in the detail view and the gallery; Escape returns to the same place.
- Try: A video plays where the browser can; what cannot be shown has its large thumbnail and a link to the file.
- Try: Speed measured again, and no target is lost.

### 20261224-15-smart-albums-and-albums — Smart albums and albums

- Try: A smart album opened from the folder shows what its query finds now.
- Try: `albums.yaml` is written after each change, holds one readable entry for each, and brings all of them back after `rebuild`.
- Try: Albums keep their photos through edits, renames, moves and a rebuild.
- Try: Folders of albums and smart albums, in their order.
- Try: The counts of 30 smart albums at 200,000 photos never hold up the gallery.
- Try: `album:` finds an album's photos.

### 20261224-16-the-map — The map

- Try: The map shows exactly the current query's photos that have a position, and says how many have none.
- Try: It works from the folder with the network off.
- Try: Photos near each other are one mark with a number, which opens as the map comes closer.
- Try: A click on a mark, or **Show these**, narrows the gallery by `area:`.
- Try: The map's data is made by a script from the public domain files, credited, and adds no more than about 8 MB to a library.
- Try: 50,000 positions move and zoom without holding up the page; speed is measured again.

### 20261224-17-serving-and-making-albums — Serving, and making albums

- Try: It listens on this computer's own address only, and refuses requests made for another name or by another site.
- Try: Nothing outside the Master Folder is served, by any path; the database and logs are not served.
- Try: No script runs but qfoto's own.
- Try: The current query is saved as a smart album, renamed, changed, moved and removed; an album is made and photos put in and taken out.
- Try: From the folder and with `--read-only`, none of that is offered, and all albums work.
- Try: Videos can be moved through.

### 20261224-18-what-caixa-will-use — What Caixa will use

- Try: `index.html#photo=<fingerprint>` opens the photo from the folder and served, after an edit, a move, a rename and a rebuild; the first 16 characters are enough.
- Try: `people.yaml` joins names into one person in the panel and in `person:`, shows the name to show, and links to their page; the way back is shown when it is given.
- Try: Without `people.yaml` everything works as before.
- Try: Import, scan, rebuild and the list of a person's photos and faces are Python calls with progress, cancelling, a workers setting and a result.
- Try: A small program in the tests uses only these, as Caixa will.
- Try: Each promise is written down in qfoto's own docs, with how a change to it would be versioned.

### 20261224-19-every-mode-end-to-end — Every mode, end to end

- Try: Import, scan and the whole gallery, from the folder and served, in light and dark, with no error and no request to anywhere else.
- Try: Everything can be done by keyboard, with the focus always visible, and named for a screen reader.
- Try: It fits a small laptop's width.
- Try: Without scripts, `index.html` says what the folder is, how it is arranged and where the database is.
- Try: All speed targets are met at 200,000 photos.
- Try: Each acceptance criterion in the Requirements is matched to a passing test, listed here.

### 20261224-20-documentation-the-mirror-and-the-completion-report — Documentation, the mirror and the completion report

- Try: qfoto's `README.md` takes someone new from installing it to their gallery.
- Try: A note in `.qfoto/` tells an heir what the folder is and how to read it without qfoto.
- Try: Caixa's README and `Development.md` are up to date.
- Try: A workflow mirrors `tools/qfoto/` as Chattr's is mirrored; how to make its token is written down, and the maintainer has added it or been told it is waiting.
- Try: A testing guide for the maintainer's own photos, in Safari and Firefox too.
- Try: The project verify command passes, and the completion report is written.

### 20261224-21-exiftool-goes-on-when-qfoto-is-killed — exiftool goes on when qfoto is killed

- Try: Every exiftool ends within seconds of qfoto being killed, whatever killed it.
- Try: An exiftool that is working, or waiting for work while qfoto lives, is not disturbed.
- Try: After the whole test suite no exiftool is left.

### 20261224-22-a-library-that-another-program-made-is-left-alone — A library that another program made is left alone

- Try: A `.qfoto` folder with anything in it and no `library.yaml` is refused by import, scan and a dry run, in words that say what to do, and nothing in it changes.
- Try: A complete library that another program made is refused by every command, and nothing in it changes: not its database, not by a lock.
- Try: A library that qfoto had only begun to make when it was stopped is made anew without asking.
- Try: qfoto's own libraries open as before, those of an older version too.

### 20261224-23-long-jobs-use-every-core-but-one — Long jobs use every core but one

- Try: Unless told otherwise, qfoto's import, scan and rebuild use one worker for each core but one, with no upper limit, and at least one.
- Try: Caixa's Workers setting begins at the same number, and can be set to all the cores of any computer.
- Try: The rule is in `AGENTS.md`, for every contributor.

### 20261224-24-qfoto-asks-step-by-step — qfoto asks step by step

- Try: `qfoto` alone, in a terminal, asks what to do; an import asks for the library, the photos, copy or move, and the settings of a new library, each with a usual answer where there is one.
- Try: Before anything is written it says what will be done, with how many photos, how much there is to copy and how much room there is; saying no leaves nothing behind.
- Try: A move is never the answer to an empty line.
- Try: A wrong answer is explained and asked again. Paths can be typed, quoted, or dragged into the window.
- Try: The number of workers is never asked.
- Try: In a script, where nobody can answer, `qfoto` alone shows its usage as before; every command stays as it is.
- Try: `./tools/install.sh` in a checkout installs exiftool, FFmpeg and qfoto in `.venv`, with a Python that all of qfoto's packages exist for.

### 20261224-25-only-what-concerns-photos-is-told — Only what concerns photos is told

- Try: Nothing is said of files that are no photos or videos: not before an import, nor after one, nor by a scan. The log still lists them.
- Try: What does concern a photo or video is said, each with its reason: one that cannot be opened, one of a kind qfoto does not take in, a RAW whose JPEG is taken in, another program's photo library.

### 20261224-26-every-core-but-one-is-really-at-work — Every core but one is really at work

- Try: In a long job each worker is a process of its own, for imports, scans, thumbnails and faces.
- Try: Its speed grows with the workers: the stand-in for many cores no longer meets the limit of one core.
- Try: One slow file does not leave the others waiting.
- Try: Ctrl-C stops an import within seconds, and what was ready is kept.
- Try: What is said about stopping is plain English.

### 20261224-27-street-maps-of-where-the-photos-were-taken — Street maps of where the photos were taken

- Try: `qfoto maps` downloads street maps of the places photos were taken, and only those, into `.qfoto/map-cache/`.
- Try: Nothing is downloaded unless its owner asked for street maps; then imports, scans and rebuilds get what is missing.
- Try: `qfoto rebuild --maps` downloads all of it again, as the map is today.
- Try: The gallery shows them with nothing running and no network; the small map opens at the street.
- Try: Without a network, the import, scan or rebuild itself does not fail.
- Try: OpenStreetMap is credited on the map.

### 20261224-28-street-maps-come-by-themselves — Street maps come by themselves

- Try: An import, a scan and a rebuild download the street maps that are missing, without being asked.
- Try: A library made before this gets them too.
- Try: They can be turned off, and on, by the command and the menu.
- Try: Without a network the work itself is done, and one line says that the maps come later.
- Try: The README says where the maps come from. No test downloads real maps.

### 20261225-01-faces-as-the-other-apps-have-them — Faces as the other apps have them

- Try: Every named face whose photo has a nested tag ending in that name is cut out, about 20% larger, into the
- Try: A name without such a tag has no picture.
- Try: A face is in its place at every orientation, taken as marked on the photo as it is seen; a conversion
- Try: The pictures follow the photos: a tag, a name, a place or a photo that changes changes them; what is no
- Try: The detail view draws a box with the name around each face, also when the photo is made larger or moved.
- Try: Cutting shares its work among the workers, and says how far it is.

---

## Backlog

In this version:

- Editing a photo's metadata, or deleting photos, from the gallery.
- Use from other devices or by other people, and the accounts that needs.
- Converting videos, or joining a Live Photo's clip to its picture.
- Importing from the browser: importing is a command here, and a screen in Caixa in the second project.

Not at all:

- Keeping HEIC or RAW originals in the library.
- Reading other programs' private databases or export files.
- Recognizing faces. qfoto uses only the faces already marked and named in the photos.
- Linking to photos kept outside the Master Folder, or sharing one library with another program.


