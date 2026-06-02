"""SchedulingEngine — orchestrates the two-phase scheduler.

The engine owns *coordination*, not *policy*. Every decision with judgement in
it is injected: which plans are feasible (strategy), how a plan is priced
(rules + scorer), in what order buses claim chargers (dispatch order), and what
counts as legal (constraints).

The algorithm is a greedy constructive scheduler:

1. the dispatch order fixes *who commits first* (the weight-driven "who gets the
   contested charger" decision, surfaced in the per-station view);
2. then, bus by bus in that order, Phase 1 enumerates the bus's range-feasible
   plans and Phase 2 prices each against the *live* charger reservations,
   committing the cheapest. Because pricing sees the reservations already made,
   plan choice is contention-aware and load spreads across stations on its own.

Committing in a fixed order keeps the result stable and explainable. Replacing
this greedy with an exact solver (CP-SAT/ILP) or a discrete-event simulator
later means writing a new engine that consumes the same injected pieces; the
domain, rules, constraints, scorer and UI are untouched.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from src.domain.entities.bus import Bus
from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.scenario import Scenario
from src.domain.models.score_breakdown import ScoreBreakdown
from src.domain.models.scheduler_result import SchedulerResult, StationVisit
from src.domain.models.violation import Violation
from src.scheduler.constraints.base import Constraint
from src.scheduler.context import SchedulingContext
from src.scheduler.policy import DispatchOrder
from src.scheduler.resources.charger_availability import StationAvailability
from src.scheduler.rules.base import Rule
from src.scheduler.scoring.scorer import ScoreCalculator
from src.scheduler.strategies.base import ChargingPlanStrategy
from src.simulation.timeline_builder import TimelineBuilder


class InfeasibleScenarioError(Exception):
    """Raised when a bus has no range-feasible charging plan at all."""


@dataclass(frozen=True, slots=True)
class _Evaluation:
    timeline: BusTimeline
    breakdown: ScoreBreakdown

    @property
    def sort_key(self) -> tuple[float, int, tuple[str, ...]]:
        # Deterministic plan choice for one bus: cheapest, then fewer charges,
        # then station order.
        return (self.breakdown.total, self.timeline.charge_count, self.timeline.plan.stations)


class SchedulingEngine:
    def __init__(
        self,
        *,
        strategy: ChargingPlanStrategy,
        scorer: ScoreCalculator,
        rules: Sequence[Rule],
        constraints: Sequence[Constraint],
        dispatch: DispatchOrder,
    ) -> None:
        self._strategy = strategy
        self._scorer = scorer
        self._rules = tuple(rules)
        self._constraints = tuple(constraints)
        self._dispatch = dispatch

    def schedule(self, scenario: Scenario) -> SchedulerResult:
        availability = {
            station.id: StationAvailability(station.id, station.charger_count)
            for station in scenario.stations.values()
        }
        builder = TimelineBuilder(scenario)
        context = SchedulingContext(scenario)

        scores: dict[str, ScoreBreakdown] = {}
        timelines: dict[str, BusTimeline] = {}

        for bus in self._dispatch.order(scenario.buses, scenario):
            best = self._best_plan(bus, builder, availability, context, scenario)
            builder.commit(availability, best.timeline)
            context.add(best.timeline)
            timelines[bus.id] = best.timeline
            scores[bus.id] = best.breakdown

        ordered_timelines = tuple(timelines[bus.id] for bus in scenario.buses)
        return self._finalise(scenario, ordered_timelines, scores)

    def _best_plan(
        self,
        bus: Bus,
        builder: TimelineBuilder,
        availability: dict[str, StationAvailability],
        context: SchedulingContext,
        scenario: Scenario,
    ) -> _Evaluation:
        """Phase 1 + 2: the cheapest feasible plan for ``bus`` given live state."""
        candidates = self._strategy.candidate_plans(bus, scenario)
        if not candidates:
            raise InfeasibleScenarioError(
                f"bus {bus.id} has no feasible charging plan within "
                f"{scenario.battery.range_km:.0f} km range"
            )
        return min(
            (self._evaluate(bus, plan, builder, availability, context, scenario) for plan in candidates),
            key=lambda evaluation: evaluation.sort_key,
        )

    def _evaluate(
        self,
        bus: Bus,
        plan: ChargingPlan,
        builder: TimelineBuilder,
        availability: dict[str, StationAvailability],
        context: SchedulingContext,
        scenario: Scenario,
    ) -> _Evaluation:
        timeline = builder.build(bus, plan, availability)
        breakdown = self._scorer.score(timeline, context, self._rules, scenario.weights)
        return _Evaluation(timeline, breakdown)

    def _finalise(
        self,
        scenario: Scenario,
        ordered_timelines: tuple[BusTimeline, ...],
        scores: dict[str, ScoreBreakdown],
    ) -> SchedulerResult:
        result = SchedulerResult(
            scenario_id=scenario.id,
            weights=scenario.weights,
            timelines=ordered_timelines,
            station_visits=self._build_station_visits(scenario, ordered_timelines),
            scores=scores,
            violations=(),
        )
        return replace(result, violations=self._validate(result, scenario))

    def _build_station_visits(
        self, scenario: Scenario, timelines: Sequence[BusTimeline]
    ) -> dict[str, tuple[StationVisit, ...]]:
        gathered: dict[str, list[StationVisit]] = {station_id: [] for station_id in scenario.stations}
        for timeline in timelines:
            for session in timeline.sessions:
                gathered[session.station_id].append(
                    StationVisit(
                        order_index=0,  # assigned after sorting
                        bus_id=timeline.bus_id,
                        operator_id=timeline.operator_id,
                        direction=timeline.direction,
                        charger_index=session.charger_index,
                        arrival_min=session.arrival_min,
                        start_min=session.start_min,
                        end_min=session.end_min,
                    )
                )
        ordered: dict[str, tuple[StationVisit, ...]] = {}
        for station_id, visits in gathered.items():
            visits.sort(key=lambda visit: (visit.start_min, visit.arrival_min, visit.bus_id))
            ordered[station_id] = tuple(
                replace(visit, order_index=index) for index, visit in enumerate(visits, start=1)
            )
        return ordered

    def _validate(self, result: SchedulerResult, scenario: Scenario) -> tuple[Violation, ...]:
        violations: list[Violation] = []
        for constraint in self._constraints:
            violations.extend(constraint.validate(result, scenario))
        return tuple(violations)
