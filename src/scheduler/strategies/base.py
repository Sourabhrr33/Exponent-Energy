"""ChargingPlanStrategy — Phase 1: enumerate feasible charging plans."""
from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.entities.bus import Bus
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.scenario import Scenario


class ChargingPlanStrategy(ABC):
    """Produces the set of *feasible* charging plans for a bus.

    Feasibility here means only the hard range rule: every leg between
    consecutive charges (and the opening/closing legs) is within battery range.
    Choosing *between* feasible plans is Phase 2's job (scoring), so a strategy
    never looks at contention, time or weights — keeping the two phases cleanly
    separable and each independently testable.

    Swapping the enumeration policy (all feasible vs. minimal-charge vs. a
    future "prefer fast chargers" heuristic) is a strategy swap selected by name
    in the scenario file, with no change to the engine.
    """

    @abstractmethod
    def candidate_plans(self, bus: Bus, scenario: Scenario) -> list[ChargingPlan]:
        ...


def feasible_plans(bus: Bus, scenario: Scenario) -> list[ChargingPlan]:
    """All range-feasible plans, depth-first over reachable stations.

    Shared by the concrete strategies so the reachability rule lives once. The
    recursion treats "battery range" as the only gate, reading every distance
    from the route geometry — so a new station, a moved station or a changed
    battery range is automatically honoured with no edit here.
    """
    route = scenario.route_for(bus)
    distance_from_origin = route.distance_from_origin(bus.direction)
    stations = scenario.stations_on_route(bus)
    station_distance = [distance_from_origin[s] for s in stations]
    destination_distance = route.total_distance
    battery = scenario.battery

    plans: list[ChargingPlan] = []

    def extend(position_km: float, next_index: int, chosen: tuple[str, ...]) -> None:
        if battery.can_cover(destination_distance - position_km):
            # Emit the plan whenever the destination is now reachable — including
            # the empty plan when the battery covers the whole route unaided.
            plans.append(ChargingPlan(chosen))
        for index in range(next_index, len(stations)):
            leg = station_distance[index] - position_km
            if leg <= 0:
                continue
            if not battery.can_cover(leg):
                break  # stations are ordered; everything beyond is also unreachable
            extend(station_distance[index], index + 1, chosen + (stations[index],))

    extend(0.0, 0, ())
    return plans
