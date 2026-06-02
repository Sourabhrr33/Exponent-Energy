"""Regression and edge-case tests closing gaps found in the adversarial review.

Covers: the <2-charge battery paths, reverse-direction and mixed-direction
contention through the engine, multi-charger end-to-end, exact queue waits,
the route-order time-monotonicity branch, the float-boundary tolerance, the
empty fleet, and headline-number regressions for the shipped scenarios.
"""
from __future__ import annotations

import pytest

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.constraints.route_order_constraint import RouteOrderConstraint
from src.scheduler.resources.charger_availability import StationAvailability
from src.scheduler.strategies.feasible_plans import AllFeasiblePlansStrategy
from src.services.scheduler_service import SchedulerService
from tests.conftest import build_scenario, make_bus

EXPECTED_TOTAL_WAIT = {
    "scenario-1": 40,
    "scenario-2": 276,
    "scenario-3": 0,
    "scenario-4": 100,
    "scenario-5": 360,
}


# --- battery range paths below the 2-charge default ------------------------

def test_zero_charge_plan_when_battery_covers_whole_route():
    scenario = build_scenario(buses=(make_bus("b", 0),), range_km=540)
    plans = {p.stations for p in AllFeasiblePlansStrategy().candidate_plans(scenario.buses[0], scenario)}
    assert () in plans  # the no-charge plan must be offered
    result = SchedulerService().run(scenario)
    timeline = result.timelines[0]
    assert timeline.charge_count == 0
    assert result.is_valid
    assert timeline.arrival_min == pytest.approx(540)  # pure 540 km drive, no stops


def test_single_charge_plan_when_range_allows_one_stop():
    scenario = build_scenario(buses=(make_bus("b", 0),), range_km=330)
    result = SchedulerService().run(scenario)
    assert result.timelines[0].charge_count == 1
    assert result.is_valid


# --- reverse and mixed-direction through the engine ------------------------

def test_reverse_bus_timings_use_reverse_distances():
    scenario = build_scenario(buses=(make_bus("rev", 0, direction=Direction.REVERSE),))
    timeline = SchedulerService().run(scenario).timelines[0]
    # Reverse origin is Kochi: C is 220 km away, A is 440 km away.
    by_station = {s.station_id: s for s in timeline.sessions}
    assert timeline.plan.stations == ("C", "A")
    assert by_station["C"].arrival_min == pytest.approx(220)  # 220 km at 60 km/h
    assert by_station["A"].arrival_min == pytest.approx(465)  # 220 + 25 charge + 220 km


def test_forward_and_reverse_share_one_charger():
    # A forward bus charges B (220 km from Bengaluru) at t=220; a reverse bus
    # reaches B (320 km from Kochi) at t=320 — inside the 220-245 window-ish band.
    forward = make_bus("fwd", 0, direction=Direction.FORWARD)
    reverse = make_bus("rev", 95, direction=Direction.REVERSE)  # reaches B at 320+95? tuned below
    scenario = build_scenario(buses=(forward, reverse), stations=("B", "D"))
    result = SchedulerService().run(scenario)
    assert result.is_valid  # capacity constraint proves no same-charger overlap
    b_visits = result.station_visits["B"]
    directions = {v.direction for v in b_visits}
    assert directions == {Direction.FORWARD, Direction.REVERSE}
    # On one charger the two sessions must be serialised, never overlapping.
    blocks = sorted((v.start_min, v.end_min) for v in b_visits)
    for (_, prev_end), (start, _) in zip(blocks, blocks[1:]):
        assert start >= prev_end - 1e-9


# --- multi-charger end-to-end ----------------------------------------------

def test_two_chargers_are_both_used_under_contention():
    buses = tuple(make_bus(f"b{i}", i * 5) for i in range(4))
    scenario = build_scenario(buses=buses, stations=("B", "D"), chargers=2)
    result = SchedulerService().run(scenario)
    assert result.is_valid
    used_indices = {s.charger_index for t in result.timelines for s in t.sessions}
    assert used_indices == {0, 1}  # the second charger genuinely carries load


def test_exact_queue_waits_at_a_single_charger():
    # Three buses 5 min apart all take B->D; B holds each for 25 min.
    buses = tuple(make_bus(f"b{i}", i * 5) for i in range(3))
    scenario = build_scenario(buses=buses, stations=("B", "D"))
    result = SchedulerService().run(scenario)
    first_waits = [t.sessions[0].wait_min for t in result.timelines]
    assert first_waits == pytest.approx([0, 20, 40])


# --- constraint coverage: time-monotonicity branch -------------------------

def test_route_order_constraint_flags_non_monotonic_times():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    # Stations in correct route order (A before C) but start times go backwards.
    timeline = BusTimeline(
        bus_id="b", operator_id="kpn", route_id="blr-kochi", direction=Direction.FORWARD,
        departure_min=0, arrival_min=600, plan=ChargingPlan(("A", "C")),
        sessions=(
            ChargingSession("A", 0, arrival_min=100, start_min=400, end_min=425),
            ChargingSession("C", 0, arrival_min=300, start_min=300, end_min=325),
        ),
    )
    result = SchedulerResult("test", WeightConfig({}), (timeline,),
                             {sid: () for sid in scenario.stations}, {}, ())
    violations = RouteOrderConstraint().validate(result, scenario)
    assert any("time" in v.detail for v in violations)


# --- float-boundary tolerance ----------------------------------------------

def test_back_to_back_reservations_neither_wait_nor_overlap():
    station = StationAvailability("A", charger_count=1)
    station.reserve(100, 25, 0)  # busy 100-125
    # A bus ready exactly when the charger frees starts immediately, no wait.
    start, _ = station.earliest_slot(125, 25)
    assert start == pytest.approx(125)


# --- empty fleet edge ------------------------------------------------------

def test_empty_fleet_produces_empty_valid_result():
    result = SchedulerService().run(build_scenario(buses=()))
    assert result.timelines == ()
    assert result.makespan_min == 0.0
    assert result.is_valid


# --- shipped-scenario headline regressions ---------------------------------

@pytest.mark.parametrize("scenario_id,expected", EXPECTED_TOTAL_WAIT.items())
def test_shipped_scenarios_total_wait_is_stable(loader, service, scenario_id, expected):
    scenario = next(s for s in loader.load_all() if s.id == scenario_id)
    assert service.run(scenario).total_wait_min == pytest.approx(expected)


def test_asymmetric_scenario_spreads_load_across_stations(loader, service):
    scenario = next(s for s in loader.load_all() if s.id == "scenario-3")
    result = service.run(scenario)
    plan_shapes = {t.plan.stations for t in result.timelines}
    assert len(plan_shapes) > 1  # load is genuinely spread, not piled on one combo
