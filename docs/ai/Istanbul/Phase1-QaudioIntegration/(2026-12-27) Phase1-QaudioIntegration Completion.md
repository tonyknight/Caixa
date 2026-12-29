---
hierarchy:
- Istanbul
- Phase1-QaudioIntegration
last_reviewed: 2026-12-29
status: complete
origin_branch: working
execute_branch: claude/keen-mccarthy-3g8e6b
---

# Phase1-QaudioIntegration Completion

Focus: Music and spoken word in Caixa, through qaudio: bring vaults into the box by their name and type, play them from the box's index and come back, and find every artist, album and song from the box's find box

Verify command (Requirements *Testing requirements*): `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`, and qaudio's page tests

Its run on 2026-12-27, in the development container:

| | Passed | Failed |
| --- | --- | --- |
| Caixa, Chattr, qfoto and qaudio, Python | 4,247 (75 skipped) | 5: four that fail without this project too, and one that depends on the moment |
| The window and the pages, in Chromium | 464 | 0 |
| qaudio's player, in Node and Chromium | 198 | 0 |
| Types | none new | 41 older errors in 16 files |

The four that fail without this project: `test_library_analyze` (a scan read by OCR), two of `test_perf_pdf_ai` (OCR is
not installed in the container) and `test_pdf_family` (two builds of a made-up PDF are not byte for byte the same). The fifth is
`test_the_progress_panel_polls_until_the_job_ends` of Chattr: its own page can miss the last lines of a conversion that ends at the very
moment it is drawn. It passed when run again by itself, is older than this project, and is in the backlog.

**Not tried:** anything on a Mac, in Safari or Firefox, with a real vault, or with the real sources from within a box. The
testing guide leads through that.

---

## Since then

Closed on 2026-12-29. The maintainer brought a real vault into a box. What came of it:

- The dashboard has one card for all audio, with a graph of its years, and audio is part of *Across the years* and of the years at the top.
- A drawing of the pages that fails says why, and what waits is kept.
- The contacts file is kept in the box, so the pages can be drawn when the one outside is gone.
- Both faults that were left in the backlog are fixed.

**Not yet tried by the maintainer, as far as this report knows:** Safari and Firefox.

The checks on 2026-12-29, in the development container:

| | Passed | Failed |
| --- | --- | --- |
| Caixa's whole Python suite | 4,309 (75 skipped) | 4 |
| The window and the pages, in Chromium | 467 | 1, which ran out of time beside other work, and passed three times by itself |
| qaudio, Python | 710 | 0 |
| qaudio's page, in Node and Chromium | 202 | 0 |

The four are the same as before: they need text recognition that the container does not have, or compare two builds of a PDF byte for byte.

---

## Tickets

### 20261227-01-qaudio-comes-with-caixa — qaudio comes with Caixa

- **Outcome:** Installing Caixa installs qaudio with it, and `caixa doctor` names it and says what FFmpeg is for. The README of a new box says what `Audio/` is; an older one is told with the first audio (`caixa/readme.py`, shared with photos). Nothing in `Audio/` is swept away by an undo or a reset, and the vaults' databases, settings and logs are given to nobody.
- **Files:** caixa/audio/__init__.py, caixa/readme.py, caixa/box.py, caixa/photos/__init__.py, caixa/undo.py, caixa/requirements.py, caixa/revision.py, caixa/diagnostics.py, caixa/service.py, pyproject.toml, tools/install.sh, README.md, Development.md, tests/conftest.py, tests/test_audio_box.py, tests/test_dependencies.py
- **Errors:** None.
- **Verify:** tests/test_audio_box.py, test_photos_box.py, test_photos_undo.py, test_undo.py, test_reset.py, test_dependencies.py, test_install_script.py passed; mypy shows no new errors.

### 20261227-02-qaudio-brings-a-vault-to-another-place-whole — qaudio brings a vault to another place whole

- **Outcome:** `commands.copy_vault` brings a vault into another folder whole: each file is checked, nothing is read or looked up again, and a move on the same disk is a rename. Stopped, also at the very end, the same call goes on. A dry run says how much room it takes and there is, even when there is not enough. `commands.page_above` makes the page above vaults for one too. `about` says a vault's lasting id, its type in words and its years.
- **Files (mismatch):** prose says `tools/qaudio/src/qaudio/whole.py, commands.py, library.py, docs/Using qaudio from another program.md, tests/test_whole.py`; git says `tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/commands.py, tools/qaudio/src/qaudio/library.py, tools/qaudio/src/qaudio/whole.py, tools/qaudio/tests/test_whole.py`
- **Errors:** None.
- **Verify:** test_whole.py, test_library.py, test_commands.py, test_documents.py: 43 passed; mypy clean; compiles with Python 3.11.

