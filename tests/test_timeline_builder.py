"""Phase 2 kinematics: TimelineBuilder produces correct, contention-aware timings."""
from __future__ import annotations

import pytest

from src.domain.models.charging_plan import ChargingPlan
from src.scheduler.resources.charger_availability import StationAvailability
from src.simulation.timeline_builder import TimelineBuilder
from tests.conftest import build_scenario, make_bus


def _empty_availability(scenario):
    return {sid: StationAvailability(sid, st.charger_count) for sid, st in scenario.stations.items()}


def test_known_plan_timings_without_contention():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    bus = scenario.buses[0]
    builder = TimelineBuilder(scenario)

    timeline = builder.build(bus, ChargingPlan(("B", "D")), _empty_availability(scenario))

    # B at 220 km -> arrive 220; charge 25; D at 440 km -> +220 travel; arrive 465; charge 25.
    assert [s.station_id for s in timeline.sessions] == ["B", "D"]
    assert timeline.sessions[0].arrival_min == pytest.approx(220)
    assert timeline.sessions[0].end_min == pytest.approx(245)
    assert timeline.sessions[1].arrival_min == pytest.approx(465)
    assert timeline.sessions[1].end_min == pytest.approx(490)
    # Final leg D->Kochi = 100 km -> arrive 590. Trip = 540 driving + 50 charging.
    assert timeline.arrival_min == pytest.approx(590)
    assert timeline.total_wait_min == pytest.approx(0)
    assert timeline.total_charge_min == pytest.approx(50)


def test_commit_makes_the_next_bus_queue():
    scenario = build_scenario(buses=(make_bus("a", 0), make_bus("b", 10)))
    builder = TimelineBuilder(scenario)
    availability = _empty_availability(scenario)

    first = builder.build(scenario.buses[0], ChargingPlan(("B", "D")), availability)
    builder.commit(availability, first)

    second = builder.build(scenario.buses[1], ChargingPlan(("B", "D")), availability)
    # Bus 'a' holds B from 220-245; bus 'b' arrives B at 230 and must wait to 245.
    assert second.sessions[0].arrival_min == pytest.approx(230)
    assert second.sessions[0].start_min == pytest.approx(245)
    assert second.sessions[0].wait_min == pytest.approx(15)


def test_build_does_not_mutate_availability():
    scenario = build_scenario(buses=(make_bus("b", 0),))
    builder = TimelineBuilder(scenario)
    availability = _empty_availability(scenario)
    builder.build(scenario.buses[0], ChargingPlan(("B", "D")), availability)
    # No reservations were committed, so a second build sees a free charger.
    again = builder.build(scenario.buses[0], ChargingPlan(("B", "D")), availability)
    assert again.sessions[0].wait_min == pytest.approx(0)
