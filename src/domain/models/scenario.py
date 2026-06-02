"""Scenario: the aggregate root that fully describes one world to schedule."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from src.domain.entities.bus import Bus
from src.domain.entities.operator import Operator
from src.domain.entities.route import Route
from src.domain.entities.station import Station
from src.domain.value_objects.battery import BatterySpec
from src.domain.value_objects.simulation import SimulationConfig
from src.domain.value_objects.weights import WeightConfig


@dataclass(frozen=True, slots=True)
class Scenario:
    """A complete, self-contained problem instance.

    A scenario carries *everything* the scheduler needs: the physical world
    (routes, stations, battery, speed), the actors (operators, buses), the
    tunable objective (weights) and the *policy selection* (which rules,
    constraints and plan strategy are active, by name). Because the active
    rules/constraints/strategy are named here rather than wired in code, the
    same engine produces different behaviour purely from data — which is the
    whole point of the design.

    A node is a charging *station* iff it appears in ``stations``; route
    endpoints (Bengaluru, Kochi) are plain nodes and are never scheduled.
    """

    id: str
    name: str
    description: str
    battery: BatterySpec
    simulation: SimulationConfig
    weights: WeightConfig
    routes: Mapping[str, Route]
    stations: Mapping[str, Station]
    operators: Mapping[str, Operator]
    buses: tuple[Bus, ...]
    rule_keys: tuple[str, ...]
    constraint_keys: tuple[str, ...]
    strategy_key: str
    dispatch_key: str

    def route_for(self, bus: Bus) -> Route:
        return self.routes[bus.route_id]

    def is_station(self, node_id: str) -> bool:
        return node_id in self.stations

    def operator_for(self, bus: Bus) -> Operator:
        return self.operators[bus.operator_id]

    def stations_on_route(self, bus: Bus) -> tuple[str, ...]:
        """Schedulable stations along this bus's path, in travel order."""
        route = self.route_for(bus)
        return tuple(n for n in route.ordered_nodes(bus.direction) if self.is_station(n))
