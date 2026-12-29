> **Developed in [Caixa](https://github.com/tonyknight/caixa).** This repository is a mirror of the
> `tools/qaudio/` folder there: its history is published from Caixa as a fast-forward. Please send
> changes, issues and pull requests to Caixa, not here.

# qaudio

qaudio keeps your music, and spoken word such as old radio shows, in folders that last. It reads what their tags say,
puts the artist or the show in the centre, and gives you a fast player that opens in any browser **with nothing running
and nothing installed**.

![The page of an artist: a picture, a text, facts and notes, the songs played most, and the queue on the right](docs/player.jpg)

*The artists, the songs and the covers here are made up by a program.*

- **Folders anyone understands.** `The Paper Lanterns/1976 Night Ferry/01 Night Ferry.mp3`. No program is needed to
  find a song, now or in thirty years.
- **A player that opens from the folder.** Open `index.html` from a disk, a USB stick or a shared folder. It finds,
  sorts and plays among 100,000 songs in moments, without the internet.
- **Artist first.** Each has a page: albums, singles, what they were a guest on, who else is on their songs, what you
  play most, a picture and a text.
- **Everything can be searched,** by word and by field: `genre:jazz year:1955..1965 -with:"Rui Prado"`. Any search can be
  a playlist that keeps itself up to date.
- **Playlists are text.** A small JSON file that you, or an assistant, can write by hand.
- **Spoken word has its own way:** shows, seasons and dates in place of albums; an episode goes on where you left it;
  faster and slower; what you heard is marked.
- **Texts and pictures** of artists, albums and shows are looked up once, and kept as Markdown beside the music. Yours to
  change.
- **Files that last.** What every browser can play is kept as it is, bit for bit. The rest is converted, with its tags,
  and its original stays where it is.

> **Status: first release.** Everything below works, and is tested on made-up sounds, 100,000 of them for speed. It has
> not yet seen many real libraries, nor browsers other than Chrome's family, and its look-ups have been tried on made-up answers
> only. So begin with a copy (which is what it makes unless you say otherwise), and keep your originals until you are
> satisfied.

## Install

**From a checkout,** on a Mac with [Homebrew](https://brew.sh), or on Debian or Ubuntu:

```bash
git clone https://github.com/tonyknight/qaudio.git && cd qaudio
```

```bash
./tools/install.sh
```

It installs what is missing and puts qaudio in `.venv`, inside the checkout. In each new Terminal window, turn that on
from the same folder:

```bash
source .venv/bin/activate
```

**Or as a program of its own,** there in every window. On a Mac:

```bash
brew install pipx ffmpeg
```

```bash
pipx install "qaudio @ git+https://github.com/tonyknight/qaudio"
```

What it needs: **Python 3.10** or later, and **[FFmpeg](https://ffmpeg.org)**, which converts what browsers cannot play and
hears how loud each song is. qaudio is developed and tested on Linux. On Windows it is untried.

## Your first vault

```bash
qaudio
```

It asks what it is (music, or spoken word), where it is, whether to copy it, move it, or use it where it lies, and where
the vault should be. It then says what it is about to do, and starts when you say so. You can also have it only show what
would happen.

A **vault** is one folder with one purpose. Choose a new one for each: `Audio/Music`, `Audio/Radio`. When there are two
or more side by side, the folder around them gets a page of its own that shows them all in one player.

The same can be said in one line, in a script too. This writes nothing:

```bash
qaudio import ~/Downloads/Albums --to ~/Audio/Music --dry-run
```

This does it:

```bash
qaudio import ~/Downloads/Albums --to ~/Audio/Music
```

And this makes a vault for spoken word:

```bash
qaudio import ~/Downloads/Radio --to ~/Audio/Radio --purpose spoken
```

qaudio copies each file into its folder and checks the copy byte for byte. Then it says how many came in, what was left and
why, and where the player is. Open that file, `index.html`, with a double click.

You can listen at once. Meanwhile qaudio hears how loud each song is, so that a quiet recording and a loud one can follow
each other, and [looks up](#texts-and-pictures) who is new. That takes a while for a large library. Ctrl-C stops it, and
the next scan goes on from there.

Bring in other folders in the same way, as often as you like. A song that is already there is not taken twice, whatever
its file is called.

**Your music is already in order,** or Apple Music keeps it? Then use it where it lies. qaudio adds its page and a folder of
its own, and moves, renames and changes nothing:

```bash
qaudio import ~/Music/Music/Media --in-place
```

**What Apple Music or iTunes knows** comes along too: when each song was added, how often it was played, its stars, and
your playlists. In that program choose *File > Library > Export Library*, then:

```bash
qaudio history ~/Desktop/Library.xml --to ~/Audio/Music
```

## The player

**The first page** sums the vault up: the range of its years, how often it was played and what never was, a bar for each year, the
top artists, albums and genres, and the songs you played most. Each leads to what it speaks of. What you played lately, or can
go on with, is there too.

**On the left** are the ways in: artists, albums, songs, genres, decades, years, playlists; for spoken word, shows, years,
episodes and stations. Beside each stands how many there are, and beside each playlist how many songs are on it. **A double click plays,** and what follows is what you were looking at. The dots beside anything, or a
right click, have the rest: play next, play last, go to the album, about this song.

The page's address says what is shown, so you can bookmark an artist, or go back. *Show it on its album*, in the menu of a
song, goes to an address of its own: a link to it goes on working when the song's tags are corrected or its file is moved.

| Key | |
|---|---|
| Space | play or pause |
| ← → | ten seconds back or on; for an episode, 15 back and 30 on |
| Shift ← → | the song before, the next one |
| S, R | shuffle, repeat |
| M | the sound off and on |
| < > | slower, faster (spoken word) |
| 0 to 5 | stars for what is playing (with the service) |
| Q | the queue |
| / | search |
| Escape | back |

The computer's own keys for play, next and previous work too.

### With the service

A page opened from a folder cannot write to your disk. To let it, start the same page with:

```bash
qaudio serve ~/Audio --open
```

| | From the folder | With the service |
|---|---|---|
| Finding and playing everything | yes | yes |
| Playlists | kept in this browser, and saved as a file | written into the vault |
| Stars, notes, *heard* | what was heard, in this browser | written into the vault |
| Photos of artists and shows | put into their folder by you | dropped onto them |
| What you played, and how often | the last 100, in this browser | written into the vault |
| Songs of an album that run into each other | joined, with a gap you hardly hear | joined to the exact sample |
| Quiet recordings | loud ones are turned down to them | turned up as well |

Stop it with Ctrl-C, or from any other window:

```bash
qaudio serve --stop
```

That stops every player you have running, and says which. With a folder, `qaudio serve --stop ~/Audio`, it stops only that one.

> **Who can use it.** The served page answers on your own computer only, never to the network. There is no password, so
> anyone who is signed in to that same computer can open it while it runs. `--read-only` serves it without anything that
> writes.

## Searching

Type words, and what fits appears: artists, albums, songs. Enter shows all of it, and there you can narrow it down by genre,
artist and album, side by side. Fields are suggested as you type.

| Search | Finds |
|---|---|
| `harbour` | the word, in titles, names, albums and the rest |
| `"night ferry"` | the words together |
| `artist:"Ana Reis"` | what she made, or was a guest on |
| `with:"Rui Prado"` | anything he has a part in: player, composer, host, cast |
| `album:"Two Harbours"` | an album |
| `title:salt` | words of the title |
| `composer:"Olle Brandt"` | who wrote the music |
| `genre:jazz,folk` | either of them |
| `genre:jazz genre:folk` | both of them |
| `year:1976` `year:1955..1965` `year:..1950` | a year, between, to |
| `date:1942-06` `date:1942-06-17` | a month, a day |
| `show:"The Harbour Watch"` `station:WXYQ` | a show, a station |
| `heard:no` | episodes not yet heard |
| `plays:50..` `stars:4..` | played fifty times or more, four stars or more |
| `added:2026` `played:..2024` | when it came in, when it was last played |
| `length:20:00..` | twenty minutes or longer |
| `lyrics:lighthouse` | words of the song |
| `playlist:"On the water"` | what is in a playlist |
| `format:flac` | the kind of file |
| `missing:cover` | what does not say it; also `year`, `genre`, `artist`, `album`, `date` |
| `genre:jazz -with:"Rui Prado"` | not him |

Capitals and accents make no difference.

## Playlists

**Drag songs onto a playlist** on the left, from any list: the one you hold, or all you have chosen (Shift and Ctrl, or ⌘, with a
click choose several). While you drag there is a place for a new playlist too. The queue, and the menu of anything, can become
one as well.

Or write one: a playlist is a file in the vault's `Playlists` folder, in an open form called
[JSPF](https://www.xspf.org/jspf), and a title and an artist are enough.

```json
{
  "playlist": {
    "title": "Down by the water",
    "track": [
      {"title": "Night Ferry", "creator": "The Paper Lanterns"},
      {"title": "Salt", "creator": "Rui Prado"},
      {"title": "Pilot", "creator": "Ana Reis"}
    ]
  }
}
```

Save it as `Playlists/Down by the water.json`, and have the page brought up to date:

```bash
qaudio scan ~/Audio/Music
```

qaudio finds the songs, and writes beside each what it knows it by. From then on the entry holds, even when the file is
renamed or its tags are corrected. A song you do not have is named beneath the list, and is in it from the day it is there.

**A search can be a playlist,** and keeps itself up to date:

```json
{"playlist": {"title": "Quiet Sundays", "query": "genre:jazz,folk year:1955..1979 length:..6:00"}}
```

**An assistant can write one for you.** Tell it something like this:

```text
Write a playlist for a rainy evening, about 25 songs, as a JSON file in this form:
{"playlist": {"title": "...", "track": [{"title": "...", "creator": "..."}]}}
"creator" is the artist. Use only what is in my library: the database is
~/Audio/Music/.qaudio/data/qaudio.db (SQLite, open it read-only). In the table
cx_recording, cx_title is the title and cx_year the year; the artists are in cx_credit,
with their names in cx_name.
Save it in ~/Audio/Music/Playlists/.
```

One that cannot read your files can write the list from what it knows of music: what you do not have is named beneath it.

Lists of other programs (`.m3u`, `.m3u8`) in a folder you import become playlists by themselves.

## Spoken word

![The page of a radio show, by night: what to go on with, who was on it, and its episodes by date](docs/show.jpg)

In a vault for spoken word the show stands in the centre, and its episodes lie by their dates:
`The Harbour Watch/1942/1942-06-17 The Last Boat.mp3`. The show is what the tags have as the artist. Where they say little, qaudio
reads the date, the number and the title from the file's name, as collectors write them:
`The Harbour Watch 42-06-17 (031) The Last Boat.mp3`; and a file without any tag belongs to the show its folder is called after.
Titles, hosts, cast and stations can be searched like anything else.

Each show has the picture that most of its files have. To choose another, drop it onto the show, or put a `show.jpg` into its folder.

An episode goes on where you left it, each show says what to go on with, and what you have heard to the end is marked.

## Texts and pictures

After an import or a scan, qaudio looks up the artists, albums and shows that are new: at
[MusicBrainz](https://musicbrainz.org), [Wikidata](https://www.wikidata.org), [Wikipedia](https://www.wikipedia.org),
[Wikimedia Commons](https://commons.wikimedia.org) and the [Cover Art Archive](https://coverartarchive.org). It sends the names
of artists, albums and shows, and the titles of a few songs of each artist, and nothing about you. Where a text and a picture are from, and their licences, stand beneath them.

MusicBrainz allows one question a second, whatever the computer, and an artist takes two or more: several hundred artists take
half an hour or longer. What is found comes onto the page meanwhile, about once a minute: load it again to see it. You can listen all
the while, or stop with Ctrl-C and go on later with `qaudio lookup`.

It takes the right one or none. Where several artists have one name, and only you can say who is meant:

```bash
qaudio lookup ~/Audio/Music --check
```

Not everyone has a photo or a text afterwards. Who has none, and why:

```bash
qaudio lookup ~/Audio/Music --missing
```

With `qaudio serve`, the page has the same list, *What's missing*.

An artist without a photo shows the cover of an album of theirs, also of one that is not here; never that of a compilation.

**To add a photo of your own,** drop a picture onto the artist or the show in the served page, there or anywhere else, or press
*Add a photo*. It is written into their folder, and shown at once.

To have none of this, write `look_up: off` in the vault's `.qaudio/vault.yaml`.

**What was found is a file you can change,** `about.md`, in the folder of the artist, the album or the show:

```markdown
---
artist: Ana Reis
from: Porto
born: 1951
seen_live: Lisbon, 2006
---

# Ana Reis

Ana Reis is a singer and guitarist who began on the ferries of a harbour town.

## Notes

*Beacon* is the one to begin with.
```

- **Notes** are yours. A look-up never writes there.
- What you change anywhere else stays as well: a look-up only renews what it wrote itself.
- A field of your own, such as `seen_live`, is shown with the other facts.
- A picture you put beside it, `artist.jpg`, `cover.jpg` or `show.jpg`, is never replaced. It shows after the next scan.
- An artist nobody has heard of needs no look-up: write the file yourself, and scan.

### Templates

What such a file has in it, and how the page shows it, are two templates for each kind:
[`artist.md` and `artist.html`](src/qaudio/data/templates/), and the same for `album` and `show`. To have your own, copy one into the
vault's `.qaudio/templates/`, and change it there.

- **In the Markdown one,** `{born}` stands for what is known. A line whose value is not known is left out, and so is a
  heading with nothing beneath it. A field you add, such as `seen_live:`, is there to be filled in.
- **In the HTML one,** an attribute says what goes where. This gives your field its own place and its own words:

```html
<div data-if="seen_live"><dt>Seen live</dt><dd data-show="seen_live"></dd></div>
```

Scripts in a template do not run. A scan brings the page up to date.

## Keeping it in step

Correct tags with any program, move files, rename them, add others by hand. Then:

```bash
qaudio scan ~/Audio
```

It finds what changed in every vault there, and brings the player up to date. Songs keep their playlists, their stars and
their plays. A scan moves only two kinds of files: what lay in `Unsorted` or `Undated` for want of tags, once it has them, and
episodes in the folder of what was their show, once that is another. So a spoken word vault that was filed by albums is filed by
artists after one scan. A folder that you gave a name of your own stays as it is. `file_unsorted: false` in `.qaudio/config.yaml` turns both off.

Names that are only probably one, such as `Ana Reis` and `Anna Reis`, wait for you:

```bash
qaudio names ~/Audio/Music
```

If the database is ever lost or damaged, make it again from the files:

```bash
qaudio rebuild ~/Audio/Music
```

## What is where

```text
Audio/
  index.html                                  the player, for all vaults
  Music/
    index.html                                the player, for this one
    The Paper Lanterns/
      about.md  artist.jpg                    the text and the picture
      1976 Night Ferry/01 Night Ferry.mp3
    Various Artists/1981 Harbour Songs/
    Playlists/On the water.json
    Unsorted/                                 what does not say what it is
    .qaudio/                                  hidden on most computers
      README.txt                              what this folder is, for whoever finds it
      vault.yaml                              the settings, with what each is for
      purpose.yaml                            how files are named, and what the page offers
      names.yaml                              which names are one, and which are not
      data/qaudio.db                          everything the files say: an SQLite database
      listening.json  plays/  imports.jsonl   stars, what you heard and when, what came in when
      templates/                              yours, if you made any
      covers/  page/  found/  logs/
  Radio/
    The Harbour Watch/1942/1942-06-17 The Last Boat.mp3
```

To back up or move a vault, copy the whole folder, `.qaudio` included. Each vault is whole in itself.

## What it does with your files

- **It copies.** `--move` removes each original, only after its copy has been checked byte for byte and recorded; it asks
  first.
- **MP3, AAC and FLAC are kept as they are,** bit for bit: every browser of today plays them.
- **Apple Lossless, WAV and AIFF become FLAC,** and are compared sample by sample. Everything else, such as Ogg, Opus and WMA,
  becomes AAC. Tags and covers come along. The original of a converted file is never removed, even in a move.
- **It never writes into a sound file you have,** and never deletes one.
- **Copy-protected songs are left** where they are, and named.
- **Your name in a bought song stays there.** Some shops write the buyer's name into the file. qaudio does not put it into its
  database, its page or its logs.
- **It leaves other programs' libraries alone.** Where another program already keeps a `.qaudio` folder, it says so and changes
  nothing.

The rules are written down in full, and tested: [Rules](<docs/(2026-12-25) qaudio Rules.md>) (folders, names, dates, importing,
playlists, look-ups) and [Schema](<docs/(2026-12-25) qaudio Schema.md>) (the database, and which tag each value comes from).

## Using it from another program

Links that last, a file that says who is who, a way back, and everything the command does, from Python:
[Using qaudio from another program](<docs/Using qaudio from another program.md>).

## Development

```bash
./tools/install.sh --dev && source .venv/bin/activate
```

```bash
python -m pytest -q -n auto tests && python -m mypy
```

The page's tests use Node's own test runner and Playwright's Chromium:
`node --test 'tests/page/*.test.mjs' 'tests/browser/*.test.mjs'`. `python tests/large_vault.py <folder>` makes a vault of 100,000
made-up songs to try the speed on. Tests use made-up sounds and names only: never commit real music.

## Thanks and licence

qaudio is free software under the [MIT License](LICENSE). It stands on [FFmpeg](https://ffmpeg.org),
[tinytag](https://github.com/tinytag/tinytag), [Pillow](https://python-pillow.org), [PyYAML](https://pyyaml.org),
[markdown-it-py](https://github.com/executablebooks/markdown-it-py), and the colours of [Nord](https://www.nordtheme.com).
