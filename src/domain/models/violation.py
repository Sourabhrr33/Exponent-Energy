"""Violation: a recorded breach of a hard constraint."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Violation:
    """A single hard-rule breach found while validating a schedule.

    Constraints return these instead of raising, so validation can report *all*
    problems at once and the UI can surface them. ``subject`` identifies what
    the breach is about (a bus id, a station id) for traceability.
    """

    constraint: str
    subject: str | None
    detail: str
