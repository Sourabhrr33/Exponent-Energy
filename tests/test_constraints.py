"""Hard constraints catch range, capacity and route-order breaches."""
from __future__ import annotations

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.models.scheduler_result import SchedulerResult, StationVisit
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.constraints.charger_capacity_constraint import ChargerCapacityConstraint
from src.scheduler.constraints.range_constraint import RangeConstraint
from src.scheduler.constraints.route_order_constraint import RouteOrderConstraint
from tests.conftest import build_scenario, make_bus


def _result(scenario, timelines, station_visits=None) -> SchedulerResult:
    return SchedulerResult(
        scenario_id=scenario.id,
        weights=WeightConfig({}),
        timelines=tuple(timelines),
        station_visits=station_visits or {sid: () for sid in scenario.stations},
        scores={},
        violations=(),
    )


def _timeline(bus_id, plan_stations, sessions, *, direction=Direction.FORWARD) -> BusTimeline:
    return BusTimeline(
        bus_id=bus_id,
        operator_id="kpn",
        route_id="blr-kochi",
        direction=direction,
        departure_min=0,
        arrival_min=600,
        plan=ChargingPlan(tuple(plan_stations)),
        sessions=tuple(sessions),
    )


def test_range_constraint_flags_overlong_leg():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    # A (100 km) -> D (440 km) is a 340 km leg, beyond the 240 km range.
    bad = _timeline("b", ["A", "D"], [
        ChargingSession("A", 0, 100, 100, 125),
        ChargingSession("D", 0, 465, 465, 490),
    ])
    violations = RangeConstraint().validate(_result(scenario, [bad]), scenario)
    assert len(violations) == 1
    assert violations[0].subject == "b"


def test_range_constraint_passes_valid_plan():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    good = _timeline("b", ["B", "D"], [
        ChargingSession("B", 0, 220, 220, 245),
        ChargingSession("D", 0, 465, 465, 490),
    ])
    assert RangeConstraint().validate(_result(scenario, [good]), scenario) == []


def test_capacity_constraint_flags_overlapping_sessions():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    visits = {
        "A": (
            StationVisit(1, "x", "kpn", Direction.FORWARD, 0, 100, 100, 125),
            StationVisit(2, "y", "kpn", Direction.FORWARD, 0, 110, 110, 135),  # overlaps 100-125
        ),
        "B": (), "C": (), "D": (),
    }
    violations = ChargerCapacityConstraint().validate(_result(scenario, [], visits), scenario)
    assert any("starts before" in v.detail for v in violations)


def test_capacity_constraint_flags_missing_charger():
    scenario = build_scenario(buses=(make_bus("b", 0),), chargers=1)
    visits = {
        "A": (StationVisit(1, "x", "kpn", Direction.FORWARD, charger_index=1, arrival_min=0,
                           start_min=100, end_min=125),),
        "B": (), "C": (), "D": (),
    }
    violations = ChargerCapacityConstraint().validate(_result(scenario, [], visits), scenario)
    assert any("has 1" in v.detail for v in violations)


def test_capacity_constraint_allows_parallel_chargers():
    scenario = build_scenario(buses=(make_bus("b", 0),), chargers=2)
    visits = {
        "A": (
            StationVisit(1, "x", "kpn", Direction.FORWARD, 0, 100, 100, 125),
            StationVisit(2, "y", "kpn", Direction.FORWARD, 1, 110, 110, 135),  # different charger
        ),
        "B": (), "C": (), "D": (),
    }
    assert ChargerCapacityConstraint().validate(_result(scenario, [], visits), scenario) == []


def test_route_order_constraint_flags_backtracking():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    # Forward bus charging C (320) then A (100) is backtracking.
    bad = _timeline("b", ["C", "A"], [
        ChargingSession("C", 0, 320, 320, 345),
        ChargingSession("A", 0, 400, 400, 425),
    ])
    violations = RouteOrderConstraint().validate(_result(scenario, [bad]), scenario)
    assert violations
