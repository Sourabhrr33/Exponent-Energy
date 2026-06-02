"""Phase 1: feasible plan enumeration honours the battery range."""
from __future__ import annotations

from src.domain.value_objects.direction import Direction
from src.scheduler.strategies.feasible_plans import AllFeasiblePlansStrategy
from src.scheduler.strategies.minimal_plans import MinimalChargingStrategy
from tests.conftest import build_scenario, make_bus


def _plans(strategy, bus, scenario):
    return {plan.stations for plan in strategy.candidate_plans(bus, scenario)}


def test_all_feasible_forward_plans():
    scenario = build_scenario(buses=(make_bus("b", 0, direction=Direction.FORWARD),))
    bus = scenario.buses[0]
    plans = _plans(AllFeasiblePlansStrategy(), bus, scenario)
    # Every plan starts at A or B (first charge within 240 km) and ends at C or D.
    assert ("A", "C") in plans
    assert ("B", "D") in plans
    assert ("B", "C") in plans
    # A->D is 340 km, must never appear as a consecutive pair.
    assert ("A", "D") not in plans
    for stations in plans:
        assert stations[0] in {"A", "B"}
        assert stations[-1] in {"C", "D"}


def test_all_feasible_reverse_plans_mirror_forward():
    scenario = build_scenario(buses=(make_bus("b", 0, direction=Direction.REVERSE),))
    bus = scenario.buses[0]
    plans = _plans(AllFeasiblePlansStrategy(), bus, scenario)
    assert ("D", "B") in plans
    assert ("C", "A") in plans
    assert ("D", "A") not in plans  # 340 km leg
    for stations in plans:
        assert stations[0] in {"D", "C"}
        assert stations[-1] in {"B", "A"}


def test_every_feasible_plan_respects_range():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    bus = scenario.buses[0]
    distance = scenario.route_for(bus).distance_from_origin(bus.direction)
    total = scenario.route_for(bus).total_distance
    for plan in AllFeasiblePlansStrategy().candidate_plans(bus, scenario):
        checkpoints = [0.0] + [distance[s] for s in plan.stations] + [total]
        legs = [b - a for a, b in zip(checkpoints, checkpoints[1:])]
        assert max(legs) <= scenario.battery.range_km


def test_minimal_strategy_returns_only_two_charge_plans():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    bus = scenario.buses[0]
    plans = MinimalChargingStrategy().candidate_plans(bus, scenario)
    assert plans
    assert all(plan.charge_count == 2 for plan in plans)


def test_no_feasible_plan_when_range_too_small():
    # 90 km range cannot bridge the 120 km A->B / C->D segments.
    scenario = build_scenario(buses=(make_bus("b", 0),), range_km=90)
    assert AllFeasiblePlansStrategy().candidate_plans(scenario.buses[0], scenario) == []
