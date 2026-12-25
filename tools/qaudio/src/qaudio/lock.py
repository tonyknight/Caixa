"""One qaudio works on a vault at a time.

The lock is the system's own on `.qaudio/lock`, so it goes with the process that holds it: a qaudio
that crashed never blocks the next.
"""

from __future__ import annotations

import errno
import os
import sys
from pathlib import Path

from qaudio.errors import Busy

BUSY = (errno.EACCES, errno.EAGAIN, errno.EDEADLK)


class Lock:
    def __init__(self, path: Path) -> None:
        self._handle: int | None = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            _take(self._handle)
        except OSError as error:
            os.close(self._handle)
            self._handle = None
            if error.errno in BUSY:
                raise Busy(
                    f"Another qaudio is working on {path.parent.parent}. Try again when it is done."
                ) from error
            raise

    def release(self) -> None:
        if self._handle is not None:
            os.close(self._handle)
            self._handle = None


if sys.platform == "win32":
    import msvcrt

    def _take(handle: int) -> None:
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)

else:
    import fcntl

    def _take(handle: int) -> None:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in (errno.ENOTSUP, errno.ENOLCK):
                raise  # (some network drives have no locks: work goes on without one)
