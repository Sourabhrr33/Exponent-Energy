"""Registry of dispatch-order policies (config-driven, like rules)."""
from __future__ import annotations

from src.scheduler.policy import DispatchOrder, FifoDispatchOrder, WeightedDispatchOrder
from src.scheduler.registry import Registry

DISPATCH_REGISTRY: Registry[DispatchOrder] = Registry("dispatch")
DISPATCH_REGISTRY.register("weighted", WeightedDispatchOrder)
DISPATCH_REGISTRY.register("fifo", FifoDispatchOrder)

__all__ = ["DISPATCH_REGISTRY"]
