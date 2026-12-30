---
hierarchy:
- Istanbul
- Obsidian
last_reviewed: 2026-12-30
focus: "Exactly how a vault's notes are read: what comes in, links, tags, properties, dates, text, drawing, and what a repository's changes mean"
---

# Obsidian Rules

A companion to the Requirements, which win where the two differ. Each line of a table here has a test.

What is said of Obsidian comes from its own help (published on 2026-12-27). Where the help is silent, the rule is Caixa's own and is
marked **(ours)**.

## 1. What comes in

| In the vault | |
|---|---|
| `Boat.md`, `Projects/Boat.MD` | a note |
| `.obsidian/plugins/x/README.md`, `.trash/Old.md`, `Projects/.draft.md` | stays out: a part of its path begins with a dot |
| a link of the file system that ends in `.md` | stays out |
| `.Boat.md.icloud`, which a Mac keeps in place of a note that is only in iCloud | cannot be read this time (section 11), and is named **(ours)** |
| `boat.jpg`, `Plan.canvas`, `Books.base`, `Boat.markdown` | stays out, and is counted by its ending |

- A note's **path** is where it lies in the vault, with `/` between folders. Its **address** is the path without `.md`.
- Its **title** is the name of its file without `.md`, as in Obsidian.
- **Names are compared** (ours) without regard to capitals, and to how an accent is encoded: `Água` typed on a Mac and on Windows are one name. `Agua` is another.
- A note is text in UTF-8, with or without a mark at its beginning. A piece that is not UTF-8 is shown as `�`. Line ends of any system are the same.

## 2. Properties

The block at the very beginning of a note, between a line `---` and the next line `---`.

| Written | Read |
|---|---|
| `place: Porto` | a text |
| `tags:` with a list below it, or `[boat, lake]` | a list |
| `tags: boat, lake` or `tags: boat lake` | the same list: old notes have it so |
| `tag: boat`, `alias: The boat` | as `tags` and `aliases`: names that Obsidian has given up |
| `created: 2020-08-21` | that text, as written; dates are read in section 5 |
| `last: ` | empty |
| `{"tags": ["journal"]}` between the lines | the same as YAML |
| `yes`, `no`, `on`, `off`, `12:30` | texts; only `true` and `false` are a tick |
| `link: "[[Boat]]"` | a text, and a link (section 3) |
| `link: [[Boat]]` | the same (ours): YAML makes a list in a list of it |

- The names of properties are compared without regard to capitals.
- A block that is not YAML or JSON, that is no list of names and values, or that uses references of YAML (`&`, `*`) **is no block**: it is shown as it is, and everything in the note comes in.
- `---` further down in a note is a line across the page. So it is at the beginning, when only words or a list follow it.

## 3. Links

**What is a link**

| Written | Leads to | Shown as |
|---|---|---|
| `[[Boat]]`, `[[Boat.md]]` | the note Boat | Boat |
| `[[Projects/Boat]]` | the note in that folder | Projects/Boat |
| `[[Boat\|the boat]]` | Boat | the boat |
| `[[Boat#Costs]]` | the heading Costs in it | Boat > Costs |
| `[[Boat#Costs#2020]]` | the heading 2020 below Costs | Boat > Costs > 2020 |
| `[[#Costs]]` | a heading in the same note | Costs |
| `[[Boat#^a1b2]]` | the block with that mark | Boat > ^a1b2 |
| `![[Boat]]`, `![[Boat#Costs]]` | the note, or that part, shown in its place | |
| `[the boat](Projects/Boat.md)`, `[the boat](Three%20laws)`, `[the boat](<Three laws.md>)` | a note, as above | the boat |
| `[the boat](Boat.md#Costs)` | the heading Costs in it | the boat |
| `[[boat.jpg]]`, `![[boat.jpg\|300]]`, `![a boat](Files/boat.jpg)` | a file that is not in the box | its name |
| `[site](https://example.org)`, `https://example.org` | the internet | site; the address |

