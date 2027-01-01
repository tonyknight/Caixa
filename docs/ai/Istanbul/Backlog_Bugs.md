# Bug backlog

Bugs discovered while working on this release train, in order. New entries go
at the end. Use `bora dev bug` to update them.

## Phase1-QfotoIntegration-b1: tools/install.sh accepts Python 3.15, which qfoto cannot be installed with

- **Status:** fixed
- **Severity:** high
- **Found:** 2026-12-25, Phase1-QfotoIntegration
- **Fixed by:** Phase1-QfotoIntegration, ticket 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto

On a Mac whose python3 is 3.15, tools/install.sh stops at 'Building wheel for pi-heif'. qfoto reads HEIC with pi-heif, whose newest release (1.4.0) has ready-made packages for Python 3.10 to 3.14 only, so pip tries to compile it. Likely cause: tools/install.sh only checks for 3.10 or newer; tools/qfoto/tools/install.sh already stops at 3.14. All packages of Caixa, Chattr, qfoto and qaudio exist ready-made for 3.14 on Apple silicon (checked 2026-12-25). Workaround: brew install python@3.14, remove .venv, tools/install.sh --python python3.14. Suggested fix: choose a Python from 3.10 to 3.14 as qfoto's script does, have Homebrew install 3.14 when there is none, and say what to do when .venv was made with a newer one.

## Phase1-QfotoIntegration-b2: A qfoto library that is refused for want of room is not said to be recognised

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-25, Phase1-QfotoIntegration
- **Fixed by:** Phase1-QfotoIntegration, ticket 20261227-01-a-qfoto-library-that-is-refused-for-want-of-room

Reported by the maintainer on 2026-12-25 with a library of 93 GB and 70 GB free. The preview says only 'These photos cannot be imported: There is not enough room for .../Photos: 93,341,084,539 bytes are needed and 70,639,931,392 are free.' The library was recognised (that check is only made for a whole library), but the reason comes before the words that say so, and nothing says that Move, on the same disk, needs no more room because the folder itself is renamed. Files: _preview_whole in caixa/collectors/photos.py, copy_library in tools/qfoto/src/qfoto/copying.py. Suggested fix: say first that the folder is a qfoto library, give the sizes in GB, and, when the library and the box are on one disk, name the Move option as the way that takes no more room; the start of the import has the same words.

## Phase1QAudio-b1: Look-ups ask MusicBrainz less often than it allows

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-26, Phase1QAudio
- **Fixed by:** Phase1QAudio, ticket 20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows

Reported by the maintainer on 2026-12-26 with a vault of over 700 artists: the look-up is very slow and the computer idles. MusicBrainz allows one question a second for each address (https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting), so its part cannot use more processors. But qaudio waits for each answer before it asks the next, so slow answers slow it down further. Measured with made-up answers of 2 seconds: one question each 2.0 s, 6 s an artist, 70 minutes for 700; with four under way at once and still at least 1.05 s between their starts: 38 minutes. And an artist whose name others have too costs a question or more for each of them (4 of one name: 6 questions in place of 3). Files: tools/qaudio/src/qaudio/lookup/asking.py (at_once=1 for MusicBrainz), lookup/__init__.py (one thread asks it), lookup/who.py. Suggested fix: several questions to MusicBrainz under way at once, their starts still 1.05 s apart; for a name that several have, one search with the titles of the albums here in place of reading every candidate's albums; and texts and pictures put on the page while it goes on, not only at its end.

## Phase1QAudio-b2: Pictures are fetched three at a time, and Wikimedia allows two

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-27, Phase1QAudio
- **Fixed by:** Phase1QAudio, ticket 20261227-01-pictures-are-fetched-three-at-a-time-and

