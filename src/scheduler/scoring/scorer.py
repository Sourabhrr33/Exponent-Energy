"""ScoreCalculator — combine weighted rule costs into an auditable total."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.score_breakdown import RuleContribution, ScoreBreakdown
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.base import Rule


class ScoreCalculator(ABC):
    """Strategy for turning (candidate, rules, weights) into a score.

    Abstracted so the *aggregation* itself is swappable — today a weighted sum,
    tomorrow a lexicographic tie-break or a normalised/“utopia-point” scheme —
    without touching rules or the engine.
    """

    @abstractmethod
    def score(
        self,
        candidate: BusTimeline,
        context: SchedulingContext,
        rules: Sequence[Rule],
        weights: WeightConfig,
    ) -> ScoreBreakdown:
        ...


class WeightedSumScoreCalculator(ScoreCalculator):
    """The classic weighted-sum aggregation: ``Σ weightᵢ · costᵢ``.

    Iterates rules polymorphically — no knowledge of any concrete rule — and
    records each contribution so the resulting :class:`ScoreBreakdown` explains
    itself. This single method is the entirety of "how weights combine"; there
    is nowhere else weights are applied.
    """

    def score(
        self,
        candidate: BusTimeline,
        context: SchedulingContext,
        rules: Sequence[Rule],
        weights: WeightConfig,
    ) -> ScoreBreakdown:
        contributions = tuple(
            RuleContribution(
                rule_name=rule.name,
                weight_key=rule.weight_key,
                weight=weights.for_key(rule.weight_key),
                raw_cost=rule.cost(candidate, context),
            )
            for rule in rules
        )
        return ScoreBreakdown(contributions)
