"""Plan-generation strategies (Phase 1) and their registry."""
from __future__ import annotations

from src.scheduler.registry import Registry
from src.scheduler.strategies.base import ChargingPlanStrategy
from src.scheduler.strategies.feasible_plans import AllFeasiblePlansStrategy
from src.scheduler.strategies.minimal_plans import MinimalChargingStrategy

STRATEGY_REGISTRY: Registry[ChargingPlanStrategy] = Registry("strategy")
STRATEGY_REGISTRY.register("all_feasible", AllFeasiblePlansStrategy)
STRATEGY_REGISTRY.register("minimal", MinimalChargingStrategy)

__all__ = [
    "AllFeasiblePlansStrategy",
    "ChargingPlanStrategy",
    "MinimalChargingStrategy",
    "STRATEGY_REGISTRY",
]
