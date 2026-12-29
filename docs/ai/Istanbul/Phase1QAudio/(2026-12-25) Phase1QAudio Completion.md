---
hierarchy:
- Istanbul
- Phase1QAudio
last_reviewed: 2026-12-29
status: complete
origin_branch: working
execute_branch: 2026-Istanbul/Phase1QAudio
---

# Phase1QAudio Completion

Focus: qaudio, an open source tool for the music and spoken word people keep: files them into vaults, each with a purpose of its own, and makes pages to search, read about and play them, with nothing running; it runs on its own, and Caixa will call it, as it calls qfoto for photos

Verify command (Requirements *Testing requirements*): `(cd tools/qaudio && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy) && node --test 'tools/qaudio/tests/page/*.test.mjs' 'tools/qaudio/tests/browser/*.test.mjs' && PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly`

Its run on 2026-12-25, in the development container, the parts that need nothing of each other side by side:

| | Passed | Failed |
| --- | --- | --- |
| qaudio, Python, in an environment without Caixa, Chattr and qfoto | 600 | 0 |
| qaudio's page, in Node and Chromium | 171 | 0 |
| qaudio's types | 68 files | 0 |
| Caixa's whole Python suite, qaudio's and qfoto's in it | 4,096 (75 skipped) | 4, which fail without this project too |

The four: `test_library_analyze` (a scan read by OCR), two of `test_perf_pdf_ai` (OCR is not installed in the container) and
`test_pdf_family` (two builds of a made-up PDF are not byte for byte the same). The first full run found one test of qaudio that
could not be loaded beside Caixa's; it was corrected, and everything ran again.

**Speed,** with 100,000 songs, the middle of three runs, and in brackets with the browser slowed six times: the first artists after 344 ms (818), a
change of the search 18 (128), an artist's page 17 (133), sound after a click 17 (82), silence between two songs 0.3 ms from the folder
and none with the service. 6,000 songs of 17 GB were imported in 57 s on four cores, and scanned again in 0.5 s.

**Not tried:** a real library, real old radio, a real file of Apple Music, the real sources of texts and pictures (this container cannot
reach them), anything on a Mac, Safari and Firefox. One acceptance criterion is open for that reason: the maintainer's own library of about 60 GB.
The [testing guide](<(2026-12-25) Phase1QAudio Testing guide.md>) leads through all of it.

### Where it departs from the Requirements

- **Tags (D4):** qaudio reads ID3, MP4 and Vorbis tags itself, and leaves other kinds to tinytag, which joins names that must stay apart.
- **Loudest point (R11):** the loudest sample is kept, not the peak between samples. The page leaves a decibel free for the difference.
- **One more file,** `.qaudio/imports.jsonl`: when each song came in and what it was converted from, so that a rebuild loses neither.
- **Playlists:** qaudio writes into a playlist file by which sound it knows each song it found. Nothing else in the file changes.
- **Opened from the folder,** what was played, heard and left is remembered by that browser alone. The served page has another address, and cannot
  take it over.
- **The list *To check*** is in the command and on the served page, not on the page opened from the folder, which could not write an answer.

---

## Since then

Closed on 2026-12-29. The maintainer made a vault of more than 700 artists and ran whole look-ups with the real sources, which these results do not repeat.
What came of it:

- Look-ups work on several artists at once and use all that the sources allow. A list says who has no photo or text, and why. There are more ways to a
  picture, one can be dropped onto an artist, and an artist without any gets the cover of an album.
- The first page is a dashboard, the left side says how many there are of everything, and songs are dragged onto playlists.
- Old radio stands by its artist, then by date and title. A show has its picture from its own files. A scan files earlier episodes so too.
- `qaudio serve --stop` ends the player from any window. An update while qaudio runs no longer breaks its page.

**Not yet tried by the maintainer, as far as this report knows:** Safari and Firefox, and the file names of real old radio.

The checks on 2026-12-29, in the development container:

| | Passed | Failed |
| --- | --- | --- |
| qaudio, Python | 710 | 0 |
| qaudio's page, in Node and Chromium | 202 | 0 |

---

## Tickets

### 20261225-01-a-place-of-its-own-for-qaudio — A place of its own for qaudio

- **Outcome:** `tools/qaudio/` is a package that installs by itself: `qaudio --version` and `--help` answer with Caixa, Chattr, qfoto and mutagen out of reach. Four modules are qfoto's but for the name, and a test of Caixa's fails when one is changed without the other; more follow as they are needed. The workflow that mirrors it is there. A rehearsal against the real, empty repository would push.
- **Files:** `tools/qaudio/` (`pyproject.toml`, `README.md`, `LICENSE`, `src/qaudio/`, `tests/`), `pyproject.toml`, `NOTICE`, `.github/workflows/mirror-qaudio.yml`, `tools/mirror/README.md`, `README.md`, `tests/test_mirror.py`, `tests/test_shared_with_qfoto.py`.
- **Errors:** none.
- **Verify:** qaudio's tests 7 passed, `mypy` no issues in 8 files; `tests/test_shared_with_qfoto.py` 4 passed; `tests/test_mirror.py` passed; mirror rehearsal: "would push".

### 20261225-02-made-up-sounds-a-small-family-and-a-very-large — Made-up sounds: a small family and a very large vault

- **Outcome:** a script makes a music folder (32 files) and a radio folder (9): MP3 with ID3v1, 2.2, 2.3 and 2.4, AAC, Apple Lossless, FLAC, WAV, AIFF, WMA, Ogg Vorbis, Opus, WavPack and bare AAC; one album that says everything in every kind of tag; many artists, two discs, guests, three spellings of one band; nonsense values, a buyer's name, a protected song, the same sound twice; episodes with their dates in a tag, a title, a file's name, and nowhere. Beside each stand the values it should give and its place in a vault. They are the same on every run, made in under two seconds. A vault of 100,000 recordings of 5,000 artists is made in 12 seconds.
- **Files:** `tools/qaudio/tests/` (`audio_family.py`, `large_vault.py`, `conftest.py`, `test_family.py`).
- **Errors:** the large vault first had 52 recordings too few, from rounding.
- **Verify:** qaudio's tests 58 passed.

### 20261225-03-purposes-the-database-and-settings — Purposes, the database and settings

- **Outcome:** the Schema and the Rules are written, and kept with the tool. The tables are the Schema's word for word, and the Schema says for every value where it comes from; tests hold them together. `music` and `spoken` are descriptions a vault carries its own copy of; where files go is a list of patterns in them. Settings are read and written whole, and a wrong one is named. A vault can be made, opened to work or to look, and made anew beside the old one; one qaudio at a time; folders kept by iTunes, Apple Music, Apple Photos or qfoto are left alone, but for Apple Music's when used where it lies. The vaults of a library are found.
- **Files:** `tools/qaudio/docs/`, `src/qaudio/` (`schema.py`, `database.py`, `purposes.py`, `config.py`, `vault.py`, `library.py`, `data/`), `tests/`, the Requirements (where the companions are).
- **Errors:** none.
- **Verify:** qaudio's tests 54 passed, `mypy` no issues in 14 files; `tests/test_shared_with_qfoto.py` 5 passed.

### 20261225-04-the-index-and-a-bare-player — The index and a bare player

- **Outcome:** a vault's page opens from its folder and shows artists, an artist's albums and songs, albums and all songs, and plays them. The next song begins a hair before the last one ends, and browsing does not stop the sound. Only the lines and pictures near the screen are in the page. A change rewrites only the data files it touches; at 100,000 recordings all are made in 2.7 s, and one change is written in 0.3 s. `#recording=<fingerprint>` leads to a recording where it belongs. A short note, `README.txt`, says what the folder is.
- **Files:** `src/qaudio/index.py`, `src/qaudio/data/README.txt`, `src/qaudio/page/` (13 files), `tests/test_index.py`, `tests/page/` (4), `tests/browser/` (3), `tests/large_vault.py`.
- **Errors:** the player that had just finished was made ready for the song after next before its last 12 ms had been heard. The test for the gap found it; it now waits.
- **Verify:** `pytest tests` 65 passed; `mypy` clean; `node --test tests/page` 17 passed; `node --test tests/browser` 12 passed; screenshots looked at, light, dark and at a telephone's width.

### 20261225-05-the-speed-trial — The speed trial

