"""Hard constraints and their registry."""
from __future__ import annotations

from src.scheduler.constraints.base import Constraint
from src.scheduler.constraints.charger_capacity_constraint import ChargerCapacityConstraint
from src.scheduler.constraints.range_constraint import RangeConstraint
from src.scheduler.constraints.route_order_constraint import RouteOrderConstraint
from src.scheduler.registry import Registry

CONSTRAINT_REGISTRY: Registry[Constraint] = Registry("constraint")
CONSTRAINT_REGISTRY.register("battery_range", RangeConstraint)
CONSTRAINT_REGISTRY.register("charger_capacity", ChargerCapacityConstraint)
CONSTRAINT_REGISTRY.register("route_order", RouteOrderConstraint)

__all__ = [
    "CONSTRAINT_REGISTRY",
    "ChargerCapacityConstraint",
    "Constraint",
    "RangeConstraint",
    "RouteOrderConstraint",
]