### 20261227-03-bringing-a-vault-into-the-box — Bringing a vault into the box

- **Outcome:** Pointed at a qaudio vault, the import says its name and type, what is in it and its years before it asks anything, then takes it in whole as `Audio/<name>/`, with the player above the vaults. A name that is taken is refused; the very vault again brings only its new songs; a folder with several vaults brings all of them; stopped, it goes on. Without enough room it still says first what it found, and whether a move would need none. An importer can now ask by what a source is (`import.ask`), and a preview can speak in sentences.
- **Files (mismatch):** prose says `caixa/collectors/audio.py, base.py, registry.py, caixa/audio/names.py, caixa/service.py, caixa/cli.py, pyproject.toml, web/src/client (ImportPage, OptionsForm, Progress, options-form, api, locales), caixa/data/web, README.md, tests/test_audio_import.py, tests/test_collector_contract.py, tests/conftest.py, web/tests/import-page.test.tsx, options-form.test.ts, fake-api.ts`; git says `README.md, caixa/audio/names.py, caixa/cli.py, caixa/collectors/audio.py, caixa/collectors/base.py, caixa/collectors/registry.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, pyproject.toml, tests/conftest.py, tests/test_audio_import.py, tests/test_collector_contract.py, web/src/client/api.ts, web/src/client/components/OptionsForm.tsx, web/src/client/components/Progress.tsx, web/src/client/locales.ts, web/src/client/options-form.ts, web/src/client/pages/ImportPage.tsx, web/tests/fake-api.ts, web/tests/import-page.test.tsx, web/tests/options-form.test.ts`
- **Errors:** None left. While building: an answer to the question before was overwritten by the new default, as the page updates later than it seems; the test for it failed first.
- **Verify:** tests/test_audio_import.py (11) and the tests of the importers, the service and the command line passed; the import page and options form tests passed; no new type errors. Looked at in a browser: a vault of 4,000 songs came in through the window.

### 20261227-04-a-plain-folder-of-audio-becomes-a-vault — A plain folder of audio becomes a vault

- **Outcome:** Pointed at a folder that is no vault, the import asks whether it is music or spoken word, and into a new vault of which name or into one that the box has; nothing is guessed. In one job the files are copied, or moved when asked, filed as qaudio files them, and heard for their loudness. The preview says whose they are, their albums and years, how much room they take, what would be converted, what is there already, what has no tags, what cannot be read, and that FFmpeg is missing when it is needed. Once more, only what is new comes in, and the vault it went into is offered first.
- **Files (mismatch):** prose says `caixa/collectors/audio.py, caixa/audio/__init__.py, caixa/audio/names.py, tests/test_audio_folder.py, web/tests/import-page.test.tsx; tools/qaudio/src/qaudio/importer.py (a dry run says whose each file is), loudness.py (how many wait for FFmpeg), its guide and tests`; git says `caixa/audio/__init__.py, caixa/audio/names.py, caixa/collectors/audio.py, tests/test_audio_folder.py, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/importer.py, tools/qaudio/src/qaudio/loudness.py, tools/qaudio/tests/test_commands.py, tools/qaudio/tests/test_loudness.py, web/tests/import-page.test.tsx`
- **Errors:** None left. While building: a folder without any audio left an empty Audio folder, and without FFmpeg nothing said that the loudness was not heard; both have a test.
- **Verify:** tests/test_audio_folder.py (9), test_audio_import.py and test_audio_box.py: 25 passed. qaudio: loudness, commands and documents 31 passed, importer passed, types clean. Import page tests 64 passed.

### 20261227-05-undo-of-an-audio-import — Undo of an audio import

- **Outcome:** An audio import can be undone, and the box is as it was. A vault that came goes again, found by its number also when its folder was renamed, and Audio/ goes with the last one; what a stopped copy left goes too. From a vault that was there before, only what the import added goes. A file that somebody put there by hand stays, and so does a picture of their own. What a person did in the vault since (listened, stars, playlists, who is who, notes) is said before the undo begins. A move is refused, with the reason.
- **Files (mismatch):** prose says `caixa/audio/undo.py, caixa/audio/__init__.py, caixa/undo.py, caixa/service.py, caixa/cli.py, tests/test_audio_undo.py; web/src/client/pages/JobsPage.tsx, api.ts, locales.ts, web/tests/jobs-page.test.tsx, caixa/data/web; tools/qaudio/src/qaudio/remove.py, commands.py, its guide, tests/test_remove.py`; git says `caixa/audio/__init__.py, caixa/audio/undo.py, caixa/cli.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, caixa/undo.py, tests/test_audio_undo.py, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/commands.py, tools/qaudio/src/qaudio/remove.py, tools/qaudio/tests/test_remove.py, web/src/client/api.ts, web/src/client/locales.ts, web/src/client/pages/JobsPage.tsx, web/tests/jobs-page.test.tsx`
- **Errors:** None left.
- **Verify:** tests/test_audio_undo.py (6), test_undo.py, test_photos_undo.py and the audio import tests: 53 passed. qaudio: 33 passed, types clean. Jobs page: 33 passed.

