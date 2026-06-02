"""Rule — the soft-objective interface (the Rule Engine seam).

A rule turns a candidate timeline + the current context into a *cost in
minutes* (lower is better). It advertises a ``weight_key`` so the scorer can
look up its tunable weight, and a human ``name`` for the audit trail. Rules are
pure and stateless; all mutable knowledge comes through the context. That is
what lets the scorer treat any number of rules uniformly — no ``if`` ladder,
just a list of polymorphic costs.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.models.bus_timeline import BusTimeline
from src.scheduler.context import SchedulingContext


class Rule(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def weight_key(self) -> str:
        """The key into :class:`WeightConfig` whose value scales this rule."""

    @abstractmethod
    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        """Penalty for choosing ``candidate`` given everything committed so far."""
