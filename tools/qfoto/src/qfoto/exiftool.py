"""exiftool, kept running and given files in batches (D3).

Starting exiftool takes longer than reading a photo with it, so each worker keeps one running and
sends it one request after another (`-stay_open`).
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from contextlib import ExitStack
from importlib import resources
from pathlib import Path
from types import TracebackType
from typing import Any, Iterable, Sequence

from qfoto.errors import QfotoError

READ = [
    "-j", "-G1", "-struct", "-n", "-api", "QuickTimeUTC=1", "-api", "LargeFileSupport=1",
    "-EXIF:all", "-IPTC:all", "-XMP:all", "-QuickTime:all",
    "-Photoshop:IPTCDigest", "-File:CurrentIPTCDigest", "-File:MIMEType",
    "-Apple:ContentIdentifier", "-Apple:MediaGroupUUID",  # (one tag: its name in older versions)
    "-Composite:ImageSize", "-Composite:Rotation", "-ExifTool:Error",
]  # fmt: skip
PLACES = (
    "/opt/homebrew/bin",
    "/usr/local/bin",
    "/opt/local/bin",
)  # not on the path of every program
HOW = {
    "darwin": "brew install exiftool",
    "win32": "winget install OliverBetz.ExifTool",
}


def find() -> str:
    """Where exiftool is; says how to install it when it is nowhere."""
    found = shutil.which("exiftool") or shutil.which("exiftool", path=os.pathsep.join(PLACES))
    if not found:
        how = HOW.get(sys.platform, "sudo apt install libimage-exiftool-perl")
        raise QfotoError(
            "qfoto needs exiftool to read what photos say about themselves, and it is not installed."
            f"\nInstall it with:  {how}\nor from https://exiftool.org, then try again."
        )
    return found


class Exiftool:
    """One running exiftool, for one worker."""

    def __init__(self) -> None:
        self._process: subprocess.Popen[bytes] | None = None  # started when it is first needed
        self._files = ExitStack()
        self._said: queue.Queue[bytes] = queue.Queue()
        self._number = 0

    def _started(self) -> subprocess.Popen[bytes]:
        if self._process is None:
            config = resources.files("qfoto").joinpath("data/exiftool.config")
            config_path = self._files.enter_context(resources.as_file(config))
            # In UTC, so that a video's time, which is in UTC, is not moved to this computer's zone.
            environment = {**os.environ, "TZ": "UTC0", "LC_ALL": "C", "LANG": "C"}
            self._process = subprocess.Popen(
                [
                    *(find(), "-config", str(config_path), "-stay_open", "True", "-@", "-"),
                    *("-common_args", "-charset", "filename=utf8"),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=environment,
                start_new_session=True,  # so that Ctrl-C does not reach it
            )
            threading.Thread(target=self._listen, args=(self._process,), daemon=True).start()
        return self._process

    def _listen(self, process: subprocess.Popen[bytes]) -> None:
        assert process.stderr is not None
        for line in process.stderr:
            self._said.put(line)
        self._said.put(b"")

    def run(self, words: Iterable[str]) -> tuple[bytes, str]:
        """Do one request: what exiftool wrote, and what it said was wrong."""
        process = self._started()
        assert process.stdin is not None and process.stdout is not None
        self._number += 1
        ready = f"{{ready{self._number}}}"
        lines = [*map(_line, words), "-echo4", ready, f"-execute{self._number}", ""]
        try:
            process.stdin.write("\n".join(lines).encode("utf-8", "surrogateescape"))
            process.stdin.flush()
        except OSError as error:
            raise QfotoError(f"exiftool stopped: {error}") from error
        end = ready.encode()
        answer = bytearray()
        line = b""
        while not line.rstrip().endswith(end):
            line = process.stdout.readline()
            if not line:
                raise QfotoError("exiftool stopped in the middle of its work.")
            answer += line
        wrong = []
        while (line := self._said.get()).strip() != end:
            if not line:
                break
            wrong.append(line.decode("utf-8", "replace").strip())
        return bytes(answer.rstrip()[: -len(end)]), "\n".join(wrong)

    def read(self, paths: Sequence[Path]) -> list[dict[str, Any]]:
        """What each file says about itself, by `group:tag`. A file exiftool cannot read says
        `{"Error": …}`: one never spoils the others."""
        if not paths:
            return []
        answer, wrong = self.run([*READ, *map(str, paths)])
        try:
            # (numbers as they are written: a serial number may be 1.50)
            found = json.loads(
                answer.decode("utf-8", "replace") or "[]", parse_int=str, parse_float=str
            )
            by_path = {one.pop("SourceFile"): one for one in found}
        except (ValueError, KeyError, TypeError, AttributeError):
            if len(paths) == 1:
                return [{"Error": wrong or "what exiftool answered could not be understood"}]
            return [self.read([path])[0] for path in paths]
        nothing = {"Error": wrong or "exiftool found nothing in it"}
        read = [by_path.get(path.as_posix()) or dict(nothing) for path in paths]
        for one in read:
            if "ExifTool:Error" in one:
                one["Error"] = one.pop("ExifTool:Error")
        return read

    def write(self, words: Iterable[str]) -> None:
        """Write tags; says what went wrong if anything did."""
        answer, wrong = self.run(words)
        told = [*answer.decode("utf-8", "replace").splitlines(), *wrong.splitlines()]
        problems = [one.strip() for one in told if one.startswith("Error") or "weren't" in one]
        if problems:
            raise QfotoError(f"exiftool could not write: {'; '.join(problems)}")

    def close(self) -> None:
        process = self._process
        if process is None:
            return
        try:
            assert process.stdin is not None
            process.stdin.write(b"-stay_open\nFalse\n")
            process.stdin.close()
            process.wait(5)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()
        if process.stdout is not None:
            process.stdout.close()
        self._files.close()

    def __enter__(self) -> Exiftool:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


def _line(word: str) -> str:
    """One argument as a line; one that holds a line break is written with an escape."""
    if "\n" not in word and "\r" not in word:
        return word
    escaped = word.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    return "#[CSTR]" + escaped
