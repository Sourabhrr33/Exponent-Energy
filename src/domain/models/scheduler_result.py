"""SchedulerResult: the complete output of one scheduling run."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.score_breakdown import ScoreBreakdown
from src.domain.models.violation import Violation
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig


@dataclass(frozen=True, slots=True)
class StationVisit:
    """One bus's use of a station charger, as seen from the station's side."""

    order_index: int
    bus_id: str
    operator_id: str
    direction: Direction
    charger_index: int
    arrival_min: float
    start_min: float
    end_min: float

    @property
    def wait_min(self) -> float:
        return self.start_min - self.arrival_min


@dataclass(frozen=True, slots=True)
class SchedulerResult:
    """Everything one run produced: per-bus timelines, per-station order,
    the score that justified each bus's plan, and any hard-rule violations.

    The result is a self-contained, serialisable value: the UI renders it
    without ever touching the engine, and tests assert on it directly.
    """

    scenario_id: str
    weights: WeightConfig
    timelines: tuple[BusTimeline, ...]
    station_visits: Mapping[str, tuple[StationVisit, ...]]
    scores: Mapping[str, ScoreBreakdown]
    violations: tuple[Violation, ...]

    @property
    def is_valid(self) -> bool:
        return not self.violations

    @property
    def total_wait_min(self) -> float:
        return sum(t.total_wait_min for t in self.timelines)

    @property
    def total_trip_min(self) -> float:
        return sum(t.trip_min for t in self.timelines)

    @property
    def makespan_min(self) -> float:
        """Time from the first departure to the last arrival across the network."""
        if not self.timelines:
            return 0.0
        first_departure = min(t.departure_min for t in self.timelines)
        last_arrival = max(t.arrival_min for t in self.timelines)
        return last_arrival - first_departure

    def timeline_for(self, bus_id: str) -> BusTimeline:
        return next(t for t in self.timelines if t.bus_id == bus_id)

    def wait_by_operator(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for timeline in self.timelines:
            totals[timeline.operator_id] = totals.get(timeline.operator_id, 0.0) + timeline.total_wait_min
        return totals
