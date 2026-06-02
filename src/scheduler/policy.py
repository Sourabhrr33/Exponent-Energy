"""DispatchOrder — the weight-driven "who claims a charger first" decision.

The two-phase scheduler makes two kinds of choice. *Which stations* a bus uses
is answered by the contention-aware plan greedy (it spreads load across stations
to avoid queues). *Which bus gets first pick of a contested charger* is answered
here, by committing buses in a weight-driven order — and this is the order the
per-station view exposes.

The base order is first-come-first-served by departure. The three soft weights
bend it:

* **individual** ("no single bus waits too long") and **overall** ("total
  network time low") both pull toward efficient FCFS — on this homogeneous route
  (every bus drives the same 540 km) serving in arrival order is what bounds
  both the worst wait *and* the total wait, so the two objectives coincide here.
* **operator** ("each fleet runs smoothly as a group") pulls the other way: it
  protects a *dominant* operator by lifting its buses ahead of the queue so they
  charge as a block.

These genuinely trade off, and the *ratio* of the weights — not their absolute
size — decides the outcome:

    excess     = max(0, operator_weight − mean(individual_weight, overall_weight))
    dominance  = how far an operator exceeds its fair share of the fleet, in [0, 1]
    priority   = fcfs_rank − excess · dominance        (lower charges first)

So at the default (all weights equal) ``excess`` is zero and the schedule is
pure efficient FCFS; raise ``operator`` above the efficiency weights and
over-represented fleets (Scenario 4's KPN) are increasingly pulled forward,
while balanced fleets (Scenario 1) have ``dominance ≈ 0`` and are untouched at
*any* weighting. That ``individual`` and ``overall`` align is a property of this
world, not the design: they are independent hooks, and an objective that makes
them diverge (time-of-day electricity pricing, where ``overall`` weighs cost not
time) pulls them apart with no code change.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from typing import Callable, Sequence

from src.domain.entities.bus import Bus
from src.domain.models.scenario import Scenario


class DispatchOrder(ABC):
    """Decides the order in which buses claim charger reservations."""

    @abstractmethod
    def order(self, buses: Sequence[Bus], scenario: Scenario) -> list[Bus]:
        ...


def _normalised_ranks(buses: Sequence[Bus], signal: Callable[[Bus], float]) -> dict[str, float]:
    """Rank buses by ``signal`` (0 = first) scaled to ``[0, 1]``."""
    ordered_values = sorted({signal(bus) for bus in buses})
    span = len(ordered_values) - 1
    rank_of = {value: (rank / span if span else 0.0) for rank, value in enumerate(ordered_values)}
    return {bus.id: rank_of[signal(bus)] for bus in buses}


def _operator_dominance(buses: Sequence[Bus]) -> dict[str, float]:
    """How far each operator exceeds its fair share of the fleet, in ``[0, 1]``.

    Fair share is ``1 / number_of_operators``. An operator at or below it scores
    0 (no protection); the most over-represented operator approaches 1. Balanced
    fleets therefore score ~0 everywhere, which is why a balanced scenario is
    immune to the operator weight at any setting.
    """
    fleet_size = Counter(bus.operator_id for bus in buses)
    total = len(buses)
    fair_share = 1.0 / len(fleet_size)
    headroom = 1.0 - fair_share
    dominance: dict[str, float] = {}
    for operator_id, size in fleet_size.items():
        excess_share = max(0.0, size / total - fair_share)
        dominance[operator_id] = excess_share / headroom if headroom else 0.0
    return dominance


class WeightedDispatchOrder(DispatchOrder):
    """FCFS, bent toward protecting dominant fleets as the operator weight rises."""

    def order(self, buses: Sequence[Bus], scenario: Scenario) -> list[Bus]:
        if not buses:
            return []
        fcfs_rank = _normalised_ranks(buses, lambda bus: bus.departure_min)
        dominance = _operator_dominance(buses)

        w_individual = scenario.weights.for_key("individual")
        w_operator = scenario.weights.for_key("operator")
        w_overall = scenario.weights.for_key("overall")
        efficiency_weight = (w_individual + w_overall) / 2.0
        excess = max(0.0, w_operator - efficiency_weight)

        def sort_key(bus: Bus) -> tuple[float, float, float, str]:
            priority = fcfs_rank[bus.id] - excess * dominance[bus.operator_id]
            # A higher ``priority`` attribute jumps the queue ahead of everything
            # else. It defaults to 0, so today's scenarios are unaffected — but a
            # "priority bus" becomes a pure data change with no engine edit.
            return (-bus.priority, priority, bus.departure_min, bus.id)

        return sorted(buses, key=sort_key)


class FifoDispatchOrder(DispatchOrder):
    """Pure first-come-first-served by departure — a weight-independent control.

    Useful in tests: any schedule difference a weight produces can be measured
    against this fixed order.
    """

    def order(self, buses: Sequence[Bus], scenario: Scenario) -> list[Bus]:
        return sorted(buses, key=lambda bus: (bus.departure_min, bus.id))