- **Outcome:** every target of R4 is met at 100,000 recordings, most with much room. In milliseconds, on a fast computer / slowed six times: first artists on the screen 263 / 1,129; the list after a change of the query 14 / 98; an artist's page 17 / 107; an album's page 8 / 51; the sound after a click 22 / 125; longest pause while scrolling 17 / 50; silence between two songs 0.3 / 0.3. The query and the finding are written, for the fields that the index itself can answer; the box to type in comes with ticket 11.
- **Files:** `src/qaudio/page/query.js`, `search.js`, `views.js`, `store.js`, `tests/speed/measure.mjs`, `tests/page/query.test.mjs`, `tests/page/search.test.mjs`.
- **Errors:** none. The first visit to an artist took 249 ms slowed; what it needs is now made ready while the page rests.
- **Verify:** `node tests/speed/measure.mjs <vault>`: no target missed; `node --test tests/page` 27 passed.

### 20261225-06-what-a-file-is-its-sound-and-its-tags — What a file is: its sound and its tags

- **Outcome:** qaudio tells what sounds in a file by what is inside it, knows a recording by the bytes of its sound, recognizes a protected file, and reads every value of R6 from ID3 (2.2 to 2.4, and version 1), MP4, Vorbis, WMA, WAV and AIFF tags, each with the tag it came from and what disagreed. An episode's date and title are also read from the title and the file's name.
- **Files:** `tools/qaudio/src/qaudio/`: `sound.py`, `mpeg.py`, `raw.py`, `tags.py`, `dates.py`, `names.py`, `ffmpeg.py`, `data/genres.txt`; `tests/test_sound.py`, `test_raw.py`, `test_tags.py`, `test_dates.py`; the Rules, the Schema document, and D4 in the Requirements.
- **Errors:** tinytag joins tags that must stay apart, so qaudio reads ID3, MP4 and Vorbis tags itself; D4 says so now. The made family lacked the sorting names of ID3v2.3, which mutagen leaves out and other programs write; corrected.
- **Verify:** `python -m pytest -q tests`: 206 passed. `python -m mypy`: no issues in 22 files.

### 20261225-07-import-copy-move-or-where-it-lies — Import: copy, move, or where it lies

- **Outcome:** `qaudio import` copies or moves audio into a vault, or takes a folder in where it lies; `qaudio scan` finds what was changed by hand. Every file is read and placed before anything is written. 6,000 songs (17 GB) came in within a minute on 4 cores.
- **Files:** `parallel.py`, `helper.py`, `naming.py`, `everyone.py`, `filing.py`, `rows.py`, `source.py`, `reading.py`, `importer.py`, `scan.py`, `telling.py`, `cli.py`, `data/schema/1.sql` (`sound_bytes`), the Schema and Rules documents, their tests.
- **Errors:** A recording that was missing and came again was named as if its own old path were taken; an answer to Ctrl-C given in the last moment of the reading was not heeded. Both corrected, with tests.
- **Verify:** `pytest tests` 265 passed; `mypy` without complaint.

### 20261225-08-conversion-and-loudness — Conversion and loudness

- **Outcome:** What browsers cannot play is converted on its way in: Apple Lossless, WAV and AIFF to FLAC with the same samples, the rest to AAC, with all tags and the cover. A folder used where it lies gets playable copies in `.qaudio/playable/`. After an import each recording and album is heard once, and the page plays them at an even volume.
- **Files:** `carry.py`, `convert.py`, `playable.py`, `loudness.py`, `ffmpeg.py`, `importer.py`, `scan.py`, `rows.py`, `telling.py`, `cli.py`, `data/schema/1.sql` (`plays_as_it_is`, `loudness_measured_at` of albums), `page/store.js`, `page/queue.js`, `page/page.js`, the Rules and Schema documents, their tests.
- **Errors:** An album was not measured again when one of its songs got another sound; corrected, with a test.
- **Verify:** `pytest tests` 289 passed; `mypy` without complaint; page tests 29 and browser tests 12 passed.

### 20261225-09-names-brought-together — Names brought together

- **Outcome:** One artist is one, however written: by the same letters, by the same MusicBrainz number (also when the two were in the vault before), or by the owner's word in `.qaudio/names.yaml`: `same`, `different`, `several`, `links`. An answer is followed at the next import or scan, and can be taken back; the albums follow, and no file moves for it. What is only probably one is listed, and `qaudio names` goes through it with one key for each answer.
- **Files:** new `answers.py`, `bring.py`; changed `everyone.py`, `filing.py` (`meet` before `plan`), `importer.py`, `scan.py`, `rows.py`, `vault.py`, `cli.py`, `telling.py`, `1.sql` (`names_said`), the Schema and the Rules.
- **Errors:** Comparing 20,000 names took 34 seconds at first; by what they have in common without one letter it takes under 3.
- **Verify:** `python -m pytest -q tests`: 308 passed; `python -m mypy`: no issues in 39 files.

### 20261225-10-covers-scan-and-rebuild — Covers, scan and rebuild

- **Outcome:** Every song and album has its cover: from the file, or from the picture beside it, which an import now brings along as `cover.jpg`. Each different picture is kept once in two sizes. A scan files what was in `Unsorted` or `Undated` and says more now, and every album knows its folder. `qaudio rebuild` makes the database again from the files; when each song came in and what it was converted from is kept in the new `imports.jsonl`. A converted song whose tag is corrected no longer forgets what it was made from.
- **Files:** new `covers.py`, `arrivals.py`, `rebuild.py`; changed `scan.py`, `importer.py`, `rows.py`, `filing.py`, `playable.py`, `source.py`, `tags.py`, `cli.py`, `telling.py`, `1.sql` (`cx_picture`, `cover_in_file`), the Schema, the Rules, the note in `.qaudio`.
- **Errors:** None that lasted.
- **Verify:** `python -m pytest -q tests`: 324 passed; `python -m mypy`: no issues in 42 files. With 6,000 songs (17 GB) on four cores: import 57 s, 500 new covers 8 s, a scan with nothing new 0.5 s, a rebuild 31 s.

### 20261225-11-browsing-and-search — Browsing and search

- **Outcome:** The page has a first page (what is new, everyone), artists, albums, songs, genres and decades with their years; a query narrows any of them, and by itself is a page of everything it finds. Lists are sorted by a click on a column. Letters stand along long lists. Genre, artist and album can stand side by side above the songs. The search box shows the query as tags; while one types, artists, albums and songs that match come first, and Enter opens or plays the first.
- **Files:** `page/values.js`, `sort.js`, `letters.js`, `columns.js`, `suggest.js`, `box.js`, `views.js`, `list.js`, `tiles.js`, `rows.js`, `search.js`, `store.js`, `core.js`, `page.js`, `page.css`, `index.py`; tests `page/{values,counts,suggest}.test.mjs`, `browser/{browse,search,page}.test.mjs`, `speed/measure.mjs`.
- **Errors:** After a space, the next suggestion took a quarter of a second with 100,000 songs, as it counted everyone of every field; that is now counted once while nothing else is going on. The class `letters` was used twice.
- **Verify:** `node --test 'tests/page/*.test.mjs'`: 42 passed; `node --test 'tests/browser/*.test.mjs'`: 25 passed. 21 queries counted by SQL as well. `tests/speed/measure.mjs` with 100,000 songs: every target kept (a suggestion 24 ms, six times slower 206 ms).

### 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole — The artist's and the album's page, and the whole player

- **Outcome:** An artist's page shows picture, facts, genres, albums along the years, the albums of others they are on, who they played with, and every credit by role; an album's page its cover, songs by disc with lengths and guests, and who did what on which songs. The queue stands on the right: played, moved and removed by hand or keys. Several songs can be chosen, and a menu plays them next or last. The queue and the place in the song are there again the next time. All keys of R13 work, and the computer's media keys and display.
- **Files:** `index.py`; `page/people.js`, `coming.js`, `menu.js`, `keys.js`, `queue.js`, `store.js`, `search.js`, `list.js`, `bar.js`, `views.js`, `page.js`, `page.css`; tests `page/{people,queue}.test.mjs`, `browser/{about,queue,keys}.test.mjs`, `test_index.py`, `large_vault.py`.
- **Errors:** Putting something next failed in a queue of more than about 100,000 songs (too many values for one call); found while reading, and corrected with a test.
- **Verify:** `node --test 'tests/page/*.test.mjs'`: 49 passed; `node --test 'tests/browser/*.test.mjs'`: 37 passed; `pytest tests/test_index.py`: 7 passed; `mypy`: clean; `tests/speed/measure.mjs --once`: every target kept.

### 20261225-13-playlists — Playlists

