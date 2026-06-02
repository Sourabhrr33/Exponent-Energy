"""TimelineBuilder — turn a (bus, plan) into a timed BusTimeline.

This is the kinematic heart of Phase 2. Given a charging plan and the live
charger reservations, it walks the route segment by segment, queues for each
charger and produces a fully timed :class:`BusTimeline`. ``build`` is a *pure
query* (it never mutates the resources), so the engine can price every
candidate plan against the same pre-commit state; ``commit`` is the separate,
explicit step that actually reserves the chosen plan's charger slots.
"""
from __future__ import annotations

from src.domain.entities.bus import Bus
from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.models.scenario import Scenario
from src.scheduler.resources.charger_availability import StationAvailability


class TimelineBuilder:
    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario

    def build(
        self,
        bus: Bus,
        plan: ChargingPlan,
        availability: dict[str, StationAvailability],
    ) -> BusTimeline:
        scenario = self._scenario
        route = scenario.route_for(bus)
        distance_from_origin = route.distance_from_origin(bus.direction)
        sim = scenario.simulation
        charge_duration = scenario.battery.charge_duration_min

        clock = bus.departure_min
        position_km = 0.0
        sessions: list[ChargingSession] = []

        for station_id in plan.stations:
            station_distance = distance_from_origin[station_id]
            arrival = clock + sim.travel_minutes(station_distance - position_km)
            start, charger_index = availability[station_id].earliest_slot(arrival, charge_duration)
            end = start + charge_duration
            sessions.append(
                ChargingSession(
                    station_id=station_id,
                    charger_index=charger_index,
                    arrival_min=arrival,
                    start_min=start,
                    end_min=end,
                )
            )
            clock = end
            position_km = station_distance

        final_arrival = clock + sim.travel_minutes(route.total_distance - position_km)
        return BusTimeline(
            bus_id=bus.id,
            operator_id=bus.operator_id,
            route_id=bus.route_id,
            direction=bus.direction,
            departure_min=bus.departure_min,
            arrival_min=final_arrival,
            plan=plan,
            sessions=tuple(sessions),
        )

    @staticmethod
    def commit(availability: dict[str, StationAvailability], timeline: BusTimeline) -> None:
        for session in timeline.sessions:
            availability[session.station_id].reserve(
                session.start_min,
                session.duration_min,
                session.charger_index,
            )
