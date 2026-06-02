"""Soft rule 3 — total time across the whole network should be low."""
from __future__ import annotations

from src.domain.models.bus_timeline import BusTimeline
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.base import Rule


class NetworkEfficiencyRule(Rule):
    """Penalise this bus's contribution to total network time.

    Trip time = driving + charging + waiting, so this rule prices the *whole*
    cost of a plan, not just its queueing. It is what pushes the scheduler
    toward minimal-charge plans when contention is light (each extra 25-minute
    stop is real network time), and it is distinct from the individual rule,
    which sees only waiting. Minimising it greedily per bus minimises the sum of
    trip times across the network.
    """

    @property
    def name(self) -> str:
        return "network_efficiency"

    @property
    def weight_key(self) -> str:
        return "overall"

    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        return candidate.trip_min
