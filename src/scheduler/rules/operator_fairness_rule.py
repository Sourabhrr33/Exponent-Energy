"""Soft rule 2 — each operator's fleet should run smoothly as a group."""
from __future__ import annotations

from src.domain.models.bus_timeline import BusTimeline
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.base import Rule


class OperatorFairnessRule(Rule):
    """Penalise *concentrating* delay on one operator's fleet.

    The smoothness of a fleet is modelled as the L2 (sum-of-squares) norm of its
    buses' waits — a convex penalty that punishes one bus waiting 40 min far
    more than two waiting 20 min each. This rule returns the *marginal* increase
    in that norm from adding the candidate:

        Δ = (W_before + w)^2 − W_before^2 = 2·W_before·w + w^2

    where ``W_before`` is the operator's already-committed wait and ``w`` is the
    candidate's wait. The crucial property: the marginal cost of a minute of
    waiting *grows with how loaded the operator already is*. So when one
    operator dominates the fleet (Scenario 4), turning this weight up makes the
    scheduler protect that operator's buses noticeably harder than an unweighted
    run would — producing a visibly different schedule.
    """

    @property
    def name(self) -> str:
        return "operator_fairness"

    @property
    def weight_key(self) -> str:
        return "operator"

    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        committed = context.operator_committed_wait(candidate.operator_id)
        wait = candidate.total_wait_min
        return 2.0 * committed * wait + wait * wait
