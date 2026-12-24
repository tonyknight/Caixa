"""The Facebook and Instagram importers (Social, R4, D9): the owner's own photo and video posts,
albums and stories from a platform's export, filed in the box's `Social/<Platform>/`.

Each reads the export with its platform's reader (`caixa.social.facebook`, `caixa.social.instagram`),
files its pictures and videos on the Workers setting's threads (`caixa.social.filing`), and records
everything as one import (`caixa.social.store`). With **Import messages** on (the default), the same
job then runs the Messenger and Instagram importer on the same export, so one undo takes both away.

A person may point at the export's .zip, its folder, a folder inside it, or a folder holding the
several zips of an export Meta split into parts.
"""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Mapping, Optional

from caixa.box import Box
from caixa.collectors import inputs
from caixa.collectors.base import CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.options import defaults
from caixa.parallel import MOST_WORKERS
from caixa.social import facebook, instagram
from caixa.social.model import Export

HOW_TO_EXPORT = (
    "In Meta's Accounts Center choose 'Your information and permissions', then 'Download your "
    "information'. Choose your {name} account, all of your information (or at least your posts, "
    "photos and videos, and your {people}), the format JSON, and the highest media quality. Meta "
    "emails a link when it is ready; download every part. Point Caixa at the .zip, at its unzipped "
    "folder, or at the folder holding all its parts. Only your own photo and video posts, albums "
    "and stories are kept: status updates, shared links, reshares of other people's posts, posts "
    "on other people's profiles, comments and likes are left out. The export is never changed."
)


def _schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "import_messages": {
                "type": "boolean",
                "default": True,
                "title": "Import messages",
                "description": (
                    "Also import the export's direct messages, as the Messenger and Instagram "
                    "importer does. Turn this off if you have imported them already."
                ),
            },
            "workers": {
                "type": "integer",
                "minimum": 1,
                "maximum": MOST_WORKERS,
                "title": "Workers",
                "description": "Pictures filed at once (default: the box's Workers setting).",
            },
        },
        "additionalProperties": False,
    }


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def _day(timestamp: Optional[int]) -> Optional[str]:
    return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat() if timestamp else None


