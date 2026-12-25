---
hierarchy:
- Istanbul
- Phase1.5
- qfoto
last_reviewed: 2026-12-25
focus: "qfoto on its own, from a folder of photos to a fast gallery that opens with nothing running"
---


# qfoto Requirements

**Approved by the maintainer on 2026-12-24.**

## Overview

qfoto takes in a folder of photos and makes a library that lasts: ordinary photo files in dated
folders, everything the photos say about themselves in a readable SQLite database beside them, and a
fast gallery that opens from the folder with nothing running. It is a tool of its own, developed in
`tools/qfoto/` and mirrored to its own repository, as Chattr is.

This is the first of two projects. This one builds qfoto on its own. The second puts photos into
Caixa: the import screen, identities, faces and the way in from the index. What the second needs from
qfoto is built here (D24 to D27).

Two companions hold the detail and are part of these Requirements:

- `(2026-12-24) qfoto Schema.md` ("the Schema"): the database, and which tag each value comes from;
- `(2026-12-24) qfoto Rules.md` ("the Rules"): names, folders, duplicates, dates, scans, thumbnails.

Where this file and a companion differ, this file wins.

## Goals

- Turn folders of photos into a dated Master Folder, safely, by copying or moving.
- Read all the industry-standard metadata in them, and lose none of it.
- Give a gallery that is really fast on a fast computer and usable on a slow one, at 200,000 photos.
- Make that metadata the way through the library: one query runs the panel, the search, the smart
  albums and the map.
- Leave something an heir can open: files, folders, pages and a database that need no qfoto.
- Give Caixa what it needs to bring photos to people's pages.

## Non-goals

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

## Architecture

### Decisions

**The tool**

- **D1. A Python package with a command, `qfoto`,** in `tools/qfoto/`: Python 3.10 or newer, MIT. It
  never imports Caixa or Chattr. Caixa will import it, as it does Chattr.
- **D2. The gallery is plain HTML, CSS and JavaScript, with no build step.** What is in the repository
  is what runs, so it can still be read and repaired in decades.
- **D3. exiftool is required.** Without it, qfoto says so once and how to install it, and does nothing
  else. It is kept running and given files in batches, never started once per photo.
- **D4. What it installs is compatible with MIT:** Pillow, `pi-heif` (reads HEIC; chosen over
  `pillow-heif`, whose ready-made packages also carry x265, an encoder under the GPL), PyYAML; and
  `rawpy`, optional, for RAW files with no full-size JPEG inside. FFmpeg is optional, for a video's
  still picture.

**The library**

- **D5. The Master Folder:** `<year>/<month>/<file>` and `Undated/<original name>`, as in the Rules.
  The library folder is `.qfoto/`: the database, the settings, thumbnails, faces and the gallery's
  data.
- **D6. The gallery opens from `index.html` at the root of the Master Folder,** as a box opens from
  its own. It is the only visible file qfoto adds.
- **D7. The database is the Schema's,** with a version 3 that adds one table, `cx_smart_album` (a
  name, a query as text, its folder and its place in the list). It is left as a single, ordinary file
  when qfoto is not working on it, so any SQLite program can open it, also from a read-only disk.
- **D8. What people make is also kept in a readable file:** `.qfoto/albums.yaml` holds the smart
  albums and albums, because nothing in the photos could bring them back. It is written after each
  change, and read when a database is rebuilt.

**Taking photos in**

- **D9. Copy by default, or move,** with the safeguards in the Rules, section 5.
- **D10. Whatever a browser cannot show comes in as a JPEG:** HEIC, camera RAW and TIFF. The original
  stays where it was, also in a move, and the summary says how many and where. JPEG, PNG, WebP and GIF
  are taken as they are.
- **D11. The JPEG is made to last:** full size, quality 95, the photo's own colour profile, upright,
  with all the metadata exiftool can carry over and the source's fingerprint.
- **D12. RAW:** the full-size JPEG the camera put inside is used when there is one; otherwise `rawpy`
  develops it; without `rawpy` the file is left and reported. Of a RAW and JPEG pair, only the
  camera's JPEG is taken.
- **D13. Dates for filing:** `DateTimeOriginal` first, then the other dates in the Schema's order
  (6.2), so that the folder and the database never disagree. A photo dated only `1975` goes to
  `1975/(1975) <original name>`, and `2019-07` to `2019/7 - July/(2019-07) <original name>`.