- **Outcome:** A JSPF file in `Playlists/` with titles and artists alone finds its songs; what is not in the vault is named, and found once it is there. A found entry gets the song's fingerprint written into the file, so a corrected tag or a moved file loses nothing. A query is a playlist that keeps itself up to date. `.m3u` and `.m3u8` lists of an imported folder become playlists. On the page: all playlists on the left, as tiles and in the suggestions; `playlist:` in the query; made from songs, the queue or a search; ordered by hand or keys; saved as a file.
- **Files:** `playlists.py`, `m3u.py`, `source.py`, `scan.py`, `importer.py`, `rebuild.py`, `telling.py`, `index.py`, `1.sql`; `page/lists.js`, `asking.js`, `list.js`, `rows.js`, `coming.js`, `menu.js`, `keys.js`, `search.js`, `suggest.js`, `views.js`, `page.js`, `core.js`, `page.css`; Rules (section 12), Schema; tests `test_playlists.py`, `test_m3u.py`, `page/lists.test.mjs`, `browser/lists.test.mjs`.
- **Errors:** None that was not seen by a new test at once.
- **Verify:** 93 Python tests of playlists, lists, import, scan, rebuild, schema, command and index passed; `node --test 'tests/page/*.test.mjs'`: 56 passed; `node --test 'tests/browser/*.test.mjs'`: 42 passed; `mypy`: clean. With 100,000 songs and 60 playlists of 100, finding every entry by title and artist takes 1.2 s once, and 0.1 s after that.

### 20261225-14-what-you-did-with-it — What you did with it

- **Outcome:** `qaudio history <file> --to <vault>` takes over when each song was added, its plays, the last of them, its stars, and the playlists, from the library file of Apple Music or iTunes. A song is found by the place its file had, else by title and artist; what is not found is named in the log. It is kept in `listening.json` and outlives a rebuild. On the page: `added:`, `played:`, `plays:`, `stars:` and `heard:` in the query and the suggestions; columns for plays and stars; the Years view; albums by plays; what was played most on an artist's page; what was played lately on the first page, where also what this browser played counts.
- **Files:** `listening.py`, `history.py`, `m3u.py`, `rebuild.py`, `index.py`, `cli.py`, `telling.py`, `1.sql`; `page/store.js`, `search.js`, `sort.js`, `values.js`, `suggest.js`, `list.js`, `letters.js`, `views.js`, `page.js`, `core.js`, `page.css`; Rules (section 13), Schema; tests `test_history.py`, `test_index.py`, `page/listening.test.mjs`, `browser/years.test.mjs`.
- **Errors:** A playlist whose title has a `/` was written into a folder of its own (also from an `.m3u` list, ticket 13): corrected, with tests. The first suggestions became slow with 100,000 songs, as the dates of plays were counted beforehand: they are counted when asked for.
- **Verify:** `pytest tests/test_history.py tests/test_index.py tests/test_rebuild.py tests/test_cli.py tests/test_schema.py tests/test_documents.py tests/test_m3u.py`: 58 passed; `node --test 'tests/page/*.test.mjs'`: 61 passed; `node --test 'tests/browser/*.test.mjs'`: 46 passed; `mypy`: clean. A library file of 100,000 songs is taken over in 20 s. Speed of the page: every target kept in the middle of three runs.

### 20261225-15-the-sources-and-the-matching — The sources and the matching

- **Outcome:** After an import, a scan or a rebuild, qaudio asks about the artists, albums and shows that are new, while it also hears how loud everything is. MusicBrainz is asked by one thread, 1.05 seconds from one question to the next; Wikidata, Wikipedia and Wikimedia Commons by six, three at a time each. Who cannot be told apart is for the owner: `qaudio lookup --check`, whose answers are kept in `names.yaml`. What was answered is in `.qaudio/found/`, and is not asked again. `look_up: off` ends it.
- **Files:** `lookup/` (`asking`, `musicbrainz`, `matching`, `who`, `wikidata`, `wikipedia`, `commons`, `texts`, `found`, `wanted`, `__init__`), `answers.py` (`leave`), `cli.py`, `telling.py`; Rules (section 14), Schema; tests `made_up_sources.py`, `test_asking.py`, `test_matching.py`, `test_texts.py`, `test_lookup.py`, `conftest.py` (no test reaches the real sources).
- **Errors:** A name of an argument that was taken twice made every search for a show empty; the made-up sources, which refuse a question they do not know, showed it. Without a network the first try took 42 seconds to give up: 2 now.
- **Verify:** `pytest tests/test_asking.py tests/test_matching.py tests/test_texts.py tests/test_lookup.py tests/test_cli.py tests/test_documents.py tests/test_answers.py tests/test_bring.py tests/test_rows.py`: 78 passed; `mypy`: clean. **The trial with the real sources could not be made:** their hosts are not reachable from the computer this was written on. The fields of MusicBrainz's answers were checked against two published packages (musicbrainzngs 0.7.1, musicbrainz-api 2.1.0); those of the wikis were not checked. So the first import of a real vault is the trial.

### 20261225-16-the-texts-templates-and-pictures — The texts, templates and pictures

- **Outcome:** Each artist, album and show that something was found of has an `about.md`: its fields and headings come from a Markdown template, the page shows it through an HTML template, with credits for text and picture. What the owner changed or took out stays, also after `--again`; `Notes` is never written to. Artists have their picture, albums without a cover get one. A vault's own templates are used instead. All of it is read again by import, scan and rebuild.
- **Files:** `about.py`, `facts.py`, `describe.py`, `lookup/pictures.py`, `data/templates/`, `page/about.js`; changes in `covers.py`, `source.py`, `scan.py`, `importer.py`, `cli.py`, `telling.py`, `index.py`, `lookup/`, `store.js`, `views.js`, `page.css`, `1.sql`; Rules section 15, Schema.
- **Errors:** Albums lost a looked-up cover after a rebuild in a folder used where it lies; the link to a cover was lost when everything was asked again. Both corrected, with tests.
- **Verify:** `pytest` test_about, test_describe, test_lookup, test_covers, test_scan, test_rebuild, test_schema, test_documents, test_importer, test_texts: 81 passed; test_index, test_describe, test_documents: 20 passed; page tests 61, browser tests 49 passed; mypy clean.

### 20261225-17-shows-and-episodes — Shows and episodes

- **Outcome:** A vault of shows is complete in the page. A show has its picture and text, who was on it, its episodes by date with a heading for each year, and *Go on* or *From the first*. Years on the air and stations have pages of their own; the first page begins with what was begun. Each episode goes on where it was left, also after the browser was closed; 15 seconds back and 30 forward, 0.75 to 2 times the speed, a mark for what was heard, and the show's next episode at the end of the queue. The import reads the usual ways collections name episodes (`42-06-17 (012) Title`, `42-06-xx`, `ep012`), takes a show from the file's name when no tag says it, and brings the picture beside a show's episodes, or an artist's. For every kind of vault: a window with everything about one recording, and `lyrics:` in the search.
- **Files:** `src/qaudio/episodes.py`, `dates.py`, `tags.py`, `importer.py`, `source.py`, `listening.py`, `index.py`, `data/schema/1.sql` (`place_at`); `page/speech.js`, `details.js`, `views.js`, `values.js`, `store.js`, `page.js`, `player.js`, `bar.js`, `keys.js`, `list.js`, `menu.js`, `tiles.js`, `page.css`; Rules sections 5, 10 and 13, the Schema.
- **Errors:** The queue was lost when the page was closed within 0.3 seconds of a change; it is written then. Letters in place of a picture were tiny; tiles were no links to a screen reader. Both are right now.
- **Verify:** pytest of episodes, dates, importer, index, describe, covers, documents: 109 passed; schema, cli: passed; mypy clean. Page tests 67 passed; browser tests, 13 files: all passed. Light, dark and narrow pages looked at.

### 20261225-18-several-vaults-in-one-player — Several vaults in one player

- **Outcome:** Vaults side by side in a folder have a page above them, made when the second one is there and kept up to date with each scan. It shows all of them in one player: on the left the vaults with their own views and playlists; the sound goes on from one to the other. Each vault has its queue, its shuffle and its place: an episode in between leaves the music where it was. A search looks in the vault one is in, or in all, and says which. Each vault still opens by itself.
- **Files:** `src/qaudio/library.py`, `pages.py` (new, out of `index.py`), `vault.py`, `cli.py`; `page/library.html`, `library.js`, `reading.js` (new), `page.js`, `coming.js`, `suggest.js`, `box.js`, `views.js`, `columns.js`, `list.js`, `page.css`; Rules section 2.
- **Errors:** A vault could be made in a folder that has vaults in it, whose files the outer one would then have taken for its own; it is refused now, and says which are there.
- **Verify:** pytest of library, vault, index, documents, cli: 40 passed; mypy clean. Page tests 67 passed; browser tests, 14 files with `several`: all passed. Light, dark and narrow pages looked at.

