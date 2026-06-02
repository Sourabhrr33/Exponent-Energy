"""A tiny, type-safe registry — the seam that makes the system config-driven.

Rules, constraints and plan strategies are all looked up by name from a
registry. A scenario file lists the names it wants active; the service resolves
those names to instances. Consequently, "add a new rule" means *write the class
and register it* — the engine, the scorer and the UI never learn its name.
"""
from __future__ import annotations

from typing import Callable, Generic, Iterable, TypeVar

T = TypeVar("T")


class Registry(Generic[T]):
    """Maps a string key to a zero-argument factory producing a fresh instance."""

    def __init__(self, kind: str) -> None:
        self._kind = kind
        self._factories: dict[str, Callable[[], T]] = {}

    def register(self, name: str, factory: Callable[[], T]) -> Callable[[], T]:
        if name in self._factories:
            raise ValueError(f"{self._kind} '{name}' is already registered")
        self._factories[name] = factory
        return factory

    def create(self, name: str) -> T:
        try:
            return self._factories[name]()
        except KeyError:
            raise KeyError(
                f"unknown {self._kind} '{name}'; registered: {sorted(self._factories)}"
            ) from None

    def create_many(self, names: Iterable[str]) -> list[T]:
        return [self.create(name) for name in names]

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._factories))

    def __contains__(self, name: object) -> bool:
        return name in self._factories
