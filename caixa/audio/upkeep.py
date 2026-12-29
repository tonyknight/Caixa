"""Looking after the vaults of audio (`caixa.vaults.upkeep`, for this one kind of vaults)."""

from __future__ import annotations

from functools import partial

from caixa.audio import AUDIO
from caixa.vaults import upkeep

JOBS, LOOK_UP = upkeep.jobs(AUDIO), upkeep.look_up_job(AUDIO)
held, answered = partial(upkeep.held, AUDIO), partial(upkeep.answered, AUDIO)
run, look_up = partial(upkeep.run, AUDIO), partial(upkeep.look_up, AUDIO)

__all__ = ["JOBS", "LOOK_UP", "answered", "held", "look_up", "run"]
