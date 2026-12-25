---
hierarchy:
- Istanbul
- Phase1-QfotoIntegration
last_reviewed: 2026-12-25
worktree: false
origin_branch: working
execute_branch: 2026-Istanbul/Phase1-QfotoIntegration
focus: "Photos in Caixa: import them through qfoto into the box, lead from the box to the gallery and back, match the people in them to identities, and give identities their photos and their face"
---

# Project

## Background

Caixa is a free, open source container for a person's life's work. It holds messages, mail, documents
and social posts, and ties them to the people they are about. The person's own photos are not in it yet.

**qfoto** (`tools/qfoto/`, project `Istanbul/Phase1.5/qfoto`) is the tool for photos, as Chattr is for
messages: it files photos by date in a Master Folder, reads all of their metadata, and makes a gallery
that opens from the folder. The maintainer has used it on 54,028 real photos and calls it "at release
level" (2026-12-25).

This is the second of the two projects planned on 2026-12-24: **photos in Caixa**. What the qfoto
briefing says about Caixa's identities, index and import belongs here from now on.

### Decided with the maintainer (2026-12-24 and 2026-12-25)

- **qfoto does the photo work; Caixa calls it**, as it calls Chattr. qfoto stays useful without Caixa.
- **The box is always complete.** Photos come into the box; it never links to photos kept elsewhere.
  They are **copied** and organized by date by default. The user may choose to **move** them instead.
- **Photos have two purposes in Caixa**: to give people and identities more content, and to be a
  first-class photo gallery.
- **A way in and a way back.** The box's `index.html` leads into qfoto, and qfoto leads back.
- **People in photos are matched to identities**, and a matched person's photos appear in a photo section
  on their page.
- **Faces give identities their picture**, in place of the coloured initials.
- **Every photo has one lasting link.** Nothing is copied to show a photo in a second place.
- **Caixa stays on the owner's computer.** Use from other devices or by other people belongs to qfoto.
- **The look is Nord**, as in the rest of the box.
- **Project and branch**: `Istanbul/Phase1-QfotoIntegration`, on `2026-Istanbul/Phase1-QfotoIntegration`.

### What qfoto already offers

- `take_in`, `scan`, `rebuild` and `maps`, called from Python, with progress, cancelling and a result.
- `people` and `photos_of`: everyone in the photos, with counts, faces and lasting links.
- `write_people`: which names are one person, the page to link to, and where the way back leads.
- The guide: `tools/qfoto/docs/Using qfoto from another program.md`.

### Plan (2026-12-24)

Every stage ends with something the maintainer can open and try.

| Stage | What it delivers |
|---|---|
| 1. The way in | Import photos through qfoto from Caixa's import screen; the entry in the index's left bar, the dashboard card, and the way back. |
| 2. People | Names in photos matched to identities or waiting in Names to match; a photo section on identity pages; photos in their calendar. |
| 3. Faces | Face pictures in place of coloured initials, with a way to choose another. |
| 4. Connections | From a day to its photos, messages and posts together, and from a person in qfoto to their identity page. |

## Goals

- Photos come into a box from Caixa's own import screen, with a preview first, progress, and undo.
- The gallery opens from the box's index, from the folder and served, and leads back.
- Whoever is in the photos and in the box is one person, with one page.
- Identities have faces.

## Non-goals

- Accounts, or use from other devices or by other people.
- Editing photos or their metadata in Caixa.
- Recognizing faces. Only faces already marked and named in the photos are used.
- Live Photos as one: qfoto takes in the photo and the video, each by itself.
- Finding the same picture in both messages and the library.

## Target users

The owner of a box, on their own computer, who is not a technical person; and whoever inherits the box and
opens it with nothing installed.

## User stories

- As the owner, I want to add my photos to my box as I add my messages, so that my box holds both.
- As the owner, I want to open a person's page and see the photos they are in.
- As the owner, I want to know people by their face in the box's index.
- As an heir, I want to go from the box's first page to the photos and back, with nothing installed.

## Constraints

- qfoto never imports Caixa, and stays under the MIT License.
- Tests use the synthetic fixture family only.
- Long jobs use several workers, and the user never counts cores (`AGENTS.md`).
- Caixa's own server lets a box's page run only scripts it knows; qfoto's have to be let in.
- An import can be undone, and qfoto's database is outside `.caixa/`, where undo keeps its copies today.
- This branch starts from `2026-Istanbul/Phase1.5-qfoto`, which was not merged into `working` then (both were, on 2026-12-25): the maintainer
  leaves it as it is for now. That one is merged first.

## Success criteria

- The maintainer brings their own photos into a box, opens the gallery from its index and comes back.
- A person who is in the messages and in the photos has one page, with both, and their face on it.

### Decided on 2026-12-25

- The photos' folder in the box is `Photos/`, one library for each box.
- A qfoto library that exists already comes into a box whole, with its albums, thumbnails, faces and maps.
- A name in the photos that matches no identity becomes one by itself.
