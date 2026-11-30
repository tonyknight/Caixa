"""Group Texts and Mail (InterfaceUpdates R7, D10), drawn from Chattr's lists in the box.

- `Groups/Group Texts.html`: one tile per group, linking to its page (`Groups/<Name>/<Name>.html`).
- `Mail/Mail.html`: the accounts, each with its conversations; and `Mail/<account>/<account>.html`
  for each, its conversations as data (`Mail/<account>/.data/conversations-<n>.js`), newest first,
  each linking to the conversation's page as Chattr drew it, and its labels as filters
  (`shell.js`, `Caixa.mail`).
"""

from __future__ import annotations

import posixpath
from collections import defaultdict
from typing import Any
from urllib.parse import quote

from markupsafe import escape

from caixa.shell.chattr_lists import load
from caixa.shell.identities import attribute

GROUPS = "Groups/Group Texts.html"
MAIL = "Mail/Mail.html"
FIRST_LABELS = ("Inbox", "Sent")


def account_page(account: str) -> str:
    from chattr.attachment_manager import safe_name

    folder = safe_name(account, "Mail")
    return f"Mail/{folder}/{folder}.html"


def _link(target: str, here: str) -> str:
    return quote(posixpath.relpath(target, posixpath.dirname(here)), safe="/()@")


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def group_texts(box: Any, shell: Any) -> str:
    groups = sorted(load(box).get("groups") or [], key=lambda g: str(g.get("title", "")).casefold())
    if not groups:
        return '<p class="hint">No group texts yet.</p>'
    tiles = "".join(
        f'<a class="tile group" href="{escape(_link(g["path"], GROUPS))}">'
        f'<span class="face" aria-hidden="true">{escape(g.get("initials") or "")}</span>'
        f'<span class="name">{escape(g["title"])}</span>'
        f'<span class="meta">{escape(_plural(int(g.get("items") or 0), "item", "items"))} · '
        f'{escape(g.get("span") or "")}</span></a>'
        for g in groups
    )
    return f'<p class="hint">{escape(_plural(len(groups), "group", "groups"))}.</p><div class="tile-grid">{tiles}</div>'


def _by_account(box: Any) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mail in load(box).get("mail") or []:
        if mail.get("account"):
            found[str(mail["account"])].append(mail)
    return dict(found)


def mail_data(box: Any) -> dict[str, list[Any]]:
    found: dict[str, list[Any]] = {}
    for account, mails in _by_account(box).items():
        page = account_page(account)
        found[f"{posixpath.dirname(page)}/conversations"] = [
            {"d": m.get("date") or "", "t": m.get("title") or "", "p": m.get("person") or "",
             "n": int(m.get("count") or 0), "l": list(m.get("labels") or []),
             "h": _link(str(m["path"]), page)}
            for m in sorted(mails, key=lambda m: str(m.get("at") or ""), reverse=True)
        ]  # fmt: skip
    return found


def _labels(mails: list[dict[str, Any]]) -> list[str]:
    found: list[str] = []
    for mail in mails:
        found += [label for label in mail.get("labels") or [] if label not in found]
    first = [label for label in FIRST_LABELS if label in found]
    return first + sorted((l for l in found if l not in FIRST_LABELS), key=str.casefold)


def mail_pages(box: Any, shell: Any) -> dict[str, tuple[str, str]]:
    accounts = _by_account(box)
    if not accounts:
        return {MAIL: ("Mail", '<p class="hint">No mail yet.</p>')}
    items = "".join(
        f'<li><a href="{escape(_link(account_page(a), MAIL))}">{escape(a)}</a> '
        f'<span class="meta">{escape(_plural(len(m), "conversation", "conversations"))}</span></li>'
        for a, m in sorted(accounts.items(), key=lambda item: item[0].casefold())
    )
    pages = {MAIL: ("Mail", f'<ul class="accounts">{items}</ul>')}
    for account, mails in accounts.items():
        page = account_page(account)
        pieces = shell.pieces.get("mail", {}).get(f"{posixpath.dirname(page)}/conversations", [])
        labels = "".join(f'<button type="button" class="pill" data-label="{escape(l)}">{escape(l)}</button>'
                         for l in _labels(mails))  # fmt: skip
        pages[page] = (
            account,
            (
                f"<div class=\"mail-account\" data-pieces='{attribute(pieces)}' "
                f"data-labels='{attribute(_labels(mails))}'>"
                f'<p class="hint">{escape(_plural(len(mails), "conversation", "conversations"))}, newest first.</p>'
                '<div class="mail-labels" role="group" aria-label="Labels">'
                f'<button type="button" class="pill" data-label="" aria-pressed="true">All</button>{labels}</div>'
                '<div class="mail-rows shell-scroll"></div></div>'
            ),
        )
    return pages


__all__ = ["GROUPS", "MAIL", "account_page", "group_texts", "mail_data", "mail_pages"]
