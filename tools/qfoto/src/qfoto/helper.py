"""A worker in a process of its own, with an exiftool of its own (D23).

`parallel.Workers` starts it and asks it for one piece of work after another. Both ways it is pickles
through pipes, between these two processes only. It ends when the one that started it does.
"""

from __future__ import annotations

import os
import pickle
import signal
import sys

from qfoto.exiftool import Exiftool

READY = "ready"


def main() -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # who started it says when to stop
    asked = sys.stdin.buffer
    said = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)  # whatever prints here does not get between the answers
    pickle.dump(READY, said)
    said.flush()
    with Exiftool() as tool:
        while True:
            try:
                work, given = pickle.load(asked)
            except (EOFError, pickle.UnpicklingError):
                return
            try:
                answer = pickle.dumps((True, work(*given, tool)))
            except Exception as error:
                answer = _told(error)
            try:
                said.write(answer)
                said.flush()
            except OSError:
                return


def _told(error: Exception) -> bytes:
    """What went wrong, for the other process: as it is, if it can be made again there."""
    try:
        told = pickle.dumps((False, error))
        pickle.loads(told)
        return told
    except Exception:
        return pickle.dumps((False, RuntimeError(f"{type(error).__name__}: {error}")))