### 20261227-06-the-player-in-caixa-s-window — The player in Caixa's window

- **Outcome:** The player is served at the address of the box, for one vault and above several, with the scripts and data of qaudio let in on its page only. Songs play and can be moved through, on every computer with the same type. Stars, plays, playlists, photos, notes and who is meant are kept in the vault by qaudio; Caixa looks at who asks and passes the rest on. Read-only, the player knows it and nothing is changed.
- **Files (mismatch):** prose says `caixa/audio/player.py, caixa/web.py, caixa/service.py, tests/test_audio_served.py; tools/qaudio/src/qaudio/serve.py (Player, Page), commands.py, its guide, tests/test_serve.py`; git says `caixa/audio/player.py, caixa/service.py, caixa/web.py, tests/test_audio_served.py, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/commands.py, tools/qaudio/src/qaudio/serve.py, tools/qaudio/tests/test_serve.py`
- **Errors:** None left. A sample vault of the tests by hand showed no artists after an import: its database was written directly with other times than its files, so qaudio read the files, which have no tags. Real vaults keep the times of their files, and a test holds that.
- **Verify:** tests/test_audio_served.py (8), test_photos_served.py and the web server tests passed; qaudio test_serve.py passed, types clean. Looked at in a browser through Caixa: a vault of 4,000 songs, its dashboard and its search, without an error in the console.

### 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back — The left bar, the dashboard cards and the way back

- **Outcome:** The index has a group Audio in its left bar, with each vault and how many songs or episodes it has, and a card for each on the dashboard: its type, what is in it, how long it plays and how much room it takes. None of it is in the timeline. The player shows the name of the box above its own and leads to its index, from the folder and served.
- **Files (mismatch):** prose says `caixa/audio/pages.py, caixa/audio/__init__.py, caixa/audio/player.py, caixa/collectors/audio.py, caixa/collectors/chattr.py, caixa/dashboard.py, caixa/documents/view.py, caixa/service.py, tools/chattr index.html (a colour), tests/test_audio_pages.py; tools/qaudio serve.py, service.js, about.js, its guide, elsewhere.test.mjs`; git says `caixa/audio/__init__.py, caixa/audio/names.py, caixa/audio/pages.py, caixa/audio/player.py, caixa/collectors/audio.py, caixa/collectors/chattr.py, caixa/dashboard.py, caixa/documents/view.py, caixa/service.py, tests/test_audio_import.py, tests/test_audio_pages.py, tests/test_audio_served.py, tools/chattr/src/chattr/templates/index.html, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/page/about.js, tools/qaudio/src/qaudio/page/service.js, tools/qaudio/src/qaudio/serve.py, tools/qaudio/tests/browser/elsewhere.test.mjs, tools/qaudio/tests/test_serve.py`
- **Errors:** Two, put right: the way back would have been taken for something a person did in the vault when an import is undone, so the import writes it; and a page that is served left the way back out, as nothing outside its folder is served by qaudio itself, so a program that does serve it now says so (Player(around=True)).
- **Verify:** test_audio_pages.py, test_audio_served.py, test_audio_undo.py, test_audio_import.py, test_audio_folder.py, test_photos_in_the_box.py and test_photos_only.py passed; qaudio test_serve.py and elsewhere.test.mjs passed; types as before. In a browser: from the index to the vault and back.

### 20261227-08-artists-albums-and-songs-in-the-find-box — Artists, albums and songs in the find box

- **Outcome:** The find box finds artists, albums and songs, and shows and episodes, from the folder and served. A result says whose it is, the year, and the vault, and opens the player there. What is called just what was typed comes first. It loads the pieces of the letters of the words that are typed, and nothing before.
- **Files (mismatch):** prose says `caixa/audio/find.py, caixa/dashboard.py, tools/chattr find.py, find.js, datapieces.py, tests/test_audio_find.py, tools/chattr/tests/test_find.py, web/tests/box-scripts.test.ts, web/tests/e2e-find.test.ts; tools/qaudio commands.py (albums), its guide, tests/test_commands.py`; git says `caixa/audio/find.py, caixa/audio/player.py, caixa/dashboard.py, tests/test_audio_find.py, tools/chattr/src/chattr/datapieces.py, tools/chattr/src/chattr/find.py, tools/chattr/src/chattr/templates/find.js, tools/chattr/tests/test_find.py, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/commands.py, tools/qaudio/tests/test_commands.py, web/tests/box-scripts.test.ts, web/tests/e2e-find.test.ts`
- **Errors:** The guide of qaudio did not list two of its calls (Player, media_type), which its own test said: put right.
- **Verify:** test_audio_find.py (3), test_social_find.py, the tests of all that writes pieces (137) and box-scripts.test.ts passed; qaudio test_commands.py passed. With 100,000 songs of 7,500 names on 11,437 albums: 1.7 s to read and 1.0 s to write (2.2 before each row was turned into text once), 49 MB in all, the largest letter 5.8 MB in 3 pieces. Looked at in a browser from the folder.