- In a table, the line in a link is written `\|`.
- Nothing in code, in a formula or in a comment is a link. A comment that never ends is no comment (ours).
- A link in a property counts, when the value is nothing but the link.
- What ends in something other than `.md` is a note if there is one of that name (`[[Version 2.0]]`), and otherwise a file, if its ending is one that Obsidian accepts.

**Where it leads**

The first of these that finds a note. The help says that paths begin at the top of the vault, and that a link may also be the shortest path or one from the note's own folder; the order is ours.

| | For `[[Projects/Boat]]` in the note `Trips/Lake.md` |
|---|---|
| 1. from the top of the vault | `Projects/Boat.md` |
| 2. from the note's own folder | `Trips/Projects/Boat.md`; `./` and `../` begin here and go no further |
| 3. any note whose path ends so | `Old/Projects/Boat.md` |

- Of several in the third, the one in the note's own folder comes first, then the one with the fewest folders, then the first by name.
- `/Boat` is only looked for at the top.
- **An alias is no destination.** Obsidian writes `[[Boat|The boat]]` itself when an alias is chosen.
- **A heading** is found by its words, without regard to capitals, signs and what makes it bold. When it is not there, the link leads to the top of the note.
- **A block's mark** is `^` with letters, digits and hyphens, after a space at the end of a paragraph or of a line in a list, or alone on a line below a list, a quotation or a table.
- When nothing is found, the note was never written.

## 4. Tags

| Written | |
|---|---|
| `#boat`, `#Água`, `#lake-house`, `#to_do`, `#🚤` | a tag |
| `#boat/repairs` | a tag that belongs to `#boat` |
| `#1984` | none: a number alone |
| `#y1984` | a tag |
| `C#boat`, `page#boat` | none: it has to begin a word |
| `#boat.` and `(#boat)` | `#boat` |
| `# boat` | a heading |
| `#Boat` after `#boat` | the same tag, shown as it was first written |

- Nothing in code, in a formula, in a comment, or in the destination of a link is a tag.
- In the property `tags`, the sign may be there or not. One with a space in it is kept there as it is (ours).

## 5. Dates

**When a note was written:** the first of these that can be read.

1. Its property `created`, `date created`, `created_at`, `creation date` or `date`, in this order.
2. Its name, when it is a **daily note**.
3. Its first commit.
4. The date of its file: weak, and marked so.

| Property | Read as | Known to |
|---|---|---|
| `2020-08-21` | 21 August 2020 | the day |
| `2020-08-21T10:30:00`, `2020-08-21 10:30` | the same, at 10:30 | the second, the minute |
| `2020-08-21T10:30:00Z`, `…+01:00` | that moment | the second |
| `2020/08/21`, `2020.08.21` | 21 August 2020 | the day |
| `2020-08`, `2020` | August 2020; 2020 | the month, the year |
| `[[2020-08-21]]` | 21 August 2020 | the day |
| `21/08/2020`, `next summer`, `2020-13-40` | nothing: it cannot be told, or is no day | |

- A time without a zone is one of this computer, as with posts and photos.
- **Daily notes** are called as the vault's setting says (`.obsidian/daily-notes.json`), and `YYYY-MM-DD` without one.

| Setting | Name | |
|---|---|---|
| none | `Journal/2020-08-21.md` | 21 August 2020 |
| `YYYY/MMMM/YYYY-MMM-DD` | `2023/January/2023-Jan-01.md` | 1 January 2023 |
| `DD.MM.YYYY` | `21.08.2020.md` | 21 August 2020 |
| `[Day] D, MMM YYYY` | `Day 3, Mar 2021.md` | 3 March 2021 |
| any | `2020-08-21 Dinner.md` | none: it is not a daily note |

- Read are `YYYY YY MMMM MMM MM M DD D Do dddd ddd` and words in square brackets, months and days in English. With a setting that has anything else, only names as `YYYY-MM-DD` are daily notes. These always are.

**When it last changed:** its last commit, else the date of its file.

## 6. The text for searching

