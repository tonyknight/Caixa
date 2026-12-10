---
hierarchy:
- Istanbul
- Social
last_reviewed: 2026-12-10
status: complete
origin_branch: working
execute_branch: 2026-Istanbul/Social
---

# Social Completion

Focus: Social posts as a domain of the box, Facebook and Instagram first: import the owner's own photo and video posts, albums, stories and friends from a platform export, file each picture once by date with its date and place written inside, and browse them off-platform through a Social section with a dashboard, posts, photos by album, and friends matched to the box's identities

Verify command (Requirements *Testing requirements*): **`PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && (cd tools/chattr && python -m pytest -q tests) && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`**. Last run 2026-12-10: Python 2,690 passed, 3 failed (one fixed by ticket 14; two fail on `working` too: a PDF date read from a scan, and the Chattr mirror's history, which the container cannot fetch); Chattr 964 passed; the window's 414 tests passed; mypy at its baseline of 41.

---

## Tickets

### 20261210-01-synthetic-facebook-and-instagram-exports — Synthetic Facebook and Instagram exports

- **Outcome:** Synthetic Facebook and Instagram exports for the fixture family, as folders and zips, plus the Facebook export a year later (two more posts, one caption edited). Every case R1 lists is in them, and `SocialFamily.expected` states what each holds (posts kept, left out by kind, pictures, videos, albums, tags, friends, followers, stories) for the readers' tests to compare with.
- **Files:** `tests/fixtures/social_family.py` (new), `tests/test_social_family.py` (new, 13 tests), `tests/conftest.py` (the `social_family` fixture), `tests/fixtures/README.md`.
- **Errors:** The first Instagram test looked for an accented letter's double encoding; its captions have em dashes instead, so the test now looks for the em dash's. exiftool was installed in the container for later tickets.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_family.py`: 13 passed. `tests/test_master.py tests/test_dashboard.py`: 25 passed (the shared test setup).

### 20261210-02-migration-10-the-social-tables-and-found-name — Migration 10: the social tables and found-name sources

- **Outcome:** Migration 10 adds `social_albums`, `social_media`, `social_posts`, `social_post_media` and `social_connections`, and lets found names come from `friend` and `follower`. Posts, pictures and videos are ordinary items, so a caption is found by the full-text search that messages already have (tested). A version-9 master keeps every found name and link when Caixa opens it.
- **Files:** `caixa/schema.py` (`MIGRATION_10`), `tests/test_social_schema.py` (new, 5 tests).
- **Errors:** Rebuilding `found_names` naively would have cascade-deleted `found_name_items` with foreign keys on; the migration fills new tables, drops the old child then parent, and renames (the rename rewrites the new child's reference). The test's first comparison failed only because Caixa's connection returns `sqlite3.Row`.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_schema.py tests/test_identities_schema.py tests/test_textsearch.py tests/test_master.py tests/test_documents_schema.py`: 42 passed. mypy: 41 errors, the same as before the change (this container's baseline; the earlier projects' "8" was another mypy setup).

### 20261210-03-the-shape-and-the-facebook-reader — The shape and the Facebook reader

- **Outcome:** `caixa/social/model.py` is the one shape every platform reads into (media, posts, albums, connections, the export with its left-out counts and notes; a picture's date by D7). `caixa/social/facebook.py` finds a Facebook export (its folder, a folder inside it, a folder holding several exports, or the unpacked parts of a split export) and reads it: exactly the synthetic export's expected posts, left-out counts, pictures, videos, albums, Timeline, tags, friends, cross-post and thread.
- **Files:** `caixa/social/__init__.py`, `caixa/social/model.py`, `caixa/social/facebook.py` (new); `tests/test_social_model.py` (4 tests), `tests/test_social_facebook.py` (11 tests).
- **Errors:** In T02 the reader was written before its test was run; red was then confirmed by running the tests without the reader (ImportError), before committing.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_family.py`: 28 passed. mypy: 41, unchanged.

### 20261210-04-the-instagram-reader — The Instagram reader

- **Outcome:** `caixa/social/instagram.py` reads the synthetic Instagram export exactly as it is stated (4 posts, 2 stories, 1 archived, 7 pictures, 2 videos, 1 repost left out, followers, following, a tag, a cross-post, a thread), and still does when posts move to `content/` and stories into `other_content.json`. What both Meta readers share is now `caixa/social/meta.py`.
- **Files:** `caixa/social/meta.py` (new), `caixa/social/facebook.py` (uses it), `caixa/social/instagram.py` (new), `tests/test_social_instagram.py` (new, 7 tests).
- **Errors:** None.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_model.py tests/test_social_facebook.py tests/test_social_instagram.py tests/test_social_family.py`: 35 passed. mypy: 41, unchanged.

### 20261210-05-filing-pictures-and-videos — Filing pictures and videos

- **Outcome:** `caixa/social/filing.py` files every picture and video of an export once: `Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>` and `Social/<Platform>/Videos/…`, albums named as the platform shows them (two *Summer*s by year), Timeline for the rest; HEIC, PNG, WebP as JPEG; the post's date (D7) with its offset and the place (its own, else its post's) written inside, never an IP; thumbnails in `.data/social/<platform>/`; prepared on the workers, moved on one thread in date and post order; filing again reuses everything; without exiftool the pictures are still filed and the gap counted. `caixa doctor` names HEIC support and what exiftool is for.
- **Files:** `caixa/social/filing.py` (new), `caixa/diagnostics.py`, `tests/test_social_filing.py` (new, 15 tests), `tests/test_diagnostics.py` (1 test).
- **Errors:** Three test mistakes, fixed in the tests: a video's date shown by exiftool in the machine's zone (now compared in UTC); sorted names put " 2.jpg" before ".jpg"; EXIF's own longitude is unsigned (the test now reads exiftool's signed composite). Same-second numbering first followed the pictures' ids; it now follows the post's order. exiftool and ffmpeg are installed in the container, so the metadata and video thumbnail tests ran for real.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_filing.py tests/test_diagnostics.py tests/test_social_model.py tests/test_social_facebook.py tests/test_social_instagram.py`: 51 passed. mypy: 41, unchanged.

### 20261210-06-the-facebook-and-instagram-importers — The Facebook and Instagram importers

- **Outcome:** **Facebook** and **Instagram** importers, in the window and on the command line (`caixa import facebook <zip|folder>`). A preview says what would be kept (posts, pictures, videos, albums, stories), what is left out and why, what is new on a re-import, the friends or followers and the message threads; a run reads, files on the workers, stores everything as one import (`caixa/social/store.py`: posts, pictures and videos as items, captions searchable), then imports the messages with the existing Messenger and Instagram importer unless **Import messages** is off. Importing again adds nothing; the newer export adds 4 items and updates the edited caption. Undo (the box's own snapshot) leaves the box exactly as before. Cancelling during filing stores nothing and leaves nothing staged.
- **Files:** `caixa/social/store.py`, `caixa/collectors/social.py` (new); `caixa/collectors/registry.py`, `pyproject.toml` (registered), `caixa/box.py` (README), `caixa/social/filing.py` (staged files cleared even when stopped); `tests/test_social_store.py` (5), `tests/test_social_import.py` (10), `tests/test_collector_contract.py` (two tests that list the built-in importers now include `social`: their intent is unchanged).
- **Errors:** The store test first expected 01:30 UTC for 21:30 at UTC-5 (it is 02:30), and posts took their offset from the machine's zone while pictures used the zone given to filing; `store` now takes the same zone. T02's tests all passed on the first run, so red was confirmed by running them without the importers (10 failed).
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_import.py tests/test_social_store.py tests/test_collector_contract.py tests/test_undo.py`: 61 passed; `tests/test_cli_commands.py tests/test_diagnostics.py tests/test_cli.py`: 33 passed. mypy: 41, unchanged.

