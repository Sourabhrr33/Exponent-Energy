"""Dispatch ordering: the weight-driven 'who charges first' decision."""
from __future__ import annotations

from dataclasses import replace

from src.domain.value_objects.direction import Direction
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.policy import FifoDispatchOrder, WeightedDispatchOrder
from tests.conftest import build_scenario, make_bus


def _balanced_buses():
    operators = ["kpn", "freshbus", "flixbus"]
    return tuple(
        make_bus(f"b{i:02d}", i * 10, operator=operators[i % 3], direction=Direction.FORWARD)
        for i in range(9)
    )


def _dominant_buses():
    # KPN owns 6 of 8 buses; departs spread out so FCFS alone would interleave.
    rows = [("kpn", 0), ("freshbus", 5), ("kpn", 10), ("kpn", 15),
            ("flixbus", 20), ("kpn", 25), ("kpn", 30), ("kpn", 35)]
    return tuple(make_bus(f"b{i:02d}", dep, operator=op) for i, (op, dep) in enumerate(rows))


def test_fifo_order_is_pure_departure():
    scenario = build_scenario(buses=_dominant_buses())
    order = FifoDispatchOrder().order(scenario.buses, scenario)
    assert [bus.departure_min for bus in order] == sorted(b.departure_min for b in scenario.buses)


def test_balanced_fleet_is_unaffected_by_operator_weight():
    scenario = build_scenario(buses=_balanced_buses(), weights={"individual": 1, "operator": 5, "overall": 1})
    weighted = [b.id for b in WeightedDispatchOrder().order(scenario.buses, scenario)]
    fifo = [b.id for b in FifoDispatchOrder().order(scenario.buses, scenario)]
    # No operator exceeds its fair share, so dominance is ~0 and order stays FCFS.
    assert weighted == fifo


def test_equal_weights_keep_fcfs_even_with_a_dominant_fleet():
    scenario = build_scenario(buses=_dominant_buses(), weights={"individual": 1, "operator": 1, "overall": 1})
    weighted = [b.id for b in WeightedDispatchOrder().order(scenario.buses, scenario)]
    fifo = [b.id for b in FifoDispatchOrder().order(scenario.buses, scenario)]
    assert weighted == fifo  # excess = 0 at equal weights


def test_high_operator_weight_pulls_dominant_fleet_forward():
    base = build_scenario(buses=_dominant_buses())
    scenario = replace(base, weights=WeightConfig({"individual": 1, "operator": 5, "overall": 1}))
    order = [bus.operator_id for bus in WeightedDispatchOrder().order(scenario.buses, scenario)]
    # The dominant operator (KPN) should now occupy the earliest commit slots.
    assert order[0] == "kpn"
    kpn_positions = [i for i, op in enumerate(order) if op == "kpn"]
    # KPN's average commit position is earlier than a neutral interleaving (~3.5).
    assert sum(kpn_positions) / len(kpn_positions) < 3.0
