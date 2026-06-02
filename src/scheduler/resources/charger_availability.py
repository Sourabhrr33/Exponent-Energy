"""Charger reservation resource — the contention model for one station."""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field

# Shared tolerance for "do two time windows touch / overlap". A single source of
# truth so the allocator (which decides a block fits) and the capacity validator
# (which decides two blocks overlap) can never disagree at the boundary.
TIME_EPSILON_MIN = 1e-9


@dataclass(slots=True)
class _Charger:
    """A single physical charger as a sorted list of busy [start, end) windows."""

    busy: list[tuple[float, float]] = field(default_factory=list)

    def earliest_start(self, ready_min: float, duration_min: float) -> float:
        """Earliest time >= ``ready_min`` at which a ``duration_min`` block fits.

        Walks the existing reservations in order, sliding the candidate start
        past any window it would overlap. Because windows are kept sorted and
        non-overlapping, the first gap that fits is the earliest one.
        """
        candidate = ready_min
        for window_start, window_end in self.busy:
            if candidate + duration_min <= window_start + TIME_EPSILON_MIN:
                break  # fits entirely before this reservation
            if candidate < window_end:
                candidate = window_end  # pushed back to when this charger frees
        return candidate

    def reserve(self, start_min: float, duration_min: float) -> None:
        bisect.insort(self.busy, (start_min, start_min + duration_min))


@dataclass(slots=True)
class StationAvailability:
    """Tracks the live availability of every charger at one station.

    The number of chargers is the *only* thing that changes between a 1-charger
    station and an N-charger station — the allocation logic below is identical
    for any count. ``earliest_slot`` is a pure query (no mutation), so candidate
    plans can be priced without committing; ``reserve`` is the explicit commit.
    """

    station_id: str
    charger_count: int
    _chargers: list[_Charger] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.charger_count < 1:
            raise ValueError("a station needs at least one charger")
        self._chargers = [_Charger() for _ in range(self.charger_count)]

    def earliest_slot(self, ready_min: float, duration_min: float) -> tuple[float, int]:
        """Return ``(start, charger_index)`` for the soonest free charger.

        Ties (two chargers free at the same instant) resolve to the lowest
        index for determinism.
        """
        best_start = float("inf")
        best_index = 0
        for index, charger in enumerate(self._chargers):
            start = charger.earliest_start(ready_min, duration_min)
            if start < best_start:
                best_start, best_index = start, index
        return best_start, best_index

    def reserve(self, start_min: float, duration_min: float, charger_index: int) -> None:
        self._chargers[charger_index].reserve(start_min, duration_min)

    def reservations(self, charger_index: int) -> list[tuple[float, float]]:
        return list(self._chargers[charger_index].busy)
