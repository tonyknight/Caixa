# Testing qaudio with a real library

For the maintainer: what to try by hand, in this order. Everything here has been tested on made-up sounds, in Chromium, on Linux. What
that cannot show is real tags, real names, the real sources, Safari and Firefox. Nothing in steps 1 to 6 changes or removes an original.

Write down what is wrong or odd as you see it: a picture of the screen, and for an import its log (`.qaudio/logs/`, a table with a line
for each file). Logs name your files, so do not put them into a public issue.

## 1. Install

As the [README](../../../../tools/qaudio/README.md#install) says. From a checkout of Caixa it is the same script:

```bash
cd tools/qaudio && ./tools/install.sh && source .venv/bin/activate
```

## 2. A few albums first

Choose five to ten that are different from each other: one bought from Apple, one of many artists, one of two discs, one live album whose songs
run into each other, one with guests, something classical if you have it.

```bash
qaudio
```

- [ ] The questions are clear, and *Only show what would happen* says what you expect.
- [ ] Folders and names are right: `Artist/Year Album/01 Title`. The album of many artists is in `Various Artists`.
- [ ] `index.html` opens with a double click, and plays.
- [ ] Bought songs play. Your name is nowhere on the page: look at *About this song* in the menu of one.

## 3. All of it

It needs as much free space again as the music has, unless you use the folder where it lies. In the container 6,000 made-up songs (17 GB)
took a minute on four cores; an ordinary disk is slower than that.

```bash
qaudio import ~/Music/Music/Media --to ~/Audio/Music --dry-run
```

```bash
qaudio import ~/Music/Music/Media --to ~/Audio/Music
```

- [ ] The computer is busy with every core but one, and says how far it is.
- [ ] Stop it with Ctrl-C, and start the same again: it goes on, and nothing is twice.
- [ ] The numbers at the end are right. What failed or was left has a reason in the log that makes sense.
- [ ] Little is in `Unsorted`, and what is there says little about itself.
- [ ] While it hears how loud the songs are, the page can be used already.

## 4. The artists

```bash
qaudio names ~/Audio/Music
```

- [ ] The pairs it asks about are worth asking. None was made one without asking that is not.
- [ ] Your ten favourite artists: their albums are whole, with the right year and cover; guests are guests.
- [ ] Search for things you know: a word of a title, `genre:`, `year:1970..1979`, `with:` someone who only plays on it.
- [ ] Scrolling through all songs does not stumble.

## 5. The first look-up with the real sources

This has never run against the real MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons, so it matters most. It begins by itself after the import. It
asks MusicBrainz once a second: some 500 artists and their albums take a while. Ctrl-C stops it, and this goes on:

```bash
qaudio lookup ~/Audio/Music
```

- [ ] It says how far it is, and names a source that does not answer.
- [ ] Twenty artists at random: the text and the picture are of the right one. **One wrong is worth more than ten missing:** please tell me the name.
- [ ] The credit beneath a text and a picture is there, and its links lead to the right page.
- [ ] Those that wait for you make sense, and the right one is among them:

```bash
qaudio lookup ~/Audio/Music --check
```

- [ ] Change a sentence in an `about.md`, add something under `## Notes`, and scan. Both are on the page. `qaudio lookup ~/Audio/Music --again` leaves
      them as they are.

## 6. What Apple Music knows

*File > Library > Export Library* there, then:

```bash
qaudio history ~/Desktop/Library.xml --to ~/Audio/Music
```

- [ ] Nearly all songs are found. Plays, stars and *added* are right on three you know well.
- [ ] Your playlists are there, in their order.

## 7. Safari and Firefox

Each once from the folder (a double click on `index.html`; in Firefox, *File > Open File*) and once served:

```bash
qaudio serve ~/Audio --open
```

| | Safari, folder | Safari, served | Firefox, folder | Firefox, served |
|---|---|---|---|---|
| The page opens and looks right, light and dark | | | | |
| An MP3, an M4A and a FLAC play | | | | |
| The next song begins by itself, also with the window behind another | | | | |
| The live album: no gap from the folder worth mentioning, none at all served | | | | |
| The play key of the keyboard, and the computer's own display of what plays | | | | |
| Quiet songs are turned up (served only) | | | | |
| Close it in the middle of a song, and open it again: the queue is there | | | | |
| Dragging within the queue and in a playlist | | | | |
| Going back and forward does not stop the music | | | | |

- [ ] On a telephone or tablet, if the folder is in a place it can open.
- [ ] Leave it playing for an evening.

## 8. Playlists

- [ ] Make one in the served page; its file is in `Playlists/`.
- [ ] Ask an assistant for one, with the [text in the README](../../../../tools/qaudio/README.md#playlists), and scan.
- [ ] Correct the title of a song in it with another program, move its file, and scan: it is still in the list.

## 9. Old radio

No two collectors name files alike, and qaudio's reading of names was written without having seen real ones. Before importing, **ten to twenty
file names of different shows** are the most useful thing to send. Then a few shows:

```bash
qaudio import ~/Downloads/Radio --to ~/Audio/Radio --purpose spoken --dry-run
```

- [ ] Show, date, number and title are read rightly from names and tags.
- [ ] After the import, the page in `~/Audio` shows both vaults, and a search finds in both.
- [ ] Stop in the middle of an episode, close the page, open it, *Go on*.
- [ ] Speed: 1.25 sounds like a voice, not like a mouse.

## 10. Keeping in step

- [ ] Scan again with nothing changed: a moment, and it says so.
- [ ] Correct an album's tags with another program, delete a song, add one by hand, and scan.
- [ ] Copy the whole vault to a USB stick and open it on another computer.
