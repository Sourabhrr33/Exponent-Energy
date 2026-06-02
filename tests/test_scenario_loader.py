"""Loading and validating scenario JSON into the domain."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from src.services.scenario_loader import ScenarioSchema, parse_clock
from src.domain.value_objects.direction import Direction


@pytest.mark.parametrize("text,minutes", [("19:00", 1140), ("00:00", 0), ("21:15", 1275), ("8:05", 485)])
def test_parse_clock(text, minutes):
    assert parse_clock(text) == minutes


def test_parse_clock_accepts_raw_minutes():
    assert parse_clock(90) == 90


def test_parse_clock_rejects_garbage():
    with pytest.raises(ValueError):
        parse_clock("not-a-time")


def _minimal_payload() -> dict:
    return {
        "id": "s",
        "name": "S",
        "battery": {"range_km": 240, "charge_duration_min": 25},
        "weights": {"individual": 1.0, "operator": 1.0, "overall": 1.0},
        "routes": [{
            "id": "r",
            "nodes": ["Bengaluru", "A", "B", "C", "D", "Kochi"],
            "segments": [
                {"start": "Bengaluru", "end": "A", "distance_km": 100},
                {"start": "A", "end": "B", "distance_km": 120},
                {"start": "B", "end": "C", "distance_km": 100},
                {"start": "C", "end": "D", "distance_km": 120},
                {"start": "D", "end": "Kochi", "distance_km": 100},
            ],
        }],
        "stations": [{"id": s, "chargers": 1} for s in "ABCD"],
        "operators": [{"id": "kpn", "name": "KPN"}],
        "buses": [{"id": "bus-1", "operator": "kpn", "route": "r", "direction": "forward", "departure": "19:00"}],
    }


def test_to_domain_maps_fields():
    scenario = ScenarioSchema.model_validate(_minimal_payload()).to_domain()
    assert scenario.battery.range_km == 240
    assert scenario.simulation.speed_kmph == 60.0          # schema default
    assert scenario.strategy_key == "all_feasible"          # scheduler defaults applied
    assert scenario.dispatch_key == "weighted"
    bus = scenario.buses[0]
    assert bus.direction is Direction.FORWARD
    assert bus.departure_min == 1140


def test_unknown_operator_is_rejected():
    payload = _minimal_payload()
    payload["buses"][0]["operator"] = "ghost"
    with pytest.raises(ValidationError, match="unknown operator"):
        ScenarioSchema.model_validate(payload)


def test_station_not_on_route_is_rejected():
    payload = _minimal_payload()
    payload["stations"].append({"id": "Z", "chargers": 1})
    with pytest.raises(ValidationError, match="not present on any route"):
        ScenarioSchema.model_validate(payload)


def test_unknown_field_is_rejected():
    payload = _minimal_payload()
    payload["surprise"] = True
    with pytest.raises(ValidationError):
        ScenarioSchema.model_validate(payload)


def test_all_five_scenarios_load(loader):
    scenarios = loader.load_all()
    assert len(scenarios) == 5
    assert {s.id for s in scenarios} == {f"scenario-{i}" for i in range(1, 6)}


def test_scenario_files_are_well_formed_json(scenario_dir):
    for path in scenario_dir.glob("*.json"):
        json.loads(path.read_text())  # raises if malformed
