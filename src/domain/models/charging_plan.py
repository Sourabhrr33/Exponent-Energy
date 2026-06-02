"""ChargingPlan: which stations a bus charges at, in travel order."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChargingPlan:
    """An ordered, immutable selection of charging stops for one bus.

    A plan is *just the station choice* — it carries no timing. Timing is the
    job of the simulation, which turns a plan into a timeline given the live
    charger reservations. Separating "which stations" (a feasibility question)
    from "at what time / after how much waiting" (a contention question) is the
    backbone of the two-phase scheduler.
    """

    stations: tuple[str, ...]

    @property
    def charge_count(self) -> int:
        return len(self.stations)
