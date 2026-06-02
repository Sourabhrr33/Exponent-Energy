"""Battery and charging physics as an immutable value object."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BatterySpec:
    """Energy model for a bus, expressed in driving range rather than kWh.

    The assignment fixes "charge always to full", so a single ``range_km``
    plus a fixed ``charge_duration_min`` fully describes the physics. The value
    object stays deliberately small: richer models (state-of-charge curves,
    per-operator battery sizes, degradation) slot in as additional fields here
    without touching the scheduler, because everything reads the battery through
    this object rather than through hard-coded constants.
    """

    range_km: float
    charge_duration_min: float

    def __post_init__(self) -> None:
        if self.range_km <= 0:
            raise ValueError("range_km must be positive")
        if self.charge_duration_min < 0:
            raise ValueError("charge_duration_min must be non-negative")

    def can_cover(self, distance_km: float) -> bool:
        """Whether a full battery can traverse ``distance_km`` without charging."""
        return distance_km <= self.range_km + 1e-9