### 20261210-07-people-friends-followers-and-tags — People: friends, followers and tags

- **Outcome:** Friends, removed friends, followers, following and tagged people become found names at import (`caixa/social/people.py`). Only sure matches are made by themselves: the same name, or for a handle the same username an identity is known by. Identities matched to tags are linked to the post and its pictures (`depicted`), recomputed after every decision so an undone match unlinks. Friends and followers stay out of Names to match and its count. Through the service: `identities.match` matches one by hand (a follower's username becomes the identity's Instagram username), `identities.new` with `category`/`subcategory` makes an identity of a dragged name in that category; decisions hold for later imports.
- **Files:** `caixa/social/people.py` (new), `caixa/identities/names.py`, `caixa/dashboard.py`, `caixa/collectors/social.py`, `caixa/service.py`, `tests/test_social_people.py` (new, 7 tests).
- **Errors:** An Instagram thread does not make Rui an identity until the owner names his handle, so the follower test now names him first (an identity with his Instagram username). The service's decision helper looked a decided name up in Names to match, which now leaves friends out; it looks in the name's own source.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_people.py tests/test_identities_names.py tests/test_service_people.py tests/test_dashboard.py`: 43 passed; identity, document-people, tags, extra people and social import suites: 49 passed. mypy: 41, unchanged.

### 20261210-08-the-left-bar-s-social-section — The left bar's Social section

- **Outcome:** Chattr's left bar takes a tree of links (a link may carry links beneath it and a `key` for its fold, at any depth), drawn and folded as Mail's accounts and labels; flat links are unchanged. Caixa gives it **Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends** and **Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers**, with counts, nothing empty, and no Social section before an import. The index (and the left bar the document pages carry) is drawn again after a social import. Looked at as screenshots, folded and open.
- **Files:** `tools/chattr/src/chattr/templates/sidebar.html`, `sidebar.css`, `pages.py` (docstring), `tools/chattr/tests/test_render_pages.py` (1 test); `caixa/social/sidebar.py` (new), `caixa/documents/view.py` (`index_links`), `caixa/service.py` (`SOCIAL_COLLECTORS`, `_index_follows_social`); `tests/test_social_sidebar.py` (new, 3 tests).
- **Errors:** A test checked that "Instagram" was absent from Facebook's entries, but Facebook has an album called *Instagram Photos*; it now checks Instagram's link.
- **Verify:** Chattr `tests/test_render_pages.py`: 51 passed; `tests/test_social_sidebar.py tests/test_documents_view.py tests/test_dashboard.py tests/test_social_import.py`: 32 passed, 10 skipped (OCR); `web` `e2e-categories`, `e2e-documents`, `e2e-pages`: 20 passed. mypy: 41, unchanged.

### 20261210-09-the-dashboards — The dashboards

- **Outcome:** Chattr's Dashboard takes a list of the program's own sources beside its documents. Facebook and Instagram are each a card (linking to the platform's dashboard), a colour in the timeline and legend, a row of the sources table and a part of every total. Each platform has its own dashboard page (`Social/<Platform>/<Platform>.html`) with the box's left bar: totals, links to Posts, Photos, Videos and Friends or Followers, posts across the years, albums with covers, the people tagged most, and friends or followers matched and waiting. The pages are drawn after an import and whenever the index is; a box with no conversations gets the small index, which now lists its documents and social pages. Looked at in light and dark, from disk, with no script errors.
- **Files:** `tools/chattr/src/chattr/pages.py`, `templates/index.html`, `tools/chattr/tests/test_render_pages.py`; `caixa/social/dashboard.py`, `caixa/social/pages.py`, `caixa/social/templates/{social.html,platform.html,social.js}` (new); `caixa/dashboard.py`, `caixa/documents/pages.py`, `caixa/documents/templates/box-index.html`, `caixa/web.py`, `caixa/collectors/social.py`, `caixa/collectors/chattr.py`, `caixa/social/store.py`; `tests/test_social_dashboard.py` (new, 5 tests); `tests/test_web_server.py` (the two tests that list the page scripts and their folders now include `social.js`), `tests/test_social_import.py` (counts only the pictures and videos under `Social/Facebook`).
- **Errors:** The screenshots showed the Timeline album without a cover (Caixa's own albums had no cover id); `store` now falls back to an album's first picture, with a test. In T03 the page tests were written first but not run red before the code. One run of Chattr's whole suite in random order had a failure that two later runs (one fixed order, one random) did not repeat; it was not identified.
- **Verify:** Chattr `tests/test_render_pages.py`: 52 passed (whole suite: 962 passed, twice); `tests/test_social_dashboard.py tests/test_dashboard.py tests/test_documents_view.py tests/test_web_server.py tests/test_social_import.py tests/test_social_sidebar.py`: 60 passed, 10 skipped (OCR); `web` `e2e-pages`, `e2e-documents`: 12 passed. mypy: 41, unchanged.

### 20261210-10-posts — Posts

- **Outcome:** `Social/<Platform>/Posts/Posts.html`. It has the PDF view's heat map of posts by month, buttons for the years that have posts (shown by the script; without it every first-screen post is there) and every post newest first as a card. A card shows the local date and time, place, caption, pictures (each a link to its file, opening in Chattr's lightbox), videos, the album, the people tagged (linked to their identity's page when matched), and a cross-post or memory mark. Each card has its own anchor. Cards past the first screen are data pieces in `Posts/.data/`. Choosing a year or a heat-map cell filters the posts, and a link to a post in a piece reaches it. Stories and archived posts are in Photos (ticket 11), not here. Looked at as a screenshot, with no script errors.
- **Files:** `caixa/social/pages.py`, `caixa/social/templates/{posts.html,post.html}` (new), `social.html`, `social.js`; `tests/test_social_posts.py` (new, 6 tests), `web/tests/e2e-social.test.ts` (new, 3 tests).
- **Errors:** The worker restarted mid-ticket; nothing was lost. Several first expectations assumed US Eastern time, but the container's zone is UTC, so dates and file names are now matched for either zone. The heat map has no row markers, so its cells are counted. Links to pages drawn by tickets 11 and 12 (Photos, Videos, Friends) are left out of this ticket's link check: the album links until ticket 11, the left bar until ticket 14 checks every page.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_posts.py tests/test_social_dashboard.py`: 11 passed; with `tests/test_web_server.py`: 29 passed; `web` `e2e-social`: 3 passed. mypy: 41, unchanged.

