"""SchedulerService — the composition root that assembles an engine per scenario.

This is the one place dependency injection happens. It reads the *names* a
scenario declared (strategy, rules, constraints), resolves them through the
registries, and hands the concrete instances to a fresh engine. The UI talks
only to this service; it never imports a rule, a constraint or the engine. Swap
a registry or inject a different scorer/dispatch policy here and the whole
system's behaviour changes from one seam.
"""
from __future__ import annotations

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.scheduler.constraints import CONSTRAINT_REGISTRY
from src.scheduler.constraints.base import Constraint
from src.scheduler.dispatch import DISPATCH_REGISTRY
from src.scheduler.engine import SchedulingEngine
from src.scheduler.policy import DispatchOrder
from src.scheduler.registry import Registry
from src.scheduler.rules import RULE_REGISTRY
from src.scheduler.rules.base import Rule
from src.scheduler.scoring.scorer import ScoreCalculator, WeightedSumScoreCalculator
from src.scheduler.strategies import STRATEGY_REGISTRY
from src.scheduler.strategies.base import ChargingPlanStrategy


class SchedulerService:
    def __init__(
        self,
        *,
        strategy_registry: Registry[ChargingPlanStrategy] = STRATEGY_REGISTRY,
        rule_registry: Registry[Rule] = RULE_REGISTRY,
        constraint_registry: Registry[Constraint] = CONSTRAINT_REGISTRY,
        dispatch_registry: Registry[DispatchOrder] = DISPATCH_REGISTRY,
        scorer: ScoreCalculator | None = None,
    ) -> None:
        self._strategy_registry = strategy_registry
        self._rule_registry = rule_registry
        self._constraint_registry = constraint_registry
        self._dispatch_registry = dispatch_registry
        self._scorer = scorer or WeightedSumScoreCalculator()

    def build_engine(self, scenario: Scenario) -> SchedulingEngine:
        return SchedulingEngine(
            strategy=self._strategy_registry.create(scenario.strategy_key),
            scorer=self._scorer,
            rules=self._rule_registry.create_many(scenario.rule_keys),
            constraints=self._constraint_registry.create_many(scenario.constraint_keys),
            dispatch=self._dispatch_registry.create(scenario.dispatch_key),
        )

    def run(self, scenario: Scenario) -> SchedulerResult:
        return self.build_engine(scenario).schedule(scenario)
