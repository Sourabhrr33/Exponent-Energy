"""BusTimeline: the scheduler's per-bus output."""
from __future__ import annotations

from dataclasses import dataclass

from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.value_objects.direction import Direction


@dataclass(frozen=True, slots=True)
class BusTimeline:
    """The complete, resolved schedule for one bus.

    This is the primary unit the engine produces and the UI renders: departure,
    the ordered charging sessions (with any waits), and final arrival. All
    headline figures (total wait, trip time, number of charges) are *derived*
    from the sessions so they can never disagree with the underlying events.
    """

    bus_id: str
    operator_id: str
    route_id: str
    direction: Direction
    departure_min: float
    arrival_min: float
    plan: ChargingPlan
    sessions: tuple[ChargingSession, ...]

    @property
    def total_wait_min(self) -> float:
        return sum(s.wait_min for s in self.sessions)

    @property
    def total_charge_min(self) -> float:
        return sum(s.duration_min for s in self.sessions)

    @property
    def trip_min(self) -> float:
        return self.arrival_min - self.departure_min

    @property
    def driving_min(self) -> float:
        return self.trip_min - self.total_wait_min - self.total_charge_min

    @property
    def charge_count(self) -> int:
        return len(self.sessions)
