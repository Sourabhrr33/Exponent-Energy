"""Hard rule: a charger serves one bus at a time (and only as many chargers
as the station actually has are ever used)."""
from __future__ import annotations

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.models.violation import Violation
from src.scheduler.constraints.base import Constraint
from src.scheduler.resources.charger_availability import TIME_EPSILON_MIN


class ChargerCapacityConstraint(Constraint):
    """No two charging sessions overlap on the same physical charger, and no
    bus is ever assigned to a charger index the station does not have.

    This proves the contention model held: the reservation resource should make
    overlaps impossible, so any violation here is a real bug the tests will
    catch — exactly why an independent validator is worth keeping.
    """

    @property
    def name(self) -> str:
        return "charger_capacity"

    def validate(self, result: SchedulerResult, scenario: Scenario) -> list[Violation]:
        violations: list[Violation] = []
        for station_id, visits in result.station_visits.items():
            capacity = scenario.stations[station_id].charger_count
            per_charger: dict[int, list[tuple[float, float, str]]] = {}
            for visit in visits:
                if visit.charger_index >= capacity:
                    violations.append(
                        Violation(
                            constraint=self.name,
                            subject=station_id,
                            detail=f"{visit.bus_id} uses charger #{visit.charger_index} "
                            f"but {station_id} has {capacity}",
                        )
                    )
                per_charger.setdefault(visit.charger_index, []).append(
                    (visit.start_min, visit.end_min, visit.bus_id)
                )
            for charger_index, blocks in per_charger.items():
                blocks.sort()
                # Compare each block against the latest-ending block before it, not
                # just its immediate predecessor, so a long session that overlaps
                # several later ones is reported against every one of them.
                latest_end, latest_bus = float("-inf"), ""
                for start, end, bus in blocks:
                    if start < latest_end - TIME_EPSILON_MIN:
                        violations.append(
                            Violation(
                                constraint=self.name,
                                subject=station_id,
                                detail=f"charger #{charger_index}: {bus} starts before {latest_bus} finishes",
                            )
                        )
                    if end > latest_end:
                        latest_end, latest_bus = end, bus
        return violations
