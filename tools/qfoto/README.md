> **Developed in [Caixa](https://github.com/tonyknight/caixa).** This repository is a mirror of the
> `tools/qfoto/` folder there: its history is published from Caixa as a fast-forward. Please send
> changes, issues and pull requests to Caixa, not here.

# qfoto

qfoto files your photos and videos into one folder that lasts, by the date they were taken. It keeps
everything they say about themselves in a readable database beside them, and gives you a fast gallery
that opens in any browser **with nothing running and nothing installed**.

![The gallery: photos of 2019, with ways to narrow down on the left and what is known about the chosen photo on the right](docs/gallery.jpg)

*The photos here are drawn by a program, 200,000 of them.*

- **Folders anyone understands.** `2023/7 - July/(2023-07-04) 18-30-05 [042].JPG`. No program is needed to
  find a photo, now or in thirty years.
- **A gallery that opens from the folder.** Open `index.html` from a disk, a USB stick or a shared folder.
  It finds, sorts and shows 200,000 photos in moments, without the internet.
- **All of what your photos say.** Captions, people and their faces, nested tags, events, places, camera
  and exposure, from EXIF, IPTC and XMP, and from sidecar files. The metadata you have written over the
  years is where a photo's story is, and here you can see it, search it and follow it.
- **Smart albums** that keep themselves up to date, and albums you fill by hand.
- **A map** of its own that needs no service, with streets where your photos were taken.
- **Files that last.** HEIC, camera RAW and TIFF come in as full-size JPEGs with all their metadata. Your
  originals stay where they are.
- **Yours alone.** Your photos and what they say are sent nowhere. There is no account, no cloud, and no
  lock-in. The only thing qfoto ever downloads is [street maps](#street-maps).

> **Status: first release.** Everything below works. It is tested on made-up photos, 200,000 of them for speed,
> and in use on a Mac with a real library of more than 50,000. It has not seen every camera and every program
> yet, so begin with a copy (which is what it makes unless you say otherwise), and keep your originals until
> you are satisfied.

## Install

**From a checkout,** on a Mac with [Homebrew](https://brew.sh), or on Debian or Ubuntu:

```bash
git clone https://github.com/tonyknight/qfoto.git && cd qfoto
```

```bash
./tools/install.sh
```

It installs what is missing and puts qfoto in `.venv`, inside the checkout. In each new Terminal window, turn
that on from the same folder:

```bash
source .venv/bin/activate
```

**Or as a program of its own,** there in every window. On a Mac:

```bash
brew install pipx python@3.14 exiftool ffmpeg
```

```bash
pipx install --python python3.14 "qfoto[raw] @ git+https://github.com/tonyknight/qfoto"
```

What it needs: **Python 3.10 to 3.14** (one of its parts has no ready-made package for 3.15 yet);
**[exiftool](https://exiftool.org)**, which reads what photos say about themselves; and, to have pictures of
your videos in the gallery, **[FFmpeg](https://ffmpeg.org)**. The `[raw]` part develops camera RAW files that
have no full-size JPEG inside. qfoto is developed and tested on Linux, and in use on macOS. On Windows it
is untried: `winget install OliverBetz.ExifTool` brings exiftool.

## Your first library

```bash
qfoto
```

It asks what you want to do, where the library should be, where the photos are, and whether to copy or move
them. It then says what it is about to do, and starts when you say so. You can also have it only show what
would happen.

The library is one folder: the **Master Folder**. Choose a new one. The same can be said in one line, in a
script too. This writes nothing:

```bash
qfoto import ~/Pictures/Camera --to ~/Photos --dry-run
```

And this does it:

```bash
qfoto import ~/Pictures/Camera --to ~/Photos
```

qfoto copies each photo into its dated folder, checks the copy byte for byte, reads its metadata and makes
its thumbnails. When it is done it says how many came in, what was left out and why, and where the gallery
is. Open that file, `~/Photos/index.html`, with a double click.

Bring in other folders in the same way, as often as you like. A photo that is already in the library is
not taken twice.

**You already have photos in folders of your own?** Give the folder to `scan`, and qfoto makes a gallery
for them where they are. It moves nothing and renames nothing:

```bash
qfoto scan "/Volumes/Photos/Our photos"
```

## The gallery

**On the left** are ways to narrow down: smart albums, albums, dates, people, tags, places, cameras. A click
shows those photos. With ⌘ (Ctrl on other computers) it adds to what is shown: *Ana*, and *2019*, and
*beach*.

**On the right** is what is known about the chosen photo. A click on any of it shows the photos that share it.

**A click chooses a photo, and a double click opens it** at full size. The gallery can be used by the keys
alone:

| Key | |
|---|---|
| arrows, Page Up, Page Down, Home, End | move through the photos |
| Enter | open the chosen photo |
| ← → | the photo before and after |
| + − 0 | closer, further away, all of it |
| F | the full screen |
| Space | play or stop a video |
| L | play the clip of a Live Photo |
| B | hide or show the boxes around faces |
| I | hide or show what is known about the photo |
| / | search |
| Escape | back |

The page's address says what is shown, so you can bookmark a view or go back to it. **Copy link** gives a
link to a photo that goes on working when the photo is edited, moved or renamed.

![The map, at night, with the photos of 2019 where they were taken](docs/map.jpg)

### Street maps

Wherever a photo has a position, the map goes down to the street, with buildings, parks and names. `import`,
`scan` and `rebuild` download the map around those places, and keep it in the library, so it is there without
the internet and in any copy of the folder. The middle of a big city takes a megabyte or so, a small town
less than half of one, and the wild a tenth.

Streets change. To have all of the maps again as they are today:

```bash
qfoto rebuild ~/Photos --maps
```

`qfoto maps ~/Photos --again` does the same and leaves the database alone. The maps come from
[Protomaps](https://protomaps.com): it is asked for pieces of the map, a mile or so across, and is sent
nothing else. To have none downloaded:

```bash
qfoto maps ~/Photos --off
```

### Searching

Type words, and the photos follow. Everything the panels do is a search too, so you can write it, change it
and save it as a smart album.

| Search | Finds |
|---|---|
| `beach` | the word, in captions, names, tags, places and the rest |
| `"family reunion"` | the words together |
| `person:"Ana Silva"` | photos she is named in |
| `person:Ana,Rosa` | either of them |
| `person:Ana person:Rosa` | both of them |
| `tag:Places/Portugal` | a nested tag, and all beneath it |
| `place:Lisbon` | a town, a state or a country |
| `camera:"iPhone 14"` | a camera, or its maker |
| `event:"Summer 1975"` | an event |
| `date:2019` `date:2019-07` `date:2019-07-12` | a year, a month, a day |
| `date:1970..1979` `date:..1950` | from, to, or between |
| `kind:video` | videos only |
| `missing:date` | photos that do not say when they were taken; also `place`, `person`, `caption`, `tag`, `camera`, `position` |
| `beach -kind:video` | not videos |

Capitals and accents make no difference.

### Making albums

A page opened from a folder cannot change anything on your disk, so to make and change albums, start the
gallery with:

```bash
qfoto serve ~/Photos --open
```

It is the same gallery, with **Save** in the search box for a smart album, and buttons to make albums and
put photos in them. What you make is there from the folder too. Stop it with Ctrl-C.

> **Who can see it.** The served gallery answers on your own computer only, never to the network. There is
> no password, so anyone who is signed in to that same computer can open it while it runs.
> `--read-only` serves it without anything that changes albums.

## Keeping it in step

Edit your photos with any program, move them, rename them, delete them, add others by hand. Then:

```bash
qfoto scan ~/Photos
```

It finds what changed and brings the gallery up to date. A photo keeps its albums and its link. A photo in
`Undated/` that you have since given a date is filed in its dated folder: the only file a scan ever moves,
and never in a folder that had photos before qfoto came.

If the database is ever lost or damaged, make it again from the photos:

```bash
qfoto rebuild ~/Photos
```

## What is where

```text
Photos/
  index.html                                  the gallery
  2023/7 - July/(2023-07-04) 18-30-05 [042].JPG
  1975/(1975) Grandma's garden.jpg            only the year is known
  Undated/                                    photos that do not say when they were taken
  .qfoto/                                     hidden on most computers
    README.txt                                what this folder is, for whoever finds it
    data/qfoto.db                             everything the photos say: an SQLite database
    library.yaml                              the settings, with what each is for
    albums.yaml                               your albums, as text
    people.yaml                               optional: which names are one person
    map-cache/                                the street maps
    faces/People/Family/Ana Silva/            the faces your photos name, in the folders of the nested tag
    thumbs/  gallery/  logs/
```

To back up or move the library, copy the whole folder, `.qfoto` included.

Useful settings in `library.yaml`, each explained in the file: the language of the month folders, whether
photos keep their own names, the time zone for videos, whether imports copy or move, and whether videos are
taken in at all (`videos: false` leaves them where they are; the clips of Live Photos still come with their photo).

## What it does with your photos

- **It copies.** `--move` removes each original, only after its copy has been checked byte for byte and
  recorded; it asks first.
- **JPEG, PNG, WebP and GIF are kept as they are,** bit for bit. So are videos.
- **The clip of a Live Photo stays with its photo.** The photo has a small sign, and L plays the clip. It is
  not counted as a video.
- **HEIC, RAW and TIFF become JPEGs** at full size and high quality, upright, with their metadata and colours.
  Their originals are never removed, even in a move, and the import tells you where they are.
- **It never writes into a photo you have,** and never deletes one from the library.
- **It leaves other programs' libraries alone.** Where another program already keeps a `.qfoto` folder, it
  says so and changes nothing.
- **It reads the standard metadata:** EXIF, IPTC and XMP, and `.xmp` sidecars. When they disagree it follows
  one written order, and keeps the others for you to see. What a program keeps only in its own database,
  such as the names Apple Photos gives to faces, is not in the photos, and qfoto cannot see it: have that
  program write it into the files first, if it can.

The rules are written down in full, and tested:
[Rules](<docs/(2026-12-24) qfoto Rules.md>) (folders, names, dates, importing, scanning) and
[Schema](<docs/(2026-12-24) qfoto Schema.md>) (the database, and which tag each value comes from).

## Using it from another program

Links that last, pictures of faces, a file that says who is who, and everything the command does, from
Python: [Using qfoto from another program](<docs/Using qfoto from another program.md>).

## Development

```bash
./tools/install.sh --dev && source .venv/bin/activate
```

```bash
python -m pytest -q tests && python -m mypy
```

The gallery's tests use Node's own test runner and Playwright's Chromium:
`node --test 'tests/gallery/*.test.mjs' 'tests/browser/*.test.mjs'`. `python tests/big_library.py <folder>`
makes a library of 200,000 made-up photos to try the speed on. Tests use made-up photos only: never commit
real ones.

## Thanks and licence

qfoto is free software under the [MIT License](LICENSE). It stands on
[exiftool](https://exiftool.org) by Phil Harvey, [Pillow](https://python-pillow.org),
[pi-heif](https://github.com/bigcat88/pillow_heif), [LibRaw](https://www.libraw.org) through
[rawpy](https://github.com/letmaik/rawpy), [FFmpeg](https://ffmpeg.org), and the colours of
[Nord](https://www.nordtheme.com).

The map is made with [Natural Earth](https://www.naturalearthdata.com), which is in the public domain. Its
borders are those in force on the ground (*de facto*), which is not to take a side: borders that are
disputed are dashed. Street maps are made from [OpenStreetMap](https://www.openstreetmap.org/copyright), ©
OpenStreetMap contributors, under the Open Database License, as built by
[Protomaps](https://protomaps.com). If you publish a picture of them, say so there too.