### 20261210-11-photos-and-videos — Photos and Videos

- **Outcome:** `Social/<Platform>/Photos/Photos.html` has every picture newest first as a thumbnail linking to its file, a chip for All and for each album with its count, and an anchor per album that the left bar and dashboard link to. Pictures past the first screen are data pieces. A chip or an `#album-<id>` link shows one album, and the lightbox then moves only within it. `Social/<Platform>/Videos/Videos.html` plays each video in the page, with its thumbnail as poster, its post's caption and a link to the file. The shared script has one piece loader for Posts and Photos. Looked at in light and dark, with no script errors.
- **Files:** `caixa/social/pages.py`, `caixa/social/templates/{photos.html,videos.html}` (new), `social.html`, `social.js`; `tools/chattr/src/chattr/templates/sidebar.css` (the left bar scrolls on its own); `tests/test_social_photos.py` (new, 5 tests), `tests/test_social_posts.py` (album links checked again), `web/tests/e2e-social.test.ts` (2 more tests).
- **Errors:** `jinja2.Markup` is gone from this Jinja (now `markupsafe.Markup`). The browser test first built a file URL with `pathToFileURL`, which encoded the `#`. Its last step clicked a left-bar entry, but the test box has no left bar (no messages); it now follows an `#album-…` link the way a left-bar entry does. The screenshots showed that a long left bar could not scroll and lost its background below the window; it now scrolls (Chattr's `sidebar.css`; today's index, find and documents browser tests still pass). They also showed the export's label "Videos" as each video's caption; a video now takes its post's caption.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_photos.py tests/test_web_server.py tests/test_social_posts.py`: 34 passed; Chattr `tests/test_render_pages.py`: 52 passed; `web` `e2e-social`, `e2e-categories`, `e2e-find`, `e2e-documents`: 24 passed. mypy: 41, unchanged.

