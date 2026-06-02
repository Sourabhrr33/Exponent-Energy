"""Hard rule: a bus never exceeds its battery range between charges."""
from __future__ import annotations

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.models.violation import Violation
from src.scheduler.constraints.base import Constraint


class RangeConstraint(Constraint):
    """Every leg — origin→first charge, charge→charge, last charge→destination —
    must be within :attr:`BatterySpec.range_km`.

    The plan generator only ever emits range-feasible plans, so this constraint
    is defence-in-depth: it independently re-derives each leg from the route
    geometry and proves the shipped schedule is sound, rather than trusting the
    generator.
    """

    @property
    def name(self) -> str:
        return "battery_range"

    def validate(self, result: SchedulerResult, scenario: Scenario) -> list[Violation]:
        violations: list[Violation] = []
        bus_by_id = {bus.id: bus for bus in scenario.buses}
        for timeline in result.timelines:
            bus = bus_by_id[timeline.bus_id]
            route = scenario.route_for(bus)
            distance_from_origin = route.distance_from_origin(bus.direction)
            checkpoints = [0.0]
            checkpoints += [distance_from_origin[s] for s in timeline.plan.stations]
            checkpoints.append(route.total_distance)
            for start, end in zip(checkpoints, checkpoints[1:]):
                leg = end - start
                if not scenario.battery.can_cover(leg):
                    violations.append(
                        Violation(
                            constraint=self.name,
                            subject=timeline.bus_id,
                            detail=f"leg of {leg:.0f} km exceeds range {scenario.battery.range_km:.0f} km",
                        )
                    )
        return violations