### 20261227-09-a-box-with-only-audio — A box with only audio

- **Outcome:** A box with audio and nothing else is a whole box: its index has the left bar, the dashboard and the find box, and is not called empty. The dashboard leaves out what says nothing there: how many years, and the identities. The box page names each vault and what is in it. Messages that come later join it, an undo takes them out again, and a reset keeps the vaults and the way to them.
- **Files (mismatch):** prose says `caixa/audio/upkeep.py, caixa/service.py, caixa/reset.py, caixa/cli.py, tools/chattr pages.py and index.html, web BoxPage.tsx, SettingsPage.tsx, api.ts, locales.ts, tests/test_audio_only.py, web/tests/box-page.test.tsx`; git says `caixa/audio/upkeep.py, caixa/cli.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/reset.py, caixa/service.py, tests/test_audio_only.py, tools/chattr/src/chattr/pages.py, tools/chattr/src/chattr/templates/index.html, web/src/client/api.ts, web/src/client/locales.ts, web/src/client/pages/BoxPage.tsx, web/src/client/pages/SettingsPage.tsx, web/tests/box-page.test.tsx`
- **Errors:** None.
- **Verify:** test_audio_only.py (4), test_photos_only.py, test_audio_pages.py, test_render_pages.py and the reset tests: 73 passed; the web tests of the box page, the photos and Settings passed.

### 20261227-10-the-vaults-in-settings — The vaults in Settings

- **Outcome:** Settings lists the vaults: each with its name, its type, what is in it, and how many files were not there at the last scan. Scan and Rebuild the database run as jobs of one vault, with progress and cancelling, and the index follows. A scan also hears how loud each new file is, as an import promises. A vault whose database is broken says so and can be rebuilt; what a person did in it stays.
- **Files (mismatch):** prose says `caixa/audio/upkeep.py, caixa/audio/names.py, caixa/collectors/audio.py, caixa/service.py, web AudioSection.tsx, SettingsPage.tsx, JobsPage.tsx, store.ts, locales.ts, tests/test_audio_upkeep.py, web/tests/audio-section.test.tsx`; git says `caixa/audio/names.py, caixa/audio/upkeep.py, caixa/collectors/audio.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, tests/test_audio_upkeep.py, web/src/client/locales.ts, web/src/client/pages/AudioSection.tsx, web/src/client/pages/JobsPage.tsx, web/src/client/pages/SettingsPage.tsx, web/src/client/store.ts, web/tests/audio-section.test.tsx`
- **Errors:** None.
- **Verify:** test_audio_upkeep.py (6), test_audio_import.py, test_audio_folder.py and test_photos_upkeep.py: 34 passed; the web tests of the section, the jobs, the store and Settings: 98 passed.

### 20261227-11-looking-up-beside-the-other-jobs — Looking up, beside the other jobs

- **Outcome:** Artists and albums are looked up in a second lane, beside the other jobs. It begins by itself after a plain folder came in, unless the vault says look_up: off, and from Settings for each vault. Other imports, an undo of them and a reset go on meanwhile. A job with the audio itself (an import, its undo, a scan, a rebuild) has the vaults to itself: looking up stops for that long and then goes on. It can be stopped; what was found stays, and the next time asks only about the rest. When Caixa is closed it goes on once the box is opened again in the window. Without a network it fails and says which source did not answer; the import stays done.
- **Files (mismatch):** prose says `caixa/service.py, caixa/audio/upkeep.py, caixa/collectors/audio.py, caixa/collectors/base.py, caixa/cli.py, tests/test_audio_lookup.py, tests/test_worker_protocol.py, web AudioSection.tsx, JobsPage.tsx, Toasts.tsx, store.ts, locales.ts and their tests; tools/qaudio commands.py (About.looks_up) and its guide`; git says `caixa/audio/upkeep.py, caixa/cli.py, caixa/collectors/audio.py, caixa/collectors/base.py, caixa/data/web/app.js, caixa/data/web/build.json, caixa/service.py, tests/test_audio_lookup.py, tests/test_audio_only.py, tests/test_worker_protocol.py, tools/qaudio/docs/Using qaudio from another program.md, tools/qaudio/src/qaudio/commands.py, web/src/client/Toasts.tsx, web/src/client/api.ts, web/src/client/locales.ts, web/src/client/pages/AudioSection.tsx, web/src/client/pages/JobsPage.tsx, web/src/client/store.ts, web/tests/audio-section.test.tsx, web/tests/jobs-page.test.tsx`
- **Errors:** The list of methods in test_worker_protocol.py lacked those of tickets 3 and 6: put right. Found and left in the backlog: a failed job of the photos is announced in the words of another.
- **Verify:** test_audio_lookup.py (10, against made-up sources), test_worker_protocol.py, and the tests of the audio, jobs, progress, reset, undo and the command line passed; the web tests of the section, the jobs and the store: 69 passed; qaudio test_commands.py passed.