### 20261225-19-the-service — The service

- **Outcome:** `qaudio serve` serves a vault, or a library, to this computer only. With it what one does is in the vault: plays, stars, the place in an episode and whether it was heard; playlists are made, changed, named and removed as files in `Playlists/`; notes are written into `about.md`; the list *To check* is answered in the page, and the one who is chosen is looked up at once. While the service is away, or an import runs, the browser remembers what was done and sends it later. Songs of an album are joined to the very sample, and quiet ones are turned up. `--read-only` writes nothing, and the page is then as from the folder.
- **Files:** `src/qaudio/serve.py`, `changes.py` (new), `sound.py`, `library.py`, `vault.py`, `listening.py`, `playlists.py`, `index.py`, `about.py`, `describe.py`, `telling.py`, `lookup/__init__.py`, `cli.py`; `page/service.js`, `checking.js`, `exact.js` (new), `lists.js`, `about.js`, `asking.js`, `player.js`, `page.js`, `views.js`, `list.js`, `bar.js`, `keys.js`, `reading.js`, `store.js`, `page.css`; `tests/test_serve.py`, `test_changes.py`, `test_answered.py`, `tests/browser/served.test.mjs`, `exact.test.mjs`, `tests/page/exact.test.mjs`; Rules sections 11 to 15.
- **Errors:** An album was turned by a different amount for each of its songs where a peak set the limit; it is one amount for all now. The player was told its speed again with every song, which stopped the sound that had been joined.
- **Verify:** pytest of the parts concerned: 148 passed; mypy clean (65 files). Page tests 70 passed; browser tests, 16 files with `served` (11) and `exact` (6): all passed. Three songs, cut from one sound, were recorded as they came out of the page: FLAC is the uncut sound, MP3 and AAC the decoded songs without a sample between them, also with six such runs at once.

### 20261225-20-the-command-and-the-questions — The command and the questions

- **Outcome:** `qaudio` alone asks what to do and leads from nothing to a page that plays. Every command says how far it is and how long it still takes, and takes a folder with several vaults. Names can have several pages elsewhere, and a vault a way back to what it is part of. Everything the command does can be called from Python, and an import can be taken back into a folder, with nothing deleted. What another program may rely on is written down.
- **Files:** `src/qaudio/interview.py`, `commands.py`, `undo.py`, `cli.py`, `telling.py`, `answers.py`, `arrivals.py`, `bring.py`, `index.py`, `scan.py`, `listening.py`; the page's `about.js`, `page.js`, `store.js`; `docs/Using qaudio from another program.md`, Rules sections 5 and 6, Schema; tests `test_cli.py`, `test_interview.py`, `test_commands.py`, `test_answers.py`, `test_rebuild.py`, `browser/elsewhere.test.mjs`.
- **Errors:** An episode's number that stood only in its first file name was lost at a rebuild since ticket 17; found by the whole suite, corrected, with a test of its own. No others open.
- **Verify:** Whole Python suite 595 passed; all page and browser tests passed (18 files, none failed); mypy clean (68 files).

### 20261225-21-every-mode-end-to-end — Every mode, end to end

- **Outcome:** The whole way, from the import by command to a playlist, is walked by a test from the folder, served, and served read-only, by day and by night, from a telephone to a large screen; nothing is cut off, goes wrong, or is asked of anywhere else. Every control has a name, text stands out by 4.5 to 1 and more, and all of it can be done with the keys alone. The page is as fast as it was, and a scan with 5,000 texts takes a second.
- **Files:** new `tests/browser/access.test.mjs`, `tests/browser/modes.test.mjs`; `page.css`, `bar.js`.
- **Errors:** Found and corrected: with the queue open, an upright tablet had no room left for the page (the queue lies over it now); Previous and Next could be pressed with nothing playing; letters on half of the coloured tiles, a marked line of a menu, "not" in a search and the queue's title stood out too little.
- **Verify:** All 20 browser files and the page's unit tests passed, Python suite 595 passed, mypy clean (68 files). Speed measured three times, the middle one inside every limit of R4.

### 20261225-22-documentation-the-testing-guide-and-the — Documentation, the testing guide and the completion report

- **Outcome:** qaudio's README leads from installing to listening: a first vault, the player with and without the service, searching, playlists by hand or by an assistant, spoken word, texts and templates, what is where, and what is done with one's files; with two pictures. `tools/install.sh` sets it up. Caixa's README and `Development.md` tell of it. A testing guide leads through a real library, the first look-up with the real sources, Safari and Firefox.
- **Files:** `tools/qaudio/README.md`, `tools/qaudio/tools/install.sh`, two pictures in `tools/qaudio/docs/`, `tests/test_documents.py`, `tests/made_up_client.py`; `README.md`, `Development.md`; the testing guide.
- **Errors:** The README named a *Copy link* that the page does not have; its text was corrected. Run with Caixa's tests, one of qaudio's took its helper from a file of the same name of Caixa's; what several tests share is now in files with names of their own.
- **Verify:** The documents' tests 9 passed: every command, search, link and example. The install script ran in a fresh copy. Page and browser 171 passed. Caixa's whole suite with qaudio's in it: 4,096 passed, 75 skipped, 4 failed, as before this project. mypy clean.

### 20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows — Look-ups ask MusicBrainz less often than it allows

- **Outcome:** qaudio no longer waits for one answer of MusicBrainz before it asks the next question; still one begins each second. Where three or more have one name, one question tells who is meant. What was found comes onto the page about once a minute while the look-up goes on.
- **Files:** `tools/qaudio/src/qaudio/lookup/` (`asking.py`, `__init__.py`, `musicbrainz.py`, `who.py`), `cli.py`, `commands.py`, `README.md`, `docs/`, and their tests
- **Errors:** Several questions that fail together would have made qaudio give MusicBrainz up sooner than before; they now count as one failure. A line that only Python 3.12 reads was found and rewritten.
- **Verify:** qaudio's whole suite, 610 passed; mypy clean. A whole made-up look-up with 2-second answers, a quarter of the artists sharing a name with four others: 95 minutes for 700 artists before, 40 after. Not tried with the real MusicBrainz.

### 20261227-01-pictures-are-fetched-three-at-a-time-and — Pictures are fetched three at a time, and Wikimedia allows two

- **Outcome:** Wikidata, Wikipedia and Wikimedia Commons are asked one question at a time, all three together, and pictures come two at a time. Being told that it was too much, qaudio waits five seconds and longer. Six pictures have to fail in a row before the rest wait for the next look-up, and one that is refused no longer ends all of them.
- **Files:** `tools/qaudio/src/qaudio/lookup/asking.py`, `lookup/commons.py`, `tests/test_asking.py`, `tests/test_lookup.py`, the Rules, the Requirements
- **Errors:** One test of the page depended on how fast the made-up sources answer; it says so itself now.
- **Verify:** 43 tests of asking, looking up and texts passed, three times; mypy clean. Not tried with the real Wikimedia, whose rules were read through a search only.

### 20261227-02-after-a-look-up-nothing-says-who-is-missing — After a look-up nothing says who is missing something, and why

- **Outcome:** `qaudio lookup --missing` and, with the service, *What's missing* on the page list everyone without a photo or without a text, each once and with one reason, and what can be done about it. A look-up ends with how many there are and where to read why. Another program can ask the same.
- **Files:** `tools/qaudio/src/qaudio/lookup/missing.py`, `lookup/__init__.py`, `telling.py`, `cli.py`, `commands.py`, `changes.py`, `page/missing.js`, `page/views.js`, `page/page.js`, `page/checking.js`, `page/page.css`, `pages.py`, their tests, the README, the Rules, the document for other programs, the Requirements
- **Errors:** None that were left.
- **Verify:** 84 tests of the command, the look-up, the service and the documents, and 18 of the page in a browser passed; mypy clean.

### 20261227-03-more-ways-to-a-picture-of-an-artist — More ways to a picture of an artist

