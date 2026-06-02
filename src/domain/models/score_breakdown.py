"""ScoreBreakdown: a transparent, per-rule view of a plan's cost."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RuleContribution:
    """One rule's contribution to a plan's total weighted cost."""

    rule_name: str
    weight_key: str
    weight: float
    raw_cost: float

    @property
    def weighted_cost(self) -> float:
        return self.weight * self.raw_cost


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    """The full, auditable cost of a candidate plan.

    Storing every rule's raw and weighted contribution (rather than only the
    final number) is what makes a schedule *defensible*: a reviewer can see
    precisely why one plan beat another, and which weight drove the decision.
    """

    contributions: tuple[RuleContribution, ...]

    @property
    def total(self) -> float:
        return sum(c.weighted_cost for c in self.contributions)

    def raw_for(self, weight_key: str) -> float:
        return sum(c.raw_cost for c in self.contributions if c.weight_key == weight_key)
