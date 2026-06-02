"""Streamlit render functions — the only module that imports Streamlit.

Each function takes a domain ``Scenario``/``SchedulerResult``, asks
:mod:`src.ui.formatting` for a display table, and renders it. There is no
scheduling, no scoring and no data shaping here — if a view needed a number that
wasn't already on the result, the fix would be to expose it on the domain model,
not to compute it in the UI.
"""
from __future__ import annotations

import streamlit as st

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.ui import formatting


def render_summary(result: SchedulerResult, scenario: Scenario) -> None:
    waits = [timeline.total_wait_min for timeline in result.timelines]
    columns = st.columns(4)
    columns[0].metric("Buses", len(result.timelines))
    columns[1].metric("Total wait", formatting.format_duration(result.total_wait_min))
    columns[2].metric("Worst single wait", formatting.format_duration(max(waits, default=0.0)))
    columns[3].metric("Network makespan", formatting.format_duration(result.makespan_min))

    if result.is_valid:
        st.success("All hard constraints satisfied (range, charger capacity, route order).")
    else:
        render_violations(result)


def render_violations(result: SchedulerResult) -> None:
    st.error(f"{len(result.violations)} hard-constraint violation(s) detected:")
    for violation in result.violations:
        subject = f" [{violation.subject}]" if violation.subject else ""
        st.write(f"- **{violation.constraint}**{subject}: {violation.detail}")


def render_scenario_input(scenario: Scenario) -> None:
    st.subheader("Scenario input")
    st.caption(scenario.description or "—")
    st.markdown("**World**")
    st.dataframe(formatting.world_summary(scenario), hide_index=True, use_container_width=True)
    st.markdown("**Departure schedule**")
    st.dataframe(formatting.scenario_bus_table(scenario), hide_index=True, use_container_width=True)


def render_bus_timetable(result: SchedulerResult, scenario: Scenario) -> None:
    st.subheader("Per-bus timetable")
    st.caption("Each bus's plan: which stations it charges at, any waiting, and final arrival.")
    st.dataframe(formatting.bus_timeline_table(result, scenario), hide_index=True, use_container_width=True)
    with st.expander("Charging sessions (detailed, one row per stop)"):
        st.dataframe(
            formatting.charging_sessions_table(result, scenario),
            hide_index=True,
            use_container_width=True,
        )


def render_station_orders(result: SchedulerResult, scenario: Scenario) -> None:
    st.subheader("Per-station charging order")
    st.caption("The order buses used each charger — this is where the dispatch weights show up.")
    station_ids = list(scenario.stations)
    for station_id, tab in zip(station_ids, st.tabs([f"Station {sid}" for sid in station_ids])):
        with tab:
            table = formatting.station_order_table(result, scenario, station_id)
            if table.empty:
                st.info("No buses charged here under this schedule.")
            else:
                st.dataframe(table, hide_index=True, use_container_width=True)


def render_operator_breakdown(result: SchedulerResult, scenario: Scenario) -> None:
    with st.expander("Wait by operator"):
        st.dataframe(
            formatting.operator_wait_table(result, scenario),
            hide_index=True,
            use_container_width=True,
        )