- **Outcome:** Without a picture at Wikidata, the free one of the Wikipedia article is taken, with its credit, and a logo only after that. Who was looked up before and has no picture is asked about once more, without MusicBrainz. An artist without a photo and without an album cover shows the cover of any recording they are on; letters come last.
- **Files:** `tools/qaudio/src/qaudio/lookup/` (`wikipedia.py`, `wikidata.py`, `texts.py`, `__init__.py`), `cli.py`, `page/store.js`, their tests, the Rules, the Requirements
- **Errors:** None that were left.
- **Verify:** 44 tests of looking up, texts, pictures and the command, 8 of the store and 22 of the page in a browser passed; mypy clean. Not tried with the real Wikipedia.

### 20261227-04-add-a-photo-of-an-artist-on-the-page — Add a photo of an artist on the page

- **Outcome:** With the service, a picture file dropped onto an artist or a show, on a tile or on their own page, is their photo at once. A button on the picture and *Photo …* in the menu do the same without a mouse. It is written where one put there by hand would be, and no look-up replaces it. One that is there is replaced only after a question.
- **Files:** `tools/qaudio/src/qaudio/changes.py`, `describe.py`, `covers.py`, `pages.py`, `page/photo.js`, `page/views.js`, `page/missing.js`, `page/core.js`, `page/page.js`, `page/page.css`, `tests/test_photos.py`, `tests/browser/photo.test.mjs`, `tests/browser/access.test.mjs`, the README, the Rules, the Requirements
- **Errors:** None that were left.
- **Verify:** All 634 Python tests of qaudio and all its page tests, 108 in a browser and 71 without one, passed; mypy clean. In a vault of 750 artists and 12,000 songs a photo takes a quarter of a second.

### 20261227-05-an-album-cover-for-artists-who-are-only-on — An album cover for artists who are only on compilations

- **Outcome:** Every artist is looked up. Without an album here, MusicBrainz is asked in one question who recorded songs with up to three of the titles that are here; only the one of that name with these songs is taken. Who is found gets a photo and a text as others do. Who has neither a photo nor an album with a cover here gets the cover of an album of their own, never of a compilation, a soundtrack or a record of others; so do several who are credited together. The page leaves out the covers of compilations. Whoever was not told before is asked about once more. The database has version 2: `cx_name.cover`.
- **Files:** `tools/qaudio/src/qaudio/lookup/` (`who.py`, `musicbrainz.py`, `matching.py`, `wanted.py`, `pictures.py`, `missing.py`, `__init__.py`), `describe.py`, `covers.py`, `index.py`, `changes.py`, `telling.py`, `schema.py`, `data/schema/2.sql`, `page/store.js`, their tests, the README, the Rules, the Schema, the Requirements
- **Errors:** A page test of ticket 20261227-02 clicked before the page had noticed that its list was scrolled; it waits for that now.
- **Verify:** 649 Python tests, 108 of the page in a browser and 71 of its parts passed; mypy clean; compiles with Python 3.11. Not tried with the real MusicBrainz and Cover Art Archive, which cannot be reached from here.

### 20261227-06-how-many-there-are-on-the-left — How many there are, on the left

