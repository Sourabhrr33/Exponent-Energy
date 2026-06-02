"""Immutable value objects: identity-free, equality-by-value building blocks."""
from __future__ import annotations

from src.domain.value_objects.battery import BatterySpec
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.simulation import SimulationConfig
from src.domain.value_objects.weights import WeightConfig

__all__ = ["BatterySpec", "Direction", "SimulationConfig", "WeightConfig"]
