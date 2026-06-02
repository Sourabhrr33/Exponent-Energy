"""Value-object invariants: battery, simulation, weights, direction."""
from __future__ import annotations

import pytest

from src.domain.value_objects.battery import BatterySpec
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.simulation import SimulationConfig
from src.domain.value_objects.weights import WeightConfig


def test_battery_can_cover_respects_range():
    battery = BatterySpec(range_km=240, charge_duration_min=25)
    assert battery.can_cover(240)
    assert battery.can_cover(239.9)
    assert not battery.can_cover(240.1)


@pytest.mark.parametrize("bad", [0, -10])
def test_battery_rejects_non_positive_range(bad):
    with pytest.raises(ValueError):
        BatterySpec(range_km=bad, charge_duration_min=25)


def test_simulation_travel_time_scales_with_speed():
    assert SimulationConfig(60).travel_minutes(100) == pytest.approx(100)
    assert SimulationConfig(120).travel_minutes(100) == pytest.approx(50)


def test_simulation_rejects_non_positive_speed():
    with pytest.raises(ValueError):
        SimulationConfig(0)


def test_weight_config_defaults_missing_key_to_default():
    weights = WeightConfig({"individual": 2.0}, default_weight=1.0)
    assert weights.for_key("individual") == 2.0
    assert weights.for_key("operator") == 1.0  # missing -> default, never dropped
    assert weights["overall"] == 1.0


def test_weight_config_is_immutable():
    weights = WeightConfig({"individual": 1.0})
    with pytest.raises(TypeError):
        weights.values["individual"] = 9.0  # type: ignore[index]


def test_direction_opposite():
    assert Direction.FORWARD.opposite is Direction.REVERSE
    assert Direction.REVERSE.opposite is Direction.FORWARD
