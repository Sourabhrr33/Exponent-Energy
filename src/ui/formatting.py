"""Presentation helpers — turn domain objects into display-ready tables.

Everything here is pure: domain/result in, ``pandas.DataFrame`` or ``str`` out.
No Streamlit, no engine. Keeping the (occasionally fiddly) shaping of data for
display out of both the engine *and* the view functions is what lets the UI stay
a thin rendering shell.
"""
from __future__ import annotations

import pandas as pd

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.value_objects.direction import Direction


def format_clock(minutes: float) -> str:
    """Minutes-since-midnight to ``HH:MM``, with a ``+Nd`` suffix past midnight."""
    total = int(round(minutes))
    day, rem = divmod(total, 24 * 60)
    hours, mins = divmod(rem, 60)
    stamp = f"{hours:02d}:{mins:02d}"
    return stamp if day == 0 else f"{stamp} +{day}d"


def format_duration(minutes: float) -> str:
    total = int(round(minutes))
    hours, mins = divmod(total, 60)
    return f"{hours}h {mins:02d}m" if hours else f"{mins}m"


def direction_label(scenario: Scenario, route_id: str, direction: Direction) -> str:
    route = scenario.routes[route_id]
    return f"{route.origin(direction)} → {route.destination(direction)}"


def scenario_bus_table(scenario: Scenario) -> pd.DataFrame:
    """The raw input: one row per bus, exactly as the scenario declares it."""
    rows = [
        {
            "Bus": bus.id,
            "Operator": scenario.operators[bus.operator_id].display_name,
            "Direction": direction_label(scenario, bus.route_id, bus.direction),
            "Departure": format_clock(bus.departure_min),
        }
        for bus in scenario.buses
    ]
    return pd.DataFrame(rows)


def world_summary(scenario: Scenario) -> pd.DataFrame:
    """The fixed parameters of the world, as a key/value table."""
    routes = "; ".join(
        f"{route.id}: {' → '.join(route.nodes)} ({route.total_distance:.0f} km)"
        for route in scenario.routes.values()
    )
    stations = ", ".join(
        f"{station.id}×{station.charger_count}" for station in scenario.stations.values()
    )
    weights = ", ".join(f"{key}={value:g}" for key, value in scenario.weights.as_dict().items())
    rows = {
        "Routes": routes,
        "Charging stations (×chargers)": stations,
        "Battery range": f"{scenario.battery.range_km:.0f} km",
        "Charge time": f"{scenario.battery.charge_duration_min:.0f} min (to full)",
        "Speed": f"{scenario.simulation.speed_kmph:.0f} km/h",
        "Weights": weights or "(defaults)",
    }
    return pd.DataFrame({"Parameter": list(rows), "Value": list(rows.values())})


def bus_timeline_table(result: SchedulerResult, scenario: Scenario) -> pd.DataFrame:
    """One row per bus: the at-a-glance timetable."""
    rows = []
    for timeline in result.timelines:
        rows.append(
            {
                "Bus": timeline.bus_id,
                "Operator": scenario.operators[timeline.operator_id].display_name,
                "Direction": direction_label(scenario, timeline.route_id, timeline.direction),
                "Departure": format_clock(timeline.departure_min),
                "Charging Plan": " → ".join(timeline.plan.stations),
                "Stops": timeline.charge_count,
                "Total wait": format_duration(timeline.total_wait_min),
                "Arrival": format_clock(timeline.arrival_min),
                "Trip": format_duration(timeline.trip_min),
            }
        )
    return pd.DataFrame(rows)


def charging_sessions_table(result: SchedulerResult, scenario: Scenario) -> pd.DataFrame:
    """One row per charging session: the detailed, sortable timeline."""
    rows = []
    for timeline in result.timelines:
        for order, session in enumerate(timeline.sessions, start=1):
            rows.append(
                {
                    "Bus": timeline.bus_id,
                    "Operator": scenario.operators[timeline.operator_id].display_name,
                    "Stop #": order,
                    "Station": session.station_id,
                    "Arrive": format_clock(session.arrival_min),
                    "Wait": format_duration(session.wait_min),
                    "Charge start": format_clock(session.start_min),
                    "Charge end": format_clock(session.end_min),
                }
            )
    return pd.DataFrame(rows)


def station_order_table(result: SchedulerResult, scenario: Scenario, station_id: str) -> pd.DataFrame:
    """The order in which buses used one station's charger(s)."""
    rows = [
        {
            "Order": visit.order_index,
            "Charger": f"#{visit.charger_index + 1}",
            "Bus": visit.bus_id,
            "Operator": scenario.operators[visit.operator_id].display_name,
            "Direction": direction_label(scenario, result.timeline_for(visit.bus_id).route_id, visit.direction),
            "Arrive": format_clock(visit.arrival_min),
            "Wait": format_duration(visit.wait_min),
            "Charge start": format_clock(visit.start_min),
            "Charge end": format_clock(visit.end_min),
        }
        for visit in result.station_visits.get(station_id, ())
    ]
    return pd.DataFrame(rows)


def operator_wait_table(result: SchedulerResult, scenario: Scenario) -> pd.DataFrame:
    rows = [
        {"Operator": scenario.operators[op].display_name, "Total wait": format_duration(total)}
        for op, total in sorted(result.wait_by_operator().items())
    ]
    return pd.DataFrame(rows)
