"""Presentation helpers shape data without losing it."""
from __future__ import annotations

from src.services.scheduler_service import SchedulerService
from src.ui import formatting
from tests.conftest import build_scenario, make_bus


def test_format_clock_rolls_over_midnight():
    assert formatting.format_clock(0) == "00:00"
    assert formatting.format_clock(1140) == "19:00"
    assert formatting.format_clock(1700) == "04:20 +1d"


def test_format_duration():
    assert formatting.format_duration(0) == "0m"
    assert formatting.format_duration(25) == "25m"
    assert formatting.format_duration(590) == "9h 50m"


def test_tables_cover_every_bus_and_station():
    scenario = build_scenario(buses=tuple(make_bus(f"b{i}", i * 15) for i in range(4)))
    result = SchedulerService().run(scenario)

    bus_table = formatting.bus_timeline_table(result, scenario)
    assert len(bus_table) == len(scenario.buses)

    sessions = formatting.charging_sessions_table(result, scenario)
    assert len(sessions) == sum(t.charge_count for t in result.timelines)

    for station_id in scenario.stations:
        table = formatting.station_order_table(result, scenario, station_id)
        assert list(table.columns)  # always a well-formed (possibly empty) frame


def test_world_summary_lists_weights():
    scenario = build_scenario(buses=(make_bus("b", 0),), weights={"individual": 2.0, "operator": 1.0, "overall": 1.0})
    summary = formatting.world_summary(scenario)
    weights_row = summary[summary["Parameter"] == "Weights"]["Value"].iloc[0]
    assert "individual=2" in weights_row
