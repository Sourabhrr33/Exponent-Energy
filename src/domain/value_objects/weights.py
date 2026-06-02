"""Tunable optimisation weights."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True, slots=True)
class WeightConfig:
    """A read-only bag of named weights keyed by *rule weight-key*.

    The three soft objectives in the brief (``individual``, ``operator``,
    ``overall``) are just the keys that ship today. A weight is looked up by the
    key a :class:`~src.scheduler.rules.base.Rule` advertises, so registering a
    new rule with a new key and adding that key to a scenario file is the entire
    cost of introducing a new tunable objective — no scorer or engine change.

    A missing key resolves to ``default_weight`` (1.0) rather than raising, so a
    freshly registered rule participates by default and is *tuned down*, never
    silently dropped because someone forgot to list it.
    """

    values: Mapping[str, float]
    default_weight: float = 1.0

    def __post_init__(self) -> None:
        # Freeze the mapping so a WeightConfig is genuinely immutable/hashable-safe.
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))

    def for_key(self, key: str) -> float:
        return self.values.get(key, self.default_weight)

    def __getitem__(self, key: str) -> float:
        return self.for_key(key)

    def as_dict(self) -> dict[str, float]:
        return dict(self.values)