### 20261227-12-every-mode-end-to-end — Every mode, end to end

- **Outcome:** The whole way works by keyboard alone, from the box to an artist, an album and a song that plays, and back: from the folder with nothing running, served and read-only, in light and dark, wide and narrow. Every result of the find box about audio leads to its own. With 100,000 songs in five vaults the index opens in 30 ms, as a small box does; its first drawing takes 5 s and the next 3 s.
- **Files (mismatch):** prose says `web/tests/e2e-audio.test.ts, web/tests/e2e-support.ts, tests/test_audio_many.py, web/src/client/pages/AudioSection.tsx`; git says `caixa/data/web/app.js, caixa/data/web/build.json, tests/test_audio_many.py, web/src/client/pages/AudioSection.tsx, web/tests/e2e-audio.test.ts, web/tests/e2e-support.ts`
- **Errors:** The buttons in Settings showed the name of the vault twice over: now it is only read aloud.
- **Verify:** e2e-audio.test.ts: 10 passed, and the browser refused nothing. test_audio_many.py (slow, run by itself): the way back and the page above 9 s for five vaults at once, first drawing 5.3 s, again 3.2 s, what the audio says 1.6 s, the index 165 kB. The first results of a search come after 0.3 s.

### 20261227-13-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- **Outcome:** The README, the Collector guide and Development.md say what audio is in a box, and how it comes in, is found, looked after and taken out. A testing guide leads the maintainer from a trial box to the real one. Every command in them was run as written.
- **Files:** README.md, Development.md, docs/Documentation/Collector.md, the testing guide, web/tests/page.test.tsx
- **Errors:** A test of the window did not know that texts may end in .audio, or that the lead of an undo depends on the importer: put right. Found and left in the backlog: the page of Chattr can miss the last lines of a conversion (a race of a moment, older than this project).
- **Verify:** The project verify command, 2026-12-27: Python 4,247 passed and 5 failed, of which four fail without this project too, and one is the race above, which passed when run again by itself. The window and the pages: 464 passed. The pages of qaudio: none failed. Types: no new errors.

### 20261228-01-audio-across-the-years-in-one-card — Audio across the years, in one card

- **Outcome:** The dashboard has one card, Audio, for all vaults, with a graph of its years, and Across the years has audio as one source in a red of its own (Nord 11; the colour before could not be told from that of Facebook). The card leads to the vault, or to all of them when there are several. The years of the whole box now begin with its oldest song.
- **Files:** `qaudio.commands.About.months`, `caixa/audio/pages.py` (`sources`), Chattr's `index.html`, their tests, Collector.md, the guide for other programs, D2 and D16 of the Requirements, the testing guide.
- **Errors:** None.
- **Verify:** `test_audio_*.py`, the dashboard, social, photo and people tests (96), Chattr's page tests (248), qaudio's `test_commands.py` and `test_documents.py` (28) and `e2e-audio.test.ts` (10) passed; 100,000 songs in five vaults: the first drawing takes 4.0 s; mypy as before; looked at by day and by night, with one vault and with two.

### 20261228-02-changes-to-people-cannot-be-put-on-the-pages-and — Changes to people cannot be put on the pages, and nothing says why

- **Outcome:** Whatever is wrong with the audio, the changes to people are drawn; with a qaudio older than Caixa's the card Audio has no graph. When an update does not work, the bar on the box's page and the line at the foot say why. `caixa doctor` names a tool that is not the one of this Caixa, and the command that puts it right.
- **Files:** `caixa/audio/pages.py`, `caixa/audio/find.py`, `caixa/service.py` (`pages.pending` has `failed`), `caixa/requirements.py`, Chattr's `index.js`, their tests, Collector.md.
- **Errors:** Found on the way, and older than this project: when a job ended while the page was asking for the list of jobs, the late answer brought it back, and the bar stayed at Redrawing the pages until the page was loaded again. Put right here, as the bar could not say why an update had failed.
- **Verify:** The maintainer's steps replayed with the qaudio of the day before: failed as reported before, drawn now. The audio, dashboard, people, doctor, photo and social tests (178), Chattr's page tests (248), and `box-scripts`, `e2e-categories`, `e2e-people`, `e2e-audio` and `e2e-big` (33) passed; mypy as before; a failed update looked at in the browser. Which cause it was on the maintainer's computer is still to be heard.

