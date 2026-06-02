"""SchedulingContext — the world state a soft rule scores against.

During greedy construction the engine commits one bus at a time. Each candidate
plan is priced against the *current* context (everything already committed). The
context exposes the running aggregates a rule needs — today, per-operator
accumulated wait — so a rule can express operator-level objectives without
reaching into engine internals or recomputing sums on every call. New aggregates
are added here as new rules require them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.scenario import Scenario


@dataclass(slots=True)
class SchedulingContext:
    scenario: Scenario
    committed: list[BusTimeline] = field(default_factory=list)
    _operator_wait: dict[str, float] = field(default_factory=dict)

    def add(self, timeline: BusTimeline) -> None:
        """Fold a freshly committed timeline into the running aggregates."""
        self.committed.append(timeline)
        operator = timeline.operator_id
        self._operator_wait[operator] = self._operator_wait.get(operator, 0.0) + timeline.total_wait_min

    def operator_committed_wait(self, operator_id: str) -> float:
        """Total wait already committed to ``operator_id``'s fleet so far."""
        return self._operator_wait.get(operator_id, 0.0)
