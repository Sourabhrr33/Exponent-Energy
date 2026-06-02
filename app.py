"""Streamlit entry point — a thin shell over the scheduler service.

This file contains no scheduling logic. It picks a scenario file, optionally
overrides the weights from the sidebar, asks :class:`SchedulerService` to run,
and hands the result to the render functions. Everything that decides *what the
schedule is* lives behind the service; everything here only decides *what to
show*.

``st.cache_resource`` (not ``cache_data``) is used deliberately: the domain
objects are frozen and hold read-only ``mappingproxy`` views, which are not
picklable. ``cache_resource`` memoises them by reference, which is safe precisely
because they are immutable.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import streamlit as st

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.value_objects.weights import WeightConfig
from src.scheduler.engine import InfeasibleScenarioError
from src.services.scenario_loader import ScenarioLoader
from src.services.scheduler_service import SchedulerService
from src.ui import views

SCENARIO_DIR = Path(__file__).parent / "data" / "scenarios"
WEIGHT_KEYS = ("individual", "operator", "overall")


@st.cache_resource
def get_service() -> SchedulerService:
    return SchedulerService()


@st.cache_resource
def load_scenario(path: str) -> Scenario:
    return ScenarioLoader(SCENARIO_DIR).load_file(path)


def weighted_scenario(path: str, weight_override: tuple[tuple[str, float], ...]) -> Scenario:
    """The scenario with the sidebar's weights applied — the single source of
    the effective weights, used for both scheduling and rendering."""
    scenario = load_scenario(path)
    if weight_override:
        scenario = replace(scenario, weights=WeightConfig(dict(weight_override)))
    return scenario


@st.cache_resource
def run_scenario(path: str, weight_override: tuple[tuple[str, float], ...]) -> SchedulerResult:
    return get_service().run(weighted_scenario(path, weight_override))


def scenario_catalogue() -> list[tuple[str, str]]:
    """(path, label) for every scenario file, ordered by filename."""
    paths = ScenarioLoader(SCENARIO_DIR).available()
    return [(str(path), load_scenario(str(path)).name) for path in paths]


def weight_sidebar(scenario: Scenario) -> tuple[tuple[str, float], ...]:
    """Sliders that default to the scenario file's weights; return an override."""
    st.sidebar.markdown("### Optimisation weights")
    st.sidebar.caption(
        "Defaults come from the scenario file. Adjust to see how the scheduler "
        "trades off the three soft objectives."
    )
    keys = list(WEIGHT_KEYS) + [k for k in scenario.weights.as_dict() if k not in WEIGHT_KEYS]
    chosen: dict[str, float] = {}
    for key in keys:
        chosen[key] = st.sidebar.slider(
            key.capitalize(),
            min_value=0.0,
            max_value=5.0,
            value=float(scenario.weights.for_key(key)),
            step=0.5,
        )
    return tuple(sorted(chosen.items()))


def main() -> None:
    st.set_page_config(page_title="Bus Charging Scheduler", page_icon="🚌", layout="wide")
    st.title("🚌 Bus Charging Scheduler")

    catalogue = scenario_catalogue()
    labels = {path: f"{label}" for path, label in catalogue}
    selected_path = st.selectbox(
        "Scenario",
        options=[path for path, _ in catalogue],
        format_func=lambda path: labels[path],
    )

    base_scenario = load_scenario(selected_path)
    override = weight_sidebar(base_scenario)
    scenario = weighted_scenario(selected_path, override)

    try:
        result = run_scenario(selected_path, override)
    except InfeasibleScenarioError as error:
        st.error(f"Scenario is infeasible: {error}")
        return

    views.render_summary(result, scenario)
    views.render_operator_breakdown(result, scenario)

    input_tab, bus_tab, station_tab = st.tabs(
        ["Scenario input", "Per-bus timetable", "Per-station order"]
    )
    with input_tab:
        views.render_scenario_input(scenario)
    with bus_tab:
        views.render_bus_timetable(result, scenario)
    with station_tab:
        views.render_station_orders(result, scenario)


if __name__ == "__main__":
    main()
