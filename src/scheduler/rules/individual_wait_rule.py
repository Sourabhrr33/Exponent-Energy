"""Soft rule 1 — no single bus should wait too long."""
from __future__ import annotations

from src.domain.models.bus_timeline import BusTimeline
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.base import Rule


class IndividualWaitRule(Rule):
    """Penalise this bus's own queueing time.

    Cost combines total queueing with an extra penalty on the single worst
    wait, so a plan that splits waiting into two short queues is preferred over
    one with a single long one — the literal reading of "no *single* bus should
    wait too long". Pure function of the candidate; ignores the rest of the
    network, which is the network rule's concern.
    """

    WORST_WAIT_PENALTY = 0.5

    @property
    def name(self) -> str:
        return "individual_wait"

    @property
    def weight_key(self) -> str:
        return "individual"

    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        if not candidate.sessions:
            return 0.0
        worst_wait = max(s.wait_min for s in candidate.sessions)
        return candidate.total_wait_min + self.WORST_WAIT_PENALTY * worst_wait
