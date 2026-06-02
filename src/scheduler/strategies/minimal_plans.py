"""Strategy: restrict the scorer to minimal-charge plans."""
from __future__ import annotations

from src.domain.entities.bus import Bus
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.scenario import Scenario
from src.scheduler.strategies.base import ChargingPlanStrategy, feasible_plans


class MinimalChargingStrategy(ChargingPlanStrategy):
    """Only consider plans with the fewest possible charging stops.

    A conservative policy for operators who treat every stop as pure cost
    (driver time, charge fees) and accept queueing over an extra detour. Exists
    to demonstrate that the *plan-selection policy* is itself swappable by name
    from a scenario file — the engine cannot tell which strategy it was handed.
    """

    def candidate_plans(self, bus: Bus, scenario: Scenario) -> list[ChargingPlan]:
        plans = feasible_plans(bus, scenario)
        if not plans:
            return plans
        fewest = min(plan.charge_count for plan in plans)
        return [plan for plan in plans if plan.charge_count == fewest]
