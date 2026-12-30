# Collectors

A **collector** turns one kind of export (a WhatsApp chat, an iMessage database, a Gmail download…)
into Caixa's archival form: pages you can read in any web browser, the photos and recordings they
refer to, and a database that keeps it all findable. This document explains how to use each collector,
where everything ends up, how the input is transformed (attachments especially), and how to tell that an
import worked.

It assumes Caixa is installed (see [Installation](../../README.md#installation)).

- [The short version](#the-short-version)
- [Before you start](#before-you-start)
- [The six collectors](#the-six-collectors): [WhatsApp](#whatsapp) · [iMessage](#imessage) ·
  [Messenger and Instagram](#messenger-and-instagram) · [Mail](#mail) · [Google Voice](#google-voice) ·
  [iPhone voicemail](#iphone-voicemail)
- [PDF documents](#pdf-documents)
- [Facebook and Instagram posts](#facebook-and-instagram-posts)
- [Photos and videos](#photos-and-videos)
- [Music and spoken word](#music-and-spoken-word)
- [Music videos and home videos](#music-videos-and-home-videos)
- [Notes from Obsidian](#notes-from-obsidian)
- [Naming the people](#naming-the-people)
- [Where the data is stored](#where-the-data-is-stored)
- [How the input is transformed](#how-the-input-is-transformed)
- [Attachments in detail](#attachments-in-detail)
- [How to measure success](#how-to-measure-success)
- [Trying the collectors with the synthetic data](#trying-the-collectors-with-the-synthetic-data)
- [Known limitations](#known-limitations)

## The short version

```bash
caixa box create ~/Our\ Box --name "Our box" --owner "Your Name"      # once
caixa collectors whatsapp                                             # how to export, and the options
caixa import whatsapp ~/Downloads/chat.zip --box ~/Our\ Box --preview # a dry run: counts, dates, people
caixa import whatsapp ~/Downloads/chat.zip --box ~/Our\ Box           # the real import
caixa people unresolved --box ~/Our\ Box                              # who is still only a number
```

Every step is also available in the browser (`caixa serve`): the **Import** section is a wizard that
does the same things in the same order. A browser import and a command-line import of the same export
give the same database rows, the same files and byte-identical pages.

Three things hold for every collector:

- **Your exports are never changed.** Caixa reads them and writes only inside the box. (Zips are
  unpacked into the box's own working folder first, safely: a zip containing a path that would escape
  that folder is refused.)
- **Running an import again is safe.** Every item has a stable identity, so a second run of the same
  export adds nothing and changes nothing. Import a newer export of the same chat and only what is new
  arrives.
- **Nothing leaves your computer unless you say so.** Reading an export uses no network at all.
  Speech-to-text runs on your own computer. Translation is off by default; turned on, it talks only to
  the address you give, and an address on the internet (a paid service) needs a second, explicit yes
  because the text being translated is sent there. See [Translation](#translation).

## Before you start

**Make a box.** A box is a folder; Caixa creates it and the folders inside it.

```bash
caixa box create ~/Our\ Box --name "Our box" --owner "Your Name"
```

`--owner` matters: it says who "me" is, so your own messages are shown as sent by you. Set `CAIXA_BOX`
to the box's path (or run commands from inside the box) and you can leave out `--box`.

**Get the export.** Each collector below says how. Keep the export where it is; Caixa copies what it
needs.

**Point Caixa at it.** The source can be the `.zip` you downloaded, the folder you unzipped it into, or
(where it makes sense) the single file. Alternatively, drop the export into the box's `Inbox/` folder
and choose it from the list in the browser.

**Preview first.** `--preview` (or the wizard's preview step) reads the export in a scratch area and
reports what an import would bring in, without touching the box or the source:

```
$ caixa import whatsapp chat.zip --box ~/Our\ Box --preview
7 items in 1 conversation, 2024-03-01 to 2024-03-02
People: Ana Costa
Not yet named: Ana Costa
```

**Options.** Every collector has options; list them with `caixa collectors <id>`. Give one with
`--option name=value` (repeat for several). Two are common to all:

| Option | Meaning |
| --- | --- |
| `contacts` | Path to a vCard (`.vcf`) export of your address book. Used to put names to phone numbers and email addresses, so far fewer people are left unnamed. |
| `owner` | Who "me" is. Empty means the owner of the box, which is almost always what you want. |

## The six collectors

The id in brackets is what you give to `caixa import` and `caixa collectors`.

### WhatsApp

*(`whatsapp`; takes a file, a folder or a .zip)*

**Export.** In WhatsApp, open a chat, tap the contact or group name, then **Export chat**, and choose
**Attach Media** to keep photos and voice notes. Save the `.zip` it makes. Each chat is exported on its
own: repeat for each chat you want.

**Import.**

```bash
caixa import whatsapp ~/Downloads/WhatsApp\ Chat\ with\ Ana.zip --box ~/Our\ Box
caixa import whatsapp ~/Downloads/all-my-chats/ --box ~/Our\ Box    # a folder of chat zips
```

Put the chats' `.zip` files in one folder and choose the folder: every chat is imported in one go.
The folder can also hold chats already unzipped, each in its own folder; every `_chat.txt` (and every
`WhatsApp Chat….txt`) is found. A zip of that folder works too. Only the zips at the top of the folder
are opened: a zip deeper down is a file someone sent in a chat. A zip that can't be read stops the
import and is named, so nothing is left out unseen. (The same holds for every source that takes a
folder: a Google Takeout in several parts, for example.)

**What you get.** One page for each person (`People/Ana Costa/Ana Costa.html`), a group's page under
`Groups/<group name>/`, and the chat's photos, videos and voice
notes in the person's `WhatsApp` folder ([details](#attachments-in-detail)).

**Good to know.** A WhatsApp export carries no time zone and sometimes an ambiguous date format (is
`03/04` the third of April or the fourth of March?). Caixa decides from the whole file and notes it when it
had to guess ("reading them month-first"); the times are kept exactly as exported and marked as having
an assumed zone.

### iMessage

*(`imessage`; takes the `chat.db` database file, or a folder containing it)*

**Export.** There is nothing to export: iMessage lives in `~/Library/Messages/chat.db` on your Mac. macOS
lets a program read it only after you give that program **Full Disk Access** (System Settings, Privacy &
Security). Caixa opens the database read-only and never changes it. You can also copy `chat.db` (and the
`Attachments` folder next to it) somewhere and import the copy.

**What is read.** Text (including messages macOS stores only in its rich-text form), tapbacks, read and
delivered times, **replies** (each shows what it answers, with a link), **edited messages** (the page
shows the final text and keeps the earlier versions with their times under "Edited"), **unsent messages**
(a line saying who unsent it, instead of an empty bubble), and the **events of a conversation** as plain
sentences: someone added or removed, the conversation named, the group photo changed, someone left,
location sharing started or stopped, an audio message kept, Emergency SOS events. An event Caixa does not
recognise is still shown, with Messages' own code for it.

Messages that are not text are read too: a **link preview** keeps its address, title, site and summary; an
**Apple Pay** transfer, a **Check In**, a poll or a message from an app (a game move, a reservation) shows
the app's name and its caption; a message **sent with an effect** says which. Messages recently **deleted**
in the Messages app (kept there for 30 days) are imported in their conversation and marked, and the
**category** Messages itself gave a message (junk, promotion, transaction) is shown.

**One person, one conversation.** Messages keeps a separate entry for each address a person uses (their
phone number for iMessage, the same number for SMS, their email), and can split one conversation into
several. Caixa joins addresses that are the same person (the same address on two services, addresses
Messages itself ties together, addresses on one Contacts card) and imports a split conversation as one.
Naming one of a person's addresses names the others. The schema is read as it is: Caixa looks at which
columns your macOS version has and uses those (`chattr-cli doctor chat.db` lists what it found).

**Messages without a conversation.** Messages keeps some messages that belong to no conversation any
more: their conversation was deleted, but the messages were not. Each goes back to the person it was
with, into their conversation if they still have one, or a conversation of its own with them if not.
A message you sent often records no recipient there; Messages does keep, for each message, the one
it came after, so such a reply goes into the conversation of the message it answered (and a run of
replies follows along). Only those with nothing to follow are kept together under **Sent, recipient
not recorded**, listed with the group conversations. Events of a group that no longer exists (someone joined or
left) are left out. Earlier versions put all of these into one conversation called "(no chat)"; import
the same `chat.db` again and it is replaced.

**Texts Google Voice forwarded to your phone.** Google Voice can forward the texts people send you to
your phone as ordinary SMS, and Messages keeps them: the other person's side only (your replies went
through Google Voice), often with no conversation left in Messages. Once both iMessage and Google
Voice are imported, a message in Messages that Google Voice also has (the same number, the same
words, within ten minutes) is taken out, and the Google Voice record, with both sides, stays. The
import says how many it found.

**Import.**

```bash
caixa import imessage ~/Library/Messages/chat.db --box ~/Our\ Box --preview
caixa import imessage ~/Library/Messages/chat.db --box ~/Our\ Box \
    --option contacts=$HOME/contacts.vcf --option region=PT
```

**Options.**

| Option | Default | Meaning |
| --- | --- | --- |
| `region` | `US` | Two-letter country code, used to read local phone numbers. |
| `spam_mode` | `aggressive` | `aggressive`, `conservative` or `disabled`: how much machine-sent noise (RCS, unknown senders, system notices) to **tag**. Nothing is ever thrown away. |
| `workers` | `4` | How many parts of the database are read at once. |
| `limit` | `0` | Read only this many messages (0 reads everything). Useful for a first try on a huge library. |
| `mac_contacts` | `true` | Name people from the Contacts app on this Mac (read-only). Needs Full Disk Access for the app you start Caixa from, the same as Messages. A `contacts` file is used as well and wins on a clash. |
| `attachment_root` | *(empty)* | Where macOS keeps attachments. Empty uses the `Attachments` folder next to `chat.db` when there is one. |

**What you get.** Messages with their tapback reactions, one page per year per person (or group). iMessage has no names of its own, only phone numbers and email addresses, so give `contacts` or
name people afterwards ([Naming the people](#naming-the-people)).

**Good to know.** Message text that macOS stores only in its binary form (`attributedBody`) is decoded.
**The files attached to iMessages are recorded but not yet copied into the box**; see
[Known limitations](#known-limitations).

For a closer look at a database before importing, Chattr has its own tools: `chattr-cli chats <chat.db>`
lists the conversations, and `chattr-cli doctor <chat.db>` checks the database and the spam filter.

### Messenger and Instagram

*(`messenger`; takes a file, a folder or a .zip. One collector handles both services.)*

**Export.** In Meta's Accounts Center choose **Your information and permissions**, then **Download your
information**. Pick Messenger and/or Instagram messages, set the format to **JSON**, and download. A
single download can hold both services.

**Import.**

```bash
caixa import messenger ~/Downloads/facebook-export.zip --box ~/Our\ Box
caixa import messenger .../inbox/joaocosta_1234567890/message_1.json --box ~/Our\ Box   # one conversation
```

Pointed at a zip or a folder, Caixa finds every conversation (`message_1.json` in each thread folder) and
imports Messenger and Instagram threads together; a thread is called Instagram when its path says so.
Pointed at one `message_1.json` it reads that whole conversation, including `message_2.json` and the
following files of a long thread.

**What is read from a Facebook download, exactly.**

| Part of the download | Used? | What for |
| --- | --- | --- |
| `…/messages/inbox/<thread>/message_1.json` (and `message_2.json`, …) | yes | your conversations |
| `…/messages/archived_threads/…`, `…/messages/e2ee_cutover/…` | yes | conversations you archived; conversations from after Messenger's end-to-end encryption |
| `…/messages/message_requests/…` | no, unless asked | people who wrote to you and were never answered |
| `…/messages/filtered_threads/…` | no, unless asked | what Facebook set aside as spam |
| `connections/friends/your_friends.json`, `removed_friends.json` | yes | who to keep, and their names (nothing is imported from them) |
| `personal_information/profile_information/profile_information.json` | yes | your own Facebook name, to know your messages (nothing is imported from it) |
| Anything else (posts, comments, photos and albums, Marketplace listings, pages, events, …) | no | |

From each conversation: its participants, its title, and each message's sender, time, text, photos,
videos, voice notes, files, GIFs and stickers, shared links, reactions (with who reacted), calls (with
their length), whether it was unsent, and "added to the group" / "left the group" notices.

**Only friends.** A Messenger history is full of people the owner never knew: Marketplace buyers and
sellers, pages, strangers. Caixa keeps only the Messenger conversations in which someone is on your
**Facebook friends list or removed-friends list**, both read from the same export
(`connections/friends/your_friends.json` and `removed_friends.json`; older exports keep them in
`friends_and_followers/` or `friends/`). A group conversation is kept when at least one friend is in it.
Those friends are also **named**, by the name Facebook gives them, so they do not appear under "Not yet
named".

- The import says how many conversations were left out, and the job's log (Jobs → the job → Log) lists
  who they were with, so you can check nothing you wanted was dropped.
- To get the lists, include **Friends** (under Connections) when you download your information. If they
  came in a separate download, point **Facebook friends list** at that download's `connections/friends`
  folder.
- If no list is found, everything is kept and the import says so.
- A conversation with an account that was deleted or deactivated (Facebook shows it as "Facebook user")
  is kept: it may have been a friend. Each such person is listed separately under "Not yet named" as
  `Facebook user (<conversation>)`, so you can link each to who they were.
- Untick **Only conversations with Facebook friends** (`--option only_friends=false`) to keep everything.
- Instagram conversations are not affected: Instagram has follows, not friends.
- A conversation imported before this was in place stays in the box; reset the box and import again
  to drop them.

**Groups** follow the rules for every group conversation (see [Group conversations](#group-conversations)):
kept only if you wrote in them, and only the members who wrote are brought in. Your Facebook messages
are recognised by your name in the box and by the name in the download's own profile, so it works when
your Facebook name differs; that name is also taken to be you, not someone else.

Every import says how many conversations it left out and why, and the job's log lists them.

**Options.** `service` (`auto`, `messenger` or `instagram`) overrides the guess; leave it on `auto`.
`only_friends` (on), `include_requests` (off) and `friends_list` (empty: found beside the messages) are
described above.

**What you get.** Pages per person and year, reactions, shared links, and the photos of the thread in the
person's `Messenger` or `Instagram` folder.

**Good to know.** Meta writes every text twice-encoded (an accented letter arrives as two odd
characters) and lists messages newest first. Caixa repairs the encoding and reads the thread oldest
first, so names and text come out right.

### Mail

*(`mail`; takes an `.mbox` file, a `.zip` holding mboxes, a folder of them, or Apple Mail's
`<name>.mbox` folders)*

**Export.** For Gmail, go to Google Takeout (takeout.google.com), choose only **Mail**, and download.
Apple Mail, Thunderbird and most other mail programs can export `.mbox` files too.

**Mail is never imported whole.** A real mailbox is mostly newsletters, notices, lists and strangers,
so mail comes in in steps, each one your decision. In the browser, the **Mail** card of Import opens
**Clean mail** in a window of its own; every step is also a command.

1. **Read.** The mbox is read into the box's mail index (`.caixa/mail/index.sqlite`): where each mail
   is, its headers, its thread, a few words of its text. Nothing is imported. You name the **account**
   the mail comes from (for example `Gmail` or `Work`); it is asked once per mbox. Reading uses the
   **Workers** setting (Settings; up to 12 processes) and can be cancelled.

   ```bash
   caixa mail read ~/Downloads/takeout-20250101.zip --account Gmail --box ~/Our\ Box
   ```

2. **Clean** (recommended the first time). The junk is shown by sender in groups: **Lists and
   newsletters**, **Notices and no-reply**, **Unsubscribe links**, **Spam and Trash**, each sender
   with their number of mails and the space they take. **Receipts and orders** are always kept and
   shown as such, and so is mail from the people in your box, mail you sent, mail from anyone you
   wrote to, and every thread you wrote in. **Keep** a sender to rescue their mail (remembered).
   Writing the cleaned mbox puts a new file beside the source,
   `(YYYY-MM-DD) <name> [Cleaned].mbox`, with everything but the junk; the source is not changed.

   ```bash
   caixa mail clean "~/Takeout/Mail/All mail Including Spam and Trash.mbox" --box ~/Our\ Box
   caixa mail keep news@school.example.org --box ~/Our\ Box
   caixa mail clean "~/Takeout/Mail/All mail Including Spam and Trash.mbox" --write --box ~/Our\ Box
   ```

3. **Sort.** **Sort mail** lists the senders as **Known** (people already in your box: chosen to
   begin with when their address is known; a match by name only waits for you to confirm it),
   **To sort** (everyone else, the people you wrote to first), **To import**, **Ignored** and
   **Imported**. Choose or ignore senders as you sort people on the index page (select, Shift-select,
   drag onto a category, Delete ignores), or type a name under an address to join it to someone in
   the box. People you wrote to who never answered are listed too, so your letters to them can come
   in. Confirm your own addresses for the account when Sort mail asks.

   ```bash
   caixa mail senders "(2026-11-20) All mail Including Spam and Trash [Cleaned].mbox" --box ~/Our\ Box
   caixa mail choose beatriz@example.net --box ~/Our\ Box
   caixa mail ignore deals@shop.example.com --box ~/Our\ Box
   ```

4. **Import.** Only the chosen senders' conversations come in: every thread they wrote in, whole,
   and every thread in which you wrote to them, even unanswered; from a mailing list's thread only
   the mails of the people in your box and yours. A mail is known by its Message-ID, so importing
   again (or the same mail from a second account) never duplicates it. An import can be undone like
   any other.

   ```bash
   caixa mail import "(2026-11-20) All mail Including Spam and Trash [Cleaned].mbox" --box ~/Our\ Box
   ```

5. **Reduce.** After an import, **Write the reduced mbox** puts
   `(YYYY-MM-DD) <name> [Reduced].mbox` beside the mbox you sorted, with every mail not yet in the
   box (ignored senders' included), so you can sort what is left another time. Reading it again shows
   whom you imported and whom you ignored.

   ```bash
   caixa mail reduce "(2026-11-20) All mail Including Spam and Trash [Cleaned].mbox" --box ~/Our\ Box
   ```

**The original export is never changed or deleted**: it stays the full record of every mail. A
Cleaned or Reduced mbox is checked mail by mail against its source before it is given its name.
What you decide (senders kept, chosen and ignored, your addresses for each account) is kept in
`.caixa/owner.json` and outlives a reset.

**What you get.**

- **A page per conversation**, filed with its person: `People/<Person>/Mail/<Account>/(YYYY-MM-DD)
  <subject>.html` (` (2)` when two share a day and subject). The person is the one who wrote most of
  it, or, for your own unanswered mail, the one you wrote to. Each mail is a card in date order: its
  subject on the card's top edge, who sent it and to whom (names and addresses), the date and time
  with its offset, the mail as it was sent (its own HTML, made safe: it runs nothing and loads nothing
  from the internet; pictures sent inside it are shown), its files beneath it, and a closed **All
  headers** fold.
- **Its files** in `People/<Person>/Mail/<Account>/Attachments/`, named `(YYYY-MM-DD) <its own
  name>`: the same file once, a different file of the same name that day numbered. One-pixel
  tracking pictures are left out, and a small picture a sender repeats in every mail (a logo in a
  signature) is kept once.
- **An entry on the person's page** for each conversation, at its first mail, for everyone in the box
  who is in it: the `@<Account>` pill, who began it, the subject, a short summary (or its first words),
  how many mails and files, and **Read the conversation**, which shows the conversation over the
  page (Escape, the cross or a click beside it closes it; **Open in its own window** opens it in a
  tab). It works from Caixa and from the folder on disk. Someone you know only by mail gets a page too.
- **The index's Mail view** lists conversations under each account, newest first, and the dashboard
  counts them by account.
- **The master database** records each mail's date, sender, recipients, subject, account and text,
  and each conversation's page, person and summary.

**In both windows** each list has a **Select all** box in its header (or Ctrl/Cmd-A): every sender in
the list is selected, then click the few that should stay out. From the moment you click **Import**
(or **Write the cleaned mbox**) a meter beside the button shows what is happening, first "Counting
what this brings…", then each step with how far it has got, and the button stays off until the job
ends. Sort mail's Import dialog has **Translate** and **Summarize** switches for this import, starting
as Settings say (greyed out when that work is not set up yet); when an import writes no summaries it
says why (off in Settings, off for this import, not set up, or the model could not be reached).

**Summaries.** In Settings → **Summaries**, turn on **Summarize mail conversations**. Who writes
them is **Automatic** to begin with, as for translation (Apple Intelligence when this Mac has it,
otherwise the endpoint); you can also choose one of the two: **Apple Intelligence (on this Mac)** (as for translation: nothing leaves the Mac, several
at once as Workers says; long conversations are summarized from their first and last mails, as its
model reads less at a time; a conversation its safety filter declines keeps its first words, and the
import says how many), or an OpenAI-compatible endpoint and model (left empty, translation's are used): a model on this computer
(Ollama, LM Studio) keeps the mail on it; a service on the internet needs **Allow a service on the
internet for summaries** (translation's yes is enough when summaries use its endpoint). **Test
summaries** sends a short made-up conversation, never your mail. Each mail import then asks for a
summary of 30 to 50 words of every conversation it brought in, in the conversation's own language,
without quoted earlier mail or signatures; the entry says **Summary written by** and the model's name.
If the endpoint is off or fails, the import still finishes and the entries show each conversation's
first words; **Summarize mail now** (or turning summaries on later) adds them, picking up where a
stopped run left off and redoing only conversations that gained mails.

**How mail bodies could look.** `caixa mail sample <mbox> --out <folder>` draws a few conversations
three ways (plain text, tidied HTML, and the mail's own HTML made safe) as pages you can open side by
side; none of them runs a script or loads anything from the internet. The box uses the third.

#### Your first own mbox: a checklist

1. Make a box (or use yours) and set **Workers** in Settings if the computer should stay free.
2. **Read** a small mbox first (a few hundred mails): name its account; note how long it took.
3. **Clean** it. Look through each group, and at **Receipts and orders (kept)**: is anything in a
   junk group that matters (a friend writing through a newsletter tool, a receipt that was not
   recognised)? **Keep** those senders, and note them.
4. Write the cleaned mbox; check that it is beside the source and that the source is unchanged.
5. **Sort** the cleaned mbox: are the people you know under Known? Is anyone known only by name
   right? Confirm your addresses. Choose a few strangers you want, ignore a few you do not.
6. **Import**; open the people's pages, their mail entries and a few conversations (does every mail
   read as it was sent? are the files there, and the logos kept once?); then **Write the reduced
   mbox** and read it again: imported senders under Imported, ignored ones under Ignored.
7. With **Summaries** on (a model on this computer), read a few summaries against their
   conversations: right language, 30 to 50 words, nothing made up?
8. Report: what was in a wrong group, what was missing, how long each step took, the size of the mbox
   and of the Cleaned copy, and anything that read badly. `caixa doctor` makes a report with no names
   or mail in it.

### Google Voice

*(`googlevoice`; takes a folder or a .zip)*

**Export.** In Google Takeout choose only **Voice** and download. The calls, texts and voicemail are in
`Takeout/Voice/Calls`.

**Import.**

```bash
caixa import googlevoice ~/Downloads/takeout-voice.zip --box ~/Our\ Box
caixa import googlevoice ~/Takeout/Voice/Calls --box ~/Our\ Box
```

**What is in the export.** Three kinds of file, all in one folder, named for who, what and when:

| File | Example | What Caixa does with it |
| --- | --- | --- |
| `.html` | `Adam Zell - Text - 2013-02-26T02_20_23Z.html` | The texts of one day with one person (or one group), one line per message with its time and sender. Also one page per call (`Placed`, `Received`, `Missed`) and per voicemail. Each message, call and voicemail becomes an item. |
| `.mp3` | `Mary Afraimi - Voicemail - 2021-01-06T18_05_49Z.mp3` | The recording of a voicemail. It is attached to its voicemail and filed as `.m4a`, like iPhone voicemail. Google's own transcript, when the page has one, is kept as the text. |
| `.jpg` (and video) | `Stella Ellis - Text - 2019-09-15T23_14_04Z-27-1.jpg` | A picture sent by text. It is attached to the message that carried it, shown in the thread, and filed like any other picture (JPEG, dated, named for its message). |

**How the days become conversations.** Google writes a page per day; Caixa joins them into one timeline
per person, with their calls and voicemail in the same place.

- **"Me"** is the owner of the box: those messages are shown as sent.
- A day on which only you wrote names nobody inside the page. Caixa takes the person from the file
  name and matches them to the number that name has on other days.
- A group's page lists its members; the group is one conversation whoever wrote that day.
- "MMS Received" and "MMS Sent" are Google's placeholders for a message that was only a picture; they
  are dropped when the picture is there.
- A voicemail `.mp3` whose page is missing is still imported, from its file name alone.

**What you get.** Calls (placed, received, missed), texts with their pictures, and voicemail as items on
the person's pages; recordings and pictures go into the person's `Google Voice` folder.

**Voicemail as text.** Google's own transcript, when the page has one, is shown as the voicemail's text.
To use your own speech model instead, save it in Settings (Speech-to-text model): **Transcribe on this
computer** is then ticked to begin with in the import's options, exactly as for iPhone voicemail. Untick
it to skip transcription for one import (`--option transcribe=false`). Every voicemail
recording is then put through the model, with the same progress and timing lines. Your model's text
replaces Google's on the page; Google's is kept in the data and stays the text for any recording the
model fails on or hears nothing in. Import the same export again with the box ticked to add transcripts
to voicemail that is already in the box.

**Many unnamed numbers.** A long Google Voice history is full of numbers that are not in your contacts
(deliveries, spam, one-off calls), and the preview lists them. They are imported under the number; name
the ones that matter afterwards, or set up Contacts in Settings first so the known ones arrive named.

### iPhone voicemail

*(`voicemail`; takes a folder or a .zip)*

**Export.** Voicemail comes in either of two forms. Point Caixa at a folder or a `.zip` of either:

- **Audio files named for the time and the caller**, as most export tools write them:
  `(2018-12-21) 15 02 31 - Diana Belenky.amr`. That is the date, the time, then a dash and the caller (a
  name or a phone number; the caller can be missing). The time can be written `15 02 31`, `15.02.31`,
  `15-02-31` or `15:02:31`, and the seconds can be left out. The audio can be `.amr`, `.m4a`, `.mp3`,
  `.wav`, `.aac`, `.caf`, `.qta`, `.3gp`, `.ogg`, `.opus` or `.flac`, and may sit in folders inside the zip.
  Files whose names do not start that way are not imported (a zip made on a Mac also holds `__MACOSX`
  and `._…` copies; those are ignored).
- **A device backup**: copy it out of a Finder or iTunes backup. The folder holds `voicemail.db` and the
  numbered `.amr` audio files (in a backup they are under `Library/Voicemail`). If a folder has both, the
  database is used.

The time in a file name has no time zone, so Caixa keeps it exactly as written and marks it as assumed;
the database form records an exact instant. The caller from a file name is a name or number to link to a
person in the People step, like a WhatsApp name.

**Import.**

```bash
caixa import voicemail ~/iphone-backup/Voicemail --box ~/Our\ Box
caixa import voicemail ~/iphone-backup/Voicemail --box ~/Our\ Box \
    --option transcribe=true --option model=$HOME/models/ggml-small.bin --option language=pt
```

**Options.**

| Option | Default | Meaning |
| --- | --- | --- |
| `transcribe` | on when a speech model is saved in Settings, else off | Turn each voicemail into text with a speech model on this computer. |
| `model` | *(empty)* | Path to a local speech model (a whisper.cpp model file, or a faster-whisper model folder). Caixa never downloads one. Empty uses **Speech-to-text model** in Settings. |
| `language` | *(empty)* | A language code such as `en` or `pt`. Empty uses **Speech language** in Settings, and if that is empty too, the model detects it. |

In the browser, the wizard's options step starts the model and language from Settings and has a **Browse
this computer** button for the model file. **Transcribe on this computer** starts ticked once a speech
model is saved in Settings, and unticked until then; untick it (or `transcribe=false`) to skip
transcription for one import.

**How long it takes.** Speech-to-text is the slow part of a voicemail import, so it has a stage of its
own, *Turning speech into text*, with a bar, "3 of 40", the time left, and for each recording how long it
took against how long it is: `12.amr: 4.1 s for 31 s of audio (7.6x real time); average 4.3 s each`. The
same lines are in the job's log (Jobs → the job → Log) and in the terminal you started `caixa serve`
from, so two models can be compared by running the same small export with each. With whisper.cpp all the
recordings of an import go to one run of the program, so the model is loaded once (the first recording's
time includes that) and not once per recording; a recording the run could not finish is tried again on
its own. A smaller model (`small`, `base`) is still usually several times faster than a large one.

**What you get.** Each voicemail as an item (who, when, how long), its audio in the caller's `Voicemail`
folder, and with transcription on, its text beside the player on the page. iPhone voicemail is recorded in
AMR, which most browsers cannot play, so Caixa files it as `.m4a`, which every browser plays (this needs
`ffmpeg`; without it the import says so and files the `.amr` as it is).

**Good to know.** Transcription needs `ffmpeg` and a model (see [Installation](../../README.md#installation)). It
runs with the network blocked for the process, so a speech engine that tried to fetch something would
fail rather than quietly phone home.

## PDF documents

The `pdf` collector brings in statements, bills, letters, contracts, scans and any other PDF.

```bash
caixa import pdf ~/Downloads/Statements --box ~/Our\ Box --preview   # what would come in
caixa import pdf ~/Downloads/Statements --box ~/Our\ Box             # a file, a folder or a zip
```

It takes a single PDF, a folder of them (with every folder inside it), or a zip. In the browser it
is the **PDF documents** card of the import wizard. Your files are never changed: Caixa works on
copies.

**What happens to each file:**

1. **Known already?** The file is hashed. A file the box already has is left out, and a copy
   found at another path is only noted.
2. **Inspected, page by page.** Pages with good text, pages that are pictures (scans), pages with
   an old text layer, and pages whose text is broken (fonts that map to nonsense) are told apart.
   A PDF locked with a password is kept as it is and waits for you.
3. **Scans made searchable.** With OCRmyPDF and Tesseract installed, pages that are pictures get
   an invisible text layer, on your computer; only the pages that need it are touched, and images
   are not recompressed. A page whose own text is broken is not changed: it is read by OCR from a
   render, and that text is kept for search.
4. **Checked.** The new copy is opened by two independent PDF readers. It must have the same pages,
   sizes and rotation as the original, and look the same, page by page. A copy that fails is not
   used: the original's exact copy is filed instead, marked so OCR can be tried again
   (`caixa documents reprocess --failed`), and the failed copy is kept in `.caixa/work/documents/`.
5. **Filed** as `Documents/PDF/<year>/<author>/(date) Title - Author.pdf`, named by the convention
   in [`Archival names.md`](../Archival%20names.md). The date is the one the document is about (a
   statement's last day, a bill's issue date), and as precise as it is known: `(2024-03-12)`,
   `(2024-03)` or `(2024)`. A document whose author or date cannot be worked out waits in
   `Documents/PDF/Unrecognized/` under its own name.

**Read by a model.** If the box has a model on your computer (Settings, Summaries: Apple
Intelligence, or an endpoint such as LM Studio), each document is read after the import. The model
says:

- what the document is (type and category), its title, who issued it, and its date;
- the other dates in it, and the people named;
- the facts its type has (a statement's account and balances, a bill's amount due);
- a short summary and a few tags.

Every fact must quote the page it comes from, and Caixa checks that the quote is there. Then
Caixa, not the model, weighs those answers against what the file name and the PDF's properties
say, and the date found in the text. Only when everything needed is there, checked, and
uncontradicted is the document renamed and moved; anything else waits for you, with the reason.
Documents are never sent to a service on the internet, even when the summaries allow one. Without
a model, documents are filed by what their file names and properties say, and can be read later:

```bash
caixa documents enrich --box ~/Our\ Box          # those not read yet (or name them, or --all)
```

**The pages.**

- `Documents/PDF/PDF.html` shows every document as a **row**, newest first: its date, its title
  (which shows the PDF over the page, at the page asked for), the identity it is by with a dot in
  the colour of that identity's category, its tags, and "Needs a look" when something waits for
  you. A calendar of the dates, **category buttons** (All, Family, Friends, Business,
  Acquaintances, Unassigned, Unrecognized), a window of years, **Tags** and a filter box narrow the
  rows. There are no author tiles and no page for an author or a year: the files stay filed under
  their year and author on disk, but nothing is drawn there.
- A document takes the **category of its identity** (an author's name matched to Apple, which is in
  Business, is a Business document; one matched to a family member is Family). A name nobody has
  matched is **Unrecognized**, like a number nobody named; an identity with no category yet is
  **Unassigned**. Each button counts the documents its click shows, following the other filters.
- The page carries its first 60 rows; the rest are data beside it (`Documents/PDF/.data/`), and only
  the rows near the screen are drawn, so thousands of documents are as light as the index's lists.
- These pages work from disk too. Served by `caixa serve`, they add search, Ask, and correction.

**Corrections, tags and authors.**

- On a row, served by Caixa and not read-only, **Correct** (it shows when the pointer is over the
  row) opens a form for the author, title, date and type, with what is already known offered, and
  where it came from. A document with no author yet is in Unrecognized: give it an **Author** and a
  **Date** and **Apply** files it.
- What you set is marked as verified, and reading again never overrides it.
- In the window the pages are redrawn together with **Update the pages**; from the command line
  at once. When an update does not work, the bar says why, and the changes, which are saved, wait for
  the next one.

```bash
caixa documents review --box ~/Our\ Box                       # what waits, and why
caixa documents update ID --author "Águas do Vale" --date 2024-03 --box ~/Our\ Box
caixa documents tags ID --add "water" --remove "bills" --box ~/Our\ Box
caixa documents tags --starter --add "pension" --box ~/Our\ Box   # the tags offered to the model
caixa documents authors --box ~/Our\ Box                       # list, rename ID NAME, merge FROM TO
```

**Search and Ask.**

- `caixa documents search` (and the search box of the served view) finds the pages that hold every
  word, scanned pages included, with accents aside, "quoted phrases" and `prefix*`. Filters narrow
  it by type, author, dates and tag.
- With an embedding model named in Settings, Documents, passages are also found by meaning (a
  "power invoice" finds the electricity bill). `caixa documents embed` prepares the documents
  already in the box; new ones are done as they arrive.
- `caixa documents ask` (and the **Ask** box) answers a question from a few passages Caixa found,
  citing each by document and page. An answer citing anything it was not given is refused. An
  answer is always marked as a model's: check it against the pages it cites.

**People.** A document's author is a **name found for an identity**, handled like a name from any
other source (see *Naming the people* and *Names to match* below): nothing is made for it. If the
name is the name of an identity (or one of its names), or you match it in Names to match, the
document is that identity's and takes its category; until then the name waits. That includes the
owner: a document whose author is the owner's identity is listed on their page and counted in their tile
(a document that only names them is not, as they are named in everything). The people the model found
written in a document are **not** linked to it unless the setting *Link a document to the people it names*
is on (`documents.mentions`; off by default, because a name found in a document, such as an addressee or a
signatory, is often not who it is about); what you tag a document with, if a tag names an identity, still
links it. With **Update the pages**, the identities' pages list their documents with **Open**.

**Names the first import made by itself.** An early version made an identity of every author it
found, with no category. They are told in Names to match ("… identities were made automatically …")
and `caixa identities cleanup` sends them back to be matched, with their documents (it says how
many and asks first; `--dry-run` only says how many). Nothing you sorted or named is touched.

**Settings, Documents.**

- whether documents are read by a model (on);
- whether scans are made searchable (on);
- Tesseract's languages (`eng`; for example `eng+por`, each installed);
- the embedding model (empty: search by words only);
- whether session logs keep the model's quotes and replies (off; see below).

`caixa doctor` reports whether OCRmyPDF, Tesseract with its languages, and Ghostscript are found.

**Reading a session log.** Each PDF import, and each `enrich`, `embed` and `reprocess` job, writes a
session log: what was decided about each document, and why.

- It is `.caixa/logs/sessions/(started) (kind) (job N).log`, for example
  `2026-11-25 09-54-14 PDF import (job 1).log`. Beside it, a `.jsonl` file holds the same events,
  one JSON object per line, for tools.
- The report of the job names it (`Session log: …`), and so does the import page in the browser.
- `caixa documents log` prints the latest; `--job N` that job's; `--json` the JSON lines.
- It opens with what decides the outcome: Caixa's version, the Python and packages, Tesseract and
  its languages, and the settings.
- Then a line per step, per document: `examine` (the kinds of pages), `ocr`, `validate`, `file`
  (where it went, and what the file name and properties said), `read` and `propose` (what the
  model was sent, how long it took, what it proposed), `decide` (moved, or why it waits), `embed`.
- A file filed in `Unrecognized` says why: `no_date`, `no_author`, `no_title`, or the dates
  disagree. Most file names give no author, so without a model reading the pages, most documents
  wait there.
- It ends with a summary: how many documents ended which way, and why; the time each stage took;
  every error.
- A file that cannot be examined is logged, and the import goes on with the others. If reading by
  a model or embedding stops on an error, the documents stay filed, the import finishes with a
  note, and `caixa documents enrich` (or `embed`) carries on later.

```text
09:54:16 examine  [3/18] 2024-06-15 Insurance Renewal - Seguradora Horizonte.pdf · pages: 1 · classes: ocr_layer 1 · needs ocr: 0 · locked: no · seconds: 0.0
09:54:16 file     [8/18] Document1.pdf → Documents/PDF/Unrecognized/Document1.pdf · filename: none · properties: created 2024-12-01 · why: no_date, no_author, no_title

--- summary: done, after 2.1 s ---
outcomes: Unrecognized 13 (no_author 12, no_date 9, no_title 4, probable_duplicate 1, locked 1) · filed 2 · unreadable 2 · already in the box 1
```

**Privacy.**

- No page text, summary, passage, question or answer goes into a log; a test checks it.
- A session log keeps the values Caixa decided on (dates, authors, titles, types) and the names of
  the facts found, not their values. The model's quotes and its replies (without their summaries)
  are kept only when Settings, Documents, **Keep the model's quotes and replies in session logs**
  is on: they are words from your pages.
- A session log that cannot be written (a full disk) stops; the job goes on, and its job log says
  why.
- Session logs and the working copies in `.caixa/work/documents/` are readable by you alone.
- What a model wrote is always told apart from what you set.

**Trying an import first.** `caixa documents prepare` is a dry run of the PDF import. It runs the
import's own steps on a folder (inspection and OCR, what the model reads, the second look, author
knowledge, organized names, filing) with Apple Intelligence and with the endpoint's model (the
one named in Settings, even when Apple Intelligence is chosen for ordinary reading). Then it shows
where each file would go. Nothing is imported or copied, and your files are not changed.

```bash
caixa documents prepare ~/PDFs --box ~/Our\ Box
```

It writes `(2026-11-28) PDF Import Preview.json`, dated the day it runs, at the root of the box,
beside `index.html`. A second run that day replaces it.

- **The trees:** the file holds both models' trees side by side, `apple` and `local`, as the
  import would build them. Folders are nested, and each file says where it came from, and why
  it waits when it does.
- **The report section:** where the two trees agree, where they file a document differently, and
  where only one of them could file it, with the time each model took.
- **Preprocessing:** the pages read by OCR, the cover sheets left out for the model, and the facts
  found only on the second look.

The command prints the same report. A file the box already has is shown where it is, "already in
the box". A model that can't run here (no Mac, no endpoint) is "not run". Only the preview is
written into the box, plus, with `--organized`, what your names teach (below).

**The Maintenance tab: two jobs.** The window's **Maintenance** tab (after Import) has two sections, each a guided
path. Starting a job never leaves the tab: its progress (what it is on, "37 of 201", Cancel, Details in Jobs) shows
under the button, and the section reads again when the job ends. Nothing runs by itself.

- **Name leftover PDFs** is for a folder outside Caixa: what an import left behind. Four steps on one page: **1.
  Folder** and **Look for names** (`caixa library look FOLDER`: it scans the folder, reads each leftover's name, the dates
  and names written inside it and the PDF's own properties, asks the model on this computer if one is set, and proposes
  a name; nothing is renamed); **2. What was found**, in three groups with counts, *Can be named* (a date and an author;
  the ones Caixa is sure of, 90% and over, are ticked), *Partly named* (finish the name as `(date) Subject (Author)`,
  then tick it; a name the import would not take cannot be ticked) and *Nothing found*, each row with an editable name,
  how sure Caixa is, *Why* (each quote with its page and where it came from) and *Open* (the PDF over the page); the list shows the surest first, and the *Sure* and *File* headers sort it (`caixa library proposals --sort`); the proposed-name column is as wide as you drag it (its edge, or the arrow keys; a double-click fits the longest name) and the name box grows with it;
  **3. Rename and import N** (`caixa library handoff`), behind a confirmation that says each original is deleted once
  it is filed, that this cannot be undone, and that tags a model made are removed while the tags in your file names
  stay; and **4. What is left**, with the naming convention and *Look again* for after you name some by hand. After an import in a box that has people pages, step 4 offers **Update the pages** (the index and the PDF page link to the people the import found, who have no page until it is drawn). **Start over** (`caixa library forget`) releases the pass: its proposals, your ticks and typed names are forgotten, nothing in your folder or the box is touched, and the next look starts fresh. Hold **Shift** and click a second tick box to tick (or untick) the whole run between them. The
  groups, the review, the rename and the hand-off are described below.
- **Improve PDFs already in Caixa** adds text, a summary, or a search index to documents that are already in the box,
  for the identities you choose, and never changes a document's name, date, author, tags or folder. A header says how
  many PDFs have searchable text, a summary, and can be found by meaning. Three tasks, each saying what you get, what
  changes and what never changes: **Make scans searchable** (OCR: the stored PDF gains an invisible text layer, checked
  against the original, undoable from Jobs), **Write summaries** and **Find by meaning** (a search index made on this
  computer by the embedding model in Settings). Each shows **who needs it, by identity** (`caixa documents maintenance
  --groups text|summary|embed`): documents, pages and the time for the **Workers** setting (every run uses all of
  them; the time is the measured speed divided by the workers, and 6 seconds a page, 25 a document or 2 for an embedding
  before anything was measured). Tick identities (search, select all), see the total, and run: **Read the scans**
  (`documents reprocess`, `--max-minutes` through *Stop after*) or **Build the search index** (`documents embed`); the
  table recounts when the run ends.
- **Summaries are a trial first** (`caixa documents summary-try`, `summary-trials`, `summary-keep`). Choose identities
  and a model, **Apple Intelligence** or the **local model** in Settings, and **Try on up to 100 documents**: the model
  writes the summaries with every worker, and nothing is saved to your documents. The trial shows each summary and
  whether the model's own date and author agree with the name (only what its quotes found on the page count). Untick
  any, **Keep the ticked summaries** adds only the summary (and which model wrote it) without asking the model again,
  or **Try again with** the other model on the same documents and compare the two trials side by side. Trials are
  kept in a private file of the box's working folder.
- A document's summary shows in the overlay ("Summary by <model>") and as the title's tooltip.
- A read-only box shows the numbers and the review and nothing to start.
- The reading that can rename and refile documents the import did not name (`caixa documents enrich`) is not in the tab;
  with `--advisory` it adds a summary and the model's own date and author to organized documents, nothing else.

**The library workbench: what is left after an organized import.** A folder of PDFs outside the box is *scanned*
(`caixa library scan FOLDER`, a job; `caixa library status [FOLDER] [--status ready|leftover] [--reason …]` says what
it found; read-only boxes can look). Only the **names** decide: a PDF whose name starts with a date in brackets,
`(YYYY)`, `(YYYY-MM)` or `(YYYY-MM-DD)`, and has an author in brackets after it is `ready` for the organized import; any other is a
`leftover` with the reason (no date at the start, an impossible date, no author). The files are not
opened and not hashed; links, hidden and system files, zips and the box itself are left alone, and a folder inside
the box is refused. A rescan looks only at what changed (size or time), at new files and at vanished ones (a renamed
file is one of each). What it knows is kept in a sidecar, `.caixa/work/library/library.sqlite` (the folder 0700, the file
0600: names, sizes and times, never page text).

**Reading a leftover's name kindly.** To propose a name for a PDF the strict import left behind, `caixa.library.names`
reads what people really write, and says where each part came from; it is never used by the strict import. Dates:
`2024-03-12` (also with `_` or `.`), `20240312`, `13.03.2024` or `03-25-2024` (the day or the month settled when one
number is over 12), `March 12, 2024`, `12 March 2024`, `12 de março de 2024`, `2024-03`, `March 2024` and a lone year;
`03-12-2024` can be either, so the year stands, both days are listed and nothing is guessed. An author in brackets is
read whether or not an identity has that name (an identity's name or alias, accents aside, gives the identity's own name
and is preferred); an identity named anywhere in the name counts; after a dash is the weakest reading. `[Tags]` are read
from any position, `[(Name)]` is `Name`, and a month, a number or a copy number in brackets is not an author. A second pass reads a month glued to a word or a year (`DetailedBillSep2022`, `Oct-2022`; the words it was glued to become two), a year glued to the next word (`April 22, 2026BillSummary`), all-digit dates with the year last (`04182024`), and a time stamp (`2025_07_02_22_25_01`), which is a date that says only when the file was made, so it is used when nothing better is there and is never "confident". A date like `12072025` could be December 7th or July 12th: the reader learns which the folder writes from the names that cannot be read the other way (an 18 is a day), at least three of them and nine in ten agreeing, or takes **Settings, How dates in file names are written** (automatic, month first, day first), and leaves a year when nothing says. A bracket cut through a word (`(AB_2024_10)99-CONS`) and one that holds a year (`(Lisbon 2006)`) are not authors, an author written twice in different case is one, and a part after a dash that is an identifier is not an author. A name that gives only a month, written or as `YYYY-MM`, is proposed as the **first day of that month**: `DetailedBillSep2022 (Tmobile) [Statement].pdf` becomes `(2022-09-01) Detailed Bill (Tmobile) [Statement]`, and the evidence says the name gives only a month and the 1st stands for the day. A day written on the pages does not replace it. The proposal counts as a full day for how sure it is (with an identity of the box it is confident and ticked).

**Proposing names for the leftovers (`caixa library analyze`).** After `caixa library scan FOLDER`, `caixa library analyze [FOLDER]` proposes a name, `(date) Subject (Author) [Tag]`, for each leftover that has none (`--redo` for those only proposed, never what a person decided; `--max-minutes` and `--max-documents` box the run, and the rest wait for the next). Each file is read by a worker (as many as the Workers setting): its name kindly, the dates written on its pages (a scan is read by OCR into the sidecar's working folder, and that copy is removed at once) and, when a model on this computer is set in Settings, what it says, used only where its quote is found on the page it cites (`--no-model`, `--no-ocr` leave either out; a model on the internet is never asked). The date is the name's; a month, or a day that could be either way, stands as its year unless exactly one full day is written on the pages within it. The author is the name's (an identity of the box preferred), else the model's verified one. Tags come from the name alone. What no source gave is listed as missing, and the name is composed from what is known. Confidence is Caixa's rule (0 when the date or the author is missing; else 0.5, +0.2 for a full day, +0.2 for an identity of the box, +0.1 when a second source agrees with the date), never a model's score. `caixa library proposals [--min-confidence N] [--state S]` lists them with the evidence. Nothing is renamed or changed; the sidecar keeps names, short quotes with their page and numbers, never page text, and no log holds any.

**Reviewing and renaming in place (Name leftover PDFs; `caixa library accept|decide|edit|rename|undo|renames`).** The section looks at a folder, proposes names and lists each proposal with the current name, a name box holding the proposal, how sure Caixa is, what is missing and, under *Evidence*, each quote with its page and where it came from. **Accept**, **Save edit** (after typing a name) and **Skip** record your decision; **Accept all confident** accepts the proposals that have a date and an author and are at least 90% sure; **Open** shows the PDF over the page, served only while the sidecar lists it under the scanned folder (`/library/<number>`, same-site, anything else is 404). **Rename accepted** is a job: each accepted or edited file is renamed in its own folder, never over another file (a name that is taken gets ` (2)`, ` (3)`…, and a file that appears at the new name meanwhile is never replaced), and only while it is still the file that was read: not a link, still under the scanned folder, with the size, time and SHA-256 recorded when it was analysed (otherwise it is refused with the reason). The old and new names are kept, so **Undo last rename** (or `caixa library undo [N]`) puts the name back while the file still has the new name and that hash and nothing is at the old name. Nothing is ever deleted. A box open read-only shows the review but offers nothing that changes anything.

**Handing the ready ones to the import (`caixa library import`, the card's *Import the ready ones*).** When the names are right, the files whose names are a strict `(YYYY)`, `(YYYY-MM)` or `(YYYY-MM-DD)` plus `(Author)` are the ready ones. *Import the ready ones* is the organized import above (D30a) for the scanned folder: the tags a model made (and tags nothing uses) are removed first and the tags in your file names stay, each file is filed by its name with no OCR and no model, and each original is **deleted** from the folder once it is filed and checked, so it asks first (the command takes `--yes`; the service call needs `confirm: true`), and the import cannot be undone. When it ends the folder is scanned again, and the job and the card say what is left: the files not named yet. The loop, start to finish, on a copy of your library: `caixa library scan FOLDER`, `caixa library analyze`, `caixa library accept` (or review in the tab), `caixa library rename`, `caixa library import`, and again with what is left. Every `library` method has a command, and nothing logs or stores page text.

**Organized PDFs only (the wizard's checkbox).** If your PDFs are named with a date, an author and tags,
tick **My PDFs are organized: (YYYY), (YYYY-MM) or (YYYY-MM-DD) first, then (Author), with [Tags]** in the import wizard
(on the command line: `--option organized_only=true`). Then:

- **Only files that qualify are imported**: the name starts with a date in brackets, `(YYYY)`,
  `(YYYY-MM)` or `(YYYY-MM-DD)` (a real month or day), and has an author in brackets after it; a `(YYYY-MM)` document
  keeps its date at month precision. An impossible date, no author, or no date at the start: the file is skipped, left where it is, and told with the reason.
- **What the name says is the whole truth.** The date is the document's date; the author, the name found for an
  identity (it links at once to an identity of exactly that name or alias, as always, and otherwise waits in
  Names to match); the `[Tags]` are its only tags. Before the import every tag a model made, and every tag
  nothing uses (the starter set too), is removed.
- **No OCR and no model.** The documents are not read by a model now or by a later import; the text of the
  pages that have text is still indexed for search.
- **Each file is deleted from its folder once it is filed**: the copy in the box is recorded, then checked
  byte for byte, then the original goes. A file the box already holds (the same bytes) is deleted too. A file
  inside a `.zip` is imported and the zip left whole. So work on a copy of your library.
- **Such an import cannot be undone** (the box then holds the only copy). **Settings, Remove the PDFs** (or
  `caixa documents clear`) takes every PDF out of the box, its page, its records, every tag and the identities
  nobody touched that were made for their authors, and leaves messages, mail, the people you sorted or named,
  and the originals; it also forgets the undo snapshots.

**PDFs you have already named well, read by a model too.** (Used by the dry run below; the wizard no longer
shows it.) If your files are named like
`(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf`, tick **My PDFs are named (date)
Subject (Author) [Tag]** in the import wizard, or give the option on the command line:

```bash
caixa import pdf ~/PDFs --box ~/Our\ Box --option organized=true
```

To see first what would happen, without importing, add `--organized` to the dry run:

```bash
caixa documents prepare ~/PDFs --box ~/Our\ Box --organized
```

- **The pattern:** `(date) Subject (Author) [Tag] [Tag].pdf`.
  - The date may be a day, a month (`2024-03`) or a year (`2024`).
  - The author and the tags may be left out, and there may be several tags.
  - The author is the **last** brackets before the tags: `Lease (signed copy) (Rui Pereira)` is a
    lease by Rui Pereira. A month name or a number there is not an author.
- **Your name is kept:** the copy keeps your file name and goes under its year and author. Your
  subject, author and tags are never changed.
- **Only the date can change**, in two cases:
  - it cannot be, such as `2024-02-30`;
  - the page clearly contradicts it: the model's date, its words found on the page, is not your
    date (or a finer form of it), and your date appears nowhere on the page.

  A date the page shows among its other dates, or a month where the page gives a day, stands.
  Only the date part of the name changes.
- **A name without an author** goes in the folder of the author the model finds (its words on the
  page, and not a name you rejected), still under your name; otherwise it waits in
  `Unrecognized/`.
- **Names that don't fit the pattern** are imported as any other PDF.
- **The model still reads each one.** It adds the type, the category, a summary and tags of its
  own beside yours, but never changes the name, the subject, the author or your tags. Reading a
  document again keeps its name.
- **Correcting one** in the authoring tool (its date, subject or author) rewrites that part of
  your name, in your pattern, not Caixa's `(date) Title - Author`.
- **What Caixa learns:** the authors and tags in your names are added to the box's
  `.caixa/author-knowledge.json`, as accepted authors (a name you had rejected becomes accepted)
  and a list of tags, by the import and by the dry run with `--organized`.
- **The dry run's report** has an *organized names* section: how many names were kept, had their
  date replaced (from and to), or wait and why, and the authors and tags learned.

Every command of `caixa documents`: `list`, `show`, `search`, `ask`, `review`, `update`, `tags`,
`authors`, `enrich`, `embed`, `reprocess`, `log` and `prepare`. Each says more with `--help`.

## Facebook and Instagram posts

The `facebook` and `instagram` collectors bring in what you posted yourself: your photo and video
posts, your albums, and on Instagram your stories and archived posts, with their captions, dates,
places and the people tagged in them. They are a separate import from **Messenger and Instagram**
(your direct messages), but read the same export: with **Import messages** on (the default) one
import does both, and one undo takes both away.

**How to export.** In Meta's Accounts Center choose *Your information and permissions*, then
*Download your information*. Choose the account, all of your information (or at least your posts,
photos and videos, and your friends or followers), the format **JSON**, and the highest media
quality. Meta emails a link when it is ready; download every part. Point Caixa at the `.zip`, its
unzipped folder, a folder inside it, or the folder holding all the parts of an export Meta split.

```bash
caixa import facebook ~/Downloads/facebook-yourname-2026-12-01.zip
caixa import instagram ~/Downloads/instagram-yourname-2026-12-01.zip -o import_messages=false
```

**What is kept, and what is left out.** Only your own original content:

| Kept | Left out (counted in the preview) |
| --- | --- |
| Posts with at least one picture or video, check-ins and shared memories that carry one, cross-posts (marked "also on Instagram") | Status updates (text alone) and link-shares |
| Albums and every picture in them, uncategorized photos, profile and cover photos, videos | Reshares of someone else's post, and posts on other people's profiles and pages |
| Instagram stories and archived posts | Comments, likes and reactions, and upload IP addresses |
| Friends and removed friends; Instagram followers and following | |

**Where the files go.** Each picture is filed **once**, named for the date of the post that showed it
(in your computer's time zone), with that date (`DateTimeOriginal`, `OffsetTimeOriginal`) and the
place (GPS) written inside it, so any photo program shows it right:

    Social/Facebook/Photos/<Album>/(2016-07-04) 21-30-00.jpg     albums named as Facebook shows them
    Social/Facebook/Photos/Timeline/…                              pictures no album holds
    Social/Facebook/Videos/(2021-12-24) 22-00-00.mp4
    Social/Instagram/Photos/{Posts,Stories,Archived,Profile pictures}/…
    Social/Instagram/Videos/…

HEIC, PNG and WebP pictures are filed as JPEG (as Chattr has always filed pictures); JPEG, GIF and
AVIF are kept as they are. A picture a post and an album both show is one file. Two albums with one
name are told apart by their year (`Summer (2017)`, `Summer (2019)`). Small thumbnails for the pages
are kept in the hidden `.data/social/` folder. Without **exiftool**, pictures Caixa does not make a
JPEG of are filed without the date and place inside; the import says how many, and importing again
once it is installed writes them.

**Importing again.** A newer export of the same account adds only what is new and updates a caption
you edited since; nothing is filed twice. The preview says how many posts are new.

**People.** Friends, followers and the people tagged in posts are found names. A name is matched to
an identity by itself only when it is the same name as one of the box's identities (or, for an
Instagram username, the same username): nothing is guessed. The others wait in the platform's
**Friends** or **Followers** page, not in Names to match. With Caixa running you can type the name
of one of the box's identities under a waiting tile to match it, or drag the tile onto a category in
the left bar to make it an identity there. A name never becomes an identity by itself. An identity
tagged in posts has them on its page, under the platform's source.

**The pages.** The left bar's **Social** section has each platform, with its entries beneath:

| Page | What it shows |
| --- | --- |
| `Social/Facebook/Facebook.html` (the platform's entry) | The platform's dashboard: totals, posts across the years, the albums with their covers, the people tagged most, how many friends are matched |
| Posts | A heat map of posts by month and the years, then every post newest first: date, place, caption, pictures (they open full size), videos, album and people tagged |
| Photos, and each album beneath it | Every picture as a grid, or one album's; the lightbox goes from picture to picture within the album |
| Videos | Each video, playable in the page |
| Friends (Facebook), Followers (Instagram) | Each person as a tile: their identity, or waiting to be matched |

The box's Dashboard has a card for each platform, and the find box finds posts by their captions
and albums by their names. Everything works opened from the folder; matching and dragging only with
Caixa running (and not read-only).

## Photos and videos

The `photos` collector brings in a folder of photos and videos, as a phone or a camera fills it. The photos live in the box's folder
`Photos/`, filed by the date they were taken, with a gallery that opens from the folder with nothing
running. **The videos go to the [home videos](#music-videos-and-home-videos),** in `Video/`; the preview and the summary name both, and one
undo takes both out. The short clip of a Live Photo is no video: it stays with its photo. The work is [qfoto](../../tools/qfoto/)'s, an open tool of its own that comes with Caixa; what it
reads and how it files is in [its own documentation](../../tools/qfoto/README.md).

Photos need **exiftool** (`brew install exiftool`, `apt install libimage-exiftool-perl`). Without it the
import says so before anything begins.

**A folder of photos.** Any folder: a camera's card, a folder you keep, or an export of a photo program
(export the originals *with their metadata*, or with XMP sidecars: that is where names, faces, captions and
tags are). Every folder inside it is looked through.

```bash
caixa import photos ~/Pictures/Holidays --preview   # what would come in; nothing is written
caixa import photos ~/Pictures/Holidays
caixa import photos ~/Pictures/Holidays -o videos_into="Home Videos"   # which of the home videos, when the box has several
```

| | |
| --- | --- |
| Copied | Each photo and video is copied and its copy checked byte for byte. Your folder is not touched. |
| Moved, when you ask | *Move the photos into the box* (`-o move=true`) deletes each original once its copy is checked. The box then has the only copy, so **such an import cannot be undone**. HEIC, RAW and TIFF originals always stay. |
| HEIC, RAW and TIFF | come in as JPEG, which everything opens |
| Without a date | `Photos/Undated/`, under their own names |
| There already | A photo that is in the box is not brought in twice, whatever its file is called |

**A library you already made with qfoto.** Choose its folder. It is brought in **whole**: albums, smart
albums, faces and maps with it, each file checked. That is for a box without photos. When the box has some
already, the library's photos come in like those of any folder, and its albums do not: the preview says so.
**So bring in the library first, and folders after it.** If the box's disk has too little room for a copy, the preview says how much it
needs and how much is free. *Move the photos into the box* needs none when both are on the same disk, as the folder itself
moves; the box then has the only copy. Its videos then go on to the home videos, and an album that has some gets a playlist of its name there.

**Videos that are among the photos from before.** A box that is older than its place for videos has them in `Photos/`. In Settings, under
*Photos*, **Move the videos to Video** says first what would happen: how many and how much, which albums have some, and how many clips of
Live Photos stay. Then each video moves to the home videos, checked by its fingerprint, with its date, people, keywords, caption and place; each album
keeps its photos, and its videos become a playlist of its name. On one disk this needs no room. It can be stopped at any
moment and goes on from there; at every moment each video is in one of the two places. **It cannot be undone.** From then on new videos go to `Video/` by themselves.

**The gallery.** *Photos* in the left bar, or `Photos/index.html`. From the folder you can browse, search, look at
the map and open any photo. With `caixa serve` you can also make and change albums and smart albums. *&lsaquo; Your box*
at its top leads back.

**Who is in them.** The people tagged in your photos become identities of the box:

- A name the box knows is that identity's, with one page for messages, documents and photos.
- A new name is an identity by itself. Its category comes from its nested tag: `People|Family|Ana Silva` is
  *Family*. You can sort it anywhere else.
- A name that is *close* to one you have is asked about in **Names to match**, with a link to the photos.
- Renaming, merging and removing work as for anyone, and the gallery follows with the next *Update the pages*.
  **What is written in the photos is never changed.**

**On an identity's page** are the latest photos of them, and one entry for each day with photos, which leads to
that day in the gallery.

**Faces.** Where a photo has a face marked with someone's name, and a nested tag that ends in it, the largest
such face stands for them in place of their initials. On their page, with Caixa running, **Choose another face**
shows all of them; *Initials instead* is there too. Caixa does not recognize faces: it uses the ones already marked.

**Looking after them**, in Settings, under *Photos*. None of these changes or deletes a photo:

| Job | When |
| --- | --- |
| **Scan the photos** | after you changed, added or removed photos in another program, or by hand in `Photos/` |
| **Rebuild the photo database** | when something is wrong with it. Every photo is read again; albums, and faces you chose, stay |
| **Update the maps** | to download the street maps again. It needs the internet |

The maps are of the places your photos were taken, and are downloaded at the end of an import. For that, and
only that, the map server is asked for the tiles around those places. Nothing else leaves the computer.

**Undo and reset.** Undoing an import of photos takes out what it brought and puts the library back as it was,
albums included. Files you put into `Photos/` yourself stay. *Starting a box again* leaves `Photos/` alone, with who is in
the photos; to take it out, move the folder out of the box yourself.

## Music and spoken word

The `audio` collector brings in music, and spoken word such as radio shows and audio books. They live in the box's folder
`Audio/`, in **vaults**: a folder for each, with a name and a type. The work is [qaudio](../../tools/qaudio/)'s, an open
tool of its own that comes with Caixa; what it reads and how it files is in [its own documentation](../../tools/qaudio/README.md).

Choose a folder. Caixa looks at it first, and then asks only what it has to know:

| The folder is | What comes in |
| --- | --- |
| **A qaudio vault** | The whole vault, with its own name and type: audio, playlists, stars, plays, texts, pictures and corrected names. You can give it another name. Nothing is looked up or measured again. |
| **A folder with several vaults** | Each of them, by its own name and type. To have only one, choose that one. |
| **Any other folder of audio** | You say whether it is music or spoken word, and into which vault: a new one, with a name, or one that the box has. Each file is filed by what its tags say. |

```bash
caixa import audio ~/Audio/Music --preview                      # the name, the type, what is in it, the room it takes
caixa import audio ~/Audio/Music                                # a vault, whole
caixa import audio ~/Audio/Music -o name="Our records"          # under another name
caixa import audio ~/Downloads/Albums -o into=new:music -o name=Music   # a plain folder, as a new vault
caixa import audio ~/Downloads/Shows -o into="in:Old Time Radio"        # or into one that the box has
```

| | |
| --- | --- |
| Copied | Each file is copied and its copy checked. Your folder is not touched. |
| Moved, when you ask | *Move it into the box* (`-o move=true`) deletes each original once its copy is checked; on the same disk the folder itself moves, which needs no room. The box then has the only copy, so **such an import cannot be undone**. |
| A vault that uses its files where they lie | can only be copied, as the files belong to another program |
| The box has this very vault already | Its new songs are added to the one in the box. Playlists, stars and plays do not come with them; the preview says so. |
| Its name is taken | Caixa asks for another |

**The player.** *Audio* in the left bar has an entry for each vault; all of them play in one player, `Audio/index.html`. From the
folder you can browse, search and listen. With `caixa serve` your stars, plays, playlists and changes to texts are kept in the
vault too; with `--read-only` nothing is. *&lsaquo; Your box* at its top leads back; while something plays, that opens a tab of its own so
the music goes on.

**On the dashboard** all your audio is one card, *Audio*, whatever the vaults hold: how much there is, how long it plays, the room it takes,
and a small graph of its years. *Across the years* has it as well. A song is in the year it first came out, an episode in the
year it was on the air; what has no date in its tags is counted, but is in no year.

**Finding.** The find box of the index finds artists, albums, songs, shows and episodes, and says which vault each is in. **Nobody in your
audio becomes an identity**, and nothing of it is in *Names to match*.

**Looking after them**, in Settings, under *Audio*. None of these changes or deletes audio:

| Job | When |
| --- | --- |
| **Scan** | after you changed, added or removed files in another program, or by hand in the vault's folder |
| **Rebuild the database** | when something is wrong with it. Every file is read again; playlists, stars, plays and notes stay |
| **Look up artists and albums** | for photos, covers and texts from MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons. It needs the internet; only names, titles and numbers are sent |

Looking up begins by itself after a plain folder came in, unless the vault's settings say otherwise (`look_up: off`), and never after a whole vault. The
sources allow few questions a second, so hundreds of artists take an hour or more. It runs beside other jobs: you can listen, import and
stop it meanwhile. What it found stays, and the next time goes on from there. An import on the command line ends without it: it goes on
when the box is open in the window (`caixa serve`), and the command says so.

**Undo and reset.** Undoing an import of audio takes out what it brought: the vault, or what it added to one. If you made playlists or
gave stars since, Caixa says so first, as they go too. *Starting a box again* leaves `Audio/` alone; to take a vault out, move its
folder out of the box yourself.

## Music videos and home videos

The `video` collector brings in videos. They live in the box's folder `Video/`, in **vaults**: a folder for each, with a name and a
purpose. The work is [qvideo](../../tools/qvideo/)'s, an open tool of its own that comes with Caixa; how it reads names and files videos is in
[its own documentation](../../tools/qvideo/README.md). Every file stays as it is, and keeps its name.

| Purpose | How they are ordered | Who is in them |
| --- | --- | --- |
| **Music videos** (`entertainment`) | by artist: `[Artist] [Title] [Year].mp4` | Artists, which are grouped as songs are. **Nobody becomes an identity.** |
| **Home videos** (`home`) | by year and day: `(2023-07-04) 18-30-05 [Ana Silva].mp4` | The names in the brackets, round or square, and those written in the file: they are identities of the box |

Choose a folder. As with audio, Caixa looks at it first, and then asks only what it has to know: a qvideo vault comes in whole, with its playlists, stars,
tags and pictures; a folder with several vaults brings each of them; of any other folder you say whether they are music videos or home
videos, and into which vault they go.

```bash
caixa import video ~/Video/"Music Videos" --preview                          # what is in it, and the room it takes
caixa import video ~/Video/"Music Videos"                                    # a vault, whole
caixa import video ~/Movies/Clips -o into=new:entertainment -o name="Music Videos"   # a plain folder, as a new vault
caixa import video ~/Movies/Home -o into=new:home -o name="Home Videos"
caixa import video ~/Movies/2024 -o into="in:Home Videos"                    # or into one that the box has
```

Copying, moving, a vault that the box has already and a name that is taken go as with [audio](#music-and-spoken-word).

**The page.** *Video* in the left bar has an entry for each vault; one page plays them all, `Video/index.html`. From the folder you can browse,
search and watch. With `caixa serve` your stars, playlists, answers and the place where you stopped are kept in the vault too; with `--read-only`
nothing is. A kind that browsers do not play, such as an old `.avi`, opens in the computer's own player when served.

**Who is in the home videos.** As with photos:

- A name the box knows is that identity's, with one page for messages, documents, photos and videos.
- A name that only stands in brackets may be a person, or a place or a subject. It is asked about once, in **Names to match**: this person, a new
  person, or a subject. What you say there or on the page of the videos holds in both. A name that the file itself has as a person needs no question.
- Renaming, merging and removing work as for anyone. **Nothing is written into a video, and no file gets another name.**

**On an identity's page** are the latest videos of them, and one entry for each day with videos, which leads to that day. An artist of music videos who is in your audio too
has a link from one to the other.

**On the dashboard** all your videos are one card, *Video*, with a graph of their years. The find box finds artists, videos, people, subjects and days.

**Looking after them**, in Settings, under *Video*: **Scan**, **Rebuild the database** and, for music videos, **Look up artists**, as with audio. Nothing is ever
looked up about home videos.

**Undo and reset** go as with audio: undoing takes out what the import brought, and *Starting a box again* leaves `Video/` alone.

## Notes from Obsidian

The `obsidian` collector brings in a vault of [Obsidian](https://obsidian.md): its Markdown files, and nothing else. They live in the box's
folder `Obsidian/`, in a folder for each vault, as they are, byte for byte. **Nothing is ever written to a vault.** Notes are written in
Obsidian, and the box keeps them, finds them and shows them, with or without Obsidian. Plugins and themes are not supported.

There are two kinds of vaults:

| | A Git repository | Any other folder |
| --- | --- | --- |
| What comes in | the notes of the last commit of the branch it is on, with the history of all notes | the notes that are there |
| Changes | commit in Obsidian or with Git, then **Update** | read only in the box; **Update** takes in what is new or changed |
| A note that was removed | is removed from the box too; only the history still knows it | stays, marked *no longer in the vault* |
| A note that was renamed, or a folder that was reorganized | the same in the box, and each is still the same note | the same, if its text did not change with it |
| Earlier versions | can be read, day by day | none |

```bash
caixa import obsidian ~/Documents/Notes --preview          # what is in it, what stays out, and who it is about
caixa import obsidian ~/Documents/Notes                    # the first time, and again whenever it changed
caixa import obsidian ~/Documents/Notes -o name="My notes" # the first time: under another name in the box
caixa import obsidian ~/Notes/Mine -o into="in:My notes"   # a vault that the box has, and that is in another place now
```

- **Only a repository needs Git** on this computer. One that is not up to date with its server is taken as it is: Caixa never fetches,
  and asks no server anything. Changes that are not committed are counted, named, and stay out until they are.
- **A history that was rewritten** is followed too: the box then has the history that the repository has.
- **What stays out:** pictures, PDFs, sound, video, canvases and Bases, counted by their kind; everything in a folder whose name begins with a
  dot, such as `.obsidian` and `.trash`; and links of the file system. Where a note shows such a file, the reader says
  *boat.jpg (not in the box)*.
- **A note that cannot be read this time,** such as one that is only in iCloud, is named, and is not taken as removed.
- **A note that somebody changed in the box** is not lost: the vault's comes in, and the changed one stays beside it as
  `Boat (changed in the box).md`.

**When a note was written** is what its property `created` says (or `date created`, `created_at`, `creation date`, `date`), else its name, when it is a daily
note, else its first commit, else the date of its file. The last one is weak: the reader says so, and it is not counted in the graph of the years.

**The reader.** *Obsidian* in the left bar has an entry for each vault, and one page shows them all, `Obsidian/index.html`, with nothing running:

- links and the way back to the notes that mention one; notes shown inside notes; callouts, tasks, tables, footnotes, formulas and Mermaid diagrams;
- folders, tags and a calendar of the daily notes; titles as you type, words, `"in quotes"`, `tag:boat`, `folder:Projects` and `year:2020-2023`;
- the earlier versions of a note, with what changed, when the vault is a repository.

A note can hold anything that somebody pasted into it. Nothing in it runs, and nothing is loaded from the internet: a picture from there is a link.

**Who notes are about.** A link that is exactly the name of an identity, or one of its other names, such as `[[Ana Cruz]]`, brings the note to that identity's
page, and the reader leads there too. Notes never add anyone to **Names to match**, and never make an identity. A name that two identities have as another
name is neither's. Whoever is renamed or merged keeps the old name as one of their other names, so that the notes still find them.

**On the dashboard** all notes are one card, with a graph of their years. The find box finds titles; with Caixa running, it reads inside the notes too.

**Looking after them**, in Settings, under *Obsidian*: what the box has of each vault, as of when and, of a repository, to which commit; **Update**, which
does the same as importing the vault again; and **Draw again**, which draws the pages anew from what is in the box. After an update of Caixa that is done
by itself, when the box is opened in the window.

**Undo and reset:** undoing an import puts the vault back as it was before it, its history included. *Starting a box again* takes the vaults out, as it does
messages and documents.

## When something does not work

**Read the message first.** When Caixa cannot find anything to import, it says what it opened and
what it was looking for, for example:

```
Nothing to import was found in /Users/you/Desktop/iPhone Voicemail.zip.
What Caixa saw: a zip with 40 files in 1 folder.
File types: 40 .amr.
Examples (letters shown as x, digits as 9): 'Xxxxx Xxxxxxxx 9999-99-99.amr'.
40 audio files were found, but none of their names start with a date and time like
'(2018-12-21) 15 02 31 - Jane Smith.amr', so Caixa cannot tell when each one came in.
Looking for: a folder with voicemail.db, or audio files named like '(2018-12-21) 15 02 31 - Jane Smith.amr'.
```

File names inside your export are shown as *shapes* (letters become `x`, digits become `9`), so the
message and any report show how your files are named without repeating anyone's name or number.
It also tells you when it opened a zip that holds another zip, when a file is not really a zip (and
how big it is), when your path does not exist (and whether its folder does), and how many hidden or
Mac system files (`__MACOSX`, `.DS_Store`) it ignored.

**Make a report.** In the browser, **Create a report** appears under a refused import and on the
**Settings** page. From the command line:

```bash
caixa doctor                                              # what is installed and set up
caixa doctor --box ~/Our\ Box                             # and the box, its recent imports
caixa doctor --collector voicemail --source ~/Desktop/"iPhone Voicemail.zip"   # and why a source will not import
```

The report lists Caixa's version, Python and your system, whether Chattr, qfoto, qaudio and qvideo are the ones
that came with this Caixa (and how to put it right when they are not), whether `ffmpeg`, `whisper-cli` and
`exiftool` are found, whether Caixa's window is running and was installed with it, the open
box's size, whether a speech model is set and its file is there, the last few imports with their
errors, and, for a source, what Caixa sees in it. It never contains a name, a number or message text,
and your home folder is shown as `~`. It changes nothing, and works with a box open read-only. Paste
it into your message when asking for help.

## Undoing an import, and running one again

Every import can be taken back. Before an import starts, Caixa keeps a copy of its databases and a list
of the box's files (in `.caixa/undo/`). **Undo** puts the databases back, removes every file the import
added, puts back any file that has moved since, and redraws the pages: the box is exactly as it was.
Your export is never touched, so you can import it again.

- In the browser: **Jobs**, **Undo the last import**. It asks twice. Each import in the list also has
  **Run again** (the same source, the same options).
- From the command line:

  ```bash
  caixa undo --box ~/Our\ Box          # says what it will undo and asks; --yes skips the question
  caixa jobs --box ~/Our\ Box          # the imports, with their numbers
  caixa again 4 --box ~/Our\ Box       # run import #4 again
  ```

Things to know:

- Undo works **newest first**: the last import, then the one before it. The last 3 imports can be undone.
- **Naming people is undone too** if you did it after that import (the names live in the same
  databases). Caixa tells you how many such changes will go before you confirm.
- An import that failed or was cancelled part-way can be undone the same way, to clean up after it.
- Undo is refused while an import is running, and in a box opened read-only.
- The copies take about as much room as Caixa's databases, three times over. They are inside `.caixa/`.

This is the loop for trying an improved importer: **undo**, update Caixa, **run again**.

### Starting a box again

To begin from scratch without setting anything up again, **reset** the box. It takes out everything
that was imported: the pages, the photos, recordings and attachments Caixa filed, the people, the list
of imports and their undo copies. It keeps:

- the box's settings (Contacts, translation, speech-to-text, privacy) and its name and owner;
- its `README.md`, its `Inbox/` and anything waiting there;
- the **owner's preference file**, `.caixa/owner.json` (see [Removing people and the preference
  file](#removing-people-and-the-preference-file)): the names you gave people (a number linked to a
  person, a rename, a merge) and their categories, which apply again on the next import unless you ask
  for them to go too, and the people you removed, who stay out either way;
- the translation key, which is not kept in the box anyway.

Only files Caixa wrote are deleted. A file you put in a person's folder yourself stays where it is, and
the reset lists it. The exports you imported from are never touched.

- In the browser: **Settings**, **Start this box again**. Tick **Also forget the names I gave people**
  to clear those too. It asks before doing anything.
- From the command line:

  ```bash
  caixa reset --box ~/Our\ Box                  # says what it will do and asks; --yes skips the question
  caixa reset --box ~/Our\ Box --forget-names   # the names you gave people go too
  ```

A reset is refused while an import is running, and in a box opened read-only. It cannot be undone.

## Picking up where you left off

Caixa remembers, in its own folder (`~/.local/share/caixa` on Linux, `~/Library/Application
Support/Caixa` on a Mac, or `$CAIXA_HOME`), in a file called `state.json` only you can read:

- **The boxes you opened lately** (the last ten). `caixa serve` with no `--box` reopens the newest one
  that is still there and says so. The **Box** section lists the others, with **Open**; one whose
  folder has gone is marked, and **Remove from list** takes it off.
- **Which section you were in** for each box (Box, Import, Jobs, …), so the page opens there.
- **An import you set up but have not started**: the source, the step you reached, the path you typed
  and the options you chose. It is put back, even after you leave the Import section for a moment, close
  the tab or stop Caixa. It is cleared when the import starts or you go back to the beginning. The preview is made
  again from your options rather than remembered.

Imports that were running when Caixa stopped are listed in **Jobs** as *interrupted*; running the same
import again is safe, since nothing is imported twice. If the worker restarts by itself while the page
is open, the page opens the box again.

None of this is kept inside a box, so a box on a read-only drive or opened read-only still remembers
where you were. Delete `state.json` to forget it all. It holds folder paths and your import choices,
not messages.

## Naming the people

Exports identify people by whatever the service uses: a phone number, an email address, a username, or a
display name. Until a handle is **named**, its pages go in a folder called after the handle
(`People/+15550101/…`). Naming a handle links it to a person, so **all of a person's messages, across
every app, live together** under that person's name.

**Who is named without being asked.**

- **Contacts** (Settings → Contacts) name a phone number, an email address or an exact name.
- **WhatsApp, Google Voice and iPhone voicemail exported as named files** show a sender by the name
  saved for them in your phone or in Google Contacts. A sender shown by a name is taken as that person; a sender shown only by a phone number
  waits for a name. On WhatsApp a name written after `~` is one people gave themselves, and is not
  taken.
- **Facebook friends** (and removed friends) are named by the name Facebook gives them.

The same name from two sources is one person: "Ana Costa" in WhatsApp, in your Contacts and on Facebook
all land on one page. A name that differs ("Jon Smith" here, "Jonathan Smith" there) makes two people,
which you can merge in the People section. Caixa never guesses that two different names are one person.
Everyone else (a number, an email address, a Messenger stranger in a group
with a friend, a deactivated Facebook account) is listed under "Not yet named" until you name them.

There are three ways to name people, and they combine:

1. **Contacts, set once.** In **Settings → Contacts** choose either or both:
   - **Use this Mac's Contacts** (on by default). Caixa reads the Contacts app's database, read-only.
     macOS allows that once the program you start Caixa from (Terminal) has **Full Disk Access** in
     System Settings → Privacy & Security; the web browser needs no permission. Settings shows how many
     people could be read, or what to do when none could.
   - **A contacts file** (`.vcf`, a vCard export of your address book). Choose it once: Caixa reads it
     then and keeps the names, numbers and addresses in the box (`.caixa/contacts.sqlite`; nothing else
     of a card). Every import uses those, and you can move or delete the file. To use a newer export,
     save it in the same place, and the next import reads it, or choose the new file. An undo and a
     reset leave what is kept, like the other settings; emptying the setting takes it out. Where both
     know a number, the file wins.

   Every import of every source uses these. From the command line a file can still be given for one
   import with `--option contacts=$HOME/contacts.vcf`.
2. **By hand**, one handle at a time:

   ```bash
   caixa people unresolved --box ~/Our\ Box
   caixa people link iMessage "+15550101" "Ana Costa" --box ~/Our\ Box
   ```

   Linking a **phone number or an email** names that address on every service; a **name or username** is
   linked for its own service only. Link to a name that is not in the box yet and a new person is made.
   If the address already names someone else the command says so; add `--move` to give it to the new person
   instead.
3. **In the browser:** the **People** section lists the unnamed handles (busiest first), offers the people
   already in the box as you type, and lets you rename a person or merge two who are really one.

Naming (or renaming, or merging) re-draws the affected pages: they move to the person's folder and the old
page is removed. The files already filed under the old name stay where they are and the new pages
link to them there.

## The box's index page

`index.html` at the top of the box is where to start. All the box's pages share one look, the Nord
colours (light or dark, following your computer), with Caixa's orange for dates and the calendar.

- **On the left, the sidebar**, in groups, each entry with how many it holds (small, in orange):
  **Dashboard**; **Identities** (All, with **Unrecognized**, **Names to match** when Caixa serves the
  page, and **Unassigned** beneath it); **Categories** (Family, Friends, Business and Acquaintances,
  with their subcategories); **Collections** (Group Texts, Mail with its accounts and labels, under
  **Documents**, PDF, and under **Social** what the social imports bring). A source the box does not
  hold has no entry, and a group with nothing in it (Social, before anything social is imported) is
  not there at all. Identities, Categories, Collections, and Documents and Social within it, fold
  from their heading; they start
  open, and the index and the box's other pages remember which are folded. At the very top is the
  **find box** (see below).
- **The index opens on the Dashboard.** Cards of fixed size, whatever the box holds: items,
  identities, size on disk and years; one chart of items across the years (a year with ten items or
  fewer is left out, and the card says how many); a card for each source the box holds (Messages,
  Group Texts, Mail, Documents, Photos, Audio) with its own months; how the
  identities divide among the categories; **Needs you**; and **Recently added** (the last five
  imports that added something). Each card links to its view. Documents are a source like the others.
- **All** shows every identity as a tile, under the box's numbers (items, identities, groups, mail,
  files and their size, and a table of each source). A **filter** by name, handle or alias narrows
  the view as you type; **Sort** is by name, most items or latest; a **letter rail** on the right
  jumps to the first name of a letter. **Business is a category** (or a subcategory of it), not a
  kind an identity is: what is in Business has a squarer face than the rounded one of the others, and
  there are no People / Businesses chips and no "Is a person / business" tool. **Every identity is
  here, whatever its source**: one with messages, one with only documents (its documents are its
  entries, and the hover says PDF), and a name found in PDFs that nobody has matched, which is a
  tile in Unrecognized like a number nobody named. The count a tile shows is the count on its page. **Under each name, a third line says where the identity is sorted**: its category (`Business`), or
  `Business/Vendor` when it is in a subcategory (and one more level under that), or `Unassigned` before it is
  sorted; it follows a drag, a rename of the subcategory and a deletion at once, and a document's row on
  the PDF page carries the same line under its identity. The line is the orange of the item counts.
- **Unassigned only.** In **All**, a toggle beside Sort narrows the view to the identities not sorted
  yet (its number is how many). With Caixa running, a click then selects, **Shift-click** selects a range, and
  the selection is dragged onto a category or subcategory, or moved with the buttons in the footer, as
  in Unassigned. From the folder it is only a filter. The sidebar's own numbers do not change with it.
- **On the right, the identities as tiles:** each a square with their initials, their name larger than the
  line beneath it (how many items and which years). Hover over a tile to see how much came from
  each source. Click it to open their page; every identity's page has an **All people** button at the
  top to come back.
- **Unrecognized** holds whoever is known only by a phone number, an address or an account that no
  longer has a name ("Facebook user"); they move out when you name them. They are listed busiest first, the
  most items on top, so the ones that matter most come first; every other category is in name order. You can also put anyone there.
- **The footer** says how many the view holds, and in Unassigned how many are selected.

**Sorting people.** Open **Unassigned**: everyone who has a name and no category yet. There a click
selects a tile instead of opening it; click more to select more, or Shift-click to select a range.
Drag the selection onto a category on the left, or use the **Move to** buttons in the footer. The
people leave Unassigned at once; Caixa saves their category in the box and redraws the pages. Escape
clears the selection.

**Subcategories.** Family, Friends, Business and Acquaintances each have a chevron: click it to
unfold the category's subcategories (alphabetical, each with how many people it holds) and, at the
bottom of the list, a **+** that adds one (type its name, Enter). A subcategory can have
subcategories of its own (School → Class of 98), which cannot. Double-click one to rename it; the ×
that shows when you point at it deletes it after asking, and its people (and its own
subcategories' people) move up to where it was. Drag people onto a subcategory from Unassigned or
from a category's own view. In a category or subcategory, ⌘-click (Ctrl-click) selects people
without opening their page, Shift-⌘-click selects everyone up to the one clicked, and dragging a box
from the empty space selects everyone it touches.

**Mail, by account and label.** On the left, **Mail** has a chevron: unfolded, it lists each account
by the name you gave it when the mbox was read, with its number of conversations, and each account
unfolds to its labels: Gmail's own labels on the mails (Inbox, Sent, your labels; not Unread or
Opened), or, for mail without them, the folder it was exported from (the mbox file's name, as Apple
Mail and Thunderbird export one file per folder: Inbox, Sent, Family…). Click Mail for every
conversation, an account for its own, a label for that account's conversations with that label;
a conversation with several labels is under each. To add more mail to an account, read another mbox
and give it the same account name: mail already in the box is recognised and not added twice.

**Dragging, everywhere.** In Caixa you can drag anyone onto a category, a subcategory or
**Unassigned** (no category) from any view: All, a category, Unassigned or Unrecognized. Someone
known only by a number or an address is kept as a person under that number as they are sorted
(rename them later, or merge them). **To merge two people, drop one onto the other:** after you
confirm, the one you dragged and everything from them become the other person (their conversations,
files and numbers). A number dropped onto a person joins them. Dropping onto someone with no name
yet is refused: name them first.

**Like folders.** A category shows and counts only the people in it who are not in one of its
subcategories, and a subcategory only its own, so you can see who is still to be sorted. ⌘-click a
category's name (or a subcategory that has its own) to **flatten** it: it then shows and counts
everyone in it and beneath it, its name turns blue, and the title says "with its subcategories".
⌘-click it again to go back. The folding and flattening are remembered. Opened from the folder, subcategories show and filter but cannot be
changed. They are kept when you reset the box, like categories.

Sorting works when the index is opened in Caixa: Browse, **Open the box's index page**. It opens in
a window of its own beside Caixa's (allow pop-ups for Caixa if your browser asks), and every page
of the box you open from Browse goes to that same window. Opened straight from the folder, in any browser, the page shows the
categories and works for browsing, but says that sorting needs Caixa. Categories are kept when you
rename or merge someone, and when you reset the box (unless you ask for the names you gave to be
forgotten).

**Back to Unassigned.** In Family, Friends, Business or Acquaintances, hover over a tile: a **×**
shows in its upper right corner. Choose it and the person goes back to Unassigned. Nothing shows on
a tile until the pointer is over it.

**Naming someone unrecognized.** In **Unrecognized**, hover over a tile and a **Name** field shows
under it. As you type, it offers the people already in the box: pick one (click it, or the arrow keys
and Enter) and the number or address joins that person, whose page is redrawn with everything from
it. Or type a new name. **Apply** shows beside the field once something is typed (Enter does the
same). A new name moves the person to Unassigned. Either way the name is kept in the preference file.

**Removing people.** In **Unassigned** or **Unrecognized**, select people and press **Delete** (or
Backspace). Caixa asks first; then their one-to-one conversations with you, and the photos, recordings
and files in them, are deleted from the box, and their pages go. What they wrote in group conversations
you took part in stays. Removed people stay out of later imports. It cannot be undone.

**Opening a page without losing the selection.** In Unassigned and Unrecognized a click selects, so
hover over a tile and choose the **↗** in its upper right corner to open that person's page in a new
window; the selection stays as it was.

### The index at scale: `.data/`

A list that is too long to carry in the page (more than 250 identities, groups or mail
conversations) keeps its first screen in `index.html`, so it and every link in it work with scripts
off, and the rest goes into a hidden **`.data/`** folder beside the index, in pieces of at most 2 MB
(`identities-1.js`, `mail-1.js`, `groups-1.js`, written only when they change). The page loads
them itself: by script tag when opened from the folder (browsers refuse to fetch local files), by
fetch when Caixa serves it. Only the rows near the screen are on the page, so 5,000 identities and
20,000 mail conversations scroll smoothly, and selecting, Shift-ranges, dragging and merging work
on the whole list. With 5,000 identities and 20,000 mail conversations `index.html` is about
190 KB. If a piece cannot be read the page names it and the rest works. A shorter list is carried
whole in the page, as before. **Reset** removes `.data/` with the other pages Caixa wrote; do not
put your own files in it.

### Find

The box at the top of the sidebar, on the index and on the document pages, shows only when scripts
run. **From the folder** it finds names, other names and addresses, document titles and tags, from a
find index in `.data/` split by first letter (`find-a-1.js`…): typing "ana" loads only the pieces
under A. **With Caixa running** the same box is labelled **Search everything** and also reads inside
messages, mail and documents, each result saying what it is (the source and day with the words found
marked, or the document and page, which opens at that page). Results are grouped (Identities, Group
Texts, Documents, Tags); Escape clears the box.

### Names to match

Under Unrecognized in the sidebar, only with Caixa running. Every name an import finds (a
document's author, a name in a file name; handles when a source records them) waits here to be
matched to an identity or made into a new one. A document's author is no different from any other
name: nothing is created for it, and it takes the category and subcategory of the identity it is
matched to. A table: **Name found** (with how many items),
**Where**, **Best match** (and why: the same name, the same name without a company suffix such as
SA, close to it, or, for a document's author only, with it on some items) and **Identity**: a
**Match** button when there is a best match, and one field. Type a few letters to list the
identities that contain them and merge into one, or **Create “…” as a new identity** (sort it into
a category afterwards, like any identity).

**Match all that have a suggestion (N)** matches, on the tab chosen, every name whose best match is
the same name or the same name without a company suffix. It asks first, saying how many; it never
matches a name that is only close to one, or found by shared items. Each matched row shows its
decision with **Undo**.

Each row has **View a document**: the first document the name came from (the earliest by date) opens over
the page, so you can see what the name is about. If the name has a best match, the overlay offers
**Match …** to confirm it from there; **Close** (or Escape) changes nothing.
The hint "Or type a few letters of a name…" shows once, on the top row. Tabs by source show only
sources with names waiting. The one count of names waiting is the same in the sidebar, the tabs, the
footer and under Needs you. A decided row shows the decision and **Undo**. A match is remembered:
later imports link the name by themselves, and a document's author's files are filed under the
identity. A change waits for **Update the pages**, like other changes.

### An identity's page

A left bar holds the identity (name, category), **Years** and **Sources** as toggle buttons
(each with its count; several can be on: Or within a group, And across them), **How the identity is
linked** (counts by role: wrote or sent, received, mentioned, documents by or naming them), and
**Reset filters**; with Caixa running, **Rename**, **Merge into…** and **Names and handles**. The chosen years and sources show as removable chips beside the count, and
are kept in the address. One calendar above the entries shows a row of twelve months for each year
chosen (every year when none is); a month goes to its entries; the months are named once, beneath
the boxes. The ramp runs from yellow `#FFE600` to orange `#FF8800`. With Caixa running, once any
filter is set, a search field reads inside the texts of this identity's messages, mail and
documents. The documents by or naming the identity are entries by date under the source **PDF**.
Without scripts every entry and link works.

### The PDF page

Documents ▸ PDF in the sidebar. One heat map of documents by month across the years (the even years
named under it, in seven blues: the shades are spread by how this box's months are distributed, half by a month's rank among them and half by its size on a log scale, so a few very busy months do not turn the quiet ones into one colour; the same on an identity's month map; lighter for fewer, darker for more, in both themes); **category buttons** (All, Family, Friends, Business, Acquaintances, Unassigned,
Unrecognized), each counting the documents it shows; a window of five years with a chevron each
side that opens the earlier or later years (several years can be chosen, and the heat map follows;
**All years** clears them); **Tags** opens the known tags with an **Or / And** switch; and the
documents as rows, newest first (date, title, identity with its category dot, tags). From the
folder a field filters titles, identities and tags; with Caixa running it searches inside the
documents, with page snippets, and **Ask** answers from them with checked citations. A row's title
opens the PDF over the page; its identity links to the identity's page. With scripts off the first
60 rows and their links work.

**Finding and correcting several documents.** Below the filters, a search bar with a menu (**Author** or
**Title**) narrows the rows to those whose author, or title, has the words typed (accents and case aside); the
buttons' counts follow it. With Caixa running, each row has a box to choose it and **Select all** above the
first row chooses every row the filters leave (Shift-click on a box chooses a range); what a new filter
leaves out is no longer chosen. **Correct** on one of the chosen rows opens the form for all of them: fill in
only what is to change (author, date, title or type) and **Apply** writes exactly those fields to every chosen
document, each filed and named as for one document; the empty fields leave each document as it is. The form then
closes and a note over the page says how many documents will be shown as corrected at the next Update the pages
(the rows chosen are no longer chosen); the form stays open only to say why nothing was done. From the
folder, or read-only, there are no boxes and no Correct.

**By list, or by people.** To the right of the search bar a switch, with a list icon on its left and a people icon
on its right, changes how the same documents are shown. In **people** mode they are grouped by the identity each
belongs to: a tile for each, with its initials (coloured as its category), the number of documents (the filters above
still apply, and the headline says how many identities), where it is sorted, and a field with its name. The face of a
tile lists its documents. With Caixa running (not read-only):

- **Drag a tile's face onto another tile** to merge them. Two identities are merged as in the people page (all of the
  dragged one's documents, whatever the filters, follow the other); a name no one has matched yet is given to the
  other identity, which is made if it is new.
- **The field under the face** corrects whose the tile's documents are: choose an identity it offers, or write a new
  name and one is made (the same as the Author in Correct).
- **Ungroup** (on a tile, or on the rows chosen in the list) says the documents have no author after all: each is
  filed in `Unrecognized/`, nothing read from it gives it an author again, and the author name that no document has
  now is forgotten, with the identity made for it if nobody has touched it. Correct them one by one, or in groups
  that belong together; `caixa documents ungroup ID… [--author NAME]` does the same from the command line.

**From the people page.** In Unassigned and in Unrecognized (and in All with *Unassigned only*), tiles of identities
and names that have documents show **Ungroup documents** in the footer when chosen: it says how many documents
will have no author, asks first, and files them in Unrecognized, as above. This is where a generic name such as
Cover or Misc shows up as one tile for documents that have nothing to do with each other.

Unrecognized has a tile that can only be opened. What is done shows at once; the pages show it after Update the pages.

**The Author in Correct is an identity.** The Author field offers the identities the box already has (each with
where it is sorted), after what the document itself says. A name that is an identity's own name or one of its
aliases (accents and case aside) files the document under that identity, by its own name; a name that is none
**makes a new identity** of that name (no kind, no category: it waits as Unassigned, to be sorted), so a
document never has an author that is not an identity. If two identities share the name typed, nothing is
changed and Correct says to write the full name of the one meant. The same holds for several chosen documents.

### Opened from the folder, with Caixa, and read-only

| | Opened from the folder | `caixa serve` | `caixa serve --read-only` |
| --- | --- | --- | --- |
| Browse, filter, sort, the calendar, the find box (names, titles, tags) | yes | yes | yes |
| Search inside messages, mail and documents; Ask | no | yes | yes |
| Select, drag, merge, name, rename, kinds, subcategories, Names to match, corrections | no | yes | no |

A box opened read-only (`box.status` says `read_only`) shows none of the tools in the last row and
none of the hints on how to use them, and Caixa refuses every change besides; the pages know because
Caixa marks each box file it serves with a `caixa-mode` cookie. A **screenshot** of any of these is
never kept in the repository.

### How a source joins the pages

Chattr draws the index and the identity pages and knows nothing of Caixa's sources; a program using
it (Caixa) adds its own through a mapping it passes in, **`overview`** (see `_overview` in
`tools/chattr/src/chattr/pages.py`, and `caixa/dashboard.py` for what Caixa gives it). Everything is
optional, and nothing shows for what the box does not hold:

| Key | What it adds |
| --- | --- |
| `documents` | A source with its own card on the Dashboard, a row in the All view's table and a colour in the timeline: `{items, files, bytes, months, first, last, line}`. This is how documents (PDF) joined; a new document format gives a number and a line. |
| `sources` | More such sources, each with its own `slug` and `name` and an optional `href` its card links to: how Facebook and Instagram joined (`caixa/social/dashboard.py`). A source holding nothing is left out. |
| `needs` | Rows under **Needs you**: `{label, count, href, act, served}`; `served` for a row only Caixa running can follow. |
| `names` | `{count}`: how many names wait to be matched, for the sidebar entry and view. |
| `recent`, `kinds` | The last imports, and the line "3,402 identities · 1,610 in Business". |
| `identity_aliases` | The other names and addresses the filter and find look in. |
| `extra_people`, `identity_documents` | Identities the conversations do not show: `extra_people` is `[{title, handles}]` (a name nobody has matched has its handle, with the service `PDF`; a known identity has none), `identity_documents` is `{title: {items, first, last}}` for the tile's count. Chattr draws their tiles and pages (the documents are `page_links`), skipping a title that already has a page. A new source passes its identities with no messages, and its names found, the same way; the index's naming field, merge and delete then work on them as on any handle (Caixa handles `PDF` in `people.link`, `people.join` and `people.delete`). |
| `find` | Rows for the find box beyond Chattr's own: `{n, k (document, tag, post or album), h, s, a}`. Given, even empty, the index has a find box and its pieces. |
| `faces` | `{an identity's title: the address of a picture of their face, from the box}`: it stands over their initials, on their tile and their page, and loads when it comes into view. |
| `sidebar` | A file to keep the sidebar in, so the program's own pages carry the same one (with every link made to land from their folder). |

Beside `overview`, `links` adds plain links to the sidebar under a group of its own (that is how
**Documents ▸ PDF** is there; a group whose `links` is empty is not drawn, and each group folds; a
link may carry `links` beneath it, at any depth, with a `key` naming its fold: that is how **Social ▸
Facebook ▸ Photos ▸ each album** is there), `page_links` adds entries to an identity's page (the documents by or
naming them; a group may name its `source`, as Social's groups name Facebook or Instagram, and its
entries then carry that source's badge and filter; a link keeps its `#anchor`; a group may be `linked`, with
`pictures` for a row at the top of the page and an `all` link, and a link of it may stand for several `items`: that
is how photos are there, one entry for each day, from `caixa/photos/people.py`), and `categories` and `subcategories` say where each identity is sorted. A page of the
program's own carries the sidebar piece, the shared styles (`tiles.css`, `sidebar.css`) and its own
script; **a script a page carries must be listed in `web.PAGE_SCRIPTS`** (Caixa lets a page run only
scripts whose hash it knows, which it works out from the template). Before a new screen is called
done it is looked at, from the folder and with Caixa running, in light and dark, with scripts off
and read-only; the end-to-end checks `e2e-pages`, `e2e-readonly` and `e2e-approved` in `web/tests`
keep what was approved.

## Removing people and the preference file

Imports bring in everyone an export holds. Two places take out the ones you do not want, with
everything that came only from them:

- the index page, in Unassigned or Unrecognized: select, then Delete (see above);
- the **People** section, under "Not yet named": the box at the top left of the first entry shows a
  box beside every entry; tick the ones to remove and choose **Delete** at the bottom of the list.

What you decide about people is kept in the **owner's preference file**, `.caixa/owner.json` in the
box. It survives a reset, and every import reads it first:

- `names`: who a number, an address or a name is (what you linked, renamed or merged). These come
  before Contacts and before the names a source gives;
- `categories`: the category each person is in;
- `removed`: the people and numbers you removed. Their conversations are not imported again.

Caixa writes the file whenever one of these changes. It is plain JSON, readable only by you (it holds
real names and numbers: keep it out of anything you share). You may edit it while Caixa is not
running: names and categories added there are taken up when the box is next opened, and deleting an
entry from `removed` lets that person be imported again. The box's settings are a different file,
`box.yaml`, beside it.

## Group conversations

The same rules apply to every group conversation, from every source (iMessage, WhatsApp, Messenger,
Instagram, Google Voice):

1. **A group is kept only if you wrote in it.** Groups someone added you to and you left, or never
   answered, are left out, messages and all. The import says how many, and the job's log names them.
   (If none of your own messages can be recognised in a source, its groups are all kept and the import
   says so: check **Your name** in the import's options.)
2. **Only the members who wrote are brought in.** Someone listed as a member who never wrote anything is
   not brought in at all: no name, no place in the group, and a reaction of theirs keeps its emoji but
   not who sent it.
3. **A phone number from a group is never brought in**, even if it wrote. Its messages stay on the
   group's page, shown with the number, but it is never listed under "Not yet named". If the number is in
   your Contacts, its messages are shown under that person's name, as anywhere else. A number you also
   have a conversation of your own with is listed as usual.

## Translation

Caixa can put an English translation under each message that is in another language. The original text
is never changed; the translation is stored beside it and shown under it on the page.

**Which messages are translated.** The rule is the one Chattr has always used:

- only text messages (not mail, not voicemail transcripts, not system notices);
- only when the language is clearly not English. Caixa recognises Portuguese, Spanish, French, German
  and Italian; a message too short to tell, or in a language it does not recognise, is left alone
  rather than guessed at;
- not when the author already translated it themselves: if the same person wrote an English message of
  about the same length (within 20%) within five minutes before or after, that is the translation and
  nothing is sent;
- never twice: a message that has a translation is not sent again.

**What does the translating.** **Translations are written by** is **Automatic** to begin with:
Apple Intelligence whenever this Mac can use it, otherwise the endpoint below. (It was the faster
and better of the two in our benchmark, `caixa benchmark`; see `tools/ai-benchmark`.) You can also
choose **Apple Intelligence (on this Mac)** or **An endpoint** only. With Automatic, an endpoint is
needed only on a computer where Apple Intelligence cannot be used.

*Apple Intelligence* is the Mac's own model: macOS 26 or later, Apple silicon, Apple Intelligence
turned on (System Settings, Apple Intelligence & Siri). It needs no address, model or key, nothing
leaves the Mac, and it works on as many messages at once as the **Workers** setting. Caixa reaches it
through a small helper program it builds the first time you choose it and press **Test** (that needs
Xcode or its command-line tools: `xcode-select --install`; if the build fails Caixa shows the command
to run, `xcrun swift build -c release --package-path tools/apple-intelligence`; it needs Swift 6.2 from Xcode 26, and Caixa says so when it finds an older one). When the Mac cannot run it,
the choice is greyed out with the reason. Its model is small, so check a few translations.

*An endpoint* is any service that speaks the OpenAI chat format. In **Settings → Translation** give:

| Setting | A model on this computer | A paid service |
| --- | --- | --- |
| Translation endpoint | `http://localhost:11434/v1` (Ollama), `http://localhost:1234/v1` (LM Studio) | `https://openrouter.ai/api/v1`, `https://api.deepseek.com/v1` |
| Translation model | the model's name, such as `llama3.1` | such as `deepseek-chat`, or an OpenRouter model name |
| Allow a service on the internet | leave off | **tick it**: without it Caixa refuses the address |
| API key | leave empty | the key the service gave you |

**The key** is not kept in the box, because a box is copied, shared and backed up. It is kept in Caixa's
own folder on this computer (`keys.json`, readable only by you), it is never shown again once saved, and
it is remembered for one host: change the endpoint to another service and the key is not sent there.

**Test** sends one sample sentence (nothing from your box) using what is typed in the form, saved or not,
and shows what came back, or says why it failed: the address does not answer, the key was refused, the
model name is unknown, the account has no credit. Use it before the first import.

**When it runs.** With translation on, every import has a *Translating messages* step after people are
matched and before the pages are written. Each import also has its own **Translate** switch (in the
import wizard's options, and in Sort mail's Import dialog), starting as Settings say: turn it off for
an export you know needs no translation, to save time; a later import with it on catches up. It considers every message in the box, so turning translation
on and importing anything (the same export again will do) also translates what was imported before. A
paid service is sent four messages at a time, a local model one. If the service fails, the import still
finishes, keeps what was translated, and says what went wrong; import again to translate the rest.

**What the model is told.** Each message is sent on its own, with an instruction to translate it and
do nothing else: the message is text to translate, never a request to act on, so a message that says
"ignore your instructions" is translated, not obeyed. A reply that is far longer than the message (a
model that started chatting) is thrown away, and a reasoning model's "thinking" is removed.

**Cost and privacy with a paid service.** The text of each message that needs translating is sent to
that service, one message per request, with no names, dates or attachments. The service will charge
for it; a large archive can be tens of thousands of messages. Nothing else leaves your computer.

From the command line the same translation is `chattr-cli translate` (see Chattr's README).

## Where the data is stored

Everything is inside the box folder.

```
Our Box/
  README.md                       plain-language note: what this folder is
  index.html                      start here: everyone, sorted into categories, and the box's numbers
  People/
    Ana Costa/
      Ana Costa.html              everything from Ana on one page: every year, every source
      WhatsApp/Attachments/
        (2024-03-01) 14-05-09 Ana Costa.png
      Voicemail/Attachments/
        (2018-12-21) 15-02-31 Ana Costa.m4a      the recording, in a format any browser plays
      Google Voice/Attachments/
        (2018-09-08) 10-22-45 Ana Costa.m4a
      Mail/Gmail/                 each mail conversation filed with Ana, one page each
        (2025-01-15) Wedding update.html
        Attachments/(2025-01-15) convite.pdf
    +15550101/                    a number nobody has named yet (it moves when you name it)
  Groups/
    Costa Family/
      Costa Family.html, WhatsApp/Attachments/…
  Inbox/                          drop exports here to find them in the browser
  .caixa/                         Caixa's own working files (below)
```

The top level is **people**. Each person's folder has **one page**, named after them, that brings every
source and every year together in time order, and one folder per source whose `Attachments` folder holds
the files that source brought (mail: one folder per account, with a page per conversation).

**One page, however long.** The page starts with a summary (how much, from when to when, from which
sources, the groups they are in and the mail they sent), then a bar of years that stays at the top while
you read. Each year begins with its calendar; a coloured day goes to that day, and a date's heading goes
back to the top. A page for someone you wrote to every day for years can hold a hundred thousand
messages; it still opens at once: the browser shows the top while the rest arrives, lays out only the
days on screen, and loads pictures, video and audio only when you scroll to them. (Measured on a page of
100,000 messages, 84 MB: the first messages show in about 0.2 seconds and the whole page has arrived in
about 2.5 seconds.) Click a picture to see it full size over the page; the arrows (or the arrow keys)
go to the pictures before and after it, and Escape closes it. That is the page's one script: without
it, in any browser, each picture is still a link to its file. Caixa's viewer lets pages run exactly
that script and nothing else.
Every file is named for its date, time and sender; nothing you can see is named by a code. You can also
keep your own notes or files in a person's folder: Caixa only ever removes pages it wrote itself.

**Everything above `.caixa/` is ordinary files** (HTML, images, audio). Open `index.html` in any web
browser, with or without Caixa, now or in fifty years. Each page also carries its own data, so it can be
read by a program as well as a person.

**Inside `.caixa/`:**

| Path | What it is |
| --- | --- |
| `caixa.sqlite` | The **master database**: one row per item (a message, a mail, a call, a voicemail), the people, their names (aliases), a record of every import, and an append-only **change log**. Each item says which page and anchor show it (`People/Ana Costa/(2024) Ana Costa.html#m-…`) and has a privacy level (`private` by default). |
| `work/chattr/Database/chattr.sqlite` | Chattr's **message archive**: every conversation, handle, message, attachment (original name, content hash, mime type, where it was filed) and reaction. This is what the pages are drawn from. |
| `work/chattr/aliases.json` | The box's names, exported for Chattr each time (rewritten on every import). |
| `work/imports/` | Zips, unpacked once. |
| `jobs.sqlite` | The record of imports run from the browser or command line: status, progress, result. |
| `logs/job-N.log` | What each import printed, and the full error if it failed. |
| `logs/sessions/` | The documents' session logs: what was decided about each PDF, and why (see *Reading a session log*). |
| `box.yaml` | The box's name and settings (written as JSON, which is valid YAML). |
| `contacts.sqlite` | The names, phone numbers and email addresses read from the contacts file chosen in Settings, so that the file is not needed again. |

**What is safe to delete.** Your original exports are yours to keep or delete; the box does not need them
once imported. Do not edit `.caixa/` by hand.

**Keeping a box.** A box is a folder: copy it to a drive to back it up. The pages and files are complete
without `.caixa/`, which is what lets Caixa and the collectors be replaced without losing the archive.

## How the input is transformed

Every collector follows the same steps:

1. **Read** the export into a common shape: conversations, people (handles), messages with their time,
   attachments and reactions. This is the only part that differs between services.
2. **File the attachments** (see [Attachments in detail](#attachments-in-detail)).
3. **Store** the messages in Chattr's archive under a **stable identity**: an ID built from the service's
   own message ID where the export has one, and otherwise from the conversation, the time, the sender and
   the text, so the same message always gets the same ID.
4. **Match people**: handles are matched against the box's names and the contacts; your own messages
   are marked as yours.
5. **Draw the pages**: `People/<Person>/<Person>.html`, `Groups/…`, `Mail/<year>/…`, plus the box's
   `index.html`.
6. **Update the master database**, recording which page shows each item.

What follows from that:

- **Dates first.** Every item has an exact time. Where the export states a zone the time is stored in UTC
  with that offset (and shown in the local time of the message); WhatsApp has no zone, so its times are
  stored as written and marked as assumed. Pages are named by year, photos and mails by date.
- **Idempotent.** An item that is already in the box is recognised by its ID and its content hash. Same
  content: nothing happens. Changed content (an edited message): the item is updated and its version goes
  up. A message that is new: inserted. The master database's change log records each of these, and
  records *nothing* for an unchanged item, which is why a repeat import shows `0 new, 0 changed`.
- **Nothing is discarded.** Spam filtering tags; it does not delete. Reactions are kept, and each source
  keeps what its export contains (mail keeps which message replies to which). Odd items (system notices,
  calls, voicemail) have their own types (`text`, `media`, `call`, `voicemail`, `email`, `system`).
- **Text is repaired, not rewritten.** Meta's doubled encoding is undone; iMessage's binary text is
  decoded; WhatsApp's multi-line messages are put back together. The wording is untouched.
- **Translation and transcripts** are stored beside the original text, never instead of it, and only when
  you turn them on.

## Attachments in detail

Attachments are where a messaging export is hardest to use: the message points at a file by a name that
means nothing outside the app (`00000012-PHOTO-2024-03-01-14-05-09.png`, `IMG_0001.PNG`, a number in a
mail's MIME structure). Caixa gives every file a **durable, dated name**, puts it next to the person it
belongs to, and makes the page link to it.

### One rule for every source

While an export is being read, its files wait in a working folder inside `.caixa/`. When the pages are
drawn, every file is **filed** beside the person it came from:

```
People/<Person>/<Source>/Attachments/(YYYY-MM-DD) HH-MM-SS <sender>.<extension>
Groups/<Group>/<Source>/Attachments/(YYYY-MM-DD) HH-MM-SS <sender>.<extension>
People/<Person>/Mail/<Account>/Attachments/(YYYY-MM-DD) <its own name>.<extension>
```

For example `People/Ana Costa/WhatsApp/Attachments/(2024-03-01) 14-05-09 Ana Costa.png`. (Mail keeps
each file's own name after its date; see [Mail](#mail).) The pieces:

- **Person or group.** Whose conversation it is. A number nobody has named yet has a folder under its
  number; when you name it, its pages *and its files* move to the person's folder.
- **Source.** `iMessage`, `WhatsApp`, `Messenger`, `Instagram`, `Google Voice`, `Voicemail`.
- **Date and time.** The time of the message that carried the file, as shown on the page (local time when
  the export gives a time zone).
- **Sender.** Who sent it, made safe for a file name (characters such as `/ : * ? "` become `-`).
- **A number**, only when it is needed: ` 1`, ` 2`… when one message carried several files, and ` (2)` if
  two different files would otherwise get the same name. Names come out the same on every run.
- **Extension.** Kept as it was, in lower case.

**Boxes made before the Attachments folders.** Before Phase 1.5 a source's files sat directly in its
folder (`People/Ana Costa/WhatsApp/(2024-03-01) …`). The first time Caixa opens such a box it draws the
pages again, which moves every file into its `Attachments` folder and updates the pages and both
databases; the job is called **Pages redrawn** and says "Moving files into Attachments folders". It
happens once. If it is stopped (cancelled, or the computer is switched off), nothing is lost: the next
time the box is opened it starts again and finishes the move, finding any file that was moved but not
yet recorded. An import made before the move can still be undone afterwards.

The original export is never touched: files are copied out of it. Importing the same export again leaves
one copy of each file, and a file Caixa did not put there is never overwritten. The same picture sent in
two messages is kept twice, once beside each.

**Dates inside the file.** If ExifTool is installed and a picture has no capture date, Caixa writes the
message's date into the *copy* (the standard `DateTimeOriginal` field) so the date travels with the file.
Without ExifTool the copy is made unchanged.

**What is not changed.** Files are kept as they arrived: a photo stays in the format it was sent in. (A
file that cannot be copied is reported in the job's log and skipped; it never stops the import.) Apple's
proprietary "plugin payload" attachments are skipped as not suitable for archiving.

### Audio

Recordings are filed as **`.m4a`** (AAC), the one format every browser and phone plays. iPhone voicemail
(`.amr`), iMessage voice notes (`.caf`), WhatsApp voice notes (`.opus`), and `.ogg`, `.wav`, `.aiff`,
`.wma` and `.flac` files are converted when they are filed, at the recording's own sample rate and
channels (8 kHz mono for voicemail, at about the same size). `.mp3` (Google Voice voicemail) is converted
too, at its own bit rate, so that every recording in the box is one format. Only the `.m4a` is kept in
the box; the file in your export is never changed. `.m4a` is filed as it is.
**Mail attachments are never converted.**

The conversion uses `ffmpeg`. If it is not installed, or a recording is damaged, the import finishes,
files the recording in its original format, says how many there were, and the page links the file with a
note that it may not play. Install `ffmpeg` and import the same export again: those recordings are then
converted and the old files removed.

### One copy of each file

The same file often arrives many times: a sticker sent fifty times, a photo sent to three people, a
meme forwarded to a group. Caixa recognises identical files by their content (a SHA-256 checksum) and
**stores each one once**. It is filed for the earliest message that carried it, and every other message
shows that same file on its page. So:

- a person's folder holds a file only if it was first seen in a conversation with them; their pages still
  show everything they sent or received;
- importing the same export again never adds a second copy;
- the one copy follows its person if they are renamed or merged, and every page that shows it follows too;
- mail is kept apart: a file that came both by mail and in a chat is kept once for each, because mail
  attachments are never converted.

### Pictures

Pictures from messages are filed so that any device and any photo library can open and date them:

- **HEIC** (iPhone photos), **PNG** and **WebP** are filed as **JPEG at quality 85**. Only the JPEG is
  kept in the box; the file in your export or on your Mac is never changed. A picture with see-through
  parts gets a white background. The colour profile (iPhones use Display P3) is kept.
- Every filed picture carries the date it was taken (`DateTimeOriginal`). A picture that already knows
  its date keeps it. One that does not (screenshots, pictures that passed through WhatsApp or Messenger)
  is given the local date and time of the message that carried it. A JPEG is dated without being
  compressed again.
- The file is named after its message, like every attachment: `(2024-03-01) 14-05-09 Ana Costa.jpg`.
- JPEG that already has its date, GIF, moving pictures (animated stickers) and video are filed exactly
  as they are. **Mail attachments are
  never converted**: there the file itself is the record.
- A picture that cannot be read (damaged, or only partly downloaded) is filed in its original format and
  the import says how many there were.

Nothing extra needs installing: Caixa does this itself. `exiftool` is used only for the rare JPEG that has
camera data but no date; without it such a file is left as it is.

### iMessage attachments

Attachments are **copied** from the Mac's store (`~/Library/Messages/Attachments`, never changed) and
filed like every other source's: `People/<Person>/iMessage/Attachments/(date) time sender.ext`.

**Files that are still in iCloud.** Messages fetches an attachment from iCloud only when its part of the
conversation has been shown on this Mac, so a database usually names files that are not on disk (often a
third or more). Caixa cannot fetch them. It tells you:

- The **preview** says how many attachments are missing, how much data, and which conversations hold the
  most.
- This lists every conversation with missing files, the most data first, with the first and last dates
  to scroll back to:

  ```bash
  chattr-cli missing ~/Library/Messages/chat.db
  chattr-cli missing ~/Library/Messages/chat.db --list "Ana"     # the files, for conversations matching
  ```

- Open those conversations in Messages, scroll back to those dates so the files load, and run it again
  until the number stops falling. Then import. Importing again later is safe and adds files that have
  arrived since; a message whose file is still missing says "file not in this archive".
- Attachments with "no file was ever recorded" have no file to fetch.

### How pages link to files

Pages use ordinary relative links (`WhatsApp/Attachments/(2024-03-01) 14-05-09 Ana Costa.png`), so the box keeps
working if you move or copy the folder. A photo is shown inline, audio and video get a player, and any
other file is a link. If the file is not in the box the page says so rather than showing a broken link.

### Summary

| Source | Where the files go | Converted? |
| --- | --- | --- |
| WhatsApp, Messenger, Instagram | `People/<Person>/<Source>/Attachments/` (or `Groups/<Group>/<Source>/Attachments/`) | pictures to JPEG, voice notes to `.m4a` |
| Google Voice | `People/<Person>/Google Voice/Attachments/` | voicemail `.mp3` to `.m4a`, pictures to JPEG |
| iPhone voicemail | `People/<Person>/Voicemail/Attachments/` | `.amr` to `.m4a` |
| Mail | `People/<Person>/Mail/<Account>/Attachments/` | never |
| iMessage | `People/<Person>/iMessage/Attachments/` | pictures to JPEG, `.caf` voice notes to `.m4a` |

## How to measure success

An import has **succeeded** when four things are true: it ran without error, it brought in about as much
as the export holds, nothing was lost on the way, and you can find and read what it brought in. Work down
this list; the first three steps are quick.

### 1. It ran, and said what it did

The command ends with a line of counts:

```
$ caixa import whatsapp chat.zip --box ~/Our\ Box
7 new, 0 changed, 0 unchanged; 1 page written.
1 handle still unnamed: WhatsApp: Ana Costa
Name them with 'caixa people link'.
```

Exit status 0 means it finished; an error is printed in plain words with exit status 1 (a missing file,
an empty folder, a wrong kind of file). In the browser the same result appears as the report at the end of
the wizard and as a toast. The record of every run is kept: `caixa jobs --box ~/Our\ Box`, or the **Jobs**
section, which also shows each job's log.

*Reading the counts.* **new** is what this import added; **changed** is items that already existed but
differ; **unchanged** counts items the box already had, **across the whole box**, not only this
source (a box that already holds 14 items from WhatsApp and iMessage and then receives 5 from Messenger
reports "5 new, 0 changed, 14 unchanged").

### 2. It brought in about what the export holds

Compare the **preview** with an independent count of the source. The preview and the real run should
agree exactly (same reader, same rules):

| Source | A quick independent count |
| --- | --- |
| Mail | `grep -c '^From ' file.mbox` is the number of mails (fixture: 4, preview: 4). |
| iMessage | `chattr-cli chats chat.db` lists conversations; `chattr-cli doctor chat.db` reports the database and how many messages the spam filter tags. |
| WhatsApp | Roughly the number of lines that begin with a date. System lines, multi-line messages and encryption notices make an exact match unlikely, so trust preview = run and check the first and last dates. |
| Messenger / Instagram | Each thread's `message_N.json` files hold a `"messages"` array; the preview's conversation count should equal the number of thread folders. |
| Google Voice | One item per `.html` file in `Calls/`. |
| Voicemail | One item per voicemail: a row in `voicemail.db`, or an audio file named `(date) time - caller`. Each keeps its audio file. |

Also check the preview's **date range** against what you know ("from 2016 to last week"), and its
**people** against who you expect.

### 3. Nothing was lost

**It is safe to repeat.** Run the same import again. It must report `0 new, 0 changed`:

```
$ caixa import whatsapp chat.zip --box ~/Our\ Box
0 new, 0 changed, 31 unchanged; 12 pages written.
```

If a repeat adds items, something about the export is unstable (please report it).

**The box adds up.** `caixa box status` shows the box's totals by kind of item:

```
$ caixa box status --box ~/Our\ Box
Doc box  (/home/me/Our Box)
31 items, 1 person; owner Maria Costa
  call: 3
  email: 4
  media: 3
  system: 1
  text: 17
  voicemail: 3
```

The total must equal the sum of the previews' item counts. "People" counts only people who exist: handles
nobody has named yet are not people, which is why the count is low at first.

**Every attachment is a file in the box.** The database lists every attachment it saw; this script checks
each one against the box (it needs only Python):

```python
# check_attachments.py: python check_attachments.py ~/Our\ Box
import sqlite3, sys
from pathlib import Path

box = Path(sys.argv[1]).expanduser()
db = sqlite3.connect(f"file:{box}/.caixa/work/chattr/Database/chattr.sqlite?mode=ro", uri=True)
rows = db.execute(
    "SELECT c.service, a.original_filename, a.storage_path FROM attachments a "
    "JOIN messages m ON m.id = a.message_id JOIN conversations c ON c.id = m.conversation_id"
).fetchall()
good = missing = unsaved = 0
for service, name, stored in rows:
    if not stored:
        unsaved += 1
        print(f"  not copied into the box: {service}: {name}")
    elif (box / stored).is_file():   # the stored path is relative to the box
        good += 1
    else:
        missing += 1
        print(f"  MISSING: {service}: {stored}")
print(f"{good} attachments in the box, {unsaved} recorded but not copied, {missing} missing")
sys.exit(1 if missing else 0)
```

Success is **no `MISSING` lines**. Lines saying "not copied into the box" are iMessage attachments that
were not on the Mac when you imported (see [iMessage attachments](#imessage-attachments)). With the
synthetic data the result is `9 attachments in the box, 0 recorded but not copied, 0 missing`.

**Failures are in the log.** Open `.caixa/logs/job-N.log` (or the job's log in the **Jobs** section). A file
that could not be copied is named there with the reason. For the chat sources (WhatsApp, Messenger,
Instagram) the log ends with attachment counts (`Successfully processed`, `Failed processing`, `Skipped
processing`); `Failed processing` should be 0.

**The source is untouched.** Caixa never writes to your export. If you want proof, take a checksum of the
export before and after (`shasum -a 256 chat.zip`).

### 4. You can find and read it

- Open `index.html` in a web browser: every person and year should be there, with message counts.
- Open a page you know: the first and last messages, a photo (it should display, not show "file not in
  this archive"), a voicemail (it should play), a mail with an attachment (the link should open).
- In the browser interface, the **Browse** section lists the box's files and opens its pages in a window of their own.
- **How many people are still just numbers?** `caixa people unresolved` lists them. A good result is
  *only* handles you do not care about (a short code, an unknown number). Import with `contacts=` and name
  the rest until the list is short.

### The checklist

| Check | How | Success |
| --- | --- | --- |
| It finished | exit status, `caixa jobs` | status `done`, no error |
| Right size | `--preview` against your count | preview = run; dates and people as expected |
| Repeatable | run the import again | `0 new, 0 changed` |
| Adds up | `caixa box status` | total = sum of the previews |
| Attachments present | the script above | no `MISSING` lines |
| No failures | the job log | `Failed processing: 0` |
| Readable | `index.html` and a few pages | text, photos and recordings all show |
| People named | `caixa people unresolved` | only handles you do not mind |

### Looking deeper (optional)

The databases are plain SQLite; use `sqlite3`, "DB Browser for SQLite", or Python. Some useful questions
(on `~/Our Box/.caixa/caixa.sqlite`, the master database):

```sql
-- what is in the box, by source and kind
SELECT service, type, COUNT(*) FROM items GROUP BY 1, 2;

-- every import, and what it did
SELECT id, collector, status, inserted, updated, unchanged, started_at FROM imports;

-- the change log: one 'insert' per new item, 'update' for changed ones, 'link' when a person was linked
SELECT operation, COUNT(*) FROM change_log GROUP BY 1;

-- which page shows a given item
SELECT file_path, anchor FROM items WHERE id = '…';
```

and on `.caixa/work/chattr/Database/chattr.sqlite`:

```sql
-- attachments that were not filed in the box (expected: iMessage only)
SELECT c.service, a.original_filename
FROM attachments a JOIN messages m ON m.id = a.message_id JOIN conversations c ON c.id = m.conversation_id
WHERE a.storage_path IS NULL;
```

## Trying the collectors with the synthetic data

The repository includes a fictional family's exports in every supported format (no real data), the same
ones the tests use. Build them and import all six into a throwaway box:

```bash
cd Caixa     # the repository
python - <<'EOF'
import sys, pathlib
sys.path.insert(0, 'tools/chattr/tests')
from fixtures import build_all
for name, path in build_all(pathlib.Path('/tmp/family')).paths.items():
    print(f'{name:18} {path}')
EOF

caixa box create /tmp/trybox --name "Try box" --owner "Maria Costa"
caixa import whatsapp    "/tmp/family/whatsapp/WhatsApp Chat - Ana Costa/_chat.txt" --box /tmp/trybox
caixa import imessage    /tmp/family/imessage/chat.db                               --box /tmp/trybox
caixa import messenger   /tmp/family/meta/meta-export/your_facebook_activity/messages/inbox/joaocosta_1234567890/message_1.json --box /tmp/trybox
caixa mail read          "/tmp/family/gmail/Takeout/Mail/All mail Including Spam and Trash.mbox" --account Gmail --box /tmp/trybox
caixa mail choose        joao.costa@example.org ana.costa@example.com                --box /tmp/trybox
caixa mail import        "/tmp/family/gmail/Takeout/Mail/All mail Including Spam and Trash.mbox" --box /tmp/trybox
caixa import googlevoice /tmp/family/google-voice/Takeout/Voice/Calls               --box /tmp/trybox
caixa import voicemail   /tmp/family/iphone/Voicemail                              --box /tmp/trybox
```

What each should bring in:

| Collector | Items | Notes |
| --- | ---: | --- |
| `whatsapp` | 7 | one photo; dates 2024-03-01 to 2024-03-02 |
| `imessage` | 7 | three attachments, recorded not copied |
| `messenger` (the one thread above) | 5 | a Messenger conversation with one photo |
| `mail` | 4 | one with a photo attachment |
| `googlevoice` | 6 | calls, texts, one voicemail recording |
| `voicemail` | 2 | two `.amr` recordings |

Point `messenger` at the whole Meta export folder instead (`/tmp/family/meta/meta-export`) and it
imports the Instagram thread as well: 7 items, in 2 conversations.

The six imports above together give **31 items**: `call: 3, email: 4, media: 3, system: 1, text: 17,
voicemail: 3`. Then open `/tmp/trybox/index.html`, run `caixa people unresolved --box /tmp/trybox`, name
one with `caixa people link`, and watch its pages move. Run any import a second time and it reports
`0 new, 0 changed`.

## Known limitations

These are known, and honest, as of this writing:

- **iMessage attachments that are still in iCloud cannot be fetched.** Caixa copies the files that are
  on the Mac and tells you which conversations hold the rest (`chattr-cli missing`); loading them is
  done in Messages, by hand.
- **Real exports are not yet verified.** Every collector was built and tested against the synthetic
  fixtures, which follow each platform's documented format. A real export that does not read correctly
  is a bug worth reporting, with the first few lines of the file (and no private content).
- **No real speech model was run.** Transcription works through a stand-in in the tests and is wired
  to whisper.cpp and faster-whisper; it has not been tried with a real model.
- **WhatsApp has no time zone** in its exports, so its times are shown as exported.
- **ExifTool is optional**, but without it photos are filed by message time rather than capture time, and
  nothing is written into them.
- **The "unchanged" count covers the whole box**, so it can look larger than the export you just
  imported.
- **Unnamed handles get a folder named after the number** until you name them; renaming moves the
  pages but not the files already filed.
- **The privacy level** (`private`, `family`, `public`) is stored on every item and in the Settings, but
  nothing yet acts on it.
- **Windows** has not been tried; `caixa serve` refuses to start there.
- **PDF documents were tried only on synthetic PDFs** in Linux and Chromium. On a Mac, Apple
  Intelligence's reading, Safari's PDF overlay, Homebrew's OCRmyPDF and real documents wait to be
  tried. Apple's own embeddings are not used yet: search by meaning needs an endpoint's embedding
  model.
- **Notes from Obsidian were tried only on made-up vaults,** in Linux and Chromium. Which of several notes with one name a link means is not written
  down in Obsidian's help; where Caixa leads elsewhere than Obsidian, that is worth reporting.
- **A person of the box with no messages has no person page**, so their documents show only on the
  document pages.
