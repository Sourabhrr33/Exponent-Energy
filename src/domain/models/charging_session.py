"""ChargingSession: one stop at one charger on a bus's timeline."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChargingSession:
    """A single charging event, fully resolved in time.

    Captures the four moments that matter for review: when the bus *arrived*,
    when it actually *started* charging (later than arrival iff it queued),
    and when it *finished*. ``wait_min`` is derived, never stored independently,
    so the invariant ``start = arrival + wait`` can never drift.
    """

    station_id: str
    charger_index: int
    arrival_min: float
    start_min: float
    end_min: float

    @property
    def wait_min(self) -> float:
        return self.start_min - self.arrival_min

    @property
    def duration_min(self) -> float:
        return self.end_min - self.start_min