### 20261228-03-the-contacts-file-outside-the-box-is-needed-for — The contacts file outside the box is needed for every drawing of the pages

- **Outcome:** The contacts file chosen in Settings is read once, when it is chosen, and the names, phone numbers and email addresses are kept in the box (`.caixa/contacts.sqlite`). Imports, drawings and Settings use those: the file can be moved or deleted. While it is still where it was, an import reads a newer version of it. A box made before keeps what its file says when it is opened; if the file is gone by then, everything goes on with the names the box has, and Settings and the next import say to choose the file again. An undo and a reset leave what is kept; emptying the setting takes it out.
- **Files:** `caixa/contacts.py` (new), `caixa/settings.py`, `caixa/collectors/chattr.py`, `caixa/service.py`, Chattr's `people.py` (`Contacts.cards`), the texts of Settings in English and Chinese, their tests, Collector.md.
- **Errors:** None. Found by the whole suite and not of this ticket: qfoto's and qaudio's files.py differ since d36abc4 (in the backlog).
- **Verify:** The report replayed with a made-up family: a contacts file chosen, an import, the file deleted, a rename, an update. Before: the very message reported, and Settings refused to save; now it is drawn and saved. `tests/test_contacts_setting.py` 14 passed, the Settings page and browser tests 45, mypy as before (41). Whole suite: 4,260 passed, 8 failed: four older scan and PDF tests that fail in this container without the change, three tests of the serve commands that ran out of time under load and pass alone, and the one now in the backlog.

### 20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the — qfoto's files.py and qaudio's are no longer the same

- **Outcome:** The files that qfoto and qaudio share are the same again: sizes are put into words in files.py in both.
- **Files:** tools/qaudio: files.py, interview.py
- **Errors:** None.
- **Verify:** test_shared_with_qfoto passes, and so do the 693 tests of qaudio. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

### 20261229-02-the-years-total-counts-audio-kept-so-by-a-test — The Years total counts audio: kept so by a test

- **Outcome:** The years at the top of the dashboard count audio already, since 20261228-01. A test holds that now, and D16 says so.
- **Files:** `tests/test_audio_pages.py`, Requirements D16
- **Errors:** None.
- **Verify:** `tests/test_audio*.py`: 70 passed. A made-up box: 1 year (2024) with messages only, 49 years (1976 to 2024) with a vault of songs.

---

## Errors and deviations

- **20261227-01-qaudio-comes-with-caixa**: None.
- **20261227-02-qaudio-brings-a-vault-to-another-place-whole**: None.
- **20261227-03-bringing-a-vault-into-the-box**: None left. While building: an answer to the question before was overwritten by the new default, as the page updates later than it seems; the test for it failed first.
- **20261227-04-a-plain-folder-of-audio-becomes-a-vault**: None left. While building: a folder without any audio left an empty Audio folder, and without FFmpeg nothing said that the loudness was not heard; both have a test.
- **20261227-05-undo-of-an-audio-import**: None left.
- **20261227-06-the-player-in-caixa-s-window**: None left. A sample vault of the tests by hand showed no artists after an import: its database was written directly with other times than its files, so qaudio read the files, which have no tags. Real vaults keep the times of their files, and a test holds that.
- **20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back**: Two, put right: the way back would have been taken for something a person did in the vault when an import is undone, so the import writes it; and a page that is served left the way back out, as nothing outside its folder is served by qaudio itself, so a program that does serve it now says so (Player(around=True)).
- **20261227-08-artists-albums-and-songs-in-the-find-box**: The guide of qaudio did not list two of its calls (Player, media_type), which its own test said: put right.
- **20261227-09-a-box-with-only-audio**: None.
- **20261227-10-the-vaults-in-settings**: None.
- **20261227-11-looking-up-beside-the-other-jobs**: The list of methods in test_worker_protocol.py lacked those of tickets 3 and 6: put right. Found and left in the backlog: a failed job of the photos is announced in the words of another.
- **20261227-12-every-mode-end-to-end**: The buttons in Settings showed the name of the vault twice over: now it is only read aloud.
- **20261227-13-documentation-testing-guide-and-completion-report**: A test of the window did not know that texts may end in .audio, or that the lead of an undo depends on the importer: put right. Found and left in the backlog: the page of Chattr can miss the last lines of a conversion (a race of a moment, older than this project).
- **20261228-01-audio-across-the-years-in-one-card**: None.
- **20261228-02-changes-to-people-cannot-be-put-on-the-pages-and**: Found on the way, and older than this project: when a job ended while the page was asking for the list of jobs, the late answer brought it back, and the bar stayed at Redrawing the pages until the page was loaded again. Put right here, as the bar could not say why an update had failed.
- **20261228-03-the-contacts-file-outside-the-box-is-needed-for**: None. Found by the whole suite and not of this ticket: qfoto's and qaudio's files.py differ since d36abc4 (in the backlog).
- **20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the**: None.
- **20261229-02-the-years-total-counts-audio-kept-so-by-a-test**: None.

