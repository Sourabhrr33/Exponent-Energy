"""Soft rules and the weighted scorer."""
from __future__ import annotations

import pytest

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.individual_wait_rule import IndividualWaitRule
from src.scheduler.rules.network_efficiency_rule import NetworkEfficiencyRule
from src.scheduler.rules.operator_fairness_rule import OperatorFairnessRule
from src.scheduler.scoring.scorer import WeightedSumScoreCalculator
from tests.conftest import build_scenario, make_bus


def _timeline(wait_a: float, wait_b: float, operator: str = "kpn") -> BusTimeline:
    sessions = (
        ChargingSession("A", 0, arrival_min=100, start_min=100 + wait_a, end_min=125 + wait_a),
        ChargingSession("C", 0, arrival_min=300, start_min=300 + wait_b, end_min=325 + wait_b),
    )
    return BusTimeline(
        bus_id="b",
        operator_id=operator,
        route_id="blr-kochi",
        direction=Direction.FORWARD,
        departure_min=0,
        arrival_min=500 + wait_a + wait_b,
        plan=ChargingPlan(("A", "C")),
        sessions=sessions,
    )


def _context() -> SchedulingContext:
    scenario = build_scenario(buses=(make_bus("x", 0),))
    return SchedulingContext(scenario)


def test_individual_rule_penalises_total_and_worst_wait():
    rule = IndividualWaitRule()
    # 30 total wait, all in one stop -> worse than 30 split evenly.
    lopsided = rule.cost(_timeline(30, 0), _context())
    balanced = rule.cost(_timeline(15, 15), _context())
    assert lopsided > balanced


def test_network_rule_is_trip_time():
    assert NetworkEfficiencyRule().cost(_timeline(10, 20), _context()) == pytest.approx(530)


def test_operator_rule_grows_with_existing_operator_load():
    rule = OperatorFairnessRule()
    context = _context()
    cold = rule.cost(_timeline(10, 0, operator="kpn"), context)
    context.add(_timeline(40, 40, operator="kpn"))  # KPN now carries 80 min of wait
    hot = rule.cost(_timeline(10, 0, operator="kpn"), context)
    assert hot > cold  # the same wait costs more once the operator is loaded


def test_weighted_scorer_sums_contributions_and_records_breakdown():
    rules = [IndividualWaitRule(), OperatorFairnessRule(), NetworkEfficiencyRule()]
    weights = WeightConfig({"individual": 2.0, "operator": 0.0, "overall": 1.0})
    breakdown = WeightedSumScoreCalculator().score(_timeline(10, 0), _context(), rules, weights)

    assert {c.rule_name for c in breakdown.contributions} == {
        "individual_wait",
        "operator_fairness",
        "network_efficiency",
    }
    assert breakdown.total == pytest.approx(sum(c.weight * c.raw_cost for c in breakdown.contributions))
    # operator weight 0 -> that rule contributes nothing regardless of its raw cost.
    operator = next(c for c in breakdown.contributions if c.rule_name == "operator_fairness")
    assert operator.weighted_cost == 0.0
