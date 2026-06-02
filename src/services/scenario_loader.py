"""ScenarioLoader — the validated boundary between JSON files and the domain.

Pydantic models mirror the on-disk JSON one-to-one and do all the *parsing and
validation* (types, cross-references, time formats). They then map to the pure
domain :class:`Scenario`. Keeping a distinct schema layer means the file format
can evolve (rename a key, add a field, accept a new time format) without the
domain or engine ever learning about JSON — the classic anti-corruption layer.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.domain.entities.bus import Bus
from src.domain.entities.operator import Operator
from src.domain.entities.route import Route, Segment
from src.domain.entities.station import Station
from src.domain.models.scenario import Scenario
from src.domain.value_objects.battery import BatterySpec
from src.domain.value_objects.direction import Direction
from src.domain.value_objects.simulation import SimulationConfig
from src.domain.value_objects.weights import WeightConfig

_DEFAULT_RULES = ("individual_wait", "operator_fairness", "network_efficiency")
_DEFAULT_CONSTRAINTS = ("battery_range", "charger_capacity", "route_order")


def parse_clock(value: str | int | float) -> float:
    """Parse a departure time into absolute minutes since 00:00.

    Accepts ``"HH:MM"`` (the human-readable form in the brief) or a raw minute
    count, so the format can grow without breaking existing files.
    """
    if isinstance(value, (int, float)):
        return float(value)
    text = value.strip()
    hours, _, minutes = text.partition(":")
    try:
        return int(hours) * 60 + int(minutes)
    except ValueError as exc:
        raise ValueError(f"invalid time '{value}', expected HH:MM") from exc


class _BatterySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    range_km: float
    charge_duration_min: float


class _SimulationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speed_kmph: float = 60.0


class _SegmentSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: str
    end: str
    distance_km: float


class _RouteSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    nodes: list[str]
    segments: list[_SegmentSchema]


class _StationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    chargers: int = 1
    attributes: dict[str, Any] = Field(default_factory=dict)


class _OperatorSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class _BusSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    operator: str
    route: str
    direction: Direction
    departure: str | int | float
    attributes: dict[str, Any] = Field(default_factory=dict)


class _SchedulerSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy: str = "all_feasible"
    dispatch: str = "weighted"
    rules: list[str] = Field(default_factory=lambda: list(_DEFAULT_RULES))
    constraints: list[str] = Field(default_factory=lambda: list(_DEFAULT_CONSTRAINTS))


class ScenarioSchema(BaseModel):
    """The full on-disk contract for a scenario file."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str = ""
    battery: _BatterySchema
    simulation: _SimulationSchema = Field(default_factory=_SimulationSchema)
    weights: dict[str, float] = Field(default_factory=dict)
    scheduler: _SchedulerSchema = Field(default_factory=_SchedulerSchema)
    routes: list[_RouteSchema]
    stations: list[_StationSchema]
    operators: list[_OperatorSchema]
    buses: list[_BusSchema]

    @field_validator("routes", "stations", "operators", "buses")
    @classmethod
    def _non_empty(cls, value: list) -> list:
        if not value:
            raise ValueError("must not be empty")
        return value

    @model_validator(mode="after")
    def _check_references(self) -> "ScenarioSchema":
        route_ids = {route.id for route in self.routes}
        operator_ids = {operator.id for operator in self.operators}
        station_ids = {station.id for station in self.stations}
        route_nodes = {node for route in self.routes for node in route.nodes}

        missing_stations = station_ids - route_nodes
        if missing_stations:
            raise ValueError(f"stations not present on any route: {sorted(missing_stations)}")

        for bus in self.buses:
            if bus.operator not in operator_ids:
                raise ValueError(f"bus {bus.id} references unknown operator '{bus.operator}'")
            if bus.route not in route_ids:
                raise ValueError(f"bus {bus.id} references unknown route '{bus.route}'")
        return self

    def to_domain(self) -> Scenario:
        routes = {
            route.id: Route(
                id=route.id,
                nodes=tuple(route.nodes),
                segments=tuple(
                    Segment(seg.start, seg.end, seg.distance_km) for seg in route.segments
                ),
            )
            for route in self.routes
        }
        stations = {
            station.id: Station(station.id, station.chargers, dict(station.attributes))
            for station in self.stations
        }
        operators = {
            operator.id: Operator(operator.id, operator.name, dict(operator.attributes))
            for operator in self.operators
        }
        buses = tuple(
            Bus(
                id=bus.id,
                operator_id=bus.operator,
                route_id=bus.route,
                direction=bus.direction,
                departure_min=parse_clock(bus.departure),
                attributes=dict(bus.attributes),
            )
            for bus in self.buses
        )
        return Scenario(
            id=self.id,
            name=self.name,
            description=self.description,
            battery=BatterySpec(self.battery.range_km, self.battery.charge_duration_min),
            simulation=SimulationConfig(self.simulation.speed_kmph),
            weights=WeightConfig(dict(self.weights)),
            routes=routes,
            stations=stations,
            operators=operators,
            buses=buses,
            rule_keys=tuple(self.scheduler.rules),
            constraint_keys=tuple(self.scheduler.constraints),
            strategy_key=self.scheduler.strategy,
            dispatch_key=self.scheduler.dispatch,
        )


class ScenarioLoader:
    """Reads and validates scenario JSON files from a directory."""

    def __init__(self, directory: str | Path) -> None:
        self._directory = Path(directory)

    def available(self) -> list[Path]:
        return sorted(self._directory.glob("*.json"))

    def load_file(self, path: str | Path) -> Scenario:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return ScenarioSchema.model_validate(raw).to_domain()

    def load_all(self) -> list[Scenario]:
        return [self.load_file(path) for path in self.available()]