---

## Bugs found

- **Phase1-QaudioIntegration-20261227-11-b1** (fixed, low): A failed or stopped job of the photos is announced as Updating the pages failed — ticket 20261227-11-looking-up-beside-the-other-jobs
- **Phase1-QaudioIntegration-20261227-13-b1** (fixed, low): Chattr's own page can miss the last lines of a conversion — ticket 20261227-13-documentation-testing-guide-and-completion-report
- **Phase1-QaudioIntegration-b1** (fixed, high): Changes to people cannot be put on the pages, and nothing says why — ticket 20261228-02-changes-to-people-cannot-be-put-on-the-pages-and
- **Phase1-QaudioIntegration-b2** (fixed, high): The contacts file outside the box is needed for every drawing of the pages — ticket 20261228-03-the-contacts-file-outside-the-box-is-needed-for
- **Phase1-QaudioIntegration-b3** (fixed, low): qfoto's files.py and qaudio's are no longer the same — ticket 20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the

---

## Testing guide for human testers

Run `(not named in Requirements)` first and confirm it passes, then walk through each
ticket below by hand.

### 20261227-01-qaudio-comes-with-caixa — qaudio comes with Caixa

- Try: Installing Caixa installs qaudio, and `caixa doctor` names it and what FFmpeg is for
- Try: The README of a new box says what `Audio/` is; that of an older box is told so with the first audio, unless a person wrote it
- Try: No undo of another import touches `Audio/`, and a reset leaves it
- Try: The vaults' databases, settings and logs are never given out by the box's server

### 20261227-02-qaudio-brings-a-vault-to-another-place-whole — qaudio brings a vault to another place whole

- Try: `commands.copy_vault` copies a vault whole: audio, playlists, stars, plays, texts, pictures, names and settings. Each file is checked, and nothing is read again
- Try: Moved on the same disk the folder is renamed; to another disk each original goes only once its copy is checked
- Try: Stopped, the same call goes on from there; a dry run says what would come and how much room it takes
- Try: A vault that is used in place is copied without what belongs to the other program, and is never moved
- Try: `commands.library` makes the page above vaults also where there is only one
- Try: All of it is in "Using qaudio from another program"

### 20261227-03-bringing-a-vault-into-the-box — Bringing a vault into the box

- Try: Pointed at a vault, the import screen says its name and its type before anything else, and the name can be changed
- Try: The preview says how many artists, albums, songs and playlists there are, the first and last year, and the room it takes in GB; without enough room it still says first what it found
- Try: The vault is in `Audio/<name>/` with everything a person did in it, and the player is at `Audio/index.html`
- Try: A name that is taken is refused with a plain reason; a vault the box has already gets only its new songs
- Try: A folder with several vaults in it brings all of them, each by its name and type
- Try: Stopped or cancelled, the same import goes on from there

### 20261227-04-a-plain-folder-of-audio-becomes-a-vault — A plain folder of audio becomes a vault

- Try: Caixa asks whether it is music or spoken word, and for a new vault's name or one of the box's vaults of that type
- Try: Files are copied, or moved when asked, filed as qaudio files them, and heard for their loudness, in one job
- Try: Imported again, only what is new comes in
- Try: The preview says what will be converted, what is there already, what cannot be read, and that FFmpeg is missing when it is needed

### 20261227-05-undo-of-an-audio-import — Undo of an audio import

- Try: A vault that was copied in, or made from a folder, goes out again, and `Audio/` with the last one
- Try: An import that added to a vault takes out what it brought, and nothing else
- Try: An import that moved cannot be undone, and says so before it begins
- Try: When a person did something in the vault since, the undo says so first
- Try: A file someone put into the vault by hand is not deleted

### 20261227-06-the-player-in-caixa-s-window — The player in Caixa's window