- **Outcome:** Beside every way in on the left stands how many there are, and beside every playlist how many songs are on it, in an orange label (#e98d3c, dark figures on it) by day and by night. A playlist that keeps itself up to date counts what its search finds now.
- **Files:** `page/values.js` (`howMany`), `page/lists.js` (`count`), `page/page.js`, `page/page.css`, `tests/browser/side.test.mjs`, the tests that read the left panel, README, Requirements R10.
- **Errors:** The first name for the labels was taken already by the count of what was heard; found by the page tests. Phase1QAudio-b4 was found and recorded: a playlist whose search cannot be read leaves the Playlists page empty.
- **Verify:** `side`, `lists`, `browse`, `several`, `shows`, `modes`, `access`, `served`, `missing`, `photo` and `years` tests passed; looked at by day and by night.

### 20261227-07-drag-songs-onto-a-playlist — Drag songs onto a playlist

- **Outcome:** Songs of any list are dragged onto a playlist on the left: the one that is held, or all that are chosen. While they are carried a small label says what they are, the playlist beneath is marked, and there is a place for a new playlist. A playlist that keeps itself up to date takes none; Escape gives up. On its own page a playlist is put in order as before.
- **Files:** `page/carry.js` (new), `page/rows.js` (`hold`), `page/list.js`, `page/page.js` (`bring`), `page/page.css`, `page/views.js`, `pages.py`, `tests/browser/carry.test.mjs`, README, Rules section 12, Requirements R14.
- **Errors:** none
- **Verify:** `carry` (8 tests: one and several, held by a link, refused, given up, a new playlist, within a playlist, from a search of all vaults, many playlists, with the service), `lists`, `queue`, `several`, `served` and `page` tests passed.

### 20261227-08-a-dashboard-on-the-first-page — A dashboard on the first page

- **Outcome:** The first page is a dashboard: the range of years, how often anything was played and what never was, when something was last added, the kinds of files; what was played lately, or can be gone on with; a bar for each year; top artists, albums and genres (shows and stations for spoken word); the songs played most; then what is new, and everyone. All of it leads to what it speaks of.
- **Files:** `page/dashboard.js` (new), `page/values.js` (`top`, `spread`), `page/views.js`, `page/details.js`, `page/page.css`, `pages.py`, `tests/browser/dashboard.test.mjs`, `tests/page/values.test.mjs`, README, Rules section 13, Requirements R10.
- **Errors:** The bars took the style of the search bar at first, as they had its name; seen in a screenshot.
- **Verify:** All of qaudio: 649 Python tests, 124 page tests in a browser and 73 without one passed; mypy and black clean. With 100,000 songs the first page is drawn in 50 ms.

### 20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the — A playlist whose search cannot be read leaves the Playlists page empty

- **Outcome:** A playlist whose search cannot be read has no songs, and says so: on its tile, and on its page with the reason and the file to correct. All other playlists are there as always.
- **Files:** `page/lists.js` (`wrong`), `page/views.js`, `tests/browser/lists.test.mjs`.
- **Errors:** None.
- **Verify:** `node --test tests/browser/lists.test.mjs`: the new test failed before the change and passes after it; all page tests of qaudio passed.

### 20261228-01-orange-numbers-on-the-left-without-a-background — Orange numbers on the left without a background

- **Outcome:** The numbers on the left are bold, in #fa9237, with nothing behind them, by day and by night. On the entry that is chosen the number has the colour of its name, as orange cannot be read on the blue there.
- **Files:** `page/page.css`, `tests/browser/side.test.mjs`, `tests/browser/access.test.mjs`, Requirements R10.
- **Errors:** None. By day the orange has a contrast of 1.9 on the light panel, less than the 4.5 that `access.test.mjs` asks for: these numbers alone are excepted there, by day only, as the maintainer chose the colour.
- **Verify:** `node --test tests/browser/side.test.mjs tests/browser/access.test.mjs`: the new test failed before the change and passes after it; all page tests of qaudio passed; looked at by day and by night, wide and narrow.

### 20261228-02-spoken-word-by-its-artist-with-a-picture-from-its — Spoken word by its artist, with a picture from its files

- **Outcome:** Spoken word is grouped by the artist in its tags, then by date and title, and each show has the picture most of its files have.
- **Files:** qaudio's reader of tags, filing, covers, look-ups and page; their tests; Rules, Schema, README; D17.
- **Errors:** Found while looking at a made-up vault: an episode was filed under the year of the album it came in, not its own. Put right here with a test.
- **Verify:** qaudio: 692 tests, 126 browser tests and 76 page tests pass, and mypy finds nothing. Caixa's audio tests: 74 pass, 1 fails (Phase1-QaudioIntegration-b3, in the backlog).

### 20261229-01-the-page-breaks-when-qaudio-is-updated-while-it — The page breaks when qaudio is updated while it is running

- **Outcome:** qaudio reads the files of its page once, as it starts, so what it writes is of one version even when it is updated meanwhile.
- **Files:** tools/qaudio: pages.py, about.py, tests/test_index.py
- **Errors:** None. The new test failed before the change just as reported.
- **Verify:** qaudio: 693 tests, 126 browser tests and 76 page tests pass, and mypy finds nothing. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

### 20261229-02-qaudio-serve-stop-ends-the-player-from-any-window — qaudio serve --stop ends the player from any window

- **Outcome:** `qaudio serve --stop` ends all players of this person, or that of one folder, from any window. While it serves, the command keeps a note in the person's own folder (not in the vault), with a key that only they can read; without it a request to stop is refused.
- **Files:** `running.py`, `serve.py`, `cli.py`, `tests/test_running.py`, `tests/conftest.py`, README, Requirements R16
- **Errors:** A player started on a folder with a single vault was not found again by that folder; found by trying it, and mended with a test.
- **Verify:** 8 new tests; `pytest` 710 passed; `mypy` clean; tried with two players at once.

### 20261229-03-a-scan-files-episodes-under-their-artist-also — A scan files episodes under their artist, also those filed before

- **Outcome:** One scan of a spoken word vault moves the episodes that lie in the folder of what was their show into that of their artist, and says how many. Folders that a person named otherwise stay.
- **Files:** `scan.py`, `tags.py`, `sound.py`, `describe.py`, `naming.py`, `telling.py`, `config.py`, `whole.py`, `remove.py`, `tests/test_scan.py`, README, Rules section 9, Requirements D18
- **Errors:** None.
- **Verify:** 9 new tests; `pytest` 710 passed; browser 126 passed; `mypy` clean.

### 20261229-04-a-darker-orange-for-the-numbers-on-the-left-by-day — A darker orange for the numbers on the left by day

- **Outcome:** By day the numbers are #a34c00, 4.8 to 1 against the panel; by night #fa9237 as before.
- **Files:** `page.css`, `tests/browser/side.test.mjs`, Requirements R10
- **Errors:** None.
- **Verify:** `node --test tests/browser/*.test.mjs`: 126 passed; seen in a screenshot.

---

## Errors and deviations

- **20261225-01-a-place-of-its-own-for-qaudio**: none.
- **20261225-02-made-up-sounds-a-small-family-and-a-very-large**: the large vault first had 52 recordings too few, from rounding.
- **20261225-03-purposes-the-database-and-settings**: none.
- **20261225-04-the-index-and-a-bare-player**: the player that had just finished was made ready for the song after next before its last 12 ms had been heard. The test for the gap found it; it now waits.
- **20261225-05-the-speed-trial**: none. The first visit to an artist took 249 ms slowed; what it needs is now made ready while the page rests.
- **20261225-06-what-a-file-is-its-sound-and-its-tags**: tinytag joins tags that must stay apart, so qaudio reads ID3, MP4 and Vorbis tags itself; D4 says so now. The made family lacked the sorting names of ID3v2.3, which mutagen leaves out and other programs write; corrected.
- **20261225-07-import-copy-move-or-where-it-lies**: A recording that was missing and came again was named as if its own old path were taken; an answer to Ctrl-C given in the last moment of the reading was not heeded. Both corrected, with tests.
- **20261225-08-conversion-and-loudness**: An album was not measured again when one of its songs got another sound; corrected, with a test.
- **20261225-09-names-brought-together**: Comparing 20,000 names took 34 seconds at first; by what they have in common without one letter it takes under 3.
- **20261225-10-covers-scan-and-rebuild**: None that lasted.
- **20261225-11-browsing-and-search**: After a space, the next suggestion took a quarter of a second with 100,000 songs, as it counted everyone of every field; that is now counted once while nothing else is going on. The class `letters` was used twice.
- **20261225-12-the-artist-s-and-the-album-s-page-and-the-whole**: Putting something next failed in a queue of more than about 100,000 songs (too many values for one call); found while reading, and corrected with a test.
- **20261225-13-playlists**: None that was not seen by a new test at once.
- **20261225-14-what-you-did-with-it**: A playlist whose title has a `/` was written into a folder of its own (also from an `.m3u` list, ticket 13): corrected, with tests. The first suggestions became slow with 100,000 songs, as the dates of plays were counted beforehand: they are counted when asked for.
- **20261225-15-the-sources-and-the-matching**: A name of an argument that was taken twice made every search for a show empty; the made-up sources, which refuse a question they do not know, showed it. Without a network the first try took 42 seconds to give up: 2 now.
- **20261225-16-the-texts-templates-and-pictures**: Albums lost a looked-up cover after a rebuild in a folder used where it lies; the link to a cover was lost when everything was asked again. Both corrected, with tests.
- **20261225-17-shows-and-episodes**: The queue was lost when the page was closed within 0.3 seconds of a change; it is written then. Letters in place of a picture were tiny; tiles were no links to a screen reader. Both are right now.
- **20261225-18-several-vaults-in-one-player**: A vault could be made in a folder that has vaults in it, whose files the outer one would then have taken for its own; it is refused now, and says which are there.
- **20261225-19-the-service**: An album was turned by a different amount for each of its songs where a peak set the limit; it is one amount for all now. The player was told its speed again with every song, which stopped the sound that had been joined.
- **20261225-20-the-command-and-the-questions**: An episode's number that stood only in its first file name was lost at a rebuild since ticket 17; found by the whole suite, corrected, with a test of its own. No others open.
- **20261225-21-every-mode-end-to-end**: Found and corrected: with the queue open, an upright tablet had no room left for the page (the queue lies over it now); Previous and Next could be pressed with nothing playing; letters on half of the coloured tiles, a marked line of a menu, "not" in a search and the queue's title stood out too little.
- **20261225-22-documentation-the-testing-guide-and-the**: The README named a *Copy link* that the page does not have; its text was corrected. Run with Caixa's tests, one of qaudio's took its helper from a file of the same name of Caixa's; what several tests share is now in files with names of their own.
- **20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows**: Several questions that fail together would have made qaudio give MusicBrainz up sooner than before; they now count as one failure. A line that only Python 3.12 reads was found and rewritten.
- **20261227-01-pictures-are-fetched-three-at-a-time-and**: One test of the page depended on how fast the made-up sources answer; it says so itself now.
- **20261227-02-after-a-look-up-nothing-says-who-is-missing**: None that were left.
- **20261227-03-more-ways-to-a-picture-of-an-artist**: None that were left.
- **20261227-04-add-a-photo-of-an-artist-on-the-page**: None that were left.
- **20261227-05-an-album-cover-for-artists-who-are-only-on**: A page test of ticket 20261227-02 clicked before the page had noticed that its list was scrolled; it waits for that now.
- **20261227-06-how-many-there-are-on-the-left**: The first name for the labels was taken already by the count of what was heard; found by the page tests. Phase1QAudio-b4 was found and recorded: a playlist whose search cannot be read leaves the Playlists page empty.
- **20261227-08-a-dashboard-on-the-first-page**: The bars took the style of the search bar at first, as they had its name; seen in a screenshot.
- **20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the**: None.
- **20261228-01-orange-numbers-on-the-left-without-a-background**: None. By day the orange has a contrast of 1.9 on the light panel, less than the 4.5 that `access.test.mjs` asks for: these numbers alone are excepted there, by day only, as the maintainer chose the colour.
- **20261228-02-spoken-word-by-its-artist-with-a-picture-from-its**: Found while looking at a made-up vault: an episode was filed under the year of the album it came in, not its own. Put right here with a test.
- **20261229-01-the-page-breaks-when-qaudio-is-updated-while-it**: None. The new test failed before the change just as reported.
- **20261229-02-qaudio-serve-stop-ends-the-player-from-any-window**: A player started on a folder with a single vault was not found again by that folder; found by trying it, and mended with a test.
- **20261229-03-a-scan-files-episodes-under-their-artist-also**: None.
- **20261229-04-a-darker-orange-for-the-numbers-on-the-left-by-day**: None.

---

## Bugs found

None that was there before this project. The four older failures are told above, and left as they are.

From the bug backlog, all fixed:

- **Phase1QAudio-b1** (fixed, medium): Look-ups ask MusicBrainz less often than it allows — ticket 20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows
- **Phase1QAudio-b2** (fixed, medium): Pictures are fetched three at a time, and Wikimedia allows two — ticket 20261227-01-pictures-are-fetched-three-at-a-time-and
- **Phase1QAudio-b3** (fixed, medium): After a look-up nothing says who is missing something, and why — ticket 20261227-02-after-a-look-up-nothing-says-who-is-missing
- **Phase1QAudio-b4** (fixed, low): A playlist whose search cannot be read leaves the Playlists page empty — ticket 20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the
- **Phase1QAudio-b5** (fixed, medium): The page breaks when qaudio is updated while it is running — ticket 20261229-01-the-page-breaks-when-qaudio-is-updated-while-it

---

## Testing guide for human testers

For a real library, follow the [testing guide](<(2026-12-25) Phase1QAudio Testing guide.md>): it goes in the order that finds
problems soonest. What follows is what each ticket promised, to look things up in.

### 20261225-01-a-place-of-its-own-for-qaudio — A place of its own for qaudio

- Try: `tools/qaudio/` installs by itself and `qaudio --version` answers, without Caixa, Chattr or qfoto.
- Try: What is the same as in qfoto but for the tool's name is listed in a test, which fails when only one of the two is changed.
- Try: `NOTICE`, licence and a first README.
- Try: A workflow mirrors it as qfoto's is; a rehearsal against the real, empty repository would push.

### 20261225-02-made-up-sounds-a-small-family-and-a-very-large — Made-up sounds: a small family and a very large vault

- Try: A script makes the small family of R2, the same on every run, with what each file should give written beside it.
- Try: Radio episodes with their dates in a tag, a title, a file's name, and nowhere.
- Try: A vault of 100,000 recordings of 5,000 artists is made on demand in about a minute.
- Try: Every artist, show, song and person is invented.

### 20261225-03-purposes-the-database-and-settings — Purposes, the database and settings

- Try: The Schema and the Rules are written, and a test holds the database to the Schema.
- Try: `music` and `spoken` are descriptions that a vault carries its own copy of.
- Try: Settings are read and written back whole; a vault with a wrong one says which.
- Try: One qaudio works on a vault at a time; a folder that another program keeps is left alone.
- Try: The vaults of a library are found by themselves.

### 20261225-04-the-index-and-a-bare-player — The index and a bare player

- Try: Opened from the folder, the page shows artists, an artist's albums and songs, and plays them.
- Try: Only what is on the screen is drawn.
- Try: The next song starts without a gap that can be heard, and browsing does not stop the sound.
- Try: Only data files that changed are written again.
- Try: Without scripts the page says what the folder is.

### 20261225-05-the-speed-trial — The speed trial

- Try: The measurements of R4 are a test that can be run again, its results written here.
- Try: The silence between songs is measured by listening to what is played.
- Try: The targets of R4 are met, or what is missing is said.

### 20261225-06-what-a-file-is-its-sound-and-its-tags — What a file is: its sound and its tags

- Try: The kind is told by the sound inside, not by the ending.
- Try: The fingerprint is the same after every tag and cover was changed, in every format.
- Try: A protected file is recognized.
- Try: Every value of R6 is in its column from every kind of tag, with its source and what disagreed.
- Try: A buyer's name and account are never kept.

### 20261225-07-import-copy-move-or-where-it-lies — Import: copy, move, or where it lies

- Try: The small family gives exactly the folders, names and rows expected, for music and for spoken word.
- Try: Nothing in the source changes when copying; when moving, an original goes only after its copy was checked and recorded.
- Try: A folder used where it lies has no audio file moved, renamed or changed.
- Try: Stopped at each step and run again, it ends as if it had not been stopped; run twice, it takes in nothing.
- Try: The summary is plain, and does not mention what is not audio.

### 20261225-08-conversion-and-loudness — Conversion and loudness

- Try: Every format of D12 is in the vault as its table says; FLAC has the same samples as its source.
- Try: Tags and covers are carried over, and the source's fingerprint is kept; its original stays.
- Try: In a folder used where it lies, what cannot be played gets a copy in `.qaudio/playable/`.
- Try: Loudness of recordings and albums is measured after the import, and goes on where it stopped.
- Try: Without FFmpeg, what is left out is said once.

### 20261225-09-names-brought-together — Names brought together

- Try: The same but for capitals, accents, signs, spaces or `The` is one name; so is the same MusicBrainz number.
- Try: Guests are found in the artist and in the title; `&`, `,` and `/` never cut a name.
- Try: What is only probably one is listed, and the answers in `names.yaml` are followed.
- Try: The name shown is the one written most.

### 20261225-10-covers-scan-and-rebuild — Covers, scan and rebuild

- Try: The cover in the file, else beside it; the same picture is kept once.
- Try: Corrected tags, moved and renamed files, new and missing ones are found by a scan; what was unsorted and is no longer is filed.
- Try: A second scan with nothing changed writes nothing.
- Try: After deleting the database, a rebuild gives the same vault.

### 20261225-11-browsing-and-search — Browsing and search

- Try: Artists, albums, songs, genres, decades; letters to jump; three columns side by side.
- Try: The query's test cases pass, and each result matches a separate count.
- Try: While typing, artists, albums and songs that match come first; Enter opens or plays.
- Try: Back and forward work, and the sound goes on.

### 20261225-12-the-artist-s-and-the-album-s-page-and-the-whole — The artist's and the album's page, and the whole player

- Try: An artist's page and an album's page as R11 says, good also without a text or a picture.
- Try: Queue, shuffle, repeat, play next and last; what was in the queue is there again when the page is opened.
- Try: Every key of R13, the computer's media keys, and even volume.
- Try: A file that cannot be played says so, and the next one starts.

### 20261225-13-playlists — Playlists

- Try: A JSPF file with titles and artists alone finds the songs; what is not there is named.
- Try: A query is a playlist that keeps itself up to date.
- Try: From the folder, a playlist made in the page is saved as a file to put in `Playlists/`.
- Try: `.m3u` and `.m3u8` lists in an imported folder become playlists.
- Try: A corrected tag or a moved file loses no entry.

### 20261225-14-what-you-did-with-it — What you did with it

- Try: Added, plays, last played, stars and playlists are read from the export and matched; the rest is counted and named in the log.
- Try: It outlives a rebuild.
- Try: The Years view shows what was added in a year, and what of it was played most.

### 20261225-15-the-sources-and-the-matching — The sources and the matching

- Try: Against made-up sources, everyone who can be told apart is found, and nobody else.
- Try: MusicBrainz is asked once a second at most; a source that is slow, refuses or is gone never stops anything.
- Try: Stopped, it goes on where it was; what was answered is kept in `found/`.
- Try: With look-ups off, nothing is asked of anyone.
- Try: A short trial with the real sources, or why it could not be made.

### 20261225-16-the-texts-templates-and-pictures — The texts, templates and pictures

- Try: `about.md` has the fields and headings of its Markdown template, and the page shows them through its HTML template.
- Try: What the owner wrote or changed stays, also after looking up again; `Notes` is never touched.
- Try: Text and pictures say where they are from and under which licence.
- Try: A vault's own templates are used instead.
- Try: *To check* can be gone through from the command.

### 20261225-17-shows-and-episodes — Shows and episodes

- Try: Episodes are filed and dated by D17.
- Try: A show's page has its years, its episodes by date and its cast.
- Try: Each episode goes on where it was stopped, after the browser was closed too.
- Try: Speed, back and forward, the mark for what was heard, and the next episode after it.

### 20261225-18-several-vaults-in-one-player — Several vaults in one player

- Try: Music and spoken word stand side by side; going from one to the other does not stop the sound.
- Try: A search looks in one or in all; queue, shuffle and next stay in their vault.
- Try: A vault taken out of the library opens by itself.

### 20261225-19-the-service — The service

- Try: Playlists are made, changed and removed; stars and notes are kept; plays are written down; an episode's place is kept in the vault.
- Try: *To check* is answered in the page.
- Try: Songs that follow each other on an album are joined exactly.
- Try: It answers on this computer only, refuses other sites, and serves nothing outside the library; `--read-only` writes nothing.

### 20261225-20-the-command-and-the-questions — The command and the questions

- Try: `qaudio` alone leads from nothing to a page that plays.
- Try: Every command of R18, with its progress and a plain summary.
- Try: Everything can be called from Python, with progress and cancelling, and is written down with a test for each promise.

### 20261225-21-every-mode-end-to-end — Every mode, end to end

- Try: The whole way, from an import to a playlist, is walked in each mode.
- Try: Every control has a name, a visible focus and enough contrast.
- Try: Nothing is asked of anyone from the page.

### 20261225-22-documentation-the-testing-guide-and-the — Documentation, the testing guide and the completion report

- Try: qaudio's README takes someone new from installing it to listening; its commands, searches and links are followed by a test.
- Try: The note in `.qaudio/`, how to write a playlist and a template, and Caixa's README and `Development.md`.
- Try: A testing guide for a real library, Safari and Firefox.
- Try: The project verify command is run, and the completion report written.

### 20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows — Look-ups ask MusicBrainz less often than it allows

- Try: MusicBrainz is still asked once a second at most, and its slow answers no longer make that less
- Try: A short outage of MusicBrainz is waited out as long as before
- Try: A name that three or more have costs one question for all of them, wherever that tells who it is; the same rule as before decides who it is (D25)
- Try: What was found comes onto the page while the look-up goes on, at most once a minute, and nothing found meanwhile is lost

### 20261227-01-pictures-are-fetched-three-at-a-time-and — Pictures are fetched three at a time, and Wikimedia allows two

- Try: Pictures come two at a time at most; Wikidata, Wikipedia and Wikimedia Commons are asked one question at a time, all three together
- Try: Pictures are asked for in a width that Wikimedia serves (1,280)
- Try: After an answer of 429 without a time to wait, qaudio waits five seconds or more; six pictures in a row have to fail before the rest are left to the next look-up
- Try: Pictures that are left are fetched by the next look-up, as before

### 20261227-02-after-a-look-up-nothing-says-who-is-missing — After a look-up nothing says who is missing something, and why

- Try: The end of a look-up says how many artists or shows have no photo and how many have no text, and how to see who and why
- Try: `qaudio lookup --missing <vault>` lists them by reason, with what can be done
- Try: With the service, the page has the same list, *What's missing*, with their pictures as elsewhere; photos and texts apart
- Try: Every artist or show on the page without a photo of their own is in the list once, with one true reason

### 20261227-03-more-ways-to-a-picture-of-an-artist — More ways to a picture of an artist

- Try: Without a picture at Wikidata, the one of the Wikipedia article is taken when it is free, at Wikimedia Commons and has a licence, with its credit
- Try: Artists and shows that were looked up before and have no picture are asked about once more by the next look-up, without asking MusicBrainz again
- Try: An artist without a photo and without an album cover of their own shows the cover of any song they are on, in lists, on their page and in the search; letters only without any

### 20261227-04-add-a-photo-of-an-artist-on-the-page — Add a photo of an artist on the page

- Try: A picture file dropped onto an artist's tile, or onto the picture on their page, becomes their photo at once; the menu and a button do the same without a mouse
- Try: It is written where a photo put there by hand belongs, `artist.jpg` in their folder, else `.qaudio/about/<Name>.jpg`, and no look-up ever replaces it
- Try: A photo that is there already is replaced only after a question
- Try: What is no picture, or is too large, is refused with a plain reason, and nothing is changed
- Try: The same for shows

### 20261227-05-an-album-cover-for-artists-who-are-only-on — An album cover for artists who are only on compilations

- Try: No artist shows the cover of a compilation: not one of the vault's albums of many artists, and not one that was looked up
- Try: An artist without a photo and without an album cover here shows the cover of an album of their own that one of their songs here is on, as MusicBrainz and the Cover Art Archive know it
- Try: Every artist is looked up. Without an album here, the titles of their songs here tell who they are, and only when that is sure; then they get their photo and text too, and a photo goes before a cover
- Try: Several artists who are credited together get the cover, and no photo or text of one of them
- Try: Who was not told before is asked about once more by the next look-up, without `--again`; nothing is asked twice after that
- Try: A cover that stands for an artist is no photo: they stay in *What's missing*, with a true reason

### 20261227-06-how-many-there-are-on-the-left — How many there are, on the left

- Try: Beside artists, albums, songs, genres, decades, years and playlists (shows, years, episodes, stations, playlists for spoken word) stands how many there are, in orange, by day and by night, and easy to read in both
- Try: Beside every playlist stands how many of its songs are here; one that keeps itself up to date counts what its search finds now
- Try: The number follows when songs are added to a playlist or taken off it, and when a playlist is made or deleted
- Try: A long name of a playlist is cut, and its number is not; a screen reader says the name and the number

### 20261227-07-drag-songs-onto-a-playlist — Drag songs onto a playlist

- Try: A song of any list is dragged onto a playlist on the left and is on it then; when several are chosen and one of them is dragged, all of them go
- Try: While songs are dragged, a small label says what is carried, and the playlist beneath the pointer is marked; one that keeps itself up to date takes none, and looks so
- Try: While songs are dragged there is a place for a new playlist on the left, also when there is none yet; dropped there, only its name is asked for
- Try: Let go anywhere else, or Escape: nothing happens. A drag never plays, chooses a link or marks text
- Try: On a playlist's own page, dragging within the list still changes the order, and onto another playlist on the left adds to that
- Try: It works from the folder and with the service, and in a library also from a search of all vaults; the menu stays for keys and touch

### 20261227-08-a-dashboard-on-the-first-page — A dashboard on the first page

- Try: The first page says the range of years, the decade with the most, how often anything was played (when that is known) and when something was last added
- Try: A chart has a bar for each year with how many songs are of it; pointing at a bar tells the year and the number, a click leads there, and each decade beneath is a link
- Try: Top artists, by plays when these are known, else by songs; the songs that were played most, when that is known; and top genres. For spoken word: shows, episodes, stations
- Try: What was played lately (for spoken word, what was begun) stands right beneath the figures, what is new and all artists stay on the page, at its end
- Try: It reads well by day, by night, on a narrow window, with keys and with a screen reader, and is there at once with 100,000 songs

### 20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the — A playlist whose search cannot be read leaves the Playlists page empty

- Try: The Playlists page shows all playlists, and that one says that its search cannot be read
- Try: Its own page opens and says what is wrong with the search, and in which file to correct it
- Try: A search for `playlist:` with its name finds nothing, and fails no more

### 20261228-01-orange-numbers-on-the-left-without-a-background — Orange numbers on the left without a background

- Try: The numbers on the left are bold, in #fa9237, with nothing behind them, by day and by night
- Try: On the entry that is chosen, whose background is blue, the number has the colour of its name, as orange cannot be read there

### 20261228-02-spoken-word-by-its-artist-with-a-picture-from-its — Spoken word by its artist, with a picture from its files

- Try: In a vault for spoken word the show is the artist's name, before the album's artist, the show's own tag and the album.
- Try: Names that say nothing (Old Time Radio, OTR, Various Artists, Unknown Artist) are passed over.
- Try: A file without any such tag belongs to the show in its own name, else to the one its folder is called after.
- Try: Episodes stand by show, date and title; those without a date come last.
- Try: A file lies in the folder of its own year, whatever year the album has that it came in.
- Try: Each show has the picture that most of its files have, and so have its episodes without one. A `show.jpg` goes first.
- Try: No picture is fetched for a show whose files have one.
- Try: A scan reads the files of a spoken word vault again once. Those of a music vault are not read again.

### 20261229-01-the-page-breaks-when-qaudio-is-updated-while-it — The page breaks when qaudio is updated while it is running

- Try: When qaudio's files are replaced while it runs, all of the page it writes is of the version that runs: scripts, styles, `index.html` and the templates.
- Try: The page is otherwise the same, byte for byte, and an earlier version's files are still removed.

### 20261229-02-qaudio-serve-stop-ends-the-player-from-any-window — qaudio serve --stop ends the player from any window

- Try: `qaudio serve --stop` ends every player this person has running, from any window, and says which; with a folder, only that folder's.
- Try: It waits until the player is gone, so that it can be started again at once.
- Try: Nobody else can end it: a page on the web cannot, nor another person on the same computer.
- Try: Nothing is written into the vault for it. A note left by a player that crashed is removed.
- Try: With nothing running, it says so; a player of an earlier qaudio is named, and how it is ended.

### 20261229-03-a-scan-files-episodes-under-their-artist-also — A scan files episodes under their artist, also those filed before

- Try: One scan moves the episodes of a spoken word vault that was filed by albums into folders named after their artist.
- Try: An episode whose artist was corrected follows it.
- Try: A folder that a person named otherwise, a file they put there since the last scan, music, and a folder used where it lies stay as they are; so does everything with `file_unsorted: false`.
- Try: The show's picture goes along when all went to one show; what qaudio itself wrote about the old name goes; what else a person put there stays; empty folders go.
- Try: The scan says how many it moved, and a second scan does nothing.

### 20261229-04-a-darker-orange-for-the-numbers-on-the-left-by-day — A darker orange for the numbers on the left by day

- Try: By day the numbers on the left are a darker orange of the same hue, with a contrast of at least 4.5 to 1 against the panel.
- Try: By night they are #fa9237 as before.

---

## Backlog

In this version:

- Playing on other devices or for other people over the network, and the accounts that needs.
- Changing tags. qaudio says what is missing or untidy; the owner corrects it in a program made for that.
- Playlists that reach over several vaults.
- Cutting a file that holds several episodes, or a whole album, into its parts.
- Importing from the browser: importing is a command here, and a screen in Caixa in the second project.

Not at all:

- Streaming services, copying CDs, or removing copy protection.
- Recognizing an unknown song by its sound.
- Reading another program's private database. A file that a program writes for others, such as Apple Music's export, is
  read.
