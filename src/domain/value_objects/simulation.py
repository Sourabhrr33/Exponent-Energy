"""Simulation kinematics."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """Maps distances to wall-clock minutes.

    Travel time is a pure function of distance and a single network-wide speed.
    Keeping speed here (instead of inlining ``distance / 60``) means a future
    "buses travel at different speeds" or "time-of-day traffic factor" change
    becomes a new field or a strategy swap, not a sweep through the codebase.
    """

    speed_kmph: float

    def __post_init__(self) -> None:
        if self.speed_kmph <= 0:
            raise ValueError("speed_kmph must be positive")

    def travel_minutes(self, distance_km: float) -> float:
        return distance_km / self.speed_kmph * 60.0