class _Social:
    """What both importers share; each says its platform, reader and messages service."""

    platform = ""
    messages_service = ""  # the Messenger and Instagram importer's service for this platform
    reader: ModuleType
    info: CollectorInfo

    def _workdir(self, box: Optional[Box], source: Path) -> Path:
        if box is not None:
            return box.work_dir("social") / "unpacked"
        return source.parent / ".caixa-unpacked"

    def locate(self, source: Path, workdir: Path) -> list[Path]:
        """The export's top folders: from its zip, its folder (or one inside it), or a folder of
        the zips Meta split it into."""
        source = Path(source).expanduser()
        if not source.exists():
            raise inputs.InputError(f"Not found: {source}")
        if source.is_file() and source.suffix.lower() == ".zip":
            folders = [inputs.unpack(source, workdir)]
        elif source.is_dir():
            folders = [source, *(inputs.unpack(z, workdir) for z in sorted(source.glob("*.zip")))]
        else:
            raise inputs.InputError(
                f"{source.name} is not a {self.info.name} export.",
                ["Choose the export's .zip, or the folder it unzips into."],
            )
        found: list[Path] = []
        problem: Optional[inputs.InputError] = None
        for folder in folders:
            try:
                found += self.reader.find_roots(folder)
            except inputs.InputError as error:
                problem = problem or error
        if not found:
            assert problem is not None
            raise problem
        return sorted(set(found))

    def _read(self, source: Path, box: Optional[Box]) -> Export:
        export: Export = self.reader.read(self.locate(source, self._workdir(box, source)))
        return export

    def _workers(self, box: Optional[Box], options: Mapping[str, Any]) -> int:
        if options.get("workers"):
            return int(options["workers"])
        if box is None:
            return 1
        from caixa import settings

        return int(settings.load(box)["workers"])

    def _messages(self, options: Mapping[str, Any]) -> bool:
        return bool(options.get("import_messages", True))

    def _lines(self, export: Export, known: int) -> list[str]:
        posts = [p for p in export.posts if p.kind not in ("story", "archived")]
        stories = sum(1 for p in export.posts if p.kind == "story")
        archived = sum(1 for p in export.posts if p.kind == "archived")
        held = [_plural(len(posts), "post", "posts"), _plural(len(export.pictures()), "picture", "pictures"),
                _plural(len(export.videos()), "video", "videos")]  # fmt: skip
        if stories:
            held.append(_plural(stories, "story", "stories"))
        if archived:
            held.append(_plural(archived, "archived post", "archived posts"))
        lines = [", ".join(held) + f" in {_plural(len(export.albums), 'album', 'albums')}"]
        if known:
            new = len(export.posts) - known
            lines.append(f"{_plural(new, 'new post', 'new posts')}, {known:,} already in the box")
        left = export.left_out
        out = [_plural(left[k], one, many) for k, one, many in (
            ("status", "status update", "status updates"), ("link", "link-share", "link-shares"),
            ("reshare", "reshare", "reshares"),
            ("other_profile", "post on other people's profiles or pages", "posts on other people's profiles or pages"),
        ) if left[k]]  # fmt: skip
        if out:
            lines.append("Left out: " + ", ".join(out) + " (and every comment and like)")
        relations = {r: sum(1 for c in export.connections if c.relation == r)
                     for r in ("friend", "removed_friend", "follower", "following")}  # fmt: skip
        people = [_plural(relations["friend"], "friend", "friends") if relations["friend"] else "",
                  _plural(relations["removed_friend"], "removed friend", "removed friends") if relations["removed_friend"] else "",
                  _plural(relations["follower"], "follower", "followers") if relations["follower"] else "",
                  f"{relations['following']:,} following" if relations["following"] else ""]  # fmt: skip
        if any(people):
            lines.append(", ".join(p for p in people if p))
        if not shutil.which("exiftool"):
            lines.append("exiftool is not installed: some pictures will be filed without their date "
                         "and place inside (install it and import again to add them)")  # fmt: skip
        return lines + list(export.notes)

    def preview(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box] = None,
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        if progress:
            progress(Progress("reading", message=f"Reading the {self.info.name} export"))
        export = self._read(source, box)
        known = 0
        if box is not None and box.master_path.exists():
            from caixa.social.store import item_id

            ids = [item_id(self.platform, "post", p.source_id) for p in export.posts]
            with box.master(read_only=True) as master:
                for start in range(0, len(ids), 500):
                    chunk = ids[start:start + 500]
                    marks = ", ".join("?" for _ in chunk)
                    known += int(master.connection.execute(
                        f"SELECT COUNT(*) FROM items WHERE id IN ({marks})", chunk).fetchone()[0])  # fmt: skip
        warnings = self._lines(export, known)
        threads = export.threads if self._messages(options) else 0
        if threads:
            warnings.append(f"{_plural(threads, 'message thread', 'message threads')}, imported as by Messenger and Instagram")
        moments = [*export.dates().values(), *(p.timestamp for p in export.posts)]
        return Preview(items=len(export.posts), conversations=threads,
                       first=_day(min(moments)) if moments else None,
                       last=_day(max(moments)) if moments else None, warnings=warnings)  # fmt: skip

    def run(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        from caixa.social.filing import file_export
        from caixa.social.store import known_files, known_folders, store

        progress(Progress("reading", message=f"Reading the {self.info.name} export"))
        export = self._read(source, box)
        with box.master(read_only=True) as master:
            known, folders = known_files(master, self.platform), known_folders(master, self.platform)

        def filed(done: int, total: int) -> None:
            progress(Progress("filing", done, total, f"{done:,} of {total:,} pictures and videos"))

        filing = file_export(box.root, export, workers=self._workers(box, options), known=known,
                             folders=folders, progress=filed)  # fmt: skip
        progress(Progress("storing", message="Recording the posts in the box"))
        with box.master() as master:
            import_id = master.start_import(self.platform, source)
            stored = store(master, export, filing, import_id)
            master.finish_import(import_id, stored.inserted, stored.updated, stored.unchanged)
            master.commit()
        self._people(box, export, progress)
        result = RunResult(inserted=stored.inserted, updated=stored.updated, unchanged=stored.unchanged)
        gaps = filing.gaps
        if gaps["metadata"]:
            result.warnings.append(f"{_plural(gaps['metadata'], 'file was', 'files were')} filed without the "
                                   "date and place inside (install exiftool and import again)")  # fmt: skip
        if gaps["conversion"]:
            result.warnings.append(f"{_plural(gaps['conversion'], 'picture', 'pictures')} could not be made "
                                   "a JPEG and were filed as they are")  # fmt: skip
        if gaps["unreadable"]:
            result.warnings.append(f"{_plural(gaps['unreadable'], 'file', 'files')} could not be read")
        result.warnings += export.notes
        from caixa.social.pages import draw_social

        progress(Progress("rendering", message=f"Drawing the {self.info.name} pages"))
        result.pages += len(draw_social(box).written)
        if self._messages(options) and export.threads:
            from caixa.collectors.chattr import Messenger

            progress(Progress("messages", message="Importing the messages"))
            messenger = Messenger()
            chosen = {**defaults(messenger.info.options_schema), "service": self.messages_service}
            said = messenger.run(box, source, chosen, progress)
            result.inserted += said.inserted
            result.updated += said.updated
            result.unchanged += said.unchanged
            result.pages += said.pages
            result.unresolved += said.unresolved
            result.warnings += said.warnings
            result.moved += said.moved
            self._people(box, export, progress)  # the threads' identities may match more names
        return result

    def _people(self, box: Box, export: Export, progress: Callable[[Progress], None]) -> None:
        """Friends, followers and tags as found names; the sure matches; tagged identities linked."""
        from caixa.social import people

        progress(Progress("people", message="Matching friends and tagged people"))
        with box.master() as master:
            people.record(master, export)
            people.match(box, master)
            people.link(master)
            master.commit()


class Facebook(_Social):
    platform = "facebook"
    reader = facebook
    messages_service = "messenger"
    info = CollectorInfo(
        id="facebook",
        name="Facebook",
        platform="Meta",
        inputs=("file", "folder", "zip"),
        how_to_export=HOW_TO_EXPORT.format(name="Facebook", people="friends"),
        options_schema=_schema(),
    )


class Instagram(_Social):
    platform = "instagram"
    reader = instagram
    messages_service = "instagram"
    info = CollectorInfo(
        id="instagram",
        name="Instagram",
        platform="Meta",
        inputs=("file", "folder", "zip"),
        how_to_export=HOW_TO_EXPORT.format(name="Instagram", people="followers and following"),
        options_schema=_schema(),
    )


def collectors() -> list[_Social]:
    return [Facebook(), Instagram()]


__all__ = ["Facebook", "Instagram", "collectors"]
