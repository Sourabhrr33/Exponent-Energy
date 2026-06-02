"""Shared fixtures and a small domain builder for focused unit tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.domain.entities.bus import Bus
from src.domain.entities.operator import Operator
from src.domain.entities.route import Route, Segment
from src.domain.entities.station import Station
from src.domain.models.scenario import Scenario
from src.domain.value_objects.battery import BatterySpec
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.simulation import SimulationConfig
from src.domain.value_objects.weights import WeightConfig
from src.services.scenario_loader import ScenarioLoader
from src.services.scheduler_service import SchedulerService

SCENARIO_DIR = Path(__file__).resolve().parent.parent / "data" / "scenarios"

# The route from the brief, reused across tests.
BRIEF_ROUTE = Route(
    id="blr-kochi",
    nodes=("Bengaluru", "A", "B", "C", "D", "Kochi"),
    segments=(
        Segment("Bengaluru", "A", 100),
        Segment("A", "B", 120),
        Segment("B", "C", 100),
        Segment("C", "D", 120),
        Segment("D", "Kochi", 100),
    ),
)


@pytest.fixture(scope="session")
def scenario_dir() -> Path:
    return SCENARIO_DIR


@pytest.fixture(scope="session")
def loader(scenario_dir: Path) -> ScenarioLoader:
    return ScenarioLoader(scenario_dir)


@pytest.fixture(scope="session")
def service() -> SchedulerService:
    return SchedulerService()


@pytest.fixture(scope="session")
def all_scenarios(loader: ScenarioLoader) -> list[Scenario]:
    return loader.load_all()


def build_scenario(
    *,
    buses: tuple[Bus, ...],
    chargers: int = 1,
    weights: dict[str, float] | None = None,
    range_km: float = 240,
    charge_duration_min: float = 25,
    speed_kmph: float = 60,
    stations: tuple[str, ...] = ("A", "B", "C", "D"),
) -> Scenario:
    """Assemble a Scenario directly from domain objects (no JSON round-trip)."""
    return Scenario(
        id="test",
        name="Test",
        description="",
        battery=BatterySpec(range_km, charge_duration_min),
        simulation=SimulationConfig(speed_kmph),
        weights=WeightConfig(weights or {"individual": 1.0, "operator": 1.0, "overall": 1.0}),
        routes={BRIEF_ROUTE.id: BRIEF_ROUTE},
        stations={sid: Station(sid, chargers) for sid in stations},
        operators={
            "kpn": Operator("kpn", "KPN"),
            "freshbus": Operator("freshbus", "Freshbus"),
            "flixbus": Operator("flixbus", "Flixbus"),
        },
        buses=buses,
        rule_keys=("individual_wait", "operator_fairness", "network_efficiency"),
        constraint_keys=("battery_range", "charger_capacity", "route_order"),
        strategy_key="all_feasible",
        dispatch_key="weighted",
    )


def make_bus(
    bus_id: str,
    departure_min: float,
    *,
    operator: str = "kpn",
    direction: Direction = Direction.FORWARD,
) -> Bus:
    return Bus(
        id=bus_id,
        operator_id=operator,
        route_id=BRIEF_ROUTE.id,
        direction=direction,
        departure_min=departure_min,
    )