Found on 2026-12-27 while looking into the maintainer's report that most artists have no photo. Wikimedia's robot policy allows two downloads at once from upload.wikimedia.org and 25 Mbit/s in all, and one question at a time to its wikis (https://wikitech.wikimedia.org/wiki/Robot_policy, read through a search only); it answers 429 beyond that. qaudio fetches pictures three at a time and asks each wiki three questions at a time. After three failures in a row the pictures are left alone until the next run, so a short refusal can leave hundreds of artists without one. Whether this happened in the maintainer's run is not known. Files: tools/qaudio/src/qaudio/lookup/asking.py. Suggested fix: two at once for pictures, one for each wiki, and more patience before pictures are given up.

## Phase1QAudio-b3: After a look-up nothing says who is missing something, and why

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-27, Phase1QAudio
- **Fixed by:** Phase1QAudio, ticket 20261227-02-after-a-look-up-nothing-says-who-is-missing

Reported by the maintainer on 2026-12-27 after a whole look-up of over 700 artists: there are no details on what it missed or why, and most artists have no photo. The end of the look-up gives numbers only. Tried on a made-up vault, an artist shows two letters because: they only have songs on albums of many artists and fewer than ten, so they are never asked about; they have single songs and no album, so they wait on To check even when MusicBrainz knows one of that name only; no album here is theirs there; MusicBrainz does not know them; it has no link to Wikidata; Wikidata has no picture; or the pictures were refused. Files: tools/qaudio/src/qaudio/telling.py, lookup/__init__.py, lookup/wanted.py, lookup/who.py. Suggested fix: a list of who has no photo or text, with the reason and what to do, on the page and by the command.

## Phase1QAudio-b4: A playlist whose search cannot be read leaves the Playlists page empty

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-27, Phase1QAudio
- **Fixed by:** Phase1QAudio, ticket 20261227-09-a-playlist-whose-search-cannot-be-read-leaves-the

qaudio, the page. A playlist written by hand with a query that cannot be read, such as {"query": "nobody:knows"}: the Playlists page then draws no tiles at all, not even those of the other playlists, as pictureOfList (views.js) reads the query while the tiles are drawn. Expected: the others are there, and that one says what is wrong with its search.

## Phase1-QaudioIntegration-20261227-11-b1: A failed or stopped job of the photos is announced as Updating the pages failed

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-27, Phase1-QaudioIntegration, ticket 20261227-11-looking-up-beside-the-other-jobs
- **Fixed by:** Phase1-QaudioIntegration, ticket 20261227-11-looking-up-beside-the-other-jobs

In Caixa's window, a scan, a rebuild or a maps update of the photos that fails is announced as 'Updating the pages failed: ...', and one that a person stopped as 'Updating the pages failed: ' with nothing after it. To see it: start Update the maps in Settings without a network. The Jobs page itself says it right. Files: web/src/client/Toasts.tsx (every kind that it does not name falls to toast.refreshFailed) and web/src/client/store.ts. Suggested fix: words of its own for kinds that begin with photos-, and no notice when a person stopped it, as the audio jobs have since ticket 11.

## Phase1-QaudioIntegration-20261227-13-b1: Chattr's own page can miss the last lines of a conversion

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-27, Phase1-QaudioIntegration, ticket 20261227-13-documentation-testing-guide-and-completion-report
- **Fixed by:** Phase1-QaudioIntegration, ticket 20261227-13-documentation-testing-guide-and-completion-report

Seen once, in a full run of the tests on a busy computer: test_the_progress_panel_polls_until_the_job_ends (tools/chattr/tests/test_web_convert.py) failed, as the page said Done but lacked the last line that the conversion had printed. It passes by itself. Older than this project (Chattr's web page was not changed in it). To see it: a conversion has to end between the moment the page's log is taken and the moment its state is read; the page then asks no more, so the last lines stay unseen until it is loaded again. File: tools/chattr/src/chattr/web.py, where a job's page is drawn. Suggested fix: read the state first and the log after it.

## Phase1QAudio-b5: The page breaks when qaudio is updated while it is running

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-27, Phase1QAudio
- **Fixed by:** Phase1QAudio, ticket 20261229-01-the-page-breaks-when-qaudio-is-updated-while-it

qaudio, pages.py. A look-up can run for hours. When qaudio is updated meanwhile (git pull in an editable install), the program in memory goes on writing the page: the list of scripts in index.html is the old one, from memory, while the scripts beside it are copied from the disk and are the new ones. A new script that the others need is then not in the page. Seen: 'qaudio.dashboard is not a function' on the first page, where everyone's pictures are; with an older one still running, 'qaudio.takesPhoto is not a function' on Artists too. To see it: start a look-up with 0861716, put the src of f7e1bd2 in its place while it runs, let it end, open index.html. Nothing in the vault is lost; a scan with the new qaudio makes the page whole again. Expected: a running qaudio writes a page whose parts belong together, whatever happens to its files on the disk.

## Phase1-QaudioIntegration-b1: Changes to people cannot be put on the pages, and nothing says why

- **Status:** fixed
- **Severity:** high
- **Found:** 2026-12-28, Phase1-QaudioIntegration
- **Fixed by:** Phase1-QaudioIntegration, ticket 20261228-02-changes-to-people-cannot-be-put-on-the-pages-and

Reported by the maintainer on 2026-12-28, after bringing a music vault into a box with messages: Update the pages shows the bar for a second, and then the changes wait as before. The changes themselves are saved. Two faults. (1) A drawing that fails says nothing on the box's page: the bar goes back to 'changes not yet on the pages' (tools/chattr/src/chattr/templates/index.js, learnPending; pages.pending in caixa/service.py). (2) The first thing a drawing does is to ask what the vaults hold, and whatever goes wrong there ends it. Replayed with a box of messages and a vault: it draws with odd or missing titles, artists and dates, with a vault that is broken, gone, in use or of the earlier version; it fails, just as reported, when the Python that runs Caixa finds a qaudio older than Caixa's own, such as that of a checkout of its own: 'About' object has no attribute 'months' (since 20261228-01). Whether that is the cause on the maintainer's computer is not known. Suggested fix: the audio never stops a drawing; the bar says why the last update did not work; caixa doctor names a tool that is not the one of this checkout.

## Phase1-QaudioIntegration-b2: The contacts file outside the box is needed for every drawing of the pages

- **Status:** fixed
- **Severity:** high
- **Found:** 2026-12-28, Phase1-QaudioIntegration
- **Fixed by:** Phase1-QaudioIntegration, ticket 20261228-03-the-contacts-file-outside-the-box-is-needed-for

Reported by the maintainer on 2026-12-28, and the cause of Phase1-QaudioIntegration-b1 on their computer: the contacts file (.vcf) chosen in Settings had been moved, and Update the pages failed with 'No such file or directory'. Caixa keeps only the file's path and reads the file anew for every import and every drawing (_name_people in caixa/collectors/chattr.py, through commands.people of Chattr). Without the file: no page is drawn, no import of messages runs, and Settings saves nothing at all, whatever was changed (save in caixa/settings.py checks the path each time). The names that the file gave before are in the box's database and are not lost. Expected: a contacts file is read once, when it is chosen, and what it says is kept in the box. Suggested fix: a small database in .caixa with the names, numbers and addresses, which an undo and a reset leave, as they do the settings; a box made before reads its file when it is opened, if the file is there.

## Phase1-QaudioIntegration-b3: qfoto's files.py and qaudio's are no longer the same

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-28, Phase1-QaudioIntegration
- **Fixed by:** Phase1-QaudioIntegration, ticket 20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the

tests/test_shared_with_qfoto.py fails for files.py since d36abc4: size_in_words was added to qfoto's copy only. Nothing in either tool works wrongly; the test keeps the two copies alike. Suggested fix: the same function in qaudio's files.py, or files.py taken out of SAME. Found in the whole suite run for 20261228-03.

## Phase1-QfotoIntegration-b3: qfoto's page can break when qfoto is updated while it is running

- **Status:** fixed
- **Severity:** medium
- **Found:** 2026-12-29, Phase1-QfotoIntegration
- **Fixed by:** Phase1-QfotoIntegration, ticket 20261229-01-qfoto-s-page-can-break-when-qfoto-is-updated

The same fault as Phase1QAudio-b5, in tools/qfoto/src/qfoto/index.py (_write_page, _copy). The list of scripts in index.html comes from the program in memory (SCRIPTS), and the scripts beside it are copied from the disk. When qfoto is updated during a long import, the page it writes at the end can lack a new script that the others need. Found on 2026-12-29 by reading the code while the backlog was reviewed; not seen happen. Nothing in the library would be lost, and a scan with the new qfoto would make the page whole again. Suggested fix: the same as for Phase1QAudio-b5, in both tools at once.

## QVideo-b1: qaudio: the queue is too narrow on a telephone

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-29, QVideo
- **Fixed by:** QVideo, ticket 20261230-01-qaudio-the-queue-is-too-narrow-on-a-telephone

Found while the same panel was made for qvideo. Below 760 pixels qaudio's queue should fill the screen; it is only as wide as its text (84 of 360 pixels in Chromium), because justify-self: end from the rule for 999 pixels still applies to it. In tools/qaudio/src/qaudio/page/page.css add justify-self: stretch to .coming in the rule for 760 pixels, as qvideo has it.

## QVideo-b2: qaudio: a picture or a text of someone without a folder loses the part of the name before a slash

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-29, QVideo
- **Fixed by:** QVideo, ticket 20261230-02-qaudio-a-picture-or-a-text-of-someone-without-a

For an artist called One/Two that has no folder of its own (a guest, or a vault used in place), qaudio writes .qaudio/about/Two.jpg and Two.md. It is found again, but another artist called Two would take the same names. Cause: describe.py uses naming.file(name) without naming.inside(name).

## QVideo-b3: The import command says nothing of looking up, and running an import again waits for it

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-29, QVideo
- **Fixed by:** QVideo, ticket 20261230-03-the-import-command-says-nothing-of-looking-up-and

caixa import audio (and video) with a plain folder starts looking up artists and ends at once. The look-up is then marked as interrupted, and goes on when the box is opened in Caixa's window, but the command does not say so. Running the same import again (caixa jobs, again) waits until everyone is looked up, which can take hours, and says so. Both should do the same: say that it goes on in the window, or wait. Found in 20261229-28.

## QVideo-b4: qfoto files a video whose camera clock was never set under 1904

- **Status:** fixed
- **Severity:** low
- **Found:** 2026-12-29, QVideo
- **Fixed by:** QVideo, ticket 20261230-04-qfoto-files-a-video-whose-camera-clock-was-never

The date in such a video (QuickTime CreateDate) is zero, and exiftool gives it as 1 January 1904. qfoto takes that as the date: the video goes to 1904/1 - January and is named (1904-01-01) 00-00-00, where Undated would be right. qvideo does not believe a camera date before 1970; the same check in tools/qfoto/src/qfoto/metadata.py would do. Videos that are filed so already would need a scan that reads them again. When such a video moves to the home videos it takes that name, and so that date, with it.

## QVideo-b5: An import stands still on one file, does not say on which, and cannot be stopped

- **Status:** open
- **Severity:** medium
- **Found:** 2027-01-01, QVideo
- **Fixed by:**

Reported by the maintainer on 2027-01-01: an import of 210 videos (20.7 GB) into a box stayed at 771.7 MB. The cause on their computer is not known yet. To see the same: start an import of some hundred videos in Caixa's window and stop one of its worker processes (kill -STOP) while it copies. qvideo gives the files their places in order (in_order in parallel.py), so one file that cannot be read on (a sleeping or failing disk, a network folder) holds up all behind it: the others are copied into .qvideo/incoming, eight for each worker, and then nothing goes on. The line in the terminal stays as it was, and nothing says which file is waited for. Stop is only asked after each finished file (_bring_all in importer.py), so it has no effect. Ctrl-C says 'Stopped Caixa.' after 30 seconds, but the program only ends with a second Ctrl-C. Nothing is lost: running the import again brought in all of them. qaudio brings files in the same way; not tried there. Expected: after half a minute without a finished file, the file that is waited for is named; the others get their places meanwhile; Stop and one Ctrl-C work at once; a file that stands still for long is named as failed, and the import ends without it.
