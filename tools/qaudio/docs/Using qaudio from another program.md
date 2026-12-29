# Using qaudio from another program

qaudio keeps audio in **vaults**: folders in which every file lies where a person would look for it, with what is known about them
beside them, in `.qaudio/`. Another program can put audio in, link to it, say who the people are, and read everything qaudio knows.
[Caixa](https://github.com/tonyknight/caixa) is to do all of that.

This page lists what such a program may rely on. Each part is a promise, and qaudio's tests use each one the way another program
would (`tests/test_commands.py`, `tests/browser/elsewhere.test.mjs`).

| Promise | A change is announced by |
|---|---|
| [The lasting links](#the-lasting-links) | a new version of qaudio (see below) |
| [The names file](#the-names-file) | a new version of qaudio |
| [The Python calls](#the-python-calls) | a new version of qaudio |
| [The database](#the-database) | `schema_version` in its table `cx_vault` |

**Versions.** `qaudio.__version__` has three numbers. A change that could break a program which relies on this page raises the first, and
is described in the release. While the first is 0, it raises the second. Additions, such as another value in a result, raise neither, so
a program should not mind values it does not know.

## The lasting links

```text
index.html#recording=ba7816bf8f01cfea
index.html#artist=Rui%20Prado
index.html#album=Night%20Ferry&artist=The%20Paper%20Lanterns
index.html#show=The%20Harbour%20Watch
index.html#q=year:1976%20genre:folk
```

They open the page at a recording, someone, an album, a show or a search, from the folder and when it is served.

- What comes after `recording=` is the **fingerprint** of its sound: a SHA-256 of the sound alone, in small letters. The first 16
  characters are enough, and all 64 are fine too. The link goes on working after the file is moved, renamed or tagged anew, and after the
  database is lost and made again.
- Names are found as they are compared: without capitals, accents, signs, and `The` in front.
- Above several vaults stands a page of its own, in the folder around them. There, `vault=` says which one is meant:
  `index.html#vault=Radio&show=The%20Harbour%20Watch`.
- What is not there, the page says.

The page is `index.html`, or `qaudio.html` where the folder already had an `index.html` of its own. The Python calls give links that are
right in either case.

## The names file

`.qaudio/names.yaml` says who is who. A person may write it, and so may a program. All of it is described in the
[Rules](<(2026-12-25) qaudio Rules.md#6-names-of-people-bands-and-shows>). Two of its parts are for programs:

```yaml
# A page elsewhere about someone, or several.
links:
  Rui Prado: ../../People/Rui Prado.html
# The way back to what this vault is part of: its name, and a link.
back:
  name: Caixa
  link: ../index.html
```

- A link is a web address, or a path from the vault's folder, written as in a web page (`%23` for a `#`). Anything else is refused.
- The links stand beneath a name on the page, and the way back above the vault's name. A path is called after the vault it leads into when it says one
  (`#vault=…`), and else after the way back.
- `qaudio serve` serves only the vault, or the folder with several. A link that leads out of it is left out there.
- qaudio reads the file at each import and scan. The call `write_links` changes these two parts, and shows them at once.

## The Python calls

Everything is in `qaudio.commands`. Other modules may change at any time.

```python
from qaudio import commands

said = commands.take_in("My box/Music", "/Volumes/OLD DISK/Music", progress=lambda what, total, done, name: None)
print(len(said.of("transferred")), "came in")

commands.measure("My box/Music")  # how loud each is, so that all play alike
commands.look_up("My box/Music")  # artists and albums, with texts and pictures

for one in commands.everyone("My box/Music"):
    print(one.name, one.recordings, one.link)

commands.write_links("My box/Music", {"Rui Prado": ["../../People/Rui Prado.html"]}, commands.Back("My box", "../index.html"))
```

Almost every call takes `root`, the vault's folder, first. It opens the vault, closes it again, and prints nothing.

**What the command does:**

| Call | What it does | Gives back |
|---|---|---|
| `take_in(root, source, purpose="music", move=None, dry_run=False, …, **settings)` | what `qaudio import` does: takes in the audio of the folder or file `source`, each only once. A vault is made if there is none. `move=True` removes each original once its copy is checked; left out, the vault's own setting decides. `dry_run=True` only says what would happen | `Result` |
| `use_in_place(root, purpose="music", …, **settings)` | what `qaudio import --in-place` does: a folder of audio becomes a vault where it lies, and nothing in it is touched | `Report` |
| `scan(root, …)` | what `qaudio scan` does: brings the vault in step with its files | `Report` |
| `rebuild(root, …)` | what `qaudio rebuild` does: makes a lost or broken database again | `Report` |
| `measure(root, …)` | hears how loud everything is that was not heard yet, so that all play at an even volume. The command does it after each import, scan and rebuild; here it is a call of its own, and needs FFmpeg | `measured`, `stopped`, and `waiting`: how many could not be heard as FFmpeg is not installed |
| `look_up(root, again=False, …)` | what `qaudio lookup` does, which the command also does after each import, scan and rebuild: asks MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about those who are new. Only names, titles and numbers are sent. MusicBrainz is asked once a second. What is found comes onto the page meanwhile, about once a minute, and the vault is in use for that moment. With `look_up: off` in the vault's settings nobody is asked | `found`, `to_check`, `nobody`, `together` (several artists credited as one), `waiting`, `troubles`, `stopped` |
| `history(root, file)` | what `qaudio history` does: takes over plays, stars and playlists from the file that Apple Music or iTunes exports | `songs`, `found`, `lost`, `there` |
| `Server(root, port=None, read_only=False)` | what `qaudio serve` does, for a vault or a folder with several. Use it in a `with`, and call its `serve_forever()`; `address` is where the page is, and `shutdown()`, from another thread, ends it | |
| `Player(read_only=False, around=False)` | the player for a program that has a server of its own. See below | |
| `media_type(file)` | what a browser calls a file of audio, by its first bytes: the same on every computer | such as `audio/mpeg`; `None` for any other file |

**In a server of your own,** at any address on it. Make one `Player` and keep it; several threads may ask it at once.

- `player.page(folder, address)` gives the page of a vault, or the one above the vaults in a folder, as it is to be sent: `file`, its name in
  that folder, `body`, and `policy`, the `Content-Security-Policy` to send with it. `address` is where the folder is served, with a `/` at the end, such
  as `http://127.0.0.1:8000/music/`. `None` when there is no page.
- The page sends what a person does to `.qaudio/changes` in the vault's folder, with `POST`, as JSON of up to `LARGEST_CHANGE` bytes.
  `player.change(vault, body)` keeps it and gives the status and the JSON to answer with. With `read_only=True` nothing is changed, and the page
  knows.
- Links that lead out of the folder, such as the way back, are left out of a page that is served, as nothing may be there. `around=True` says that your
  server gives out what the vaults are part of too, and keeps them.
- Your server gives out the files. Of `.qaudio`, only the folders in `OPEN`, and above the vaults `page/app` and `library.js`; the database, the settings and
  the logs are private. `media_type(file)` says what a browser calls a file of audio. Answer requests for a part of a file (`Range`), or there is no
  going to a place in a song.
- **Look at who asks.** Take a change only when its `Origin` is your own address, and answer no other site.

**A whole vault:**

| Call | What it does | Gives back |
|---|---|---|
| `copy_vault(source, root, move=False, dry_run=False, …)` | brings the vault in `source` to the folder `root`, as it is: audio, playlists, stars, plays, texts, pictures, names and settings. Each file is checked against its original, and nothing is read, heard or looked up again. `root` has nothing in it, and gives the vault its name. With `move=True` the folder is renamed, or, to another disk, each original is deleted once its copy is checked. `dry_run=True` only says what would come and how much room it takes, also when there is not enough | `Copied` |
| `page_above(folder)` | makes the page above the vaults in a folder, or brings it up to date. qaudio does it by itself as soon as there are two vaults; this does it for one too, and keeps it from then on. When no vault is left, the page goes | where the page is, or `None` |

A vault that was stopped on its way is no vault yet, and the same call goes on from there. One that is used where it lies, because another
program keeps the folder, can only be copied: its recordings, what lies beside them, its playlists and `.qaudio` come, and the other
program's own files do not.

**Who is who:**

| Call | What it does | Gives back |
|---|---|---|
| `probable(root)` | names that are probably one | a list of `Pair` |
| `same(root, shown, other)` | these two are one, to be shown as the first | |
| `different(root, one, other)` | these two are not | |
| `to_check(root)` | those of whom the sources know several | a list of `Unsure` |
| `missing(root)` | those without a photo or without a text, by the alphabet, and why | a list of `Missing` |
| `choose(root, name, who)` | the candidate with this `id` is meant, or with `None` nobody. The next `look_up` asks about that one | |
| `write_links(root, links, back)` | the pages elsewhere of each name in `links`, a list for each, and the way back: a `Back(name, link)` or `None`. Names that are not given keep theirs; an empty list takes them away. A page at MusicBrainz or Wikidata, which says who is meant, always stays | |

**What is in a vault:**

| Call | What it does | Gives back |
|---|---|---|
| `vaults(folder)` | the vaults directly inside a folder | a list of paths |
| `page(root)` | where the page of a vault, or of the folder around several, is | a path, or `None` |
| `about(root)` | what the vault holds | `About` |
| `everyone(root)` | everyone with a part in it, those on most recordings first | a list of `Someone` |
| `found_out(root)` | every artist whom a look-up found, for a program that would ask the sources the same, such as qvideo. Nobody is asked anything | a list of `FoundOut`: `key`, what was `said`, and the file of the `picture`, or `None` |
| `albums(root)` | its albums, by whose they are | a list of `Album` |
| `recordings(root, name=None)` | all recordings by their dates, or those someone has a part in | a list of `Recording` |

**Undoing an import:**

| Call | What it does | Gives back |
|---|---|---|
| `imports(root)` | every import of which something is here, the first one first | a list of `Import` |
| `take_back(root, number, to, …)` | takes what this import brought out of the vault, into the folder `to`, in folders as they were. Nothing is deleted, so an import that moved its files can be taken back too. Everything else stays: other files, texts, pictures, stars and plays. Should a file come in again, its stars and plays are there again | `taken`, `missing`, `failed`, `stopped` |
| `remove_vault(root, files, imports=())` | deletes a vault that your program brought in: the `files` that came with it, as paths from its folder, every recording of these `imports` wherever it lies now, and what qaudio made for it (its page, playlists, texts and the pictures it fetched). A file that somebody put there themselves stays, and so does the folder then. It also takes away what a stopped `copy_vault` left. **The files are gone for good**: do it only to what you copied there yourself, and ask first | `Removed` |
| `by_person(root)` | what a person did in a vault, as a mark each for `plays`, `stars`, `playlists`, `names` (who is who) and `notes`. A mark changes once they do more: keep them after an import, and you can say before a vault goes that it was used since | a dict |

**The long ones,** those with a `…` above, also take:

- `workers`: how many files to work on at once. Left out, one for each processor core but one.
- `progress(what, total, done, name)`: called after every few files, from the thread that made the call. `what` is what is being done,
  such as `reading` or `copying`; one call goes through several.
- `cancelled()`: asked after every few files. When it says true, the work ends there and the result has `stopped` set. What was done is
  complete, and the same call goes on from there. A `rebuild` that is stopped leaves the database as it was.

**Settings** are for a new vault, and are ignored when there is one: `language`, `loudness`, `look_up`, and the others that
`.qaudio/vault.yaml` lists.

**What they give back:**

- `Result`: `outcomes`, a list of `Outcome(source, outcome, action, destination, reason, …)`, where `outcome` is `transferred`, `skipped` or
  `failed`; `of("failed")` gives those of one kind. A dry run also says whose each file is that would come (`by`, the artist or the show), and its
  `album` and `year`; what no tag says is empty. Also `log`, `stopped` and `dry_run`.
- `Report`: `added`, `changed`, `moved`, `filed`, `missing`, `found_again`, `left`, `failed`, `stopped`, `log`. It counts as false when nothing is
  different. Paths start from the vault.
- `Copied`: `files` and `bytes`, all that comes; `needed` and `free`, the bytes of room it still takes and there are; `renamed`, when the folder was moved as one;
  `failed`, a list of `(path, why)`; `originals_removed` and `stopped`.
- `About`: `id` (every copy of a vault has the same), `title`, `purpose` (`music`, `spoken`, or what a person called it) and `kind`, the same in words, `words` (what a
  `recording` and its `centre`, such as an artist, are called: one, and several), `years` (the first and the last, or `None`), `months` (how many are of each: `1942-06`, or `1976` where no more is known), `in_place`, `looks_up` (whether its settings let the sources be asked), `recordings`, `seconds` and `bytes` of all of them, `names` (artists, or shows), `albums`,
  `playlists`, `missing` (recordings whose files were not there at the last scan) and `page`.
- `Someone`: `name` to show, `names` as the files have them, `roles` (what they did, such as `artist`, `composer` or `cast`), `recordings` (how many), `albums` of
  their own, `picture`, `link` to them on the page, `pages` elsewhere, from the names file, and `key`, how the name is compared: someone with the
  same one in another vault, or in one of qvideo, is called the same.
- `Album`: `title`, `by` (whose it is; `None` when it is of many, or not known), `year` (when it first came out), `recordings` (how many), `cover` and `link` to it on the page.
- `Recording`: `fingerprint`, `path`, `title`, `by` (the artists, or the show), `album`, `date` (`1976`, `1976-04` or `1976-04-02`, as much as is known), `seconds`, `added`,
  `plays`, `last_played`, `stars`, `cover` and `link`. Times are UTC. Paths and links start from the vault. Pictures have up to 1,000 pixels.
- `Import`: `number`, `how` (`copy`, `move`, `in place`, or `scan` for what somebody put there by hand), `source`, `started`, `finished` and how many `recordings` of it are here.
- `Removed`: `files`, how many went; `left`, the paths of those that stay, as somebody put them there; `failed`, a list of `(path, why)`. While something failed
  it is still a vault, and the same call goes on.
- `Unsure`: `kind`, `name` and `candidates`, each with an `id` and what else the source says of them.
- `Missing`: `kind` and `name`, `recordings`, how many are theirs, and why there is no `photo` and no `text`; `None` when there is one. Why is
  one word: `check` (several have the name, or none of their albums is here: only a person can say), `left` (a source did not answer),
  `waiting` (not asked about yet), `off` (looking up is turned off), `none` (found, and there is none that is free), `nobody` (the source does
  not know them), `few` (only on albums of others, and their songs do not tell who they are), `together` (several artists, credited as one), `gone` (it was taken away), `leave` (a person said that nobody is meant).
- `Pair`: `one`, the name used more, `other`, and `uses`, how often each is used.

**Errors.** `QaudioError` says in a sentence what a person can put right: a folder that is not there, a setting that does not exist, a link
that cannot be one. `Busy`, one kind of it, means that another qaudio is working on the vault; looking at it is always possible. A file that
fails does not end the work: it is in the result.

## The database

`.qaudio/data/qaudio.db` is an ordinary SQLite file, and any program may read it. The view `cx_recording_overview` has one line for each
recording, and is a good place to begin. Only qaudio should write to it: what people make is also kept in files of its own, and the page
has files to keep in step. Its tables are described in the [Schema](<(2026-12-25) qaudio Schema.md>).
