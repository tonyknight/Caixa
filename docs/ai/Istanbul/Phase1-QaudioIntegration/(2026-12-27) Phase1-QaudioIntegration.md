---
hierarchy:
- Istanbul
- Phase1-QaudioIntegration
last_reviewed: 2026-12-27
worktree: false
feature_branch: claude/keen-mccarthy-3g8e6b
origin_branch: working
focus: "Music and spoken word in Caixa, through qaudio: bring vaults into the box by their name and type, play them from the box's index and come back, and find every artist, album and song from the box's find box"
---

# Project

## Background

Caixa is a free, open source container for a person's life's work. It holds messages, mail, documents, social posts and
photos. What the person listened to is not in it yet.

**qaudio** (`tools/qaudio/`, project `Istanbul/Phase1QAudio`) is the tool for that, as qfoto is for photos: it files music and
spoken word into vaults, reads and looks up what is known about them, and makes a player that opens from the folder. The
maintainer uses it on their own library.

This is the second of the two projects planned on 2026-12-25: **audio in Caixa**. It follows `Istanbul/Phase1-QfotoIntegration`,
which did the same for photos, wherever nothing speaks against it.

### Decided with the maintainer (2026-12-27)

- **No identities are created from audio.** An artist is not a person of the box.
- **Caixa keeps track of artists, albums and songs.**
- **An import of a vault knows the vault's name and what type of content it has.**
- **A box can have any number of audio vaults.**
- **They live in `Audio/`**, each a folder with the vault's name, with one player on top of all of them.
- **Both can be imported:** a vault made with qaudio, and a plain folder of music or recordings.
- **Project:** `Istanbul/Phase1-QaudioIntegration`.

### What qaudio already offers

- `take_in`, `scan`, `rebuild`, `measure` and `look_up`, called from Python, with progress, cancelling and a result.
- `vaults(folder)`, and `about(vault)` with its name, its type and how much is in it.
- `everyone` and `recordings`: every artist, album and song, with lasting links.
- `imports` and `take_back`: what each import brought, and taking it out again.
- `write_links`: where the way back leads.
- A page above several vaults, with one player for all of them.
- The guide: `tools/qaudio/docs/Using qaudio from another program.md`.

### Plan

Every stage ends with something the maintainer can open and try.

| Stage | What it delivers |
|---|---|
| 1. The way in | Bring in a vault, or a plain folder, from Caixa's import screen; play it from the box's index, and come back. |
| 2. Keeping track | Every artist, album and song in the box's find box; upkeep of each vault in Settings. |
| 3. To the end | Every mode at full size, and the documentation. |

## Goals

- Music and spoken word come into a box from Caixa's own import screen, with a preview first, progress and undo.
- Each vault keeps its name, its type and everything a person did with it: playlists, stars, plays, texts and pictures.
- The player opens from the box's index, from the folder and served, and leads back.
- Whoever looks for an artist, an album or a song in the box finds it.

## Non-goals

- Identities, pages of people, or calendars from audio.
- Editing tags, or anything else about audio, on Caixa's own screens. The player does what it does today.
- Use from other devices or by other people.
- Joining two vaults, or their playlists.

## Target users

The owner of a box, on their own computer, who is not a technical person; and whoever inherits the box and opens it with
nothing installed.

## User stories

- As the owner, I want to bring my music vault into my box as it is, so that my playlists and stars are there.
- As the owner, I want my music and my Old Time Radio to stand apart, each by its own name.
- As the owner, I want to type an artist's name on the box's first page and go to their music.
- As an heir, I want to open the box, play what my parent listened to, and go back, with nothing installed.

## Constraints

- qaudio never imports Caixa, stays under the MIT License, and gets no code from Caixa or Chattr, which are under the GPL.
- Tests use synthetic audio only.
- Long jobs use several workers, and the user never counts cores (`AGENTS.md`).
- Caixa's own server lets a box's page run only scripts it knows; the player's have to be let in.
- Caixa does one job at a time, and looking up hundreds of artists takes most of an hour, as MusicBrainz allows one question a second.

## Success criteria

- The maintainer's own music vault comes into a box whole, plays from its index, and has its playlists, stars and plays.
- A second vault, of spoken word, stands beside it under its own name.
- An artist, an album and a song of it are found from the box's first page.
