"""Models: composite domain objects, including scheduler inputs and outputs."""
from __future__ import annotations

from src.domain.models.bus_timeline import BusTimeline
from src.domain.models.charging_plan import ChargingPlan
from src.domain.models.charging_session import ChargingSession
from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult, StationVisit
from src.domain.models.score_breakdown import RuleContribution, ScoreBreakdown
from src.domain.models.violation import Violation

__all__ = [
    "BusTimeline",
    "ChargingPlan",
    "ChargingSession",
    "RuleContribution",
    "Scenario",
    "SchedulerResult",
    "ScoreBreakdown",
    "StationVisit",
    "Violation",
]
