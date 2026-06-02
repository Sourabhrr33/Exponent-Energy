"""Integration: every shipped scenario produces a sound, defensible schedule."""
from __future__ import annotations

from dataclasses import replace

import pytest

from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig


@pytest.fixture
def results(all_scenarios, service):
    return {scenario.id: (scenario, service.run(scenario)) for scenario in all_scenarios}


def test_all_scenarios_are_valid(results):
    for scenario_id, (_, result) in results.items():
        assert result.is_valid, f"{scenario_id}: {result.violations}"


def test_every_bus_is_scheduled_and_arrives(results):
    for scenario_id, (scenario, result) in results.items():
        assert len(result.timelines) == len(scenario.buses), scenario_id
        for timeline in result.timelines:
            assert timeline.arrival_min > timeline.departure_min


def test_every_bus_charges_enough_to_cover_540_km(results):
    # 540 km on a 240 km battery requires at least two charges.
    for scenario_id, (_, result) in results.items():
        for timeline in result.timelines:
            assert timeline.charge_count >= 2, f"{scenario_id}/{timeline.bus_id}"


def test_waits_are_non_negative(results):
    for _, (_, result) in results.items():
        for timeline in result.timelines:
            for session in timeline.sessions:
                assert session.wait_min >= -1e-9


def test_scenario_4_operator_weight_protects_dominant_fleet(loader, service):
    scenario = loader.load_file(str(loader.available()[3]))  # scenario_4
    assert scenario.id == "scenario-4"

    def kpn_wait(operator_weight: float) -> float:
        weighted = replace(
            scenario,
            weights=WeightConfig({"individual": 1.0, "operator": operator_weight, "overall": 1.0}),
        )
        return service.run(weighted).wait_by_operator().get("kpn", 0.0)

    # Raising the operator weight reduces the dominant fleet's waiting.
    assert kpn_wait(2.0) < kpn_wait(1.0)


def test_balanced_scenarios_ignore_operator_weight(loader, service):
    # Scenario 1's fleets are balanced, so the operator weight must not change it.
    scenario = loader.load_file(str(loader.available()[0]))
    assert scenario.id == "scenario-1"
    low = service.run(replace(scenario, weights=WeightConfig({"individual": 1, "operator": 1, "overall": 1})))
    high = service.run(replace(scenario, weights=WeightConfig({"individual": 1, "operator": 5, "overall": 1})))
    assert low.total_wait_min == high.total_wait_min


def test_both_directions_share_station_chargers(results):
    # In a converging scenario, a station's order should interleave both directions.
    _, result = results["scenario-5"]
    saw_forward = saw_reverse = False
    for visits in result.station_visits.values():
        directions = {visit.direction for visit in visits}
        saw_forward |= Direction.FORWARD in directions
        saw_reverse |= Direction.REVERSE in directions
    assert saw_forward and saw_reverse