- **D14. Undated photos:** when a photo in `Undated/` has gained a date, in any program, the next scan
  files it. It is the only file a scan moves. A folder that qfoto did not make is not touched in this
  way unless its owner turns it on.
- **D15. Videos:** filed and indexed like photos, and played where the browser can. Dates given only
  in UTC use the zone in the video, else the library's own, set once. A Live Photo's clip is filed as
  a video.

**The gallery**

- **D16. One index, loaded once and searched in the browser.** Small data files beside the page hold,
  for every photo, only what the panels, the query and the grid need. A photo's full metadata is in
  other pieces, loaded when it is looked at. The gallery therefore works the same from the folder and
  when served. Only the photos on the screen are drawn.
- **D17. One query runs everything.** The left panel, the search box, smart albums, the map and links
  from other pages all read or write the same text. Its form is under [The query](#the-query).
- **D18. The page's address holds the query and the open photo,** so that back and forward work, and a
  view can be bookmarked or linked to.
- **D19. Counts beside smart albums** are worked out in the background and kept until the library
  changes. They never hold up the gallery.
- **D20. The map is qfoto's own drawing** in the Nord colours, from public domain Natural Earth data
  (coasts, borders, lakes, rivers, main roads, towns). It comes with qfoto and is copied into the
  library, so it works from the folder. Its detail stops at the region and the nearest town.
- **D21. Nord, light and dark,** following the computer, as in the box's pages.

**Serving**

- **D22. `qfoto serve` answers only on this computer.** It serves the same gallery, and adds what a
  folder cannot do: making and changing smart albums and albums. It serves nothing outside the Master
  Folder.
- **D23. Long jobs use several workers,** one for each processor core but one unless told otherwise
  (the maintainer, 2026-12-24). Database writes, file moves and the log stay on one thread.
- **D28. `qfoto` by itself asks, step by step** (the maintainer, 2026-12-24): what to do, where the library
  should be, where to import from, copy or move, and a new library's settings. It says what it will do before
  it does it. The commands stay for those who know them, and for scripts.
- **D29. Street maps of where the photos were taken** (the maintainer, 2026-12-24). They are cut from
  Protomaps' daily build of OpenStreetMap, only around photos with a position, and kept in
  `.qfoto/map-cache/` in the form of the built-in map, so they work from the folder with no network. An
  import, a scan and a rebuild get those that are missing, without asking (the maintainer, 2026-12-24: showing
  right where a photo was taken is the point); `rebuild --maps` gets them all again, and `qfoto maps --off`,
  or `street_maps` in `library.yaml`, ends it. The README says where they come from. OpenStreetMap is
  credited on the map, as its licence asks.

**For Caixa**
  In a long job each worker is a process of its own, not a thread: Python runs one thread at a time in a
  process, and with many cores the threads waited for each other (found with the maintainer's 54,028 photos on
  a Mac, 2026-12-24). A job of 50 items or fewer is done by threads, being over before processes have started.
- **D24. The lasting link:** `index.html#photo=<fingerprint>`, from the photo's original fingerprint,
  so it survives edits, moves, renames and a rebuilt database. The first 16 characters are enough. If
  photos share a fingerprint, it opens the one that came first.
- **D25. Face pictures** (changed with the maintainer, 2026-12-25, to be as in the maintainer's other apps):
  every face marked and named in the photos is cut out of the full-size photo, 20% larger than it is marked
  (a tenth on each side), at most 512 pixels long. Its folder is the nested tag that names the person, so
  that `People|Family|Ana Silva` is `.qfoto/faces/People/Family/Ana Silva/`, and its file is named as the photo
  is in the library. A name that no nested tag of the photo ends in has no picture: no path is made up. Faces
  are marked on the photo as it is seen, so nothing turns them. They can always be made again.
- **D26. The people file:** `.qfoto/people.yaml`, optional, says which names are one person, the name
  to show, and a page to link to; and where the way back leads. Caixa will write it. Anyone may write
  one by hand. Without it, names are shown as they are in the photos.
- **D27. Everything the command does can be called from Python,** with progress, cancelling and a
  result, so that Caixa can use it as it uses Chattr.

### The query

Words and `field:value` pairs, separated by spaces. A photo must match them all.

| Write | To find |
|---|---|
| `beach` | the word in a caption, headline, event, source, person, tag, place, camera or file name |
| `"family reunion"` | those words together |
| `person:"Ana Silva"` | photos naming exactly that person, by any name the people file gives them |
| `tag:Places/France` | that nested tag and every tag beneath it; `tag:France` finds it at any level; plain keywords count as tags |
| `place:Lisbon` | a location, city, state or country |
| `camera:"iPhone 6"`, `camera:Apple` | a model, or all of a maker's |
| `event:"Family reunion"` | the event |
| `album:Summer` | the photos in an album |
| `date:2019`, `date:2019-07`, `date:1990..1999`, `date:2010..` | a year, month or day, a range, or from then on |
| `kind:video`, `kind:photo` | one or the other |
| `area:36.8,-122.2,37.1,-121.7` | inside an area of the map (south, west, north, east); written by the map |
| `missing:place` | photos with no `date`, `place`, `person`, `caption`, `tag`, `camera` or `position` |
| `person:Rosa,Sam` | either |
| `-tag:Work` | not |

- Capitals and accents make no difference: `sao` finds `São`.
- A word finds the words that begin with it, so that photos appear as it is typed: `beach` finds
  `beaches`. In quotes it is that word only. Signs between words make no difference.
- Levels work for places and cameras as they do for tags: `place:Portugal/Lisbon`,
  `camera:"Apple/iPhone 6"`. A `/` in front means from the top level only: `place:/Georgia` is the
  country. The panels write a level only where the name alone would find other photos too.
- A maker may be called by its first words: `camera:Nikon` finds `NIKON CORPORATION`.
- A comma between values means either of them; in `area` it separates the four numbers. A value that
  itself holds a space or a comma is put in quotes. A `/` inside a tag's own name is written `\/`.
- A photo dated only `1975` is found by `date:1975` and `date:1970..1979`, and not by `date:1975-07`.
- A query qfoto cannot read is not guessed at: the box says which part, and the photos stay as they
  were.

### Components

In `tools/qfoto/src/qfoto/`:

| Part | What it does |
|---|---|
| `schema`, `database` | The tables, their versions, the connection, the single-file state (D7) |
| `config` | `library.yaml`, every key read and written back |
| `exiftool` | The running exiftool, batches, its answers |
| `dates`, `naming` | The one date parser; folders, names, collisions |
| `intake`, `convert` | Taking files in, duplicates, the log; JPEGs from HEIC, RAW and TIFF |
| `metadata` | Tags to columns, from `cx_value_sources.json` |
| `scan` | Keeping the library in step |
| `thumbnails`, `faces` | The two thumbnails, video stills, face pictures |
| `index` | The gallery's data files, only those that changed |
| `albums`, `people` | `albums.yaml`, `people.yaml` |
| `serve` | The local server and its few writing calls |
| `commands`, `cli` | The Python calls, and the command |
| `gallery/` | The page, its styles and its scripts: `query`, `grid`, `panels`, `detail`, `map` |

### Data model

The Schema, plus version 3 (D7). Beside the photos:

```text
<Master Folder>/
  index.html                       the gallery
  2023/7 - July/(2023-07-04) 18-30-05 [042].JPG
  Undated/
  .qfoto/
    README.txt                     what this folder is, for whoever finds it
    data/qfoto.db                  the database
    library.yaml                   the settings
    albums.yaml                    smart albums and albums, readable
    people.yaml                    optional
    thumbs/large/…  thumbs/small/…
    faces/…
    gallery/                       the page's scripts, styles, index pieces and map
    logs/                          one file for each import and scan
```

### Key flows

**Import:** `qfoto import <folder> --to <Master Folder> [--move]` → look at the source and say what
would happen → for each file, on the workers: claim a name, copy or convert, check, read, make
thumbnails → on one thread: write the rows, remove the original if moving → make face pictures, the
index and the page → summary and log.

**Scan:** `qfoto scan <Master Folder>` → compare files with the database (Rules, section 6) → file
undated photos that have gained a date → read and draw again what changed → index → summary and log.

**Look:** open `index.html`, or `qfoto serve <Master Folder>` → the page loads the index → the query
in its address decides what is shown.

**Rebuild:** `qfoto rebuild <Master Folder>` → a new database from the files and `albums.yaml`; the
old one is kept beside it until the new one is complete.

## Requirements

### R1. A place of its own

- The qfoto repository's first commit is joined to Caixa's history with `git subtree add` before
  anything is put in `tools/qfoto/`.
- A workflow mirrors `tools/qfoto/` to `tonyknight/qfoto` as Chattr's does: fast-forward only, never
  forced.
- `NOTICE` names qfoto and its licence. No code derived from imessage-exporter is used in it.

### R2. Made-up photos

- **A small family of photos** for the tests: real image files (JPEG, HEIC, PNG, WebP, GIF, TIFF, RAW)
  and videos, drawn by a script, with all 67 tags in EXIF, IPTC and XMP between them, sidecars, named
  faces at every orientation, nested tags in every scheme, conflicting captions, partial, missing and
  impossible dates, places with and without a position, and duplicates.
- **A very large library** on demand: 200,000 photos in the database and index, with thumbnails, for
  the speed tests.
- No real photo, name or place of a real person's life.

### R3. The database and settings

- The Schema and its conformance checks (section 10); versions 1 to 3 by forward-only migrations.
- Settings read and written back whole.
- One qfoto works on a library at a time; a second says so and stops.

### R4. Speed

At 200,000 photos, measured in Chromium in the development container, and again with the processor
slowed six times to stand in for a slow computer. **These targets stand:** after using qfoto on a Mac
with a real library, the maintainer found the speed acceptable on 2026-12-25 and closed the trial (ticket 5).

| | Fast | Slowed six times |
|---|---|---|
| First photos on the screen, from the folder | 1 s | 3 s |
| Photos shown after a change to the query | 0.1 s | 0.3 s |
| Longest pause in a scripted scroll through the library | 0.05 s | 0.15 s |
| Next photo in the detail view, from its neighbour | 0.1 s | 0.3 s |

- The measurements are a test that can be run again, and a change that makes one clearly worse is
  noticed.
- Nothing loads the whole library's thumbnails, or puts every photo in the page.

### R5. Taking photos in

- The Rules, sections 2 to 5, with D9 to D15.
- Nothing in the source is changed when copying. When moving, an original goes only after its copy is
  checked byte for byte and recorded; a converted original never goes.
- Stopped at any moment and run again, an import neither loses nor doubles a photo.
- `--dry-run` says what would happen and writes nothing.
- Every file ends as transferred, skipped with a reason, or failed with an error, in the summary and
  the log.

### R6. Reading them

- All 67 tags to the Schema's columns, by its order of precedence, with the source of each value and
  the values that disagreed (Schema, sections 5.9 to 7), from embedded metadata and sidecars.
- One photo that cannot be read never stops the others.

### R7. Thumbnails and faces

- The Rules, section 7, at the version the speed trial settles; D25.
- Faces are upright and in the right place at every orientation, also in a converted photo.

### R8. Keeping in step

- The Rules, section 6, with D14: edits, moves, renames and new files found; nothing deleted when a
  drive is missing; albums and links kept.
- A second scan with nothing changed writes nothing.

### R9. The gallery's page

- **In the middle,** the photos at their own proportions, with a slider for their size, and how many
  are shown. Newest or oldest first.
- **On the left, ways to narrow down,** each a section that folds: smart albums and albums; dates (year,
  month); people; tags as a tree with their children; places (country, state, city); cameras (maker,
  model); photos and videos; undated. A click writes the query; ⌘-click or Ctrl-click adds to it.
  Sections with nothing in them are not shown. Counts follow the current query, except beside smart
  albums and albums, where they are for the whole library (D19).
- **On the right, the selected photo's metadata:** what it is and where its file is; date, event,
  people, caption, tags; place, with a small map; camera and exposure. Any value the query knows is a
  link to the photos that share it. Where sources disagreed, it says so and shows the others.
- **Above,** the search box with the query in it, each part removable; the Map button; the buttons that
  hide either panel.
- The query's words are suggested as they are typed: fields, then the values the library has.

### R10. Smart albums and albums

- Smart albums come first in the left panel. Each is a name and a query, always up to date.
- When served: save the current query as a smart album, rename, change, order and remove it; make an
  album and put selected photos in it.
- From the folder they are shown and work, and cannot be changed.

### R11. The map

- The Map button shows the photos of the current query where they were taken, and says how many have no
  position.
- Photos near each other are one mark with a number, which opens as the map is brought closer.
- A click on a mark, or **Show these**, narrows the gallery to that area.

### R12. The detail view

- The photo at full resolution: the large thumbnail at once, then the file itself. The neighbours are
  made ready.
- Keys: ← → for the previous and next, Home and End, + − 0 for size, F for the full screen, B for the
  boxes around faces, I for the metadata, Space to play a video, Escape to go back to the same place in
  the gallery. In the gallery, the arrows move the selection and Enter opens it.
- A box with the name around each face the photo marks, without a name where there is none. A button in the
  bar, with how many there are, shows and hides them, and the choice is remembered (the maintainer,
  2026-12-25).
- A file the browser cannot show (a HEIC already in a folder qfoto was pointed at, some videos) shows
  its large thumbnail and a link to the file.

### R13. Serving

- D22. It listens on this computer's own address only, refuses requests made for another name or
  by another site, and allows no script but qfoto's own.
- `--read-only` serves without the writing calls.

### R14. What Caixa will use

- D24 to D27, documented as promises that do not change without a new version, each with a test.

### R15. Every mode

- From the folder and served, in light and dark, by keyboard alone, and at the width of a small laptop.
- Current Chrome, Edge, Firefox and Safari. The container has Chromium only: Safari and Firefox are
  checked by the maintainer with the testing guide.
- Without scripts, `index.html` says what the folder is, how it is arranged, and where the database is.

### R16. Documentation

- qfoto's own `README.md`; a readable note in `.qfoto/` that explains the folder to an heir; Caixa's
  README, `Development.md`; a testing guide for the maintainer's own photos; the completion report.

## Acceptance criteria

- Importing the small family gives exactly the folders, names and rows its expected results list, on
  systems set to other languages and time zones.
- All 67 tags are in the right columns, from embedded metadata, from XMP alone, and from sidecars.
- Importing the same folder again adds nothing, also after a photo in the library was edited.
- After a copy, the source is byte for byte what it was. After a move, only what the library holds byte
  for byte is gone from it.
- An import stopped at each step in turn, then run again, ends as if it had not been stopped.
- Every HEIC, RAW and TIFF of the family is a full-size, upright JPEG with its metadata, and its original
  is untouched. No HEIC or RAW is in a library qfoto filed.
- A photo in `Undated/` given a date by exiftool is in its dated folder after a scan, with the same
  link, in the same albums.
- After deleting the database and running `rebuild`, the canonical dump (Schema, section 10) is the
  same, and the smart albums, albums and links work.
- The query's test cases, one file of queries and expected photos, pass, and each result matches a
  separate count.
- Every way of narrowing down writes a query that finds the same photos as its count says.
- The speed targets of R4, as confirmed after the trial, are met.
- The Map button shows exactly the photos of the current query that have a position.
- `index.html`, opened from the folder with the network off, shows the gallery, the map and the detail
  view, with no error and no request to anywhere else.
- qfoto works in an environment without Caixa and Chattr installed.
- The mirror's dry run is a fast-forward of the qfoto repository.

## Testing requirements

- **Per ticket:** its own tests, plus the suites of the code it touches.
  - Python: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests`
  - Types: `cd tools/qfoto && python -m mypy` (strict from the first line)
  - The query and the other scripts, without a browser:
    `node --test 'tools/qfoto/tests/gallery/*.test.mjs'`
  - The gallery in a browser: `node --test 'tools/qfoto/tests/browser/*.test.mjs'`, with Playwright's
    Chromium.
    Node's own test runner is used so that qfoto needs no JavaScript packages in its repository.
- **Speed (R4):** a test of its own, marked slow, run in tickets 4, 5, 13, 14 and 16 and at the end.
- **Tools in the container:** exiftool and FFmpeg are installed for the tests that need them. A test
  whose tool is missing is skipped with the reason, never faked, and the ticket says so.
- **Caixa's own suite** stays green; `tools/qfoto/tests` joins its `testpaths`.
- **Project verify command,** at the end and when the maintainer asks:
  `(cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy) && node --test
  'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs' && PYTHONUNBUFFERED=1 python -m pytest -q -p
  no:randomly`.
- **Fixtures:** made-up photos only (R2).

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests and the suites it touches pass; mypy shows no errors in qfoto
- [ ] For a ticket that changes the gallery: its browser tests pass, and its screenshots, light and dark,
      were looked at
- [ ] The author and committer are the maintainer; AI assistance is credited with a `Co-Authored-By`
      trailer
- [ ] No documentation only in an agent-specific location
- [ ] No real photos, personal data, secrets or generated databases staged
- Commit message: `{ticket-id} {task-id}: {title}`
- **Branches:** tickets are committed on `2026-Istanbul/Phase1.5-qfoto`, merged into
  `working` when the project is done; `main` is production only.

## Tasks Breakdown

Each item becomes a ticket, in this order. Each stage ends with something the maintainer can try.

**Stage 1. Speed first**

1. **A place of its own:** the joined history, the package, its tests and types, `NOTICE` (R1).
2. **Made-up photos:** the small family, and the very large library (R2).
3. **The database and settings** (R3).
4. **The index and a bare gallery:** the data files, and the grid that draws only what is on the screen,
   from the folder (D16, R4).
5. **The speed trial:** measure loading, scrolling and thumbnails, fast and slowed; tune; settle the
   thumbnail sizes and the targets. The maintainer said on 2026-12-24 to go on with the other tickets
   meanwhile, and will judge the trial on return: this ticket stays open until then, and the project is
   not finished without it.

**Stage 2. Taking photos in**

6. **Dates, names and collisions** (R5; Rules, sections 2 to 4).
7. **Import:** copy, move, duplicates, dry run, log, workers, stopping and starting again (R5).
8. **JPEGs from HEIC, RAW and TIFF** (D10 to D12).

**Stage 3. Reading them**

9. **Metadata:** the 67 tags, precedence, sources and conflicts, sidecars, videos (R6).
10. **Thumbnails, video stills and face pictures** (R7).
11. **Scan and rebuild,** with undated photos (R8).

**Stage 4. The gallery**

12. **The query:** its form, its test cases, suggestions (D17).
13. **The left panel, the search box and the address** (R9, D18).
14. **The metadata panel and the detail view** (R9, R12).
15. **Smart albums and albums:** the table, the readable file, the panel, counts in the background (R10,
    D8, D19).

**Stage 5. The map**

16. **The map:** the drawing, the marks, and the way back to the gallery (R11, D20).

**Stage 6. On its own feet**

17. **`qfoto serve`,** and making and changing albums (R13, R10).
18. **What Caixa will use:** links, the people file, the Python calls (R14).
19. **Every mode, end to end** (R15), and the speed targets once more.
20. **Documentation, the mirror's workflow, the testing guide and the completion report** (R16, R1),
    then the maintainer's trial with real photos.

## Risks and assumptions

- **Scrolling and thumbnails** were the first risk, and were measured before anything depended on them (ticket
  5). The small thumbnail grew to 400 pixels, and the targets of R4 are met.
- **A page opened from a folder can do less than a served one:** browsers refuse it modules and
  `fetch`. Scripts and data are therefore plain script files, as in the box's pages.
- **Faces and orientation.** Programs differ in whether a face's place is given before or after the photo
  is turned. In the maintainer's photos it is after (2026-12-25), and qfoto takes it so for all. A program
  that writes it before would have its faces beside their place in photos that are turned.
- **A JPEG is the library's only copy** of a HEIC, RAW or TIFF. If a conversion loses something, it is
  lost once the owner deletes the original. That is why D11 is strict and the summary says where the
  originals are.
- **Names are as good as the metadata.** A library whose photos were never tagged has dates, cameras and
  perhaps places, but no people or faces.
- **Everything in the index can be read** by whoever has the folder, as the photos themselves can. When
  other people are let in, in a later project, each must be given an index of only what they may see.
- **The built-in map is made for a region, not a town.** Closer than about 100 km across it has little to
  show without the street maps (D29).
- **The street maps come from others' server.** Protomaps keeps a week of builds and says its addresses may
  change. What is downloaded stays; `qfoto maps --from` takes another copy of the same kind of file.
- **A Master Folder in a synchronized folder** (iCloud Drive, Dropbox) may be read while it is being
  written. The single-file state helps; two computers working on one library at once is not supported.
- **Safari and Firefox** cannot be tested in the container.
- **Caixa's own server lets a box's page run only scripts it knows.** Letting qfoto's in is the second
  project's work.

## Open questions

The recommendations in the draft were confirmed by the maintainer's approval on 2026-12-24.

Still for the maintainer:

- **Reusing the maintainer's own code** from Caixa and Chattr (for example the full-size viewer), which is
  GPL there, in qfoto under MIT. Only the maintainer can allow that. Until then it is written anew. What
  derives from imessage-exporter is never used.

Settled since:

- **Speed targets (R4):** they stand as written; the maintainer closed the speed trial on 2026-12-25.
- **The small thumbnail:** 400 pixels, quality 0.55 (the maintainer, 2026-12-24), version 3 of the Rules'
  thumbnail specification.
- **The write token** for the qfoto repository: the maintainer made it on 2026-12-24, and the mirror runs by
  itself.
