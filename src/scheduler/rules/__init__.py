"""Soft rules (Phase 2 objectives) and their registry.

To add a soft objective: write a ``Rule`` subclass, register it here under a
name, give it a ``weight_key``, then list that name in a scenario's ``rules``
and (optionally) its weight in ``weights``. The engine, scorer and UI need no
changes.
"""
from __future__ import annotations

from src.scheduler.registry import Registry
from src.scheduler.rules.base import Rule
from src.scheduler.rules.individual_wait_rule import IndividualWaitRule
from src.scheduler.rules.network_efficiency_rule import NetworkEfficiencyRule
from src.scheduler.rules.operator_fairness_rule import OperatorFairnessRule

RULE_REGISTRY: Registry[Rule] = Registry("rule")
RULE_REGISTRY.register("individual_wait", IndividualWaitRule)
RULE_REGISTRY.register("operator_fairness", OperatorFairnessRule)
RULE_REGISTRY.register("network_efficiency", NetworkEfficiencyRule)

__all__ = [
    "IndividualWaitRule",
    "NetworkEfficiencyRule",
    "OperatorFairnessRule",
    "RULE_REGISTRY",
    "Rule",
]
