---
hierarchy:
- Istanbul
- Phase1-QaudioIntegration
last_reviewed: 2026-12-27
focus: "Music and spoken word in Caixa, through qaudio"
---

# Phase1-QaudioIntegration Requirements

Approved by the maintainer on 2026-12-27.

## Overview

A box gets a folder `Audio/`, with a folder in it for each vault: `Audio/Music/`, `Audio/Old Time Radio/`. Caixa's import screen
brings a vault in whole, knowing its name and its type, or makes one from a plain folder. The box's index leads to the
player, which plays all vaults, and the player leads back. Every artist, album and song is found from the box's find box.
Nobody becomes an identity.

qaudio does the audio work and Caixa calls it, as it calls qfoto.

## Goals

- Import audio from Caixa's window: a preview first, progress, cancelling, and undo.
- Any number of vaults in a box, each with its name and its type.
- A vault that exists comes in with everything a person did in it.
- The box knows its artists, albums and songs.
- All of it works from the folder, with nothing running, and in Caixa's window.

## Non-goals

- Identities, pages of people, calendars or Names to match from audio.
- Editing tags in Caixa.
- Joining vaults, or merging the playlists, stars and plays of two copies of one vault.
- Taking over plays from Apple Music in Caixa's window. `qaudio history` does it, on a vault in a box too.
- Use from other devices, or by other people.

## Architecture

### Decisions

**The box**

- **D1. `Audio/` is a qaudio library** (the maintainer, 2026-12-27): a folder with vaults in it. `Audio/index.html` is one player for all
  of them, and is there from the first vault on, so that a link into it goes on working when a second one comes.
- **D2. A vault has a name and a type** (the maintainer, 2026-12-27). The name is its folder's, as in qaudio. The type is what the vault
  itself says in `.qaudio/purpose.yaml`: **music**, **spoken word**, or one that a person described. Caixa shows both wherever it names a
  vault: in the preview and in Settings (on the dashboard all vaults are one card since 2026-12-28, D16). No two vaults of a box have one name, in capitals or not.
- **D3. Nobody becomes an identity** (the maintainer, 2026-12-27). Artists, hosts and casts are neither made into identities nor matched
  to them, and Names to match does not list them. An artist who has the name of someone in the box stays apart from them.
- **D4. The facts are kept once,** in each vault's own database, as with photos. Caixa keeps track of artists, albums and songs by
  asking the vaults: how many there are, and what each is called and where it is, each time the box's pages are drawn. So a
  vault that was changed elsewhere needs only a scan, nothing can come to disagree, and Caixa's database needs no migration.
- **D5. Caixa uses only what qaudio promises:** `qaudio.commands` and the files described in "Using qaudio from another program". What
  Caixa needs beyond that is added to qaudio as a promise, with a test, and is useful to any program. qaudio never imports Caixa.

**Import**

- **D6. An importer named Audio** beside the others, pointed at a folder. Caixa looks at the folder at once, and the next step depends
  on what it is:

  | The folder is | Caixa asks | Name and type |
  |---|---|---|
  | a qaudio vault | nothing it must have; the name can be changed | both come from the vault |
  | a folder with several vaults in it | nothing | each comes in by its own name and type; to have only one, point at that one |
  | a plain folder of audio | is it music or spoken word, and into which vault: a new one, with what name, or one of that type in the box | from the answers |

- **D7. A vault comes in whole,** whatever else is in the box: its audio, playlists, stars, plays, texts, pictures, corrected names
  and settings. Each file is checked against its original. Nothing is read, measured or looked up again. Copying is the
  default. With move, an original goes only once its copy is checked, or, on the same disk, the folder is renamed. A vault in
  use by another qaudio is refused with the reason.
- **D8. When its name is taken,** Caixa asks for another. When the box has this very vault already (a vault has a lasting mark of its
  own), its new songs are added to the one in the box. The preview says so, and that playlists, stars and plays do not come
  with them.
