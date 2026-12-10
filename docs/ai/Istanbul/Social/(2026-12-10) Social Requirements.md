---
release_train: Istanbul
project: Social
tags:
- Release Train
- Project
hierarchy:
- Istanbul
- Social
last_reviewed: 2026-12-10
focus: "Facebook and Instagram posts as a domain of the box: two importers that keep only the owner's own photo and video posts, albums and stories; each picture filed once by date with its date and place written inside; a Social section in the left bar with a dashboard, Posts, Photos by album, Videos and Friends for each platform; friends and tagged people matched to identities"
status: draft; the maintainer's open questions answered 2026-12-10, awaiting approval
---

# Social Requirements

## Overview

The box gets a **Social** domain. Two importers, **Facebook** and **Instagram**, read a platform's
data export (a zip or the unzipped folder) and keep the owner's own photo and video posts, albums
and stories, with their captions, dates, places and tagged people. Each picture is filed once
under `Social/<Platform>/Photos/<Album>/` (videos under `Social/<Platform>/Videos/`), named by its
date, with the date and the place written inside it. The box's pages show each platform under a
**Social** section in the left bar: a dashboard, a Posts timeline, Photos by album, Videos, and
Friends (Facebook) or Followers (Instagram) matched to the box's identities.

The briefing, `(2026-12-10) Social.md`, records the decisions made with the maintainer on
2026-12-10; the decisions below (D1–D18) carry them and the architecture agreed the same day. The
maintainer's *Social Media Export — Structure & Post Extraction Guide* describes the exports;
where it differs from these decisions, the decisions win.

### What Caixa already has for this

- **The collector contract** (`caixa/collectors/base.py`, `registry.py`): preview, run, progress,
  cancel, undo, run again; the import wizard is drawn from each collector's declaration.
- **The Messenger and Instagram importer** (`caixa/collectors/chattr.py`, `Messenger`), which
  already imports a Meta export's direct messages, and reads the Facebook friends list
  (`chattr.meta_friends`).
- **Chattr's filing** (`chattr.filing`): pictures named by date, HEIC, PNG and WebP filed as JPEG at
  quality 85, `DateTimeOriginal` written with exiftool, one copy per SHA-256. Meta's double-encoded
  text is mended by Chattr's Messenger parser.
- **The master database** (`caixa/schema.py`, migrations 1–9): `items` (with full-text search of
  `items.text` through `items_fts`), `item_people` (roles include `depicted` and `mentioned`),
  `found_names` and `found_name_items` (sources already include `photo_tag` and `handle`), and the
  matching rules of Names to match (`caixa/identities/names.py`: a name is matched by itself only
  when it is "the same name"; nothing is guessed).
- **The box's pages**: Chattr's index (left bar, dashboard, identity tiles with drag and drop onto
  categories, find box) and the hooks Caixa feeds it (`caixa/dashboard.overview`, `links`,
  `page_links`); Caixa's own pages beside it (the PDF view with its heat map and year range,
  `caixa/documents/`); Chattr's lightbox (`lightbox.js`); the left bar's **Social** group, drawn only
  once it has links (hot fix of 2026-12-10).
- **Workers** (`caixa.parallel.in_parallel`) and the Workers setting.

## Goals

- Import a Facebook export and an Instagram export with preview, progress, cancel, undo, and import
  again without duplicates.
- Keep the owner's own photo and video posts, albums, stories and archived posts; leave out the
  rest (D2).
- File each picture once, by date, with its date and place inside it; posts and albums link to it.
- Browse each platform off-platform: dashboard, Posts, Photos by album, Videos, Friends or
  Followers, from the left bar's Social section.
- Match friends, followers and tagged people to the box's identities, and show an identity's social
  posts on their page.
- Find posts by their captions and albums by their names from the find box.

## Non-goals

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

## Architecture

### Decisions

- **D1. Platforms.** Facebook and Instagram, each its own importer (`facebook`, `instagram`), named
  **Facebook** and **Instagram** in the window.
