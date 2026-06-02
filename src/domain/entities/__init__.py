"""Entities: objects with identity that persist across a scenario."""
from __future__ import annotations

from src.domain.entities.bus import Bus
from src.domain.entities.operator import Operator
from src.domain.entities.route import Route, Segment
from src.domain.entities.station import Station

__all__ = ["Bus", "Operator", "Route", "Segment", "Station"]
