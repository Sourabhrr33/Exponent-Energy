"""Operator: the fleet owner a bus belongs to."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Operator:
    """A fleet owner (KPN, Freshbus, Flixbus, ...).

    Operators are first-class so that operator-scoped objectives and future
    constraints (SLA targets, priority tiers, contractual charge-cost caps) have
    a home. Such fields go in ``attributes`` and are read by rules, so adding an
    operator — or an operator-level SLA — is a data edit, never a code edit.
    """

    id: str
    name: str | None = None
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))

    @property
    def display_name(self) -> str:
        return self.name or self.id