- **D9. A vault used in place** (a folder that another program keeps, such as Apple Music's) can only be copied, never moved, and keeps
  its own order of folders in the box.
- **D10. The preview says what a person needs to know:** the vault's name and type; how many artists, albums, songs and playlists; the
  first and last year; what is there already; what will be converted; and the room it takes, in GB. When there is not enough
  room, it still says first what was recognized, and that Move on the same disk needs none.
- **D11. A plain folder** goes through qaudio's own import: copied by default or moved, filed by artist and album or by show, then
  heard for its loudness, all in one job.
- **D12. Looking up is a job of its own,** begun after a plain folder came in, if the vault's setting says so. It runs **beside** the other
  jobs, as it waits for the network and hardly uses the computer: the import is done, the music plays, and other
  imports go on meanwhile. It has progress and can be stopped, and goes on from there the next time. After a whole vault nobody is
  asked: it has what it has.
- **D13. Undo.** A vault that was copied in, or made from a plain folder, goes out again. An import that added to a vault takes out what
  it brought, through qaudio. An import that moved cannot be undone and says so before it begins. If something was
  done in the vault since (a playlist, stars, plays), the undo says first that this goes too.
- **D14. Long jobs use Caixa's Workers setting,** every core but one unless changed.

**Pages**

- **D15. The left bar** gets a group **Audio** with an entry for each vault and how many songs or episodes it has. Each leads to that
  vault in the player (`Audio/index.html#vault=Music`).
- **D16. The dashboard** gets one card for all audio, whatever the vaults hold: how much there is of it, how long it plays, how much
  room it takes, and a graph of its years. *Across the years* has it too, as one source with a colour of its own, and
  the number of years at the top counts it. Its dates are those
  that qaudio files by: when a song first came out, when an episode was on the air. (Changed by the maintainer on 2026-12-28; before,
  each vault had a card without a graph, and audio was not in the timeline.)
- **D17. The find box finds artists, albums and songs,** and shows and episodes, from the folder too. Its index is already in pieces by
  letter, of which the page loads only the one that was typed, so a large vault does not make the first page slower. A
  result says which vault it is in and opens the player there.
- **D18. The way back:** the player shows the box's name, and leads to its index. While something plays, it opens in a tab of its own
  so that the music goes on, as qaudio does today.
- **D19. A box with audio and nothing else is a whole box,** as one with only photos is.

**Served by Caixa**

- **D20. Caixa's server serves the player** at the same address as the box, under a policy of its own that lets in qaudio's scripts and
  data from `Audio/` and nothing else. The policy of the box's other pages does not change. The vaults' databases, settings
  and logs are never served.
- **D21. What a person does in the player is kept there too:** stars, plays, playlists, photos and texts of artists, and who is meant.
  qaudio's own code keeps it, through a call it will promise; Caixa passes the request on, with its own checks of who asks.
  When Caixa is read-only, so is the player.
- **D22. Settings** gets a list of the vaults, each with its name, its type, how much is in it, and **Scan**, **Rebuild the database** and
  **Look up artists and albums**, as jobs with progress and cancelling. Reset leaves `Audio/` as it is.

### What qaudio gets for this

Each is a promise of `qaudio.commands`, tested and documented in qaudio, and usable by any program:

- a vault copied or moved whole, with a dry run;
- the page above vaults, also for a folder with only one;
- the player's page and its policy, for a program that serves it, and a call that does what the player asks;
- whether a vault was changed by a person since a given time.

### Data model

Caixa's database gets no new table. Its list of imports says when a vault came in and from where. qaudio's schema does not change.

### Key flows

- **Bring in a vault:** Import ▸ Audio ▸ its folder → name and type, as the vault says → preview → copy and check → the page above the vaults →
  the way back → the box's index.
- **Bring in a plain folder:** Import ▸ Audio ▸ a folder → type and vault → preview → run: take in, hear the loudness → pages → look up, beside.
- **Listen:** index ▸ Audio ▸ Music ▸ an artist ▸ an album ▸ play ▸ back to the box.
- **Find:** the find box ▸ "Night Ferry" ▸ the album, in the player.

## Requirements

- **R1. The first audio import** makes `Audio/`, and the box's `README.md` says what it is.
- **R2. Several vaults,** of the same type or of others, stand side by side, and each is always named by its name and type.
- **R3. A vault arrives with everything:** the same songs, playlists, stars, plays, texts, pictures, corrected names and settings.
- **R4. Import again** adds only what is new. An interrupted or cancelled import goes on where it stopped.
- **R5. Nothing is lost.** An original is removed only when moving was chosen, and only once its copy is checked.
- **R6. Undo** leaves the box as it was, `Audio/` included.
- **R7. No identity, name to match, calendar entry or page of a person** comes from audio.
- **R8. Artists, albums and songs are found** from the box's first page, from the folder and served, and each result opens where it is.
- **R9. Every link works** from the folder and served, both ways.
- **R10. Quick.** With 100,000 songs in five vaults, the box's index opens as quickly as without them, and what audio adds to drawing
  the pages takes seconds.
- **R11. Look and access.** Nord, light and dark, by keyboard alone, with names read aloud.
- **R12. Read-only** shows and plays everything and changes nothing.
- **R13. qaudio alone stays as it is:** all that is added to it works without Caixa, and is documented.
- **R14. Installing Caixa installs qaudio.** FFmpeg is needed only for what has to be converted and for the loudness: the preview says so
  when it is missing.
- **R15. Documentation:** Caixa's README, `Development.md`, qaudio's guide for other programs, a testing guide for the maintainer, the
  completion report.

## Acceptance criteria

- The maintainer's own music vault comes into a box whole, by its name, and opens from the box with its playlists, stars and plays.
- A vault of spoken word stands beside it. Both play in one player, and shuffle never mixes them.
- A plain folder becomes a vault with the name and type that were chosen; a second one is added to it; each is undone, and the box
  is as it was.
- The box's identities are the same before and after.
- An artist, an album and a song are found from the first page and open in the player.
- From the folder with nothing running: index → player → album → song → back, without a broken link.

## Testing requirements

- **For a ticket:** its own tests and those of the files it changes, run once when it is done:
  `PYTHONUNBUFFERED=1 python -m pytest -q <files>`; `pnpm --dir web exec vitest run <files>` when the window or a page changes;
  `python -m mypy --python-version 3.12 caixa` (no new errors); in `tools/qaudio`, `python -m pytest -q -n 4 <files> && python -m mypy`, and
  `node --test tests/browser/<file>` when the player changes.
- **New tests:** `tests/test_audio_*.py` and `web/tests/e2e-audio.test.ts`.
- **Project verify command**, once, at the end:
  `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly && pnpm --dir web test && python -m mypy --python-version 3.12 caixa`, and
  qaudio's page tests. Four older tests about scans and PDFs fail in the development container without this project too.
- **Fixtures:** the sounds and names that qaudio's tests make up, and the synthetic family.

## Commit criteria

Before marking a ticket or subtask done, and before any git commit:

- [ ] Plan-task verification passed (RED, then GREEN)
- [ ] The change meets the matching requirement and acceptance criteria
- [ ] The ticket's tests pass; mypy shows no new errors
- [ ] For a ticket that changes a screen, its screenshots were looked at
- [ ] The built window is rebuilt and committed when `web/src` changed
- [ ] No personal data, real audio, secrets or generated databases staged
- [ ] Committed with `bora dev commit`, one ticket to a commit, by the maintainer

## Tasks Breakdown

**Stage 1. The way in** — at its end: bring a vault or a folder in, play it from the index, come back.

1. **qaudio comes with Caixa:** installed with it and named by `caixa doctor`; `Audio/` in the box, its README, undo and reset (D1, R1, R14).
2. **qaudio brings a vault to another place whole,** and has its page above only one vault too (D1, D7, D9).
3. **Bringing a vault into the box:** the importer, the screen with name and type, the preview, names that are taken, several vaults at
   once (D2, D6 to D10).
4. **A plain folder:** a new vault, or one of the box's; its loudness (D6, D11, D14).
5. **Undo of an audio import** (D13).
6. **The player in Caixa's window:** its policy, what a person does in it, read-only (D20, D21).
7. **The left bar, the dashboard cards and the way back** (D15, D16, D18).

**Stage 2. Keeping track** — at its end: the box knows what is in its vaults.

8. **Artists, albums and songs in the find box** (D4, D17).
9. **A box with only audio** (D19).
10. **The vaults in Settings:** scan and rebuild (D22).
11. **Looking up, beside the other jobs** (D12, D22).

**Stage 3. To the end**

12. **Every mode, end to end,** with 100,000 songs in five vaults (R9 to R12).
13. **Documentation, testing guide and completion report** (R15).

## Risks and assumptions

- **A job beside the others.** Caixa runs one job at a time, and what may not happen meanwhile (reset, undo, another import into the same
  vault) relies on that. Ticket 11 settles what waits for what. If it turns out to be large, looking up starts as an ordinary
  job that waits for its turn.
- **The size of the find index** with 100,000 songs is measured in ticket 8. If it is too large, songs stay in the player's own search,
  and the find box offers to look there.
- **Room.** Copying a vault of 60 GB needs 60 GB. Moving on the same disk needs none.
- **Two copies of one vault** come to differ once both are used. Caixa does not bring them together again (D8).

## Open questions

None.
