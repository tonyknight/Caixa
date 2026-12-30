# Caixa test fixtures

Caixa's tests use the same synthetic fixture family as Chattr. The builders live with Chattr, so
Chattr can run its own tests on its own:

- **Builders and documentation:** [`tools/chattr/tests/fixtures/`](../../tools/chattr/tests/fixtures/README.md)
- **Entry point:** `fixtures.build_all(out_dir)` (also available as the `fixture_family` pytest
  fixture in `tools/chattr/tests/conftest.py`)

Caixa-specific fixtures, such as master-database scenarios, go in this folder as later tickets
need them. Never add real personal data.

## The PDF family

PDFs are Caixa's own domain, so their builders live here: [`pdf_family.py`](pdf_family.py).
`build_pdf_family(out_dir)` (the `pdf_family` pytest fixture) writes every PDF with PyMuPDF and
an `answers.json` with what is known about each: the class of every page (`text`, `needs_ocr`,
`ocr_layer`, `broken_text`, `blank`), the document's type, title, author and naming date, its key
fields, the words a search must find and where, and whether its filename contradicts it.

- Digital, scanned (pictures at 200 dpi without text), mixed, a good and a poor OCR layer, a page
  whose text extracts to garbage, a rotated narrow receipt and a blank page; English and
  Portuguese.
- Descriptive (`2024-11 Banco Atlântico Checking Statement.pdf`), uninformative (`scan_00482.pdf`,
  `Document1.pdf`, `download.pdf`) and misleading (`2022 Car Insurance.pdf`, really a 2024
  electricity bill) filenames; wrong properties (`2023 Property Tax Bill.pdf`).
- Files an import must survive: a password-locked statement (`PASSWORD`), a policy with only an
  owner password, a damaged scan (MuPDF repairs it into an empty page), a text file named `.pdf`,
  an exact copy in `Arquivo/2024/`, the same statement saved again with different bytes, and a
  `notes.txt`. `zip_family(folder, zip_path)` zips the folder.

People are the synthetic family's; institutions are invented. Two builds are byte-identical except
the encrypted files.

## The note vaults

Obsidian vaults for the Obsidian project: [`note_vaults.py`](note_vaults.py), made by code each time, since a repository
inside a repository, and names with accents, do not travel well.

- `folder(at)`: a small vault of Maria Costa's, with every rule of the project's *Rules* in it, and files that stay out.
  `LINKS` says where each link leads.
- `repository(at)`: the same vault with a past: a note renamed into a folder, one removed, a branch by Rui, a merge.
- `hostile(at)`: notes that would run, load or send something, in a repository whose settings run programs.
- `large(at)`, `large_history(at)`: 10,000 notes of 3 KB, as a folder, and with 1,500 commits.

## The social family

Facebook and Instagram exports for the Social project: [`social_family.py`](social_family.py).
`build_social_family(out_dir)` (the `social_family` pytest fixture) writes, for Maria Costa:

- **A Facebook export** (folder and zip), shaped as the maintainer's export guide describes:
  photo posts with one and three pictures, a check-in with a picture and one without, a shared
  memory showing an earlier post's picture, a cross-post from Instagram, a video post; and what is
  left out (a status, a post via Twitter, a link-share, a reshare with someone else's picture, a
  post on Ana's timeline, a post on a page). Seven albums, among them two named *Summer* (2017 and
  2019) and *João's 40th Aniversário*; a picture in an album and in no post; uncategorized photos;
  a video in no post. Pictures as JPEG, HEIC, PNG, WebP, AVIF and GIF; GPS and a taken time before
  its post; comments, likes, friends, a removed friend, the owner's profile and a Messenger thread.
- **A newer Facebook export**, a year later: two more posts and the first post's caption edited.
- **An Instagram export** (folder and zip): posts in both schemas (`posts.json` with
  `label_values`, `posts_1.json` with `media`), a carousel, GPS, a tagged user, a cross-post to
  Facebook, a video, stories, an archived post, a profile picture, a repost (left out), comments,
  likes, followers, following and a direct-message thread.

`SocialFamily.expected` says what each export holds (posts kept, left out by kind, pictures,
videos, albums, tags, friends, followers, stories), so tests compare with what was built. Text is
double-encoded as Meta writes it; IP addresses are from the documentation ranges; the friends
Beatriz Lima and Carlos Mendes are invented and match no identity.