The title, the aliases, and what is read on the page: the words of links, headings, tables, code and tags. Not the marks, not comments, not the destinations of links, and not
the other properties. A note shown in a note is searched in its own place only.

## 7. How a note is drawn

| Written | Drawn |
|---|---|
| a single line break | a line break; with *Strict line breaks* in the vault's settings, a space |
| `**bold**`, `*italic*`, `~~gone~~`, `` `code` `` | as usual |
| `==boat==` | highlighted |
| `==🔴boat==` and 🟠 🟡 🟢 🔵 🟣 | highlighted in that colour, without the sign |
| `- [ ]`, `- [x]`, `- [?]` | a task that is open; done; with its sign. None can be ticked. |
| `[^1]`, `^[a note]` | a footnote |
| `%%…%%`, in a line or over several | nothing |
| `> [!tip] Title` | a callout; `+` after it can be folded, `-` is folded |
| `$…$`, `$$…$$` | a formula |
| a block of code `mermaid` | a diagram |
| a block of code of a plugin, `query` or `base` | its text |
| HTML | what is allowed of it (section 9) |

- **Callouts:** `note`, `abstract` (`summary`, `tldr`), `info`, `todo`, `tip` (`hint`, `important`), `success` (`check`, `done`), `question` (`help`, `faq`), `warning` (`caution`, `attention`), `failure` (`fail`, `missing`), `danger` (`error`),
  `bug`, `example`, `quote` (`cite`). Any other is drawn as `note`. Without a title, its type is the title. They can be inside each other.
- A note shown in a note shows that part of it. Inside of that, two more are shown, and then a link stands in its place; so does it for a note that would show itself, and after 200 notes shown in one (ours).

## 8. What is not in the box

| Written | Shown |
|---|---|
| `![[boat.jpg]]`, `![a boat](Files/boat.jpg)` | *boat.jpg (not in the box)* |
| `![[Plan.canvas]]`, `[[Contract.pdf]]` | *Plan.canvas (not in the box)* |
| `![a boat](https://example.org/boat.jpg)` | a link: *a boat (picture on the internet)* |
| a note with the property `excalidraw-plugin` | *A drawing, made with a plugin*, and what is written in it outside of the drawing |

## 9. HTML

- **Allowed:** what gives text its form: paragraphs, headings, lists, tables, `b i u s em strong small sub sup mark kbd code pre blockquote hr br span div details summary abbr cite q del ins`, and links to the internet and by mail.
- **Taken out with what is in it:** `script`, `style`, `template`, `noscript`, `title`, `svg`, `math`.
- **Taken out, its text stays:** everything else, such as `iframe`, `form`, `button`, `font`, and every attribute but the address of a link, `title`, `colspan`, `rowspan`, `open` and `lang`.
- A link to the internet opens in a window of its own, and tells the site nothing of where it was.

## 10. Repositories

- **What comes in** is section 1, for every commit. A commit that touched no note is not in the box's history; a merge that brought one is.
- **Renamed** is what Git calls so: at least half of the text is the same. Folders are only the paths of notes, so a reorganized folder is many renamed notes.
- **Not committed** is a note whose text differs from that of the last commit, line ends aside, one that Git does not know, or one of that commit that is gone from the folder. They are counted, and up to ten are named in the preview.
- **The first commit** of a note is the first of the history under any of its names; **its versions** are the commits that touched its text.
- **Which commit is which** is in the box's repository, in `.git/caixa/`.

## 11. Importing a vault again

| In the vault, without Git | In the box |
|---|---|
| a new note | comes in |
| another text under the same path | is replaced |
| another path, the same text, and the old path is gone | is moved, and is the same note |
| the path is gone, and its text nowhere else | stays, marked *no longer in the vault* |
| it was gone, and is there again | the mark goes |
| it cannot be read this time | stays as it is, and is named |
| someone changed it in the box | the vault's comes in, the changed one stays beside it as `Boat (changed in the box).md` |

With Git, the box is made to be what the branch is: the fourth line does not hold, and the note goes.
