{{title}}
A library of photos and videos

If you have found this folder and wonder what it is, this is for you. You
need no special program to use it.


THE PHOTOS

The photos and videos are in the folder that holds this one (.qfoto).
They are ordinary files. They are filed by the year and the month they were
taken, such as {{example}}, and named by their date and time; any that
were here before are where they were. Undated holds those that do not say when
they were taken.

To look through them, open index.html (or qfoto.html, if there is one), in
the same folder as the photos, in any web browser. It is a gallery with a
search, albums and a map. It works without the internet, and with nothing
installed.


COPYING IT

Copy the whole folder, this one included. Many computers hide a folder whose
name begins with a dot, but copy it with the rest. Only the photos themselves
cannot be made again: if you must choose, save them first, then albums.yaml.


WHAT IS IN THIS FOLDER

  data/qfoto.db  what is known about the photos: when, where, who, captions
  data/          beside it, what helps to make it again
  albums.yaml    the albums, as text
  people.yaml    which names are one person, as text, if someone wrote it
  library.yaml   the settings, as text
  thumbs/        small copies of the photos, for the gallery
  faces/         the faces named in the photos, in folders as they are tagged
  gallery/       the gallery's own files
  logs/          what was brought in, and when
  lock           empty; it keeps two programs from working here at once

The three files that end in .yaml were written by the owner's choices, and
the logs are a record. The rest can be made again from the photos, by the
program that made this folder.


THE DATABASE

What the photos say about themselves is written inside each of them, where
many programs can read it. data/qfoto.db holds the same, in one place. It is
an SQLite database, one of the most widely used forms there is, and free
programs open it: DB Browser for SQLite, for one, or the command sqlite3.

These are questions to ask it. Every photo, the newest first:

  SELECT file_path, cx_date_taken, cx_caption, people, cx_city, cx_country
  FROM cx_photo_overview
  ORDER BY cx_date_taken DESC;

The photos of one year:

  SELECT file_path, cx_caption
  FROM cx_photo_overview
  WHERE cx_date_taken LIKE '2023%';

Who is in the photos, and in how many:

  SELECT person_name, count(*) AS photos
  FROM cx_photo_person JOIN cx_person USING (person_id)
  GROUP BY person_name
  ORDER BY photos DESC;

The places:

  SELECT cx_country, cx_city, count(*) AS photos
  FROM cx_photo
  GROUP BY cx_country, cx_city
  ORDER BY photos DESC;

What each table and column means is written in the database too:

  SELECT sql FROM sqlite_schema
  WHERE name = 'cx_photo';

A file_path begins at the folder that holds the photos. A date is written
year-month-day, as the clock of the camera showed it, and only as much of it
as is known: 1975 is a photo of that year.


THE PROGRAM

This folder was made by qfoto, a free and open source program:
https://github.com/tonyknight/qfoto. The photos, the gallery and the database
do not need it. It brings in more photos, and lets albums be changed.

You may write in this file, such as who is who. qfoto wrote it once, and
leaves it as it is.
