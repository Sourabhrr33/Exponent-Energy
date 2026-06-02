"""Strategy: offer every range-feasible plan to the scorer."""
from __future__ import annotations

from src.domain.entities.bus import Bus
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.scenario import Scenario
from src.scheduler.strategies.base import ChargingPlanStrategy, feasible_plans


class AllFeasiblePlansStrategy(ChargingPlanStrategy):
    """Hand the scorer the full feasible set and let weights pick the winner.

    This maximises the scorer's freedom: with light contention it will converge
    on minimal-charge plans (less driving + charging time), but under heavy
    contention it can choose an extra stop or a different station to dodge a
    queue. That flexibility is what makes weight changes visibly reshape a
    schedule.
    """

    def candidate_plans(self, bus: Bus, scenario: Scenario) -> list[ChargingPlan]:
        return feasible_plans(bus, scenario)
