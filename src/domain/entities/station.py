"""Charging station: static configuration of a schedulable stop."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Station:
    """A node where buses may charge, with a fixed number of parallel chargers.

    This is *static* configuration only — it carries no availability state. The
    runtime "who is plugged in when" lives in a separate resource object
    (:class:`~src.scheduler.resources.charger_availability.StationAvailability`)
    so that the same station definition can be replayed across scenarios and so
    that scaling from 1 to N chargers is a data change to ``charger_count``.

    ``attributes`` is an open extension slot: charger power (kW), connector
    type, electricity tariff zone, or an outage window can be attached here and
    consumed by a future rule without changing this class.
    """

    id: str
    charger_count: int = 1
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.charger_count < 1:
            raise ValueError(f"station {self.id} must have at least one charger")
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))
