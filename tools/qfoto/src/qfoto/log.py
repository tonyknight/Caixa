"""The log of an import or a scan: a CSV file any spreadsheet opens (Rules, section 5)."""

from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path
from typing import IO, Any, Collection

COLUMNS = ("timestamp", "source", "action", "destination", "renamed", "outcome", "reason", "sha256")


class Log:
    """One line for each file. The file is made with its first line, so a run with nothing to say
    leaves none."""

    def __init__(self, folder: Path, what: str) -> None:
        self._folder = folder
        self._what = what
        self._file: IO[str] | None = None
        self._writer: Any = None
        self.path: Path | None = None

    def add(self, **said: str) -> None:
        if self._file is None:
            self._folder.mkdir(parents=True, exist_ok=True)
            start = f"{datetime.now().astimezone():(%Y-%m-%d) %H-%M-%S} {self._what}"
            number = 1
            while self._file is None:
                self.path = self._folder / f"{start}{'' if number == 1 else f' {number}'}.csv"
                try:
                    self._file = self.path.open("x", encoding="utf-8", newline="")
                except FileExistsError:
                    number += 1
            self._writer = csv.writer(self._file)
            self._writer.writerow(COLUMNS)
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        self._writer.writerow([stamp, *(said.get(column, "") for column in COLUMNS[1:])])

    def flush(self) -> None:
        if self._file is not None:
            self._file.flush()

    def close(self) -> None:
        if self._file is not None:
            self._file.close()


def came_as(folder: Path, places: Collection[str]) -> dict[str, str]:
    """The names that files had when they were brought to these places in the library, as far as the logs are there."""
    names: dict[str, str] = {}
    for path in sorted(folder.glob("*.csv")) if places else ():
        try:
            with path.open(encoding="utf-8", newline="") as file:
                for line in csv.DictReader(file):
                    if line.get("outcome") == "transferred" and line.get("destination") in places:
                        names[line["destination"]] = re.split(r"[/\\]", line["source"])[-1]
        except (OSError, ValueError, csv.Error):
            continue  # (someone has been at it)
    return names
