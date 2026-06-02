"""Constraint — the hard-rule interface.

A constraint *validates* a finished schedule and reports every breach as a
:class:`~src.domain.models.violation.Violation`. Hard rules are kept separate
from soft rules on purpose: soft rules trade off against each other through
weights, but a hard rule is binary and inviolable. Adding a hard rule is
"write a Constraint subclass and register it" — nothing else changes.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.models.scenario import Scenario
from src.domain.models.scheduler_result import SchedulerResult
from src.domain.models.violation import Violation


class Constraint(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def validate(self, result: SchedulerResult, scenario: Scenario) -> list[Violation]:
        """Return one Violation per breach; an empty list means satisfied."""
