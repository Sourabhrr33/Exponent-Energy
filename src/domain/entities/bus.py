"""Bus: a scheduled trip request."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
from types import MappingProxyType

from src.domain.value_objects.direction import Direction


@dataclass(frozen=True, slots=True)
class Bus:
    """A single trip to be scheduled.

    A bus is intentionally a *request*, not a moving object with mutable state:
    it names which route it runs, in which direction, who operates it and when
    it departs. The scheduler turns this request into a
    :class:`~src.domain.models.bus_timeline.BusTimeline`. Keeping the bus
    immutable and free of timing state makes the engine trivially re-runnable
    and testable.

    ``attributes`` carries anything the core does not yet model — a priority
    tier, a driver-shift window, a wheelchair flag — for rules to consume.
    """

    id: str
    operator_id: str
    route_id: str
    direction: Direction
    departure_min: float
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))

    @property
    def priority(self) -> float:
        """Higher means more urgent. Defaults to 0 when unset."""
        return float(self.attributes.get("priority", 0.0))
