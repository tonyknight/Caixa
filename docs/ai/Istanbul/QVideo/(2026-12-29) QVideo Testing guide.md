# Testing qvideo with real videos

For the maintainer: what to try by hand, in this order. Everything here has been tested on made-up videos, in Chromium, on Linux. What that
cannot show is real names, real cameras, the real sources, Safari and Firefox. Nothing in steps 1 to 6 changes or removes an original.

Write down what is wrong or odd as you see it: a picture of the screen, and for an import its log (`.qvideo/logs/`, a table with a line for each
file). Logs name your files, so do not put them into a public issue.

How Caixa takes videos in has a part of its own, at the end.

## 1. Install

As the [README](../../../../tools/qvideo/README.md#install) says, in a checkout of qvideo:

```bash
./tools/install.sh && source .venv/bin/activate
```

## 2. What your browsers play

This makes one short film of each kind, and a page that tries them all. It takes a few seconds.

```bash
python tests/kinds_page.py ~/Desktop/kinds
```

Open `~/Desktop/kinds/index.html` in Safari and in Firefox. Lines on a yellow ground are those where the browser does something else than qvideo expects.

- [ ] Safari: a picture of the whole page.
- [ ] Firefox: the same.

The folder can be deleted afterwards.

## 3. A few music videos

Choose ten or twenty whose names differ: with brackets, with a dash, with a guest, with `[Live]`, one that is a number, one without a year.

```bash
qvideo
```

- [ ] The questions are clear, and *Only show what would happen* says what you expect.
- [ ] Each lies in the folder of its artist, under its own name. Little is in `Unsorted`.
- [ ] On the page, artist, title and year are right. **Every name that was read wrongly is useful to me,** with what it should be.
- [ ] `index.html` opens with a double click, and a click plays.
- [ ] Go back while one plays: it goes on small in the corner.

## 4. All of them

They need as much room again as they have, unless you use the folder where it lies.

```bash
qvideo import ~/Movies/"Music Videos" --to ~/Video/"Music Videos" --dry-run
```

```bash
qvideo import ~/Movies/"Music Videos" --to ~/Video/"Music Videos"
```

- [ ] It says how far it is. While it makes stills, the computer is busy with every core but one.
- [ ] Stop it with Ctrl-C, and start the same again: it goes on, and nothing is twice.
- [ ] The numbers at the end are right. What failed or was left has a reason that makes sense.
- [ ] The stills are good ones: not black, not a title card. Which are not?
- [ ] The strip follows the pointer over a still.
- [ ] A quiet one after a loud one: about the same.

## 5. The artists, with the real sources

This has never run against the real MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons. It begins by itself after the import. Ctrl-C stops it, and this goes on:

```bash
qvideo lookup ~/Video/"Music Videos"
```

- [ ] Twenty artists at random: the text and the picture are of the right one. **One wrong is worth more than ten missing:** please tell me the name.
- [ ] Those that wait for you make sense, and the right one is among them:

```bash
qvideo lookup ~/Video/"Music Videos" --check
```

- [ ] The reasons are right:

```bash
qvideo lookup ~/Video/"Music Videos" --missing
```

## 6. Home videos

Begin with one year, or one folder.

```bash
qvideo import ~/Movies/Home --to ~/Video/"Home Videos" --purpose home --dry-run
```

```bash
qvideo import ~/Movies/Home --to ~/Video/"Home Videos" --purpose home
```

- [ ] Day and time are right: of those whose name says it, of those from a phone, and of old tapes. A tape must not have the day on which it was copied.
- [ ] A tag that is asked about is one, and is asked about once. What is no tag, such as a number or a remark, is not asked about.
- [ ] A person's page shows all of their videos, and who else is in them.
- [ ] Upright videos stand upright.
- [ ] The clips of Live Photos were left, and nothing else was.
- [ ] Correct a name: add ` [Name of somebody]` to a file with the Finder, and scan. The video is with that person, and has kept its stars.

```bash
qvideo scan ~/Video
```

- [ ] The page in `~/Video` shows both vaults, and a search finds in both.

## 7. Safari and Firefox

Each once from the folder (a double click on `index.html`; in Firefox, *File > Open File*) and once served:

```bash
qvideo serve ~/Video --open
```

| | Safari, folder | Safari, served | Firefox, folder | Firefox, served |
|---|---|---|---|---|
| The page opens and looks right, light and dark | | | | |
| An MP4 plays, and one from a phone (H.265) | | | | |
| The next one begins by itself | | | | |
| Going back makes it small, and it does not stop | | | | |
| Full screen, and out of it again | | | | |
| The small pictures along the line of the player | | | | |
| The play key of the keyboard, and the computer's own display of what plays | | | | |
| Volume, speed | | | | |
| Dragging a video onto a playlist, and within one | | | | |
| Tab and the arrow keys go through a page (Safari: turn on *Press Tab to highlight each item*, in its settings under *Advanced*) | | | | |

- [ ] An old `.avi` or `.mpg`: the page says that it cannot play it. Served, the button opens it in the computer's own player.
- [ ] One with a sound that the browser does not know, such as AC-3: it plays, and the page says so.
- [ ] On a telephone or tablet, if the folder is in a place it can open.

## 8. Playlists, stars, and going on

- [ ] Make a playlist in the served page; its file is in `Playlists/`.
- [ ] Ask an assistant for one, with the [text in the README](../../../../tools/qvideo/README.md#playlists), and scan.
- [ ] Give a video in it another name, move its file, and scan: it is still in the list.
- [ ] Stop in the middle of one that is longer than ten minutes, close the page, open it, *Go on*.

## 9. Keeping in step

- [ ] Scan again with nothing changed: a moment, and it says so.
- [ ] Delete one, add one by hand, and scan.
- [ ] Copy a whole vault to a USB stick and open it on another computer.
