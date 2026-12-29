> **Developed in [Caixa](https://github.com/tonyknight/caixa).** This repository is a mirror of the
> `tools/qvideo/` folder there: its history is published from Caixa as a fast-forward. Please send
> changes, issues and pull requests to Caixa, not here.

# qvideo

qvideo keeps music videos and home videos in folders that last. It reads what the names of the files say, puts the
artist, or the day and the people, in the centre, and gives you pages to find and watch them that open in any browser
**with nothing running and nothing installed**.

![The page of an artist: a picture, a text, facts and notes, their videos, one that plays small in the corner, and the queue on the right](docs/artist.jpg)

*The artists, the videos and the pictures here are made up by a program.*

- **Folders anyone understands.** `Rui Prado/[Rui Prado] [Salt] [1983].mp4`, `2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4`. No program
  is needed to find a video, now or in thirty years.
- **A page that opens from the folder.** Open `index.html` from a disk, a USB stick or a shared folder. It finds, sorts and plays
  among 50,000 videos in moments, without the internet.
- **The name of the file is what counts.** What you wrote there is what the page shows: who, what and when. Correct a name with
  any program, and the page follows.
- **Two kinds, each in its own way.** Music videos by artist, with texts and pictures; home videos by day, with the people in them, and what
  was filmed on this date in other years.
- **Everything can be searched,** by word and by field: `artist:"Rui Prado" year:1980..1989 -title:live`. Any search can be
  a playlist that keeps itself up to date.
- **You go on looking while it plays.** The video becomes small in the corner, and the next one follows.
- **Your files stay as they are,** bit for bit, whatever is in them. Nothing is converted, and no file gets another name.

> **Status: first release.** Everything below works, and is tested on made-up videos, 50,000 of them for speed. It has
> not yet seen many real ones, nor browsers other than Chrome's family, and its look-ups have been tried on made-up answers
> only. So begin with a copy (which is what it makes unless you say otherwise), and keep your originals until you are
> satisfied.

It is for videos of one song, one moment or one day. For films and series there are better programs.

## Install

**From a checkout,** on a Mac with [Homebrew](https://brew.sh), or on Debian or Ubuntu:

```bash
git clone https://github.com/tonyknight/qvideo.git && cd qvideo
```

```bash
./tools/install.sh
```

It installs what is missing and puts qvideo in `.venv`, inside the checkout. In each new Terminal window, turn that on
from the same folder:

```bash
source .venv/bin/activate
```

**Or as a program of its own,** there in every window. On a Mac:

```bash
brew install pipx ffmpeg exiftool
```

```bash
pipx install "qvideo @ git+https://github.com/tonyknight/qvideo"
```

What it needs: **Python 3.10** or later; **[FFmpeg](https://ffmpeg.org)**, which looks into the videos and makes their stills; and
**[exiftool](https://exiftool.org)**, which reads what a camera or a program wrote into home videos. qvideo is developed and tested on Linux. On
Windows it is untried.

## Your first vault

```bash
qvideo
```

It asks what it is (entertainment, or home videos), where it is, whether to copy it, move it, or use it where it lies, and where
the vault should be. It then says what it is about to do, and starts when you say so. You can also have it only show what
would happen.

A **vault** is one folder with one purpose. Choose a new one for each: `Video/Music Videos`, `Video/Home Videos`. When there are
two or more side by side, the folder around them gets a page of its own that shows them all.

The same can be said in one line, in a script too. This writes nothing:

```bash
qvideo import ~/Downloads/Clips --to ~/Video/"Music Videos" --dry-run
```

This does it:

```bash
qvideo import ~/Downloads/Clips --to ~/Video/"Music Videos"
```

And this makes a vault for home videos:

```bash
qvideo import ~/Movies/Camera --to ~/Video/"Home Videos" --purpose home
```

qvideo copies each file into its folder and checks the copy byte for byte. Then it says how many came in, what was left and
why, and where the page is. Open that file, `index.html`, with a double click.

You can watch at once. Meanwhile qvideo makes the stills, and hears how loud each music video is, so that a quiet one and a loud one
can follow each other. That takes a while for many videos. Ctrl-C stops it, and the next scan goes on from there.

Bring in other folders in the same way, as often as you like. A video that is already there is not taken twice, whatever
its file is called.

**Your videos are already in order?** Then use them where they lie. qvideo adds its page and a folder of its own, and moves,
renames and changes nothing:

```bash
qvideo import ~/Movies/Concerts --in-place
```

## How to name a file

**Entertainment:** `[Artist] [Title] [Year]`.

| Name | Artist | Title | Year | |
|---|---|---|---|---|
| `[The Paper Lanterns] [Night Ferry] [1981].mp4` | The Paper Lanterns | Night Ferry | 1981 | |
| `[Rui Prado] [1999] [2004] [Live].mp4` | Rui Prado | 1999 | 2004 | Live |
| `[Marta Quill] [Salt feat. Rui Prado].mp4` | Marta Quill | Salt | | with Rui Prado |
| `Marta Quill - Low Tide (1978).mp4` | Marta Quill | Low Tide | 1978 | |

**Home videos:** `(YYYY-MM-DD) HH-MM-SS [Tag]`, with any number of tags, in square brackets or in parentheses. Each part may be missing.

| Name | When | Tags | Title |
|---|---|---|---|
| `(2004-07-04) 18-30-05 [Ana Cruz].mp4` | 4 July 2004, 18:30:05 | Ana Cruz | |
| `(2004-07-04) [Rui Prado] [Lake House] The boat.avi` | 4 July 2004 | Rui Prado, Lake House | The boat |
| `(2010-06-05) [Ana Cruz, Rui Prado].mp4` | 5 June 2010 | Ana Cruz, Rui Prado | |
| `(1994) Summer at the lake.mpg` | 1994 | | Summer at the lake |

- What the name does not say is read from the file: what a phone wrote into it, or a program such as Lightroom or digiKam. Then the folder it
  came from is asked. The date on which a file was last changed is never taken for the day it was filmed.
- What nobody says stays empty, and is easy to find: `missing:date`, `missing:artist`. Such videos lie in `Undated` or `Unsorted`. Give the file a better name
  there and scan, and it goes where it belongs.
- **qvideo never gives a file another name.** To add a person, write `[Ana Cruz]` into the file's name with any program, and scan.

All of it is in the [Rules](<docs/(2026-12-29) qvideo Rules.md#4-names-of-entertainment>), with the odd cases.

## The page

![The page of a year of home videos, by night: its days, each with its videos, who is in them and when](docs/year.jpg)

**The first page** sums the vault up: its years, what you watched and what you never did, what is new, and what you can go on with. For home videos it has what was filmed on
this date in other years.

**On the left** are the ways in: artists, videos, decades, years, genres and playlists; for home videos years, videos, people, subjects and playlists. Beside each
stands how many there are. **A click plays,** and what follows is what you were looking at. Move the pointer over a still to see what is in the video. The dots
beside it, or a right click, have the rest: play next, play last, add to a playlist, about this video.

**Go back while it plays,** and the video goes on small in the corner. A long one, of ten minutes or more, goes on the next time where you left it.

The page's address says what is shown, so you can bookmark an artist or a day. A link to a video goes on working when its file is renamed or moved.

| Key | |
|---|---|
| Space | play or pause |
| ← → | ten seconds back or on |
| Shift ← → | the video before, the next one |
| F | full screen |
| S, R | shuffle, repeat |
| M | the sound off and on |
| < > | slower, faster |
| 0 to 5 | stars for what is playing (with the service) |
| Q | the queue |
| / | search |
| Escape | make the video small, go back |
| Tab, then ← → ↑ ↓ | go through the videos of a page; Enter plays |

### What plays, and what does not

A browser does not play every kind of video, and qvideo converts none.

| Inside | |
|---|---|
| H.264 in `.mp4`, `.m4v` and `.mov`, WebM | plays everywhere |
| H.265 (HEVC), which phones record | in Safari; in others where the computer can |
| `.mkv` | in some |
| old kinds: DV, MPEG-2, most `.avi`, WMV | in none |

All of them have their still, their day and their names, and are found like any other. The page tries each, and says so when it cannot. With the
service, a button opens such a video in the player that your computer has for it, such as QuickTime or [VLC](https://www.videolan.org). `browser:no`
finds all that not every browser plays.

### With the service

A page opened from a folder cannot write to your disk. To let it, start the same page with:

```bash
qvideo serve ~/Video --open
```

| | From the folder | With the service |
|---|---|---|
| Finding and playing everything | yes | yes |
| Playlists | kept in this browser, and saved as a file | written into the vault |
| Stars, and what you watched | what was watched, in this browser | written into the vault |
| Who is a person, and what is not | with `qvideo tags` | answered on the page |
| Photos of artists | put into their folder by you | dropped onto them |
| What no browser plays | you open the file yourself | a button opens it |

Stop it with Ctrl-C, or from any other window:

```bash
qvideo serve --stop
```

That stops every one you have running, and says which. With a folder, `qvideo serve --stop ~/Video`, it stops only that one.

> **Who can use it.** The served page answers on your own computer only, never to the network. There is no password, so
> anyone who is signed in to that same computer can open it while it runs. `--read-only` serves it without anything that
> writes.

## Searching

Type words, and what fits appears: artists, people, days, videos. Enter shows all of it. Fields are suggested as you type.

| Search | Finds |
|---|---|
| `harbour` | the word, in titles, names, tags, notes and genres |
| `"night ferry"` | the words together |
| `artist:"Rui Prado"` | whose video it is, or who is a guest in it |
| `with:"Ana Cruz"` | home videos she is in |
| `tag:"Lake House"` | any tag: a person, a place, an occasion |
| `title:salt` | words of the title |
| `genre:soul,funk` | either of them |
| `year:1981` `year:1975..1985` `year:..1990` | a year, between, to |
| `date:2004-07` `date:2004-07-04` | a month, a day |
| `plays:5..` `stars:4..` | watched five times or more, four stars or more |
| `added:2026` `played:..2024` | when it came in, when it was last watched |
| `length:10:00..` | ten minutes or longer |
| `playlist:"On the water"` | what is in a playlist |
| `format:mkv` | the kind of file |
| `browser:no` | what not every browser plays |
| `missing:date` | what does not say it; also `year`, `title`, `artist`, `tag`, `genre`, `picture` |
| `year:2004 -with:"Ana Cruz"` | not her |

Capitals and accents make no difference.

## Playlists

**Drag a video onto a playlist** on the left, from any list. While you drag there is a place for a new playlist too. The queue, and the menu of
anything, can become one as well.

Or write one: a playlist is a file in the vault's `Playlists` folder, in an open form called
[JSPF](https://www.xspf.org/jspf), and a title and an artist are enough. A home video is called by the name of its file.

```json
{
  "playlist": {
    "title": "Down by the water",
    "track": [
      {"title": "Night Ferry", "creator": "The Paper Lanterns"},
      {"title": "Low Tide", "creator": "Marta Quill"}
    ]
  }
}
```

Save it as `Playlists/Down by the water.json`, and have the page brought up to date:

```bash
qvideo scan ~/Video/"Music Videos"
```

qvideo finds the videos, and writes beside each what it knows it by. From then on the entry holds, even when the file is
renamed. A video you do not have is named beneath the list, and is in it from the day it is there.

**A search can be a playlist,** and keeps itself up to date:

```json
{"playlist": {"title": "The early eighties", "query": "year:1980..1984 length:..6:00"}}
```

**An assistant can write one for you.** Tell it something like this:

```text
Write a playlist for a rainy evening, about 15 music videos, as a JSON file in this form:
{"playlist": {"title": "...", "track": [{"title": "...", "creator": "..."}]}}
"creator" is the artist. Use only what is in my vault: the database is
"~/Video/Music Videos/.qvideo/data/qvideo.db" (SQLite, open it read-only). In the table
cx_video, cx_title is the title and cx_year the year; the artists are in cx_credit,
with their names in cx_name.
Save it in "~/Video/Music Videos/Playlists/".
```

## People

A tag of a home video can be a person, a place or an occasion, and only you know which. qvideo asks about each once, after an import or with:

```bash
qvideo tags ~/Video/"Home Videos"
```

With the service, the page asks the same under *To answer*. People then have a page each, with a still, their videos year by year, and who else is in them.

The answers are in `.qvideo/tags.yaml`, which you can write by hand too. It is also the place to say that two names are one person:

```yaml
people:
  Ana Cruz: [Ana C, Aninhas]
  Rui Prado: []
subjects:
  Lake House: [The lake house]
none: [copy, final]
```

Nothing about home videos is ever asked of anyone but you, and none of it leaves your computer.

## Texts and pictures

After an import or a scan of music videos, qvideo looks up the artists who are new: at [MusicBrainz](https://musicbrainz.org),
[Wikidata](https://www.wikidata.org), [Wikipedia](https://www.wikipedia.org) and [Wikimedia Commons](https://commons.wikimedia.org). It sends the names of artists and the titles of a few
of their videos, and nothing about you. Where a text and a picture are from, and their licences, stand beneath them.

MusicBrainz allows one question a second, whatever the computer, so several hundred artists take a while. You can watch meanwhile, or stop
with Ctrl-C and go on later with `qvideo lookup`.

It takes the right one or none. Where several artists have one name, or two names are perhaps one artist, only you can say:

```bash
qvideo lookup ~/Video/"Music Videos" --check
```

Who has no photo or no text afterwards, and why:

```bash
qvideo lookup ~/Video/"Music Videos" --missing
```

An artist without a photo shows a still of one of their videos. **To add a photo of your own,** drop a picture onto the artist in the served page, or put an
`artist.jpg` into their folder.

To have none of this, write `look_up: off` in the vault's `.qvideo/vault.yaml`.

**What was found is a file you can change,** `about.md`, in the folder of the artist:

```markdown
---
artist: Marta Quill
from: Porto
born: 1951
seen_live: Lisbon, 2006
---

# Marta Quill

Marta Quill is a singer who began on the ferries of a harbour town.

## Notes

*Low Tide* is the one to begin with.
```

- **Notes** are yours. A look-up never writes there.
- What you change anywhere else stays as well: a look-up only renews what it wrote itself.
- A field of your own, such as `seen_live`, is shown with the other facts.
- An artist nobody has heard of needs no look-up: write the file yourself, and scan.

What such a file has in it, and how the page shows it, are two templates: [`artist.md` and `artist.html`](src/qvideo/data/templates/). To have your own, copy one
into the vault's `.qvideo/templates/`, and change it there.

## Keeping it in step

Give files better names with any program, move them, add others by hand. Then:

```bash
qvideo scan ~/Video
```

It finds what changed in every vault there, and brings the pages up to date. Videos keep their playlists, their stars and their plays. A scan moves only one kind
of file: what lay in `Unsorted` or `Undated`, once its name says where it belongs. `file_unsorted: false` in `.qvideo/vault.yaml` turns that off.

If the database is ever lost or damaged, make it again from the files:

```bash
qvideo rebuild ~/Video/"Home Videos"
```

## What is where

```text
Video/
  index.html                                  the page, for all vaults
  Music Videos/
    index.html                                the page, for this one
    The Paper Lanterns/
      about.md  artist.jpg                    the text and the picture
      [The Paper Lanterns] [Night Ferry] [1981].mp4
    Playlists/On the water.json
    Unsorted/                                 what does not say what it is
    .qvideo/                                  hidden on most computers
      README.txt                              what this folder is, for whoever finds it
      vault.yaml                              the settings, with what each is for
      purpose.yaml                            how files are filed, and what the page offers
      names.yaml                              which names are one artist, and which are not
      data/qvideo.db                          everything the files say: an SQLite database
      listening.json  plays/  imports.jsonl   stars, what you watched and when, what came in when
      templates/                              yours, if you made any
      stills/  page/  found/  logs/
  Home Videos/
    2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4
    Undated/                                  what does not say when it was
    .qvideo/tags.yaml                         who is a person, and what is not
```

To back up or move a vault, copy the whole folder, `.qvideo` included. Each vault is whole in itself.

## What it does with your files

- **It copies.** `--move` removes each original, only after its copy has been checked byte for byte and recorded; it asks
  first.
- **It converts nothing, writes into no video, and deletes none.**
- **A name stays as it is.** Only when a folder already has another video of that very name does the new one get a ` 2`, and the summary says so.
- **What lies beside a video under the same name comes along:** a picture, which becomes its still, subtitles, an `.xmp` file.
- **The clip of a Live Photo is left** where it is, when its photo lies beside it: it belongs to the photo.
- **Copy-protected videos are left** too, and named.
- **Your name in a bought video stays there.** Some shops write the buyer's name into the file. qvideo does not put it into its
  database, its page or its logs.
- **It leaves other programs' libraries alone.** Where another program already keeps a `.qvideo` folder, it says so and changes
  nothing.

The rules are written down in full, and tested: [Rules](<docs/(2026-12-29) qvideo Rules.md>) (folders, names, dates, people, importing,
playlists, look-ups) and [Schema](<docs/(2026-12-29) qvideo Schema.md>) (the database, and where each value comes from).

## Using it from another program

Links that last, a file that says who is who, a way back, and everything the command does, from Python:
[Using qvideo from another program](<docs/Using qvideo from another program.md>).

## Development

```bash
./tools/install.sh --dev && source .venv/bin/activate
```

```bash
python -m pytest -q -n auto tests && python -m mypy
```

The page's tests use Node's own test runner and Playwright's Chromium:
`node --test 'tests/page/*.test.mjs' 'tests/browser/*.test.mjs'`. `python tests/large_video_vault.py <folder>` makes two vaults of 50,000
made-up videos to try the speed on, and `python tests/kinds_page.py <folder>` a page that says which kinds of video a browser plays. Tests use made-up videos and names
only: never commit real ones.

## Thanks and licence

qvideo is free software under the [MIT License](LICENSE). It stands on [FFmpeg](https://ffmpeg.org) and [exiftool](https://exiftool.org), which it runs as programs of
their own, on [Pillow](https://python-pillow.org), [PyYAML](https://pyyaml.org) and [markdown-it-py](https://github.com/executablebooks/markdown-it-py), and the
colours of [Nord](https://www.nordtheme.com).
