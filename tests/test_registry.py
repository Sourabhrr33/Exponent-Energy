"""The registry: the seam that makes rules/constraints/strategies config-driven."""
from __future__ import annotations

import pytest

from src.scheduler.constraints import CONSTRAINT_REGISTRY
from src.scheduler.dispatch import DISPATCH_REGISTRY
from src.scheduler.registry import Registry
from src.scheduler.rules import RULE_REGISTRY
from src.scheduler.strategies import STRATEGY_REGISTRY


def test_register_and_create():
    registry: Registry[str] = Registry("thing")
    registry.register("greeting", lambda: "hello")
    assert registry.create("greeting") == "hello"
    assert "greeting" in registry


def test_duplicate_registration_is_rejected():
    registry: Registry[str] = Registry("thing")
    registry.register("x", lambda: "a")
    with pytest.raises(ValueError):
        registry.register("x", lambda: "b")


def test_unknown_name_lists_options():
    registry: Registry[str] = Registry("thing")
    registry.register("known", lambda: "k")
    with pytest.raises(KeyError, match="known"):
        registry.create("missing")


def test_default_registries_expose_the_shipped_components():
    assert set(RULE_REGISTRY.names()) >= {"individual_wait", "operator_fairness", "network_efficiency"}
    assert set(CONSTRAINT_REGISTRY.names()) >= {"battery_range", "charger_capacity", "route_order"}
    assert set(STRATEGY_REGISTRY.names()) >= {"all_feasible", "minimal"}
    assert set(DISPATCH_REGISTRY.names()) >= {"weighted", "fifo"}
