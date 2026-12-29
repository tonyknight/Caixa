# Using qfoto from another program

qfoto keeps photos in a **Master Folder** of dated folders, and what is known about them beside them, in
`.qfoto/`. Another program can put photos in, link to them, say who the people in them are, and read
everything qfoto knows. [Caixa](https://github.com/tonyknight/caixa) does all of that.

This page lists what such a program may rely on. Each part is a promise, and qfoto's tests use each one
the way another program would (`tests/another_program.py`, `tests/test_commands.py`,
`tests/browser/link.test.mjs`, `tests/browser/box.test.mjs`).

| Promise | A change is announced by |
|---|---|
| [The link to a photo](#the-link-to-a-photo) and to a search | a new version of qfoto (see below) |
| [The people file](#the-people-file) | `people_version` in the file |
| [The pictures of faces](#the-pictures-of-faces) | a new version of qfoto |
| [The Python calls](#the-python-calls) | a new version of qfoto |
| [The database](#the-database) | `schema_version` in its table `cx_library` |

**Versions.** `qfoto.__version__` has three numbers. A change that could break a program which relies on
this page raises the first, and is described in the release. While the first is 0, it raises the second.
Additions, such as another value in a result, raise neither, so a program should not mind values it does
not know. A people file or a database of an older version goes on being read.

## The link to a photo

```text
index.html#photo=ba7816bf8f01cfea
```

It opens the gallery with that photo, from the folder and when it is served. What comes after `photo=` is
the photo's **original fingerprint**: the SHA-256 of its bytes as they first came in, in small letters.
The first 16 characters are enough, and all 64 are fine too.

- The link goes on working after the photo is edited, moved or renamed, and after the database is lost
  and made again.
- When two photos have the same fingerprint, the one that came in first opens.
- When the photo is not in the library, the gallery says so.

A search can be linked to as well. It is written as in the search box, as part of an address:

```text
index.html#q=person:%22Ana+Silva%22
```

The page is `index.html`, or `qfoto.html` where the folder already had an `index.html` of its own. The
Python calls below give links that are right in either case.

## The people file

Photos name people as someone once wrote them: `Ana`, `Ana Silva`, `A. Silva`. `.qfoto/people.yaml` says
which names are one person. It is optional: without it the gallery shows the names the photos have.

```yaml
people_version: 1
back:                       # the way back, shown at the top of the gallery
  name: Caixa
  link: ../index.html
people:
  - name: Ana Silva         # the name to show
    names: [Ana, A. Silva]  # the other names photos have for her
    link: ../people/ana.html
```

- `people_version` is needed. `back`, `names` and `link` may be left out.
- Names are compared without capitals, accents and spaces too many. One name can be only one person's.
- A link is a web address, or starts from the Master Folder and is written as in a web page (`%23` for a
  `#` in a file's name). Anything else is refused.
- The person is one entry in the gallery, found by any of the names, with a link to their page.
- Someone who is in no photo does no harm.
- `qfoto serve` serves only the Master Folder. A link that leads out of it is left out there, and a web
  address is shown.
- qfoto reads the file at each import and scan, and the Python call `write_people` shows it at once. A
  file that is wrong is refused before the work begins, with the place in it. No command ever changes it.

## The pictures of faces

Where a photo says where a face is and whose it is, and has a nested tag that ends in that name, qfoto cuts
the face out, upright and 20% larger than it is marked: a JPEG of at most 512 pixels. It is in the folders
of that tag, and named as the photo is: `People|Family|Ana Silva` is `.qfoto/faces/People/Family/Ana Silva/`.
Characters that some disks refuse in a name are a `-` there, and a second face that would have the same
name ends in ` 2`. Without such a tag there is no picture. `.qfoto/faces/faces.json` lists them by the names
the photos have, the largest first:

```json
{
 "Ana Silva": [
  {
   "file": "People/Family/Ana Silva/(2023-07-04) 18-30-05 [042].jpg",
   "photo": "ba7816bf8f01cfea",
   "pixels": 912,
   "made_from": "1-5c1b0f9a7e2d4c3b-400-250-200-300"
  }
 ]
}
```

`photo` is what a link to the photo ends in, and `pixels` is how large the face is in the full-size photo.
`made_from` is qfoto's own, to see when a photo has changed.
The pictures can always be made again, so their files may come and go: read the list each time.

## The Python calls

Everything is in `qfoto.commands`. Other modules may change at any time.

```python
from qfoto import commands

result = commands.take_in("My box/photos", "/Volumes/CARD", progress=lambda done, total, name: print(done, total))
print(len(result.of("transferred")), "photos came in")

for one in commands.people("My box/photos"):
    print(one.name, one.photos, one.faces[0].file if one.faces else "")

commands.write_people(
    "My box/photos",
    [commands.Person("Ana Silva", names=("Ana",), link="../people/ana.html")],
    commands.Back("My box", "../index.html"),
)
```

Every call takes `root`, the Master Folder, first. It opens the library, closes it again, and prints
nothing.

| Call | What it does | Gives back |
|---|---|---|
| `take_in(root, source, move=None, videos=None, dry_run=False, …, **settings)` | what `qfoto import` does: takes in every photo and video of the folder `source`, each only once. `move=True` removes each original once its copy is checked, and `videos=False` leaves videos where they are, but for the clips of Live Photos; left out, the library's own settings decide. A new library is set to what `videos` says. `dry_run=True` only says what would happen | `Result` |
| `scan(root, …, **settings)` | what `qfoto scan` does: brings the library in step with the files. In a folder of photos without a library, it makes one and moves nothing | `Report` |
| `rebuild(root, …)` | what `qfoto rebuild` does: makes a lost or broken database again | `Report` |
| `maps(root, again=False, source=None, …)` | what `qfoto maps` does: downloads the street maps that are missing of where the photos were taken; with `again=True`, all of them. `take_in`, `scan` and `rebuild` download none by themselves here: call this after them | `streets.Report` |
| `about(root)` | what the library holds | `About` |
| `Server(root, port=None, read_only=False)` | what `qfoto serve` does. Use it in a `with`, and call its `serve_forever()`; `address` is where the gallery is, and `shutdown()`, from another thread, ends it | |
| `people(root, faces=12)` | everyone named in the photos, those in most photos first, with that many of their faces (`None`: all) | a list of `Someone` |
| `photos_of(root, name)` | the photos of a person, by any of their names, the oldest first | a list of `Photo` |
| `appearances(root, latest=12)` | for everyone in the photos, the days they are on and their latest photos | a list of `Appearances` |
| `read_people(root)` | what that file says now | a tuple of `Person`, and a `Back` or `None` |
| `write_people(root, people, back=None)` | writes the people file whole and shows it in the gallery. `people` is a list of `Person(name, names, link)`, `back` a `Back(name, link)` | |

| `copy_library(source, root, move=False, dry_run=False)` | brings a whole library to a folder with nothing in it: photos, albums, thumbnails, faces and maps, each file checked and none read again. With `move` the folder is renamed, or, to another disk, each original deleted once its copy is checked | `Copied` |
| `keep(root, folder)`, `came_in(root, folder)`, `put_back(root, folder)` | for a program with an undo: see below | how many photos, the last two |

| `take_videos(root, on)` | whether the library takes videos in from now on (`videos` in its settings). Those in it stay | |
| `videos(root)`, `let_go(root, paths)` | for a program that keeps the videos itself: see below | `Videos`; how many were let go |

| `gallery_page(root, address, changes=None)` | the gallery's page, for a program that serves the folder itself: see below | `Page`, or `None` |
| `change_albums(root, asked)` | does what the gallery asked in the body of its request | the status and the JSON to answer with |

**The long ones,** `take_in`, `copy_library`, `scan`, `rebuild` and `maps`, also take:

- `workers`: how many photos to work on at once. Left out, one for each processor core but one.
- `progress(done, total, name)`: called after every few photos, from the thread that made the call.
- `cancelled()`: asked after every few photos. When it says true, the work ends there and the result has
  `stopped` set. What was done is complete, and the same call goes on from there. A `rebuild` that is
  stopped leaves the database as it was.

**Settings** are for a new library, and are ignored when there is one: `time_zone` (for videos that say
their time only in UTC), `month_language`, and the others that `.qfoto/library.yaml` lists.

**Serving the gallery from another program.** The files of the Master Folder are served as they are, but for
two: the page, and changes of albums.

- `gallery_page` gives `file` (`index.html` or `qfoto.html`), the `body` to send for it and the `policy` for
  its `Content-Security-Policy`: scripts come from `.qfoto/gallery/` and `.qfoto/map-cache/` and nowhere else.
  `address` is where the Master Folder is served, with a `/` at its end.
- With `changes`, an address of that program, albums and smart albums can be made and changed. The gallery
  sends a `POST` with JSON there, and the program hands its body to `change_albums`, one at a time. It makes
  sure first that its own page sent it (`Origin`, and `Host` too, for a program on this computer).
- Of `.qfoto` the gallery needs `gallery`, `thumbs`, `faces` and `map-cache`. The rest is nobody's to see.

**A library that was stopped on its way** has `.qfoto/copied.json` and no `.qfoto/library.yaml`. Nothing else
can be taken into that folder until the same library has come whole, or `put_back` has taken it out.

**Undoing an import** takes three calls and a folder of the caller's, one for each import:

1. `keep(root, folder)` before it: keeps the database, the settings, the people file, the albums and the
   list of the files there. The library need not exist yet.
2. `came_in(root, folder)` after it, however it ended: notes which photos it brought.
3. `put_back(root, folder)`, whenever it is asked for. The photos that came in are deleted and what was kept
   is put back, so albums made since go too. Files a person put in the folder since stay. **Not after a
   move:** the library then has the only copy.

**Taking the videos out of a library,** for a program that has a place of its own for them:

1. `videos(root)` says what is known of each: its path, fingerprints, date, people, keywords, tags, caption,
   place and sidecars, and which albums have videos, in their order. The clips of Live Photos are not among them:
   they belong to their photo.
2. That program moves the files, and what is `beside` them, and makes sure of each.
3. `let_go(root, paths)` forgets those whose file is not there any more. One that is still there is not
   forgotten, so nothing is lost when the work is stopped between two steps. An album keeps its photos, and one that
   had only videos goes. `put_back` of an import from before does not bring them back.
4. `take_videos(root, False)`, so that no more come in. An import then has the videos it left among its
   `outcomes`, as `skipped` with the reason `NO_VIDEOS`, and `videos_left` says how many.

**What they give back:**

- `About`: `photos` and `videos` (how many), `clips` (of Live Photos: each belongs to its photo, and is not among the videos), `undated` of both, `first` and `last` (the days, or as much as is
  known of them), `people`, `albums`, `smart_albums`, `street_maps`: whether the library is to have them, `bytes`,
  `months`: how many are of each (`{"2023-07": 12}`, or `1975` where no more is known), and `page`: the
  gallery's, `index.html` or `qfoto.html`.
- `Videos`: `films`, each a `Film(path, fingerprint, original, bytes, taken, offset, people, keywords, tags, caption, place,
  position, beside)`, by when they were taken; and `albums`, each an `Album(name, folders, about, films, photos)`: `films`
  are the paths of its videos, `photos` is how many photos it has.
- `Result`: `outcomes`, a list of `Outcome(source, outcome, action, destination, reason, taken, …)`, where
  `outcome` is `transferred`, `skipped` or `failed`, and `taken` the date of one that came in, or
  would; `of("failed")` gives those of one kind. Also `log`, `stopped`, `dry_run`, `originals_left` (HEIC, RAW and TIFF, whose originals stay where they were),
  `clips` (how many of those that came in belong to a Live Photo; each says `clip`), `videos_waiting` (in the library without a picture, as FFmpeg is not installed) and `not_drawn`.
- `Copied`: `files` and `bytes` (all that came, or would), `needed` (the bytes of room it still takes: none when the folder
  is renamed) and `free`, by which a dry run tells whether there is room, `renamed`, `failed` (each a path and why),
  `originals_removed`, `stopped`. One that was stopped is not a library yet.
- `Report`: `added`, `changed`, `moved`, `filed`, `missing`, `found_again`, `left`, `failed`, `stopped`,
  `log`. Paths start from the Master Folder.
- `Someone`: `name` to show, `names` as the photos have them, `link` from the people file, `tags` (the nested tags
  that end in a name of theirs, such as `People|Family|Ana Silva`, the one on most photos first), `photos` (how
  many), `faces` (the largest first), and `gallery`, a link to all their photos.
- `Face`: `file`, `pixels` (of the face in the full-size photo), `photo` (a link to it), `mark` (the first 16
  characters of the photo's fingerprint, which stay whatever becomes of the file's name) and `name`, as the photo
  has it.
- `Photo`: `fingerprint`, `path`, `kind` (`photo` or `video`), `taken`, `caption`, `thumbnail` and `small` (up to
  1080 and 400 pixels), `link`. All paths and links start from the Master Folder.
- `Appearances`: `name`, `names`, `days` (each a `Day(date, photos, videos, gallery)`: a date as far as it is
  known, how many, and a link to them), `latest` (their latest, each a `Photo`), and `gallery`, a link to all.

**Errors.** `QfotoError` says in a sentence what a person can put right: a folder that is not there, a
setting that does not exist, exiftool not installed. `Busy`, one kind of it, means that another qfoto is
working on the library. A photo that fails does not end the work: it is in the result.

## The database

`.qfoto/data/qfoto.db` is an ordinary SQLite file, and any program may read it. The view
`cx_photo_overview` has one line for each photo, and is a good place to begin. Only qfoto should write to
it: what people make is also kept in `albums.yaml`, and the gallery has files of its own to keep in step.
Its tables are described in the [Schema](<(2026-12-24) qfoto Schema.md>).