- **D2. Only the owner's original content.** Kept: posts with at least one picture or video
  (including check-ins and shared memories that carry one, and cross-posts), albums and their
  pictures, uncategorized photos, profile and cover photos, videos, Instagram stories and archived
  posts. Left out, and counted in the preview:
  - status updates (no picture or video) and link-shares (an `external_context` and no media);
  - posts on other people's profiles and pages (`posts_on_other_pages_and_profiles.json`, titles
    "… wrote on …'s profile/timeline");
  - reshares of someone else's post ("… shared a post." / "… shared …'s post"): not the owner's
    content, even with a picture;
  - comments (the export holds the owner's comments on others' posts, without the post), likes and
    reactions;
  - upload IP addresses.
- **D3. A Social domain of Caixa's**, like Documents: a `caixa/social/` package (readers, filing,
  pages, people), its own tables in the master database, its own pages beside Chattr's. Chattr is
  not given posts; it gains only what its hooks need (a tree of links in the left bar, more than
  one extra source on the dashboard, two more kinds in the find box).
- **D4. Posts and pictures are items.** Each post, picture and video is an `items` row (`type`
  `post`, `photo` or `video`; `collector` `facebook` or `instagram`), so the dashboard's totals,
  the timeline, full-text search (a post's caption is its `text`) and `item_people` work as for
  other sources. The social tables hold the rest (data model below).
- **D5. Stable identity, import again safely.** A picture is known by its platform id (the export
  file's name, `10166147566838083.jpg`) and by its SHA-256; a post by its platform, timestamp and
  first picture. A newer export adds only what is new and updates what changed (a caption edited
  since); nothing is filed twice.
- **D6. Pictures are filed the way the box files pictures** (reusing Chattr's filing): HEIC, PNG
  and WebP become JPEG at quality 85 and the original is not kept; JPEG, GIF and AVIF are kept as
  they are; `DateTimeOriginal` is written inside; the **GPS position** from the export is written
  inside too (exiftool, `GPSLatitude`/`GPSLongitude` and their refs). One copy per SHA-256: a post
  and an album that show the same picture link to the one file. Videos keep their format and get
  their date (`QuickTime:CreateDate`) where exiftool can write it. Without exiftool the files are
  filed, the gap is reported, and importing again later writes what was missing.
- **D7. The date of a picture is always the date of the post** that carried it (the export does not
  carry the original EXIF, so a `taken_timestamp` is not trusted over the post). A picture several
  posts show takes the earliest. A picture no post shows (an album's, a profile or cover photo)
  takes its `creation_timestamp`. That date is written as `DateTimeOriginal`, replacing any in the
  file, and names the file.
- **D8. Where files go:**

  ```
  Social/Facebook/Facebook.html                      the platform's dashboard
  Social/Facebook/Posts/Posts.html                   the Posts timeline (no picture files)
  Social/Facebook/Photos/Photos.html                 every photo, flat; an album shows its own
  Social/Facebook/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.jpg
  Social/Facebook/Videos/Videos.html
  Social/Facebook/Videos/(YYYY-MM-DD) HH-MM-SS.mp4
  Social/Facebook/Friends.html
  Social/Instagram/Instagram.html
  Social/Instagram/Posts/Posts.html
  Social/Instagram/Photos/Photos.html
  Social/Instagram/Photos/{Posts,Stories,Archived,Profile pictures}/(YYYY-MM-DD) HH-MM-SS.jpg
  Social/Instagram/Videos/Videos.html
  Social/Instagram/Videos/(YYYY-MM-DD) HH-MM-SS.mp4
  Social/Instagram/Followers.html
  ```

  - A Facebook album folder takes the album's name as Facebook shows it ("Mobile uploads", "Izzy's
    second birthday"), made safe for every file system; two albums with one name are told apart by
    their year.
  - A picture no album file describes (the export's `your_posts/` folder, uncategorized photos) goes
    in **Timeline**.
  - Pictures with the same second get ` 2`, ` 3`, … before the extension.
  - Small thumbnails (about 480 px, JPEG) for the pages are kept in the hidden `.data/social/`
    folder, never beside the pictures.
- **D9. Messages.** Each social importer has an **Import messages** option, on by default. On, the
  same job also runs the Messenger and Instagram importer on the same export (its own options at
  their defaults), and one undo removes both. Off, the export's messages are not read.
- **D10. Cross-posts** (`cross_post_source`, "Shared from Instagram") are kept on each platform and
  marked as cross-posts; they are not merged.
- **D11. The left bar.** The Social section holds each platform imported, each with its own
  entries, folding as Mail's accounts and labels do:
  - **Facebook** (its dashboard) ▸ **Posts**, **Photos** ▸ each album, **Videos**, **Friends**;
  - **Instagram** (its dashboard) ▸ **Posts**, **Photos** ▸ Posts, Stories, Archived, Profile
    pictures, **Videos**, **Followers**.

  An entry with nothing in it is not drawn. Chattr's `links` slot accepts a tree for this (a link
  may have `links` beneath it); today's flat groups (Documents ▸ PDF) draw as before.
- **D12. Pages, not a page per post.** Each view is one page that loads its long lists as data
  pieces from `.data/` (as the index and the PDF view do), so the box's page count grows by a
  handful, not by the number of posts.
- **D13. Photos view.** A grid of thumbnails; Photos shows every picture, an album (from the left bar
  or the album chips on the page) only its own. Clicking a picture opens it full size in Chattr's
  lightbox, with the arrows for the next. To be revisited when the owner's own photo library is
  imported.
- **D14. Posts view.** The PDF view's heat map and year range; under them the posts of the chosen
  years, newest first, each a card: date and time, place, caption, its pictures as thumbnails (the
  lightbox), its tagged people (linked to their identity when matched), its album, and a cross-post
  mark.
- **D15. Dashboards.** The box's Dashboard gets a card for each platform imported (its count, a
  short line, a sparkline, the identities tagged most) and a colour in the timeline. Each
  platform's own dashboard (its entry in the left bar) shows its totals (posts, pictures, videos,
  albums, friends or followers, years), its posts across the years, its albums with their covers,
  the people tagged most, and the friends or followers matched and waiting.
- **D16. Friends and Followers.** Read from the export: Facebook's friends and removed friends,
  Instagram's followers and following. Each is a **found name** (new sources `friend` and
  `follower`):
  - matched by itself only when it is the same name as an identity or among its names, or, for
    Instagram, the same username as a handle the box knows: the Names to match rule, nothing
    guessed;
  - shown as tiles in the same UI as the identities (matched ones with their identity's tile and
    category); a filter for matched and waiting, and on Instagram for followers and following;
  - served, a text field on a waiting tile matches it to an existing identity, with suggestions as
    in Names to match;
  - **a name becomes an identity only when the owner drags its tile onto an identity category**
    (or subcategory), served; it then takes that category, as identities do today. Unmatched
    names never become identities by themselves.
- **D17. People in posts.** People tagged in a post (Facebook `tags`, Instagram user tags) are found
  names (source `photo_tag`) linked to the post's items. Once matched, the identity is linked to the
  post and its pictures (`item_people`, role `depicted`), and the identity's page gets a **Social**
  group listing those posts (`page_links`), each linking to the post on the Posts view.
- **D18. Platform-agnostic core.** The readers turn an export into one shape (posts, media, albums,
  people); filing, the database, the pages and the people work from that shape, so Twitter/X joins
  as one more reader and importer.

### Components

- `caixa/social/model.py`: the shape the readers produce (`Post`, `Media`, `Album`, `Connection`,
  `Tag`, `LeftOut` counts).
- `caixa/social/facebook.py`, `caixa/social/instagram.py`: find the files in an export (by name,
  anywhere in the tree, zip or folder), mend Meta's text, apply D2, produce the shape. They write
  nothing.
- `caixa/social/filing.py`: dates (D7), names and folders (D8), JPEG conversion and metadata (D6,
  via Chattr's filing), thumbnails; in parallel, with moves and database writes on one thread.
- `caixa/social/store.py`: the social tables, items, found names, re-import (D5), undo records.
- `caixa/social/people.py`: friends, followers and tags as found names, matching (D16, D17),
  matching by hand, a name dragged to a category.
- `caixa/social/pages.py` and `caixa/social/templates/`: the dashboard, Posts, Photos, Videos,
  Friends and Followers pages, their data pieces and scripts (each script listed in
  `web.PAGE_SCRIPTS`).
- `caixa/collectors/social.py`: the two importers, registered as `facebook` and `instagram`, with
  the Import messages option (D9); `caixa import facebook|instagram …` on the command line.
- Chattr: the tree of links in the left bar (D11), more than one extra source on the dashboard
  (D15), `post` and `album` rows in the find box.
- `caixa doctor`: exiftool (dates and places in pictures) and HEIC support (pillow-heif).

### Data model

Migration 10:

- `social_albums`: `id`, `platform`, `source_id` (the export's folder or album file), `name`,
  `description`, `folder` (in the box), `cover_item_id`, `modified_at`, `kind` (`album`,
  `timeline`, `stories`, `archived`, `profile`, `cover`, `posts`).
- `social_media`: `item_id` (→ `items`), `platform`, `source_id` (platform id), `sha256` (unique),
  `kind` (`photo`, `video`), `path` (in the box), `album_id`, `taken_at`, `latitude`, `longitude`,
  `width`, `height`, `thumbnail`, `metadata` (the export's media metadata as JSON, IP addresses
  removed).
- `social_posts`: `item_id` (→ `items`), `platform`, `source_id`, `kind` (`post`, `story`,
  `archived`, `checkin`, `memory`), `title`, `place`, `latitude`, `longitude`, `cross_post`
  (source app or null), `metadata` (JSON).
- `social_post_media`: `post_item_id`, `media_item_id`, `position`.
- `social_connections`: `platform`, `name`, `username`, `relation` (`friend`, `removed_friend`,
  `follower`, `following`), `since`, `found_name_id` (→ `found_names`).
- `found_names.source` gains `friend` and `follower` (the table is rebuilt to change its `CHECK`).

### Key flows

- **Import:** choose Facebook or Instagram, point at the zip or folder → preview: posts kept,
  pictures, videos, albums, stories, friends or followers, what is left out and why (D2), message
  threads when Import messages is on → run: read → file pictures and thumbnails (workers) → store
  → people → draw the Social pages, the index and the sidebar piece → messages, when on.
- **Import again:** a newer export of the same account adds only new posts and pictures and updates
  changed captions; the preview says how many are new.
- **Undo:** removes the import's posts, pictures (their files), albums made by it, connections and
  found names it added, and, when it ran, the messages part.
- **Browse:** Social ▸ Facebook (dashboard) → Photos ▸ an album → a picture in the lightbox; Posts
  → a year in the heat map → a post's pictures; Friends → a waiting name → type a name to match it
  (served) or drag it onto Family (served).
- **People:** a friend or tag matched (by itself or by hand) links the identity to their posts; the
  identity's page lists them under Social.

## Requirements

### R1. Synthetic exports

- A synthetic Facebook export and a synthetic Instagram export for the fixture family, shaped as the
  maintainer's guide describes, built by a fixture builder (`tests/fixtures/social_family.py`) as
  zip and folder.
- They hold at least: albums (one with an apostrophe and accents in its name), photo posts with one
  and several pictures, pictures in no album, a picture in an album and in no post, a HEIC, a PNG, a
  WebP, an AVIF, a GIF, GPS positions, a `taken_timestamp` that differs from its post, a video, a
  check-in with and without a picture, a shared memory, a status, a link-share, a reshare, a post on
  someone else's profile, comments, likes, upload IPs, double-encoded text, a cross-post, Instagram
  posts in both schemas (`posts.json`, `posts_1.json`), stories, archived posts, profile photos,
  friends, removed friends, followers, following, tagged people (some matching fixture identities),
  and message threads.
- No real data, names or addresses.

### R2. Reading an export

- A Facebook or Instagram export is found from a zip, its folder, or any folder inside it, by its
  files' names wherever they are; a wrong export (the other platform, a messages-only export) is
  named in the preview.
- D2 is applied exactly; each left-out kind is counted.
- Captions, album names and titles come out as written (double-encoded text mended).
- Timestamps in milliseconds are recognized (over 10^12) and taken as UTC.
- Reading writes nothing, to the box or to the export.

### R3. Filing pictures and videos

- D6, D7 and D8: one file per picture, named and placed as stated, with `DateTimeOriginal` and GPS
  written when the export has them; HEIC, PNG, WebP as JPEG; IP addresses never written.
- The export is never changed.
- Thumbnails in `.data/social/`, written only when missing or changed.
- Shared out to the Workers setting; moves and database writes on one thread.
- Without exiftool, or without HEIC support, the import still succeeds and says what was not done;
  importing again once installed completes it.

### R4. The importers

- **Facebook** and **Instagram** in the import window and on the command line, with how to export
  (Meta Accounts Center, JSON format), inputs file, folder and zip, and the Import messages option
  (D9).
- Preview, progress (reading, filing, storing, people, pages, messages), cancel, undo, run again.
- Import again adds only what is new (D5), and says so in the preview and the result.

### R5. The database

- Migration 10 as above; a box at version 9 is migrated when opened; the migration test covers an
  existing box with documents and messages.
- Each post, picture and video is an item (D4), so the Dashboard totals, the timeline and
  full-text search count and find them.

### R6. People

- Friends, followers and tagged people are found names (D16, D17), matched only by the Names to
  match rule.
- Served: match a waiting name to an identity with the text field; drag a name onto a category or
  subcategory to make it an identity there; undo a match.
- A matched identity is linked to the posts and pictures it is tagged in, and later imports apply
  the decisions by themselves.
- Names to match does not fill with friends and followers: they are listed in Friends and
  Followers, not in Names to match.

### R7. The left bar

- D11, on the index, the document pages and the Social pages; the Social section and each platform
  appear only once imported; the folds are remembered as the other sections' are.

### R8. The dashboards

- D15: a card and a timeline colour for each platform on the box's Dashboard; each platform's own
  dashboard page.

### R9. Posts

- D14 from data pieces; years with no posts are not offered; the first screen works with scripts
  off (its posts and every link).

### R10. Photos and Videos

- D13: the flat view, each album's own view, the lightbox; videos play in the browser; every
  thumbnail is a link to its file.

### R11. Friends and Followers

- D16: tiles in the identities' UI, the filters, the text field and the drag onto categories
  (served), matched ones with their identity.

### R12. Find and identity pages

- Captions and album names in the find box (`post`, `album`), linking to the post or the album.
- The identity page's **Social** group (D17).

### R13. Every mode

- From disk, served, and served read-only: every Social page opens without a script error; tools
  (matching, dragging) only when served and not read-only; every link reaches a file that exists.
- Safari on the maintainer's Mac.

### R14. Checking the screens

- No review gates (the maintainer, 2026-12-10): as in InterfaceUpdates' round two, a screen ticket
  closes on its tests. Its end-to-end checks hold what matters (what shows, what is hidden, every
  mode), and the agent looks at screenshots (light and dark, from disk and served) before closing
  it. The maintainer can ask for a gate on any ticket.

### R15. Documentation

- README, the box README (the `Social/` folder), `docs/Documentation/Collector.md` (the social
  importers and how a platform joins), Development.md, the completion report and a testing guide
  for the maintainer's real exports.

## Acceptance criteria

- Importing the synthetic Facebook export keeps exactly the posts, albums, pictures and videos R1
  says should be kept, and its preview counts each left-out kind correctly.
- Every filed picture opens, has the expected name, folder and `DateTimeOriginal`, and has GPS when
  the export did; the HEIC and PNG are JPEGs; no IP address is in any file or the database.
- A picture shown by a post and an album exists once.
- Importing the same export again adds nothing; importing a newer one (fixture variant with two new
  posts and one edited caption) adds two posts and updates one.
- Undo leaves the box as before the import (files, rows, pages).
- With Import messages on, the export's threads are imported as by the Messenger and Instagram
  importer; off, none are.
- The left bar shows Social ▸ Facebook and Instagram with their entries, and no Social section
  before any import.
- A fixture friend with the same name as a fixture identity is matched without the owner doing
  anything; one with a different name waits; matching it by the text field and dragging another
  onto Family both work served, and neither tool shows from disk or read-only.
- A tagged identity's page lists the post under Social.
- A caption word finds its post in the find box.
- Every Social page passes the every-mode checks (R13).

## Testing requirements

- **Per ticket:** its own tests, plus the suites of the code it touches:
  `PYTHONUNBUFFERED=1 python -m pytest -q <files>`; Chattr's tests (`cd tools/chattr && python -m
  pytest -q tests`) when Chattr changes; `cd web && pnpm exec vitest run <files>` for the end-to-end
  checks of the pages it changes; `python -m mypy --python-version 3.12 caixa` before every commit
  (no new errors).
- **New tests:** `tests/test_social_*.py` (readers, filing, store, people, collectors, pages) and
  `web/tests/e2e-social.test.ts` (the Social pages in every mode, the lightbox, matching and
  dragging).
- **Today's tests stay:** the end-to-end tests of the index, the document pages and the identity
  pages (`e2e-categories`, `e2e-people`, `e2e-browse`, `e2e-documents`, `e2e-names`, `e2e-find`,
  `e2e-readonly`, `e2e-pages`, `e2e-approved`) pass unchanged, except where the maintainer agrees.
- **Tools in the container:** exiftool and pillow-heif are installed for the tests that need them;
  tests that need a missing tool are skipped with the reason, never faked.
- **Project verify command**, at the end and when the maintainer asks:
  `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && (cd tools/chattr && python -m pytest -q
  tests) && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`.
- **Fixtures:** the synthetic family only.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] For a ticket that changes a screen: its end-to-end checks pass and its screenshots were looked
      at (R14)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no new errors
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] The author and committer are the maintainer; AI assistance is credited with a
      `Co-Authored-By` trailer
- [ ] No documentation only in an agent-specific location
- [ ] No personal data, real exports, secrets or generated databases staged
- Commit message: `{ticket-id} {task-id}: {title}`
- **Branches:** tickets are committed on `2026-Istanbul/Social`; the branch is merged into
  `working` when the project is done; `main` is production only.

## Tasks Breakdown

Each item becomes a ticket, in this order:

1. **Synthetic Facebook and Instagram exports** (R1).
2. **Migration 10:** the social tables and the `friend` and `follower` found-name sources (R5).
3. **The shape and the Facebook reader:** the model, finding the files, D2, mended text, albums,
   tags, places, friends (R2).
4. **The Instagram reader:** both post schemas, stories, archived posts, profile photos, cross-posts,
   GPS, followers and following (R2).
5. **Filing pictures and videos:** dates, names, folders, JPEG conversion, `DateTimeOriginal` and
   GPS, one copy, Timeline, Videos, thumbnails, workers; `caixa doctor` (R3).
6. **The importers:** store and re-import, preview and left-out counts, progress, cancel, undo,
   Import messages, the command line (R4, R5).
7. **People:** friends, followers and tags as found names, matching, matching by hand, dragging to a
   category, the service calls (R6).
8. **The left bar's Social section:** the tree of links in Chattr, each platform and its entries
   (R7).
9. **The dashboards:** the platform cards on the box's Dashboard (more than one extra source in
   Chattr), each platform's dashboard page (R8).
10. **Posts:** the timeline view (R9).
11. **Photos and Videos:** the grid, albums, the lightbox (R10).
12. **Friends and Followers:** the tiles, filters, text field and drag (R11).
13. **Find and identity pages** (R12).
14. **Every mode, end to end:** `e2e-social`, read-only, `web.PAGE_SCRIPTS`, Safari notes (R13).
15. **Documentation, the testing guide and the completion report** (R15), then the maintainer's
    trial with real exports.

## Risks and assumptions

- **Real exports differ from the guide.** Meta changes file names and shapes (Instagram's posts in
  `content/` or `media/`, stories in `stories.json` or `other_content.json`). The readers find files
  by name and accept the known variants; the maintainer's trial with real archives is the test that
  matters, and a difference found there is a ticket.
- **Facebook strips EXIF** from most pictures, so a picture's date is its post's (D7); a picture
  shared long after it was taken carries the date it was posted.
- **Size.** A Facebook export can be tens of gigabytes; reading from a zip streams members, and
  filing and thumbnails are shared out to workers.
- **exiftool and pillow-heif** are optional on the owner's Mac; without them dates, places or HEIC
  are not done, and the import says so.
- **AVIF** shows in Safari 16 and later and current Chromium; exiftool may not write metadata into
  every AVIF; the database keeps it either way.
- **Tagged people** are named by display name only; two friends with one name are one found name
  until the owner tells them apart.

## Open questions

None open. Answered by the maintainer on 2026-12-10:

1. **The date of a picture:** always the post's date; the export has no original EXIF (D7).
2. **Reshares:** "… shared a post" is left out, "… shared a memory" is kept (D2).
3. **PNG and WebP** are filed as JPEG with HEIC (D6).
4. **Names:** **Friends** on Facebook, **Followers** on Instagram with a followers/following
   filter (D11).
5. **Review gates:** none; screens close on their tests, as today (R14).