### 20261210-12-friends-and-followers — Friends and Followers

- **Outcome:** `Social/Facebook/Friends.html` and `Social/Instagram/Followers.html` show each person once, as a tile in the identities' style. The tile says what they are (friend since…, removed friend, follower · following) and either their identity (name, category, link to its page) or "waiting to be matched". Filters cover matched and waiting, and on Instagram followers and following; long lists are data pieces. Served and not read-only, a waiting tile takes an identity's name (suggestions, best match first) and is matched, or is dragged onto a category or subcategory in the left bar and made an identity there. Both were checked through a real `caixa serve`. From disk the page only shows. Looked at as a screenshot.
- **Files:** `caixa/social/pages.py`, `caixa/social/templates/{people.html,person.html}` (new), `social.js`; `tests/test_social_friends.py` (new, 3 tests); `web/tests/e2e-social.test.ts` (2 more: from disk, and served).
- **Errors:** The dashboard's count of friends unpacked four columns of the connections query, which T01 widened; it reads them by index now. My served test first read `jobs.list` as `{jobs}`; it returns a list.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_friends.py tests/test_social_dashboard.py`: 8 passed; `tests/test_social_friends.py tests/test_web_server.py tests/test_social_people.py`: 33 passed; `web` `e2e-social`: 7 passed. mypy: 41, unchanged.

### 20261210-13-find-and-identity-pages — Find and identity pages

- **Outcome:** The find box finds each post by its caption (or place and date), with the people tagged as other words, and each album by its name; they are listed under **Posts** and **Albums** and link to the post or the album. Served search inside the texts leads to a post too, because each post item records its page and anchor. An identity tagged in posts has a **Social: Facebook** (or Instagram) group on its page: each post is an entry on its day, with the platform's badge and filter chip and a link to the post (anchor kept), and the page counts "Posts they are tagged in". People's pages are redrawn after a social import that tags someone, or wait for Update the pages in Caixa's window. Looked at as screenshots.
- **Files:** `tools/chattr/src/chattr/find.py`, `templates/find.js`, `pages.py`, `templates/page.html`, `templates/base.html`, `tools/chattr/tests/test_find.py` (1 test), `test_render_pages.py` (1 test); `caixa/social/find.py` (new), `caixa/social/people.py` (`person_links`), `caixa/dashboard.py`, `caixa/documents/people.py`, `caixa/social/store.py`, `caixa/service.py`; `tests/test_social_find.py` (new, 3 tests).
- **Errors:** The service answers text search with `hits`, not `texts` (test corrected). A group's `source` was dropped by the copy of the links Chattr keeps for drawing in parallel; it is kept now.
- **Verify:** Chattr `test_find.py` 8, `test_render_pages.py` 53 passed; `tests/test_social_find.py tests/test_documents_people.py tests/test_social_import.py` and the other social suites: 63 passed; `web` `e2e-people`, `e2e-find`, `e2e-social`: 13 passed. mypy: 41, unchanged.

### 20261210-14-every-mode-end-to-end — Every mode, end to end

