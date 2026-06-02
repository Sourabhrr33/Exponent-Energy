"""The engine end-to-end on small, hand-built scenarios."""
from __future__ import annotations

import pytest

from src.domain.value_objects.direction import Direction
from src.scheduler.engine import InfeasibleScenarioError
from src.services.scheduler_service import SchedulerService
from tests.conftest import build_scenario, make_bus


def test_single_bus_takes_two_charges_and_arrives():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    result = SchedulerService().run(scenario)
    timeline = result.timelines[0]
    assert result.is_valid
    assert timeline.charge_count == 2          # 540 km needs >= 2 charges at 240 km range
    assert timeline.total_wait_min == 0        # nothing to contend with
    assert timeline.arrival_min == pytest.approx(590)


def test_contention_forces_a_wait_but_stays_valid():
    # Three buses, 5 min apart, all forced onto a single-charger world (only B and D usable).
    buses = tuple(make_bus(f"b{i}", i * 5) for i in range(3))
    scenario = build_scenario(buses=buses, stations=("B", "D"))
    result = SchedulerService().run(scenario)
    assert result.is_valid
    assert result.total_wait_min > 0           # one charger at B forces queueing
    assert all(t.charge_count == 2 for t in result.timelines)


def test_engine_is_deterministic():
    buses = tuple(make_bus(f"b{i}", i * 8, direction=Direction.FORWARD) for i in range(6))
    scenario = build_scenario(buses=buses)
    first = SchedulerService().run(scenario)
    second = SchedulerService().run(scenario)
    assert [t.plan.stations for t in first.timelines] == [t.plan.stations for t in second.timelines]
    assert first.total_wait_min == second.total_wait_min


def test_infeasible_scenario_raises():
    scenario = build_scenario(buses=(make_bus("b", 0),), range_km=90)
    with pytest.raises(InfeasibleScenarioError):
        SchedulerService().run(scenario)


def test_doubling_chargers_removes_contention():
    buses = tuple(make_bus(f"b{i}", i * 5) for i in range(3))
    one = SchedulerService().run(build_scenario(buses=buses, stations=("B", "D"), chargers=1))
    two = SchedulerService().run(build_scenario(buses=buses, stations=("B", "D"), chargers=2))
    assert two.total_wait_min < one.total_wait_min  # capacity is pure data, no engine change
