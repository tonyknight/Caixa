# Using qvideo from another program

qvideo keeps videos in **vaults**: folders in which every file lies where a person would look for it, with what is known about them
beside them, in `.qvideo/`. Another program can put videos in, link to them, say who the people are, and read everything qvideo knows.
[Caixa](https://github.com/tonyknight/caixa) is to do all of that.

This page lists what such a program may rely on. Each part is a promise, and qvideo's tests use each one the way another program
would (`tests/test_commands.py`, `tests/browser/elsewhere.test.mjs`).

| Promise | A change is announced by |
|---|---|
| [The lasting links](#the-lasting-links) | a new version of qvideo (see below) |
| [The people file](#the-people-file) | `people_version` in it |
| [The Python calls](#the-python-calls) | a new version of qvideo |
| [The database](#the-database) | `schema_version` in its table `cx_vault` |

**Versions.** `qvideo.__version__` has three numbers. A change that could break a program which relies on this page raises the first, and
is described in the release. While the first is 0, it raises the second. Additions, such as another value in a result, raise neither, so
a program should not mind values it does not know.

## The lasting links

```text
index.html#video=ba7816bf8f01cfea
index.html#artist=Rui%20Prado
index.html#person=Ana%20Cruz
index.html#subject=Lake%20House
index.html#day=2004-07-04
index.html#q=year:2004%20lake
```

They open the page at a video, an artist, a person, a subject, a day or a search, from the folder and when it is served.

- What comes after `video=` is the **fingerprint** of its film: a SHA-256 of the picture and the sound alone, in small letters. The first 16
  characters are enough, and all 64 are fine too. The link goes on working after the file is moved, renamed or tagged anew, and after the
  database is lost and made again.
- Names are found as they are compared: without capitals, accents and signs.
- A tag of which nobody has said yet whether it is a person has `tag=`. That link goes on working once it is answered.
- Above several vaults stands a page of its own, in the folder around them. There, `vault=` says which one is meant:
  `index.html#vault=Home%20Videos&person=Ana%20Cruz`.
- What is not there, the page says.

The page is `index.html`, or `qvideo.html` where the folder already had an `index.html` of its own. The Python calls give links that are
right in either case.

## The people file

`.qvideo/people.json` is for a program that knows people. It is that program's own file: qvideo only reads it, at each import and scan. The call
`write_people` writes it, and shows it at once.

```json
{
  "people_version": 1,
  "back": {"name": "My box", "link": "../../index.html"},
  "people": [
    {"name": "Ana Cruz Prado", "names": ["Ana Cruz", "Aninhas"], "link": "../../people/ana.html"}
  ]
}
```

- `name` is needed. `names`, their other names, and `link`, a page about them, are not. A name belongs to one person only.
- In home videos, everyone in it is a person: a tag with one of their names is theirs, and is shown as `name`. What the owner of the vault said in
  `tags.yaml` comes first, so a name that they call a subject stays one.
- In entertainment the people mean nothing, as an artist is no person of home videos. Give an empty list there, and the way back.
- `back` is the way back from the page to what the vault is part of: its name, and a link. It stands above the vault's name. A path to a page about someone is called after the vault
  it leads into when it says one (`#vault=…`), and else after the way back.
- A link is a web address, or a path from the vault's folder, written as in a web page (`%23` for a `#`). Anything else is refused.
- `qvideo serve` serves only the vault, or the folder with several. A link that leads out of it is left out there.

The answers of the owner, `tags.yaml` and `names.yaml`, are described in the
[Rules](<(2026-12-29) qvideo Rules.md#7-people-and-subjects>). A program changes them with the calls `say`, `same`, `different`, `choose` and `write_links`.

## The Python calls

Everything is in `qvideo.commands`. Other modules may change at any time.

```python
from qvideo import commands

root = "My box/Home Videos"
said = commands.take_in(root, "/Volumes/OLD DISK/Videos", purpose="home", progress=lambda what, total, done, name: None)
print(len(said.of("transferred")), "came in")

commands.prepare(root)  # the pictures of each, for the page

commands.write_people(root, [commands.Person("Ana Cruz", ("Aninhas",), "../People/Ana Cruz.html")], commands.Back("My box", "../index.html"))
commands.say(root, subjects=["Lake House"])

for one in commands.tags(root):
    print(one.name, one.kind, one.videos, one.link)
```

Almost every call takes `root`, the vault's folder, first. It opens the vault, closes it again, and prints nothing.

**What the command does:**

| Call | What it does | Gives back |
|---|---|---|
| `take_in(root, source, purpose=None, move=None, dry_run=False, …, **settings)` | what `qvideo import` does: takes in the videos of the folder or file `source`, each only once. A vault is made if there is none, and then `purpose` has to be said: `"entertainment"` or `"home"`. `move=True` removes each original once its copy is checked; left out, the vault's own setting decides. `dry_run=True` only says what would happen. With `only`, a list of files in the folder `source`, just these come in, each with its sidecar and its subtitles: for a program that knows which of its files are videos of their own. A picture beside one stays where it is, and none is taken for the clip of a photo | `Result` |
| `use_in_place(root, purpose=None, …, **settings)` | what `qvideo import --in-place` does: a folder of videos becomes a vault where it lies, and nothing in it is touched | `Report` |
| `scan(root, …)` | what `qvideo scan` does: brings the vault in step with its files | `Report` |
| `rebuild(root, …)` | what `qvideo rebuild` does: makes a lost or broken database again | `Report` |
| `prepare(root, …)` | makes the still and the strip of every video that has none yet, and hears how loud entertainment is, so that all play at an even volume. The command does it after each import, scan and rebuild; here it is a call of its own, as it takes long | `Prepared` |
| `look_up(root, again=False, …)` | what `qvideo lookup` does, which the command also does after each import, scan and rebuild of entertainment: asks MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about the artists who are new. Only names, titles and numbers are sent. MusicBrainz is asked once a second. What is found comes onto the page meanwhile, about once a minute, and the vault is in use for that moment. With `look_up: off` in the vault's settings nobody is asked, and never about home videos | `found`, `to_check`, `nobody`, `together` (several artists credited as one), `waiting`, `troubles`, `stopped` |
| `Server(root, port=None, read_only=False)` | what `qvideo serve` does, for a vault or a folder with several. Use it in a `with`, and call its `serve_forever()`; `address` is where the page is, and `shutdown()`, from another thread, ends it | |
| `Player(read_only=False, around=False)` | the page for a program that has a server of its own. See below | |
| `media_type(file)` | what a browser calls a video file, by its first bytes: the same on every computer | such as `video/mp4`; `None` for any other file |

**In a server of your own,** at any address on it. Make one `Player` and keep it; several threads may ask it at once.

- `player.page(folder, address)` gives the page of a vault, or the one above the vaults in a folder, as it is to be sent: `file`, its name in
  that folder, `body`, and `policy`, the `Content-Security-Policy` to send with it. `address` is where the folder is served, with a `/` at the end, such
  as `http://127.0.0.1:8000/videos/`. `None` when there is no page.
- The page sends what a person does to `.qvideo/changes` in the vault's folder, with `POST`, as JSON of up to `LARGEST_CHANGE` bytes.
  `player.change(vault, body)` does it and gives the status and the JSON to answer with. With `read_only=True` nothing is changed, and the page
  knows. Opening a file in the computer's own player goes on working.
- Links that lead out of the folder, such as the way back, are left out of a page that is served, as nothing may be there. `around=True` says that your
  server gives out what the vaults are part of too, and keeps them.
- Your server gives out the files. Of `.qvideo`, only the folders in `OPEN`, and above the vaults `page/app` and `library.js`; the database, the settings and
  the logs are private. `media_type(file)` says what a browser calls a video. Answer requests for a part of a file (`Range`), or there is no
  going to a place in a video.
- **Look at who asks.** Take a change only when its `Origin` is your own address, and answer no other site.

**A whole vault:**

| Call | What it does | Gives back |
|---|---|---|
| `copy_vault(source, root, move=False, dry_run=False, …)` | brings the vault in `source` to the folder `root`, as it is: videos, playlists, stars, plays, texts, pictures, answers and settings. Each file is checked against its original, and nothing is read, made or looked up again. `root` has nothing in it, and gives the vault its name. With `move=True` the folder is renamed, or, to another disk, each original is deleted once its copy is checked. `dry_run=True` only says what would come and how much room it takes, also when there is not enough | `Copied` |
| `page_above(folder)` | makes the page above the vaults in a folder, or brings it up to date. qvideo does it by itself as soon as there are two vaults; this does it for one too, and keeps it from then on. When no vault is left, the page goes | where the page is, or `None` |

A vault that was stopped on its way is no vault yet, and the same call goes on from there. One that is used where it lies, because another
program keeps the folder, can only be copied: its videos, what belongs to them, its playlists and `.qvideo` come, and the other
program's own files do not.

**Artists: who is who,** in vaults for entertainment:

| Call | What it does | Gives back |
|---|---|---|
| `probable(root)` | artists that are perhaps one | a list of `Pair` |
| `same(root, shown, other)` | these two are one, to be shown as the first | |
| `different(root, one, other)` | these two are not | |
| `to_check(root)` | those of whom the sources know several | a list of `Unsure` |
| `missing(root)` | those without a photo or without a text, by the alphabet, and why | a list of `Missing` |
| `choose(root, name, who)` | the candidate with this `id` is meant, or with `None` nobody. The next `look_up` asks about that one | |
| `write_links(root, links)` | the pages elsewhere of each artist in `links`, a list for each. Names that are not given keep theirs; an empty list takes them away. A page at MusicBrainz or Wikidata, which says who is meant, always stays | |
| `learn(root, found_out)` | takes over what another program found out about artists: what `qaudio.commands.found_out(…)` gives of a vault of music. Only of artists of whom nothing is known here yet, and who are not said to be somebody else. The sources are not asked about them again | how many it was |

**Home videos: who and what is in them:**

| Call | What it does | Gives back |
|---|---|---|
| `tags(root)` | every person, every subject, and every tag that waits for an answer, those of the most videos first | a list of `Tag` |
| `say(root, people=(), subjects=(), none=(), same=None, unanswered=())` | answers for as many tags as you like: these are people, these are something else, such as a place, and these are no tags at all. `same`, such as `{"Aninhas": "Ana Cruz"}`, says that the first is the second. `unanswered` takes back what was said of these. No file is renamed or read again | |
| `read_people(root)` | what `write_people` wrote last | `people`, a tuple of `Person`, and `back`, a `Back` or `None` |
| `appearances(root, latest=12)` | for every person: the days they are on, with how many videos, and their latest videos | a list of `Appearances` |
| `tag_key(name)` | how names are compared: two that give the same are one tag | a text |
| `write_people(root, people, back)` | writes the people file: a list of `Person(name, names, link)`, all that you know, and the way back, a `Back(name, link)` or `None` | whether that is something else than before |

**What is in a vault:**

| Call | What it does | Gives back |
|---|---|---|
| `vaults(folder)` | the vaults directly inside a folder | a list of paths |
| `page(root)` | where the page of a vault, or of the folder around several, is | a path, or `None` |
| `about(root)` | what the vault holds | `About` |
| `artists(root)` | every artist and every guest, those of the most videos first | a list of `Artist` |
| `videos(root, by=None, tag=None)` | all videos by their dates; or those that an artist has a part in, or those of a person or a subject | a list of `Video` |

**Playlists:**

| Call | What it does | Gives back |
|---|---|---|
| `add_playlist(root, title, videos, note="")` | makes a playlist of these videos, given by their `fingerprint`, in this order. Told the same twice, it is there once; another one of its name gets a file of its own | its file, as a path from the vault's folder |

**Undoing an import:**

| Call | What it does | Gives back |
|---|---|---|
| `imports(root)` | every import of which something is here, the first one first | a list of `Import` |
| `take_back(root, number, to, …)` | takes what this import brought out of the vault, into the folder `to`, in folders as they were. Nothing is deleted, so an import that moved its files can be taken back too. Everything else stays: other files, texts, stars and plays. Should a file come in again, its stars and plays are there again | `taken`, `missing`, `failed`, `stopped` |
| `remove_vault(root, files, imports=())` | deletes a vault that your program brought in: the `files` that came with it, as paths from its folder, every video of these `imports` wherever it lies now, and what qvideo made for it (its page, playlists, texts and the pictures it fetched). A file that somebody put there themselves stays, and so does the folder then. It also takes away what a stopped `copy_vault` left. **The files are gone for good**: do it only to what you copied there yourself, and ask first | `Removed` |
| `by_person(root)` | what a person did in a vault, as a mark each for `plays`, `stars`, `playlists`, `names` (who the artists are), `tags` (who and what is in the videos) and `notes`. A mark changes once they do more: keep them after an import, and you can say before a vault goes that it was used since. What `write_people` wrote is not among them | a dict |

**The long ones,** those with a `…` above, also take:

- `workers`: how many files to work on at once. Left out, one for each processor core but one.
- `progress(what, total, done, name)`: called after every few files, from the thread that made the call. `what` is what is being done,
  such as `reading` or `copying`; one call goes through several. Where a file can be large, `total` and `done` count bytes.
- `cancelled()`: asked after every few files. When it says true, the work ends there and the result has `stopped` set. What was done is
  complete, and the same call goes on from there. A `rebuild` that is stopped leaves the database as it was.

**Settings** are for a new vault, and are ignored when there is one: `language`, `loudness`, `look_up`, and the others that
`.qvideo/vault.yaml` lists.

**What they give back:**

- `Result`: `outcomes`, a list of `Outcome(source, outcome, action, destination, reason, …)`, where `outcome` is `transferred`, `skipped` or
  `failed`; `of("failed")` gives those of one kind. After a dry run each also has `by`, the first artist, `year`, and `tagged`, the tags of a home
  video. Also `videos` and `bytes` that were to come, `needed` and `free`, the bytes of room, `log`, `stopped` and `dry_run`.
- `Report`: `added`, `changed`, `moved`, `filed`, `missing`, `found_again`, `left`, `failed`, `stopped`, `log`. It counts as false when nothing is
  different. Paths start from the vault.
- `Prepared`: `pictures`, how many videos have theirs now; `measured`, how many were heard; `failed`, how many show no picture; and `stopped`.
- `Copied`: `files` and `bytes`, all that comes; `needed` and `free`, the bytes of room it still takes and there are; `renamed`, when the folder was moved as one;
  `failed`, a list of `(path, why)`; `originals_removed` and `stopped`.
- `About`: `id` (every copy of a vault has the same), `title`, `purpose` (`entertainment`, `home`, or what a person called it) and `kind`, the same in words, `centre` (what everything goes by: `artist` or `day`), `words` (what a
  `video` and its `centre` are called: one, and several), `years` (the first and the last, or `None`), `months` (how many are of each: `2004-07`, or `1994` where no more is known), `in_place`, `looks_up` (whether the sources are asked about its artists), `videos`, `seconds` and `bytes` of all of them, `artists` (with a video of their own), `people`, `subjects`, `unanswered` (tags of
  which nobody has said what they are), `undated` (videos without a year), `playlists`, `missing` (videos whose files were not there at the last scan) and `page`.
- `Artist`: `name` to show, `names` as the files have them, `videos` (how many), `guest` (in how many of those they are only a guest), `picture`, `link` to them on the page, `pages` elsewhere, and `key`, how the name is compared: an artist with the same one in another vault, or in one of qaudio, is called the same.
- `Tag`: `name` to show, `names` as the files have them, `kind` (`person`, `subject`, or `None` while nobody has said it), `said_by` (`owner`, `file` for a field for people or for keywords in a file, or `program` for the people file), `videos` (how many), `still` of the
  latest of them, `link` to it on the page, and `page`, theirs from the people file.
- `Appearances`: `name` and `names` as in `Tag`, `days`, `latest` (each a `Video`, the latest first) and `link`, to all of theirs on the page. A `Day` has its `date`, as much as is known of it, or `""` for those without one,
  which come last; `videos`, how many; and `link`, to theirs of that day.
- `Video`: `fingerprint`, `file` (a SHA-256 of the whole file, another one once something is written into it), `path`, `title`, `note` (what else its name says, such as `Live`), `caption`, `by` (the artists) and `guests`, `people`, `subjects` and `tags` (those that wait for an answer), `date` (`1994`, `1994-07` or `1994-07-04`, as much as is known) and `time`, where it was taken; `place` in words, `seconds`, `added`,
  `plays`, `last_played`, `stars`, `browser` (whether browsers play it: `yes`, `some` or `no`), `still` and `link`. `added` and `last_played` are UTC. Paths and links start from the vault. Pictures have up to 1,280 pixels.
- `Import`: `number`, `how` (`copy`, `move`, `in place`, or `scan` for what somebody put there by hand), `source`, `started`, `finished` and how many `videos` of it are here.
- `Removed`: `files`, how many went; `left`, the paths of those that stay, as somebody put them there; `failed`, a list of `(path, why)`. While something failed
  it is still a vault, and the same call goes on.
- `Unsure`: `name` and `candidates`, each with an `id` and what else the source says of them.
- `Missing`: `name`, `videos`, how many are theirs, and why there is no `photo` and no `text`; `None` when there is one. Why is
  one word: `check` (several have the name, or none of their songs is here: only a person can say), `left` (a source did not answer),
  `waiting` (not asked about yet), `off` (looking up is turned off), `none` (found, and there is none that is free), `nobody` (the source does
  not know them), `together` (several artists, credited as one), `gone` (it was taken away), `leave` (a person said that nobody is meant).
- `Pair`: `one`, the name used more, `other`, and `uses`, how often each is used.

**Errors.** `QvideoError` says in a sentence what a person can put right: a folder that is not there, a setting that does not exist, a link
that cannot be one. `Busy`, one kind of it, means that another qvideo is working on the vault; looking at it is always possible. A file that
fails does not end the work: it is in the result.

## The database

`.qvideo/data/qvideo.db` is an ordinary SQLite file, and any program may read it. The view `cx_video_overview` has one line for each
video, and is a good place to begin. Only qvideo should write to it: what people make is also kept in files of its own, and the page
has files to keep in step. Its tables are described in the [Schema](<(2026-12-29) qvideo Schema.md>).
