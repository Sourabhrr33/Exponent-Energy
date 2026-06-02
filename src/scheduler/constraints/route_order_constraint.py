"""Hard rule: a bus visits stations in route order — no backtracking."""
from __future__ import annotations

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.models.violation import Violation
from src.scheduler.constraints.base import Constraint


class RouteOrderConstraint(Constraint):
    """Charging stops appear in strictly increasing distance-from-origin order,
    and charging times are non-decreasing along the trip.

    Encodes "buses move forward only": a plan may skip stations but may never
    revisit one or charge out of sequence.
    """

    @property
    def name(self) -> str:
        return "route_order"

    def validate(self, result: SchedulerResult, scenario: Scenario) -> list[Violation]:
        violations: list[Violation] = []
        bus_by_id = {bus.id: bus for bus in scenario.buses}
        for timeline in result.timelines:
            bus = bus_by_id[timeline.bus_id]
            distance_from_origin = scenario.route_for(bus).distance_from_origin(bus.direction)
            positions = [distance_from_origin[s] for s in timeline.plan.stations]
            if any(b <= a for a, b in zip(positions, positions[1:])):
                violations.append(
                    Violation(
                        constraint=self.name,
                        subject=timeline.bus_id,
                        detail=f"stations {timeline.plan.stations} are not in forward route order",
                    )
                )
            starts = [s.start_min for s in timeline.sessions]
            if any(b < a for a, b in zip(starts, starts[1:])):
                violations.append(
                    Violation(
                        constraint=self.name,
                        subject=timeline.bus_id,
                        detail="charging events are not monotonically ordered in time",
                    )
                )
        return violations
