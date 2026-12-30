"""A note as clean HTML (Istanbul/Obsidian, Rules, sections 7 to 9)."""

from __future__ import annotations

from html.parser import HTMLParser

import pytest
from note_vaults import HOSTILE, NOTES, large_notes

from caixa.obsidian.drawing import ATTRIBUTES, CLASSES, TAGS, draw
from caixa.obsidian.reading import read


def html(text: str, strict: bool = False) -> str:
    return draw(read(text.encode("utf-8"), "Note.md", strict)).strip()


@pytest.mark.parametrize(
    "text, drawn",
    [
        ("one\ntwo", "<p>one<br>\ntwo</p>"),
        ("**bold** *italic* ~~gone~~ `code`", "<p><strong>bold</strong> <em>italic</em> <s>gone</s> <code>code</code></p>"),
        ("==boat==", "<p><mark>boat</mark></p>"),
        ("==\U0001f534boat== ==\U0001f7e3*x*==", '<p><mark class="hl-red">boat</mark> <mark class="hl-purple"><em>x</em></mark></p>'),
        ("a == b == c", "<p>a == b == c</p>"),
        ("- [ ] open", '<ul>\n<li data-task=" ">open</li>\n</ul>'),
        ("- [x] done", '<ul>\n<li data-task="x">done</li>\n</ul>'),
        ("1. [?] asked", '<ol>\n<li data-task="?">asked</li>\n</ol>'),
        ("a %%b%% c", "<p>a  c</p>"),
        ("%%\na\n\nb\n%%\nc", "<p>c</p>"),
        ("$x^2$", '<p><span class="math">x^2</span></p>'),
        ("$$\nx<2\n$$", '<div class="math">x&lt;2</div>'),
        ("costs $5 or $6", "<p>costs $5 or $6</p>"),
        ("```mermaid\nA --> B\n```", '<pre data-lang="mermaid"><code>A --&gt; B\n</code></pre>'),
        ("```dataview\nLIST\n```", '<pre data-lang="dataview"><code>LIST\n</code></pre>'),
        ("    code", "<pre><code>code\n</code></pre>"),
        ("## On *it*\n\n# Two", '<h2 data-place="h0">On <em>it</em></h2>\n<h1 data-place="h1">Two</h1>'),
        ("One. ^a1", '<p data-place="b-a1">One.</p>'),
        ("- a ^x\n- b\n\n^all", '<ul data-place="b-all">\n<li data-place="b-x">a</li>\n<li>b</li>\n</ul>'),
        ("| a | b |\n|:-:|--:|\n| 1 | 2 |", '<table>\n<thead>\n<tr>\n<th class="center">a</th>\n<th class="right">b</th>\n</tr>\n</thead>\n'
            '<tbody>\n<tr>\n<td class="center">1</td>\n<td class="right">2</td>\n</tr>\n</tbody>\n</table>'),
        ("#boat/repairs", '<p><a data-tag="boat/repairs">#boat/repairs</a></p>'),
        ("[[Boat|the *boat*]]", '<p><a data-link="0">the *boat*</a></p>'),
        ("![[Boat#Costs]]", '<p><a data-link="0" data-embed="">Boat &gt; Costs</a></p>'),
        ("[the *boat*](Boat.md)", '<p><a data-link="0">the <em>boat</em></a></p>'),
        ("![a boat](Files/boat.jpg)", '<p><a data-link="0" data-embed="">a boat</a></p>'),
        ("[site](https://example.org/a?b=1&c=2)", '<p><a href="https://example.org/a?b=1&amp;c=2">site</a></p>'),
        ("https://example.org.", '<p><a href="https://example.org">https://example.org</a>.</p>'),
        ("![a boat](https://example.org/b.jpg)", '<p><a href="https://example.org/b.jpg">a boat (picture on the internet)</a></p>'),
        ("![](https://example.org/b.jpg)", '<p><a href="https://example.org/b.jpg">example.org/b.jpg (picture on the internet)</a></p>'),
        ('<img src="https://example.org/b.jpg" alt="a &amp; b">', '<a href="https://example.org/b.jpg">a &amp; b (picture on the internet)</a>'),
        ("Two <img src='Files/boat.jpg'> x", '<p>Two <span class="absent">boat.jpg (not in the box)</span> x</p>'),
        ("<b onclick=\"x()\">fat</b> <span style='color:red'>red</span>", "<p><b>fat</b> <span>red</span></p>"),
        ("a<br>b &nbsp; c", "<p>a<br>b &nbsp; c</p>"),
        ("<iframe src='https://example.org'></iframe><form>Go <button>on</button></form>", "Go on"),
    ],
)  # fmt: skip
def test_what_is_drawn(text: str, drawn: str) -> None:
    assert html(text) == drawn