- Try: Served by Caixa, the player plays, seeks and searches, for one vault and across several
- Try: Stars, plays, playlists, photos and texts made there are in the vault, and are kept by qaudio's own code
- Try: Read-only, everything is shown and played and nothing is changed
- Try: The player's scripts are let in on its page only; the policy of the box's other pages is the same as before
- Try: A change that does not come from the player's own page is refused

### 20261227-07-the-left-bar-the-dashboard-cards-and-the-way-back — The left bar, the dashboard cards and the way back

- Try: The left bar has a group Audio with each vault by its name and how many songs or episodes it has
- Try: The dashboard has a card for each vault: name, type, how many of what, how long, how much room
- Try: Audio is not in the box's timeline by month
- Try: The player shows the box's name and leads to its index, from the folder and served
- Try: After an import the index is up to date by itself

### 20261227-08-artists-albums-and-songs-in-the-find-box — Artists, albums and songs in the find box

- Try: Artists, albums and songs, and shows and episodes, are found from the folder and served, with the vault they are in
- Try: Each result opens the player where it is
- Try: The first page does not load more than before; with 100,000 songs a letter's piece is there quickly, and the time to draw is measured
- Try: No identity, found name or calendar entry comes from audio

### 20261227-09-a-box-with-only-audio — A box with only audio

- Try: The index has its left bar, its dashboard and its find box
- Try: The way in and the way back work
- Try: Messages imported later find their place beside it

### 20261227-10-the-vaults-in-settings — The vaults in Settings

- Try: Settings shows each vault with its name, its type and how much is in it
- Try: Scan and Rebuild the database run as jobs, with progress and cancelling, and the index follows
- Try: The reset says that `Audio/` stays

### 20261227-11-looking-up-beside-the-other-jobs — Looking up, beside the other jobs

- Try: After a plain folder came in, looking up begins by itself, unless the vault's setting is off
- Try: Other imports run meanwhile, and only what would disturb it waits or is refused, with the reason
- Try: It has progress, can be stopped, and goes on from there the next time
- Try: Settings has **Look up artists and albums** for each vault
- Try: Without a network it says so, and nothing else fails

### 20261227-12-every-mode-end-to-end — Every mode, end to end

- Try: From the folder with nothing running, served, and read-only: index, player, album, song and back, without a broken link
- Try: With 100,000 songs in five vaults the index opens as quickly as without them, and drawing what audio adds takes seconds
- Try: By keyboard, and in light and dark

### 20261227-13-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- Try: Caixa's README and `Development.md` say what audio is in a box
- Try: A testing guide for the maintainer's own vault
- Try: The completion report
- Try: The project's verify command passes

### 20261228-01-audio-across-the-years-in-one-card — Audio across the years, in one card

- Try: *Across the years* has audio as one source, with a colour that can be told from the others
- Try: The dashboard has one card, *Audio*, with a graph of its years, for all vaults of whatever type
- Try: The card leads to the player: to the vault when there is one, to all of them when there are several
- Try: A song or an episode without a date is counted, and is in no year

### 20261228-02-changes-to-people-cannot-be-put-on-the-pages-and — Changes to people cannot be put on the pages, and nothing says why

- Try: Changes to people are drawn whatever is wrong with the audio, and with a qaudio older than Caixa's
- Try: When an update does not work, the bar on the box's page says why, until one works or something else is changed
- Try: `caixa doctor` names a tool that is not the one that came with this Caixa, and the command that puts it right

### 20261228-03-the-contacts-file-outside-the-box-is-needed-for — The contacts file outside the box is needed for every drawing of the pages

- Try: A contacts file is read when it is chosen; with the file deleted, imports still name people from it, changes to people are drawn, and Settings saves
- Try: In a box whose file was gone before anything was kept, changes are drawn, imports run, everyone keeps their name, and Settings and the import say what to do
- Try: A box made before keeps what its file says when it is opened, if the file is there
- Try: Only names, phone numbers and email addresses are kept; an undo and a reset leave them, and emptying the setting takes them out

### 20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the — qfoto's files.py and qaudio's are no longer the same

- Try: `tests/test_shared_with_qfoto.py` passes for every file.
- Try: qaudio's questions say sizes as before.

### 20261229-02-the-years-total-counts-audio-kept-so-by-a-test — The Years total counts audio: kept so by a test

- Try: With audio in the box, the years at the top of the dashboard begin with its oldest recording.
- Try: A test fails if that ever changes.

---

## Backlog

- Identities, pages of people, calendars or Names to match from audio.
- Editing tags in Caixa.
- Joining vaults, or merging the playlists, stars and plays of two copies of one vault.
- Taking over plays from Apple Music in Caixa's window. `qaudio history` does it, on a vault in a box too.
- Use from other devices, or by other people.