- **Outcome:** `web/tests/e2e-social.test.ts` builds a box with messages, Facebook and Instagram through a real `caixa serve`, then opens every page under `Social/` (all ten), the index and an identity's page. It does so from disk, served, and served read-only, each with no script error, which also means the page-script policy refused nothing. With scripts off each page has its first screen and every link reaches a file. The matching tools appear only when served and writable. Every Social script is in `web.PAGE_SCRIPTS`. The project's full verify command was run: it found Caixa importing Pillow, pillow-heif and markupsafe without naming them, now fixed.
- **Files:** `web/tests/e2e-social.test.ts` (5 more tests, 12 in all), `caixa/requirements.py`, `pyproject.toml`.
- **Errors:** In the full run, 3 of 2,768 Python tests failed. `test_dependencies` was this project's (fixed, T02). The other two also fail on `working` without this project: `test_library_analyze.py::test_a_scan_is_read_by_ocr_into_the_sidecar_only` (a PDF's date read from a scan) and `test_mirror.py::test_the_real_history_descends_from_chattrs_published_main` (checked on a clean checkout of `origin/working`; it needs Chattr's published history, which this container cannot fetch). **Safari:** not tried here (the container has Chromium only). It is part of the maintainer's trial; see the testing guide.
- **Verify:** `pnpm exec vitest run tests/e2e-social.test.ts`: 12 passed. The project verify command (2026-12-10): Python 2,690 passed, 75 skipped, 3 failed (above; after T02, `tests/test_dependencies.py tests/test_diagnostics.py`: 18 passed); Chattr 964 passed; `pnpm --dir web test` 44 files, 414 tests passed; mypy 41 errors, the baseline.

### 20261210-15-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- **Outcome:** `docs/Documentation/Collector.md` has a *Facebook and Instagram posts* section and an updated *How a source joins the pages*. README has the new sources row, the Social row of where the project is, ExifTool's new role and the box's pages. Development.md has the timeline, the project and what it taught, where things stand and next. The project's completion report is assembled from the tickets, with a guide for trying it on the maintainer's real exports, Safari first.
- **Files:** `README.md`, `Development.md`, `docs/Documentation/Collector.md`, `docs/ai/Istanbul/Social/(2026-12-10) Social Completion.md`.
- **Errors:** None. Development.md has no section for `Istanbul/PDF-Maintenance` (2026-12-05 to 07); that is outside this project and is left as it was.
- **Verify:** `tests/test_repository_hygiene.py tests/test_service_box.py`: 28 passed; `bora dev lint Istanbul/Social`: clean.

---

## Errors and deviations

- **20261210-01-synthetic-facebook-and-instagram-exports**: The first Instagram test looked for an accented letter's double encoding; its captions have em dashes instead, so the test now looks for the em dash's. exiftool was installed in the container for later tickets.
- **20261210-02-migration-10-the-social-tables-and-found-name**: Rebuilding `found_names` naively would have cascade-deleted `found_name_items` with foreign keys on; the migration fills new tables, drops the old child then parent, and renames (the rename rewrites the new child's reference). The test's first comparison failed only because Caixa's connection returns `sqlite3.Row`.
- **20261210-03-the-shape-and-the-facebook-reader**: In T02 the reader was written before its test was run; red was then confirmed by running the tests without the reader (ImportError), before committing.
- **20261210-04-the-instagram-reader**: None.
- **20261210-05-filing-pictures-and-videos**: Three test mistakes, fixed in the tests: a video's date shown by exiftool in the machine's zone (now compared in UTC); sorted names put " 2.jpg" before ".jpg"; EXIF's own longitude is unsigned (the test now reads exiftool's signed composite). Same-second numbering first followed the pictures' ids; it now follows the post's order. exiftool and ffmpeg are installed in the container, so the metadata and video thumbnail tests ran for real.
- **20261210-06-the-facebook-and-instagram-importers**: The store test first expected 01:30 UTC for 21:30 at UTC-5 (it is 02:30), and posts took their offset from the machine's zone while pictures used the zone given to filing; `store` now takes the same zone. T02's tests all passed on the first run, so red was confirmed by running them without the importers (10 failed).
- **20261210-07-people-friends-followers-and-tags**: An Instagram thread does not make Rui an identity until the owner names his handle, so the follower test now names him first (an identity with his Instagram username). The service's decision helper looked a decided name up in Names to match, which now leaves friends out; it looks in the name's own source.
- **20261210-08-the-left-bar-s-social-section**: A test checked that "Instagram" was absent from Facebook's entries, but Facebook has an album called *Instagram Photos*; it now checks Instagram's link.
- **20261210-09-the-dashboards**: The screenshots showed the Timeline album without a cover (Caixa's own albums had no cover id); `store` now falls back to an album's first picture, with a test. In T03 the page tests were written first but not run red before the code. One run of Chattr's whole suite in random order had a failure that two later runs (one fixed order, one random) did not repeat; it was not identified.
- **20261210-10-posts**: The worker restarted mid-ticket; nothing was lost. Several first expectations assumed US Eastern time, but the container's zone is UTC, so dates and file names are now matched for either zone. The heat map has no row markers, so its cells are counted. Links to pages drawn by tickets 11 and 12 (Photos, Videos, Friends) are left out of this ticket's link check: the album links until ticket 11, the left bar until ticket 14 checks every page.
- **20261210-11-photos-and-videos**: `jinja2.Markup` is gone from this Jinja (now `markupsafe.Markup`). The browser test first built a file URL with `pathToFileURL`, which encoded the `#`. Its last step clicked a left-bar entry, but the test box has no left bar (no messages); it now follows an `#album-…` link the way a left-bar entry does. The screenshots showed that a long left bar could not scroll and lost its background below the window; it now scrolls (Chattr's `sidebar.css`; today's index, find and documents browser tests still pass). They also showed the export's label "Videos" as each video's caption; a video now takes its post's caption.
- **20261210-12-friends-and-followers**: The dashboard's count of friends unpacked four columns of the connections query, which T01 widened; it reads them by index now. My served test first read `jobs.list` as `{jobs}`; it returns a list.
- **20261210-13-find-and-identity-pages**: The service answers text search with `hits`, not `texts` (test corrected). A group's `source` was dropped by the copy of the links Chattr keeps for drawing in parallel; it is kept now.
- **20261210-14-every-mode-end-to-end**: In the full run, 3 of 2,768 Python tests failed. `test_dependencies` was this project's (fixed, T02). The other two also fail on `working` without this project: `test_library_analyze.py::test_a_scan_is_read_by_ocr_into_the_sidecar_only` (a PDF's date read from a scan) and `test_mirror.py::test_the_real_history_descends_from_chattrs_published_main` (checked on a clean checkout of `origin/working`; it needs Chattr's published history, which this container cannot fetch). **Safari:** not tried here (the container has Chromium only). It is part of the maintainer's trial; see the testing guide.
- **20261210-15-documentation-testing-guide-and-completion-report**: None. Development.md has no section for `Istanbul/PDF-Maintenance` (2026-12-05 to 07); that is outside this project and is left as it was.

---

## Testing guide for human testers

Run `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && (cd tools/chattr && python -m pytest -q tests) && pnpm --dir web test && python -m mypy --python-version 3.12 caixa` first and confirm it passes (but for the two tests named above), then walk through each
ticket below by hand.

### 20261210-01-synthetic-facebook-and-instagram-exports — Synthetic Facebook and Instagram exports

- Try: `tests/fixtures/social_family.py` builds a Facebook export and an Instagram export (folder and zip) and a newer Facebook export (two more posts, one caption edited); a pytest fixture exposes them.
- Try: Everything R1 lists is present: albums (one named with an apostrophe and accents), one- and several-picture posts, pictures in no album, a picture in an album and in no post, HEIC, PNG, WebP, AVIF, GIF, GPS, a `taken_timestamp` that differs from its post, a video, check-ins with and without a picture, a shared memory, a status, a link-share, a reshare, a post on someone else's profile, comments, likes, upload IPs, double-encoded text, a cross-post, Instagram posts in both schemas, stories, archived posts, profile photos, friends, removed friends, followers, following, tagged people (some matching fixture identities), message threads.
- Try: The builder states what it built (expected counts of kept and left-out posts, pictures, albums), so tests compare with it rather than with numbers copied into them.
- Try: Pictures are real, small, valid images (HEIC only when pillow-heif is present; otherwise that case is skipped with the reason).
- Try: No real data, names, addresses or IPs; `tests/fixtures/README.md` describes the social family.

### 20261210-02-migration-10-the-social-tables-and-found-name — Migration 10: the social tables and found-name sources

- Try: `social_albums`, `social_media`, `social_posts`, `social_post_media`, `social_connections` exist as the Requirements' data model says, with their keys and indexes.
- Try: `found_names.source` accepts `friend` and `follower`; existing found names and their items survive the rebuild.
- Try: A box at version 9 (with messages, mail, documents and found names) migrates when opened; the migration test checks rows before and after.
- Try: `items.type` values `post`, `photo`, `video` are accepted wherever types are checked.

### 20261210-03-the-shape-and-the-facebook-reader — The shape and the Facebook reader

- Try: `caixa/social/model.py` defines `Post`, `Media`, `Album`, `Connection`, `Tag` and left-out counts.
- Try: `caixa/social/facebook.py` reads the synthetic export from its zip, its folder, or a folder inside it; a messages-only or Instagram export is named as such.
- Try: D2 exactly: photo/video posts, check-ins and shared memories with a picture, cross-posts kept; statuses, link-shares, reshares, posts on others' profiles, comments, likes left out and counted; IPs dropped from metadata.
- Try: Albums with their pictures, covers and descriptions; uncategorized pictures marked for Timeline; profile and cover photos; videos.
- Try: Tags, places and GPS from posts and media; friends and removed friends with their dates.
- Try: Double-encoded text mended; millisecond timestamps recognized; times in UTC.
- Try: Results match the builder's expected counts.

### 20261210-04-the-instagram-reader — The Instagram reader

- Try: `caixa/social/instagram.py` reads the synthetic export from zip or folder, finding files by name wherever they are (`media/` or `content/`, `stories.json` or `other_content.json`).
- Try: `posts.json` (label_values) and `posts_1.json` (media list) both read; carousels keep their order.
- Try: Stories and archived posts kept as their kinds; profile photos; videos.
- Try: `cross_post_source` marked (D10); GPS from EXIF and from Latitude/Longitude labels.
- Try: Followers and following with their usernames and dates; user tags.
- Try: Results match the builder's expected counts.

### 20261210-05-filing-pictures-and-videos — Filing pictures and videos

- Try: Each picture is filed once at `Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>` (videos `Social/<Platform>/Videos/`), same-second names numbered; album folders named as the platform shows them, safe on every file system, clashes told apart by year.
- Try: The date is the post's (the earliest post, when several); a picture in no post takes its `creation_timestamp`; it is written as `DateTimeOriginal`, replacing any in the file.
- Try: GPS written when the export has it; no IP address written anywhere.
- Try: HEIC, PNG and WebP become JPEG (quality 85) and only the JPEG is kept; JPEG, GIF, AVIF kept as they are; videos get their date where exiftool can write it.
- Try: The same picture in a post and an album is one file; filing again changes nothing.
- Try: Thumbnails (about 480 px JPEG) in `.data/social/`, written only when missing or changed.
- Try: Work shared out with `caixa.parallel.in_parallel` to the Workers setting; moves and database writes on one thread.
- Try: Without exiftool or HEIC support: filed anyway, the gap reported, completed by importing again later. `caixa doctor` lists both.

### 20261210-06-the-facebook-and-instagram-importers — The Facebook and Instagram importers

- Try: `facebook` and `instagram` are registered collectors, named Facebook and Instagram, with how to export, inputs file/folder/zip, and Import messages (on by default).
- Try: Preview counts posts kept, pictures, videos, albums, stories, friends or followers, each left-out kind, message threads when Import messages is on, and how many are new on a re-import.
- Try: Run stores posts, pictures and videos as items with their social rows; captions are searchable through `items_fts`; progress reports reading, filing, storing, people, pages, messages; cancel stops cleanly.
- Try: Import again adds nothing; the newer export adds two posts and updates one caption.
- Try: Undo removes the import's rows and files (and its messages, when that part ran), leaving the box as before.
- Try: With Import messages on, the threads are imported as by the Messenger and Instagram importer; off, none.
- Try: `caixa import facebook <path>` and `caixa import instagram <path>` work like the window's import.
- Try: The box README describes `Social/`.

### 20261210-07-people-friends-followers-and-tags — People: friends, followers and tags

- Try: Friends and removed friends are found names with source `friend`, followers and following `follower`, tags `photo_tag` linked to the post's items; each connection keeps its relation.
- Try: A same-name (or alias) match, or for Instagram a known handle, is matched by itself; nothing else.
- Try: Service calls (served, not read-only): match a found name to an identity, undo it, make a new identity of it in a category or subcategory (the drag).
- Try: A matched identity gets `item_people` rows (role `depicted`) for the posts and pictures it is tagged in; later imports apply decisions by themselves.
- Try: Friends and followers do not appear in Names to match or its count.
- Try: Unmatched names never become identities by themselves.

### 20261210-08-the-left-bar-s-social-section — The left bar's Social section

- Try: A link in `links` may carry `links` beneath it, drawn with a fold as Mail's accounts and labels; today's flat groups draw exactly as before.
- Try: After an import: Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends; Social ▸ Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers; entries with nothing in them are not drawn; counts on every entry.
- Try: No Social section before any import; the same left bar on the index, the document pages and the Social pages; folds remembered.
- Try: Chattr's tests and today's end-to-end tests of the index and document pages pass; screenshots looked at (R14).

### 20261210-09-the-dashboards — The dashboards

- Try: The box's Dashboard shows a Facebook and an Instagram card (count, short line, sparkline, identities tagged most) and their colours in the timeline; the PDF card is unchanged; no card for a platform not imported.
- Try: `Social/Facebook/Facebook.html` and `Social/Instagram/Instagram.html`: totals, posts across the years, albums with covers, people tagged most, friends or followers matched and waiting; the left bar beside them.
- Try: Each page opens from disk and served without a script error; screenshots looked at (R14).

### 20261210-10-posts — Posts

- Try: `Social/<Platform>/Posts/Posts.html`: heat map and year range; posts of the chosen years newest first, each a card with date and time, place, caption, thumbnails, tagged people (linked when matched), album, cross-post mark.
- Try: Long lists load from `.data/` pieces; the first screen works with scripts off; years with no posts not offered.
- Try: Clicking a thumbnail opens Chattr's lightbox; every thumbnail is also a link to its file.
- Try: From disk, served, read-only: no script error; screenshots looked at (R14).

### 20261210-11-photos-and-videos — Photos and Videos

- Try: `Photos/Photos.html` shows every picture; an album (left bar entry or chip, `#album-…`) only its own; counts shown.
- Try: `Videos/Videos.html` lists the videos, which play in the browser.
- Try: Thumbnails from `.data/social/`, each a link to its file; the lightbox with next and previous.
- Try: From disk, served, read-only: no script error; screenshots looked at (R14).

### 20261210-12-friends-and-followers — Friends and Followers

- Try: `Social/Facebook/Friends.html` and `Social/Instagram/Followers.html` show each name as a tile in the identities' UI; matched ones with their identity's tile and category.
- Try: Filters: matched and waiting; on Instagram, followers and following.
- Try: Served and not read-only: a waiting tile's text field matches it to an identity with suggestions; dragging a tile onto a category or subcategory in the left bar makes it an identity there; neither tool from disk or read-only.
- Try: End-to-end checks cover matching and dragging; screenshots looked at (R14).

### 20261210-13-find-and-identity-pages — Find and identity pages

- Try: The find box finds a post by a caption word (kind `post`, linking to the post on Posts) and an album by its name (kind `album`); its results list both kinds.
- Try: A matched identity's page lists its posts under **Social**, each linking to the post.
- Try: From disk and served; screenshots looked at (R14).

### 20261210-14-every-mode-end-to-end — Every mode, end to end

- Try: `e2e-social` opens every Social page from disk, served and served read-only with no script error, checks tools only when served and not read-only, and that every link reaches a file.
- Try: Today's end-to-end tests pass unchanged.
- Try: The project verify command passes.

### 20261210-15-documentation-testing-guide-and-completion-report — Documentation, testing guide and completion report

- Try: README, the box README, `docs/Documentation/Collector.md` (the social importers, how a platform joins), Development.md updated.
- Try: A testing guide for the maintainer's real exports (what to import, what to look at, what to report).
- Try: The completion report assembled (`bora dev report`).

---

## Trying it with your real exports

This project was built and tested on synthetic exports shaped as your guide describes. Your real
archives are the test that matters. In the order that finds problems soonest:

1. **Safari first.** Open any page under `Social/` of a box from the folder in Safari, then with
   `caixa serve`: the Posts page's years and heat map, a picture in the lightbox (arrows, Escape), an
   album from the left bar, a video playing, the Friends page's filters. AVIF pictures need Safari 16
   or later.
2. **Preview each export before importing** (`caixa import facebook <zip> --preview`, or the window).
   Check the counts against what you know: posts kept, pictures, videos, albums; and what is left out
   and why (statuses, link-shares, reshares, posts on others' profiles). A count of 0 where you
   expected many means the export's files are somewhere the readers do not look: please send the
   preview and the export's folder names (not its content).
3. **Import Facebook, then Instagram** (Import messages off if you imported your messages already).
   For a large export, note how long filing took and how many workers it used.
4. **Look at the files.** In `Social/Facebook/Photos/`, are the albums named as Facebook shows them?
   Open a few pictures in Photos or Preview: is the date the post's, and is the place right on the
   map? Are HEIC pictures now JPEGs? Is anything in `Timeline` that should be in an album?
5. **Look at the pages.** Each platform's dashboard; Posts (captions, places, tagged people, the
   cross-post marks); Photos by album; Videos; Friends or Followers (which were matched by
   themselves, and are they right?). Match one friend by typing a name and drag another onto a
   category; check the identity's page shows the posts they are tagged in.
6. **Import the same export again**: nothing should be added. If you have an older and a newer
   export, import the older first: the newer should add only what is new.
7. **Undo** the last import from the window: the box should be as it was.

Worth reporting: anything counted wrongly in the preview; a picture with the wrong date or place, or
twice; a post with a missing picture; an Instagram tagged user that was not recognized (where
Instagram writes tags was a guess); a page that looks wrong in Safari; and any error the import
shows (with `caixa doctor`'s report).

---

## Backlog

- Twitter/X (the next round; the domain is designed so it can join, D18).
- Direct messages: the existing importer keeps doing them; the social importers only call it or not
  (D9).
- Status updates, link-shares, comments of any kind, posts on other people's profiles and pages,
  reshares of other people's posts, likes and reactions, upload IP addresses (D2).
- A page for each post (D12).
- One set of import buttons per platform for posts and messages together (later).
- A photo library of the owner's own camera roll; when it comes, the Photos view may be refactored
  to match it (D13).
- Sending anything to the platforms or to any service on the internet.