def test_strict_line_breaks() -> None:
    assert html("one\ntwo  \nthree", strict=True) == "<p>one\ntwo<br>\nthree</p>"


@pytest.mark.parametrize(
    "written, kind, title",
    [
        ("tip", "tip", "Tip"), ("TIP", "tip", "Tip"), ("hint", "tip", "Hint"), ("important", "tip", "Important"), ("summary", "abstract", "Summary"),
        ("tldr", "abstract", "Tldr"), ("info", "info", "Info"), ("todo", "todo", "Todo"), ("check", "success", "Check"), ("done", "success", "Done"),
        ("help", "question", "Help"), ("faq", "question", "Faq"), ("caution", "warning", "Caution"), ("attention", "warning", "Attention"),
        ("fail", "failure", "Fail"), ("missing", "failure", "Missing"), ("error", "danger", "Error"), ("bug", "bug", "Bug"),
        ("example", "example", "Example"), ("cite", "quote", "Cite"), ("note", "note", "Note"), ("nonsense", "note", "Nonsense"),
    ],
)  # fmt: skip
def test_the_kinds_of_callouts(written: str, kind: str, title: str) -> None:
    assert html(f"> [!{written}]\n> x") == (
        f'<div class="callout" data-callout="{kind}">\n<div class="callout-title">{title}</div>\n<p>x</p>\n</div>'
    )


def test_a_callout_with_a_title_folded_and_one_in_another() -> None:
    assert html("> [!tip]- On [[Boat]]\n> x\n> > [!bug]+\n> > - y") == (
        '<details class="callout" data-callout="tip">\n<summary class="callout-title">On <a data-link="0">Boat</a></summary>\n'
        '<p>x</p>\n<details class="callout" data-callout="bug" open="">\n<summary class="callout-title">Bug</summary>\n<ul>\n<li>y</li>\n</ul>\n'
        "</details>\n</details>"
    )
    assert (
        html("> [!tip] Only this")
        == '<div class="callout" data-callout="tip">\n<div class="callout-title">Only this</div>\n</div>'
    )
    assert html("> no [!tip]") == "<blockquote>\n<p>no [!tip]</p>\n</blockquote>"


def test_footnotes() -> None:
    drawn = html("a[^x] b^[inline] c[^x]\n\n[^x]: The first.")
    assert drawn == (
        '<p>a<sup data-place="r0"><a data-to="f0">1</a></sup> b<sup data-place="r1"><a data-to="f1">2</a></sup>'
        ' c<sup><a data-to="f0">1</a></sup></p>\n<section class="footnotes">\n<ol>\n<li data-place="f0"><p>The first. '
        '<a data-to="r0">\u21a9</a></p>\n</li>\n<li data-place="f1"><p>inline <a data-to="r1">\u21a9</a></p>\n</li>\n</ol>\n</section>'
    )


def test_a_block_that_could_not_be_read_and_a_drawing() -> None:
    assert html("---\na: [\n---\nx") == '<pre data-lang="yaml"><code>a: [\n</code></pre>\n<p>x</p>'
    drawing = NOTES["Drawing.excalidraw.md"]
    assert isinstance(drawing, str)
    assert html(drawing) == ('<p class="absent">A drawing, made with a plugin</p>\n<p>A plan of <a data-link="0">it</a>.</p>')


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found.append((tag, {name: value or "" for name, value in attrs}))


def test_nothing_hostile_is_left() -> None:
    large = [text for _path, text in large_notes(20)]
    for text in [*HOSTILE.values(), *large, *(t if isinstance(t, str) else t.decode("latin-1") for t in NOTES.values())]:
        parser = _Tags()
        parser.feed(html(text))
        for tag, attributes in parser.found:
            assert tag in TAGS, (tag, text)
            assert set(attributes) <= ATTRIBUTES.get(tag, set()) | ATTRIBUTES["*"] | {"class"}, (tag, attributes)
            assert set(attributes.get("class", "").split()) <= CLASSES.get(tag, set())
            assert attributes.get("href", "https://x").startswith(("http://", "https://", "mailto:")), attributes
    assert not {"script", "style", "iframe", "img", "form", "input", "svg", "math", "object", "link", "base", "meta"} & TAGS
    assert not {"id", "name", "style", "src", "onclick"} & set().union(*ATTRIBUTES.values())


def test_the_words_of_a_script_are_gone_and_those_of_other_tags_stay() -> None:
    assert html("a <script>evil()</script> b <font>c</font> <title>x</title>") == "<p>a  b c </p>"
    assert "window.ran" not in html(HOSTILE["Script.md"]) and "attacker" not in html(HOSTILE["Script.md"])
