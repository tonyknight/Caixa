# Testing audio in a box with a real vault

For the maintainer: what to try by hand, in this order. Everything here has been tested on made-up sounds, in Chromium, on Linux. What
that cannot show is a real vault of 700 artists, a Mac's disk, Safari and Firefox. Nothing in steps 1 to 5 changes or removes your vault.

Write down what is wrong or odd as you see it: a picture of the screen, and for an import its log. Logs name your files, so do not put
them into a public issue.

## 1. A box to try it in

Use a new box first, not your real one. In your checkout of Caixa, on the branch `working`:

```bash
git pull && ./tools/install.sh && source .venv/bin/activate
```

```bash
caixa box create ~/Desktop/"Audio test" --name "Audio test"
```

```bash
caixa serve --box ~/Desktop/"Audio test"
```

## 2. The preview

*Import ▸ Audio*, and choose the folder of your vault.

- [ ] Caixa says at once that it is a vault, by its right name and type, and asks nothing it need not.
- [ ] The numbers of artists, albums, songs and playlists are those that the player shows.
- [ ] The room it takes is right. If there is not enough, it still says first what it recognized.

## 3. The import

- [ ] The computer is busy, and Caixa says how far it is.
- [ ] Stop it half-way, and start the same import again: it goes on from there, and nothing is twice.
- [ ] Your own vault still opens and plays from where it was.

## 4. Listening

- [ ] *Audio* in the left bar names the vault. The card *Audio* on the dashboard says what is in it and draws its years, and *Across the
      years* has them too.
- [ ] In the player: playlists, stars, plays, artist photos and covers, corrected names. All came along.
- [ ] The find box finds an artist, an album and a song that you know, and each result opens the right one.
- [ ] *‹ Audio test* at the top of the player leads back, and while a song plays the music goes on.
- [ ] Give a star, make a playlist, close the browser, open it again: both are there. Your own vault does not have them.
- [ ] Stop `caixa serve` and open `index.html` in the box's folder with a double click, in Safari and in Firefox. All of the above, but
      for keeping stars and playlists, works.

## 5. A second vault, and undo

- [ ] Import a folder of a few albums that is no vault. Caixa asks for the type and the vault; make a new one.
- [ ] It plays as soon as the import is done. Its artists are looked up meanwhile, and *Jobs* says how far that is.
- [ ] Import something else while that runs. Stop the looking up, then begin it again in *Settings ▸ Audio*: it goes on from there.
- [ ] Undo that import under *Jobs*. The vault is gone and the first one is as it was.

## 6. Your real box

When all of this is right. If your vault and the box are on the same disk, *Move it into the box* takes no room and no time, **but cannot be
undone**. With a backup of the vault, move; without one, copy.

- [ ] Drawing the pages of the box takes no longer than before that you would notice.
- [ ] Nobody from the audio is among the identities or in Names to match.
