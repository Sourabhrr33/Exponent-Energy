"""Travel direction along a route."""
from __future__ import annotations

from enum import Enum


class Direction(str, Enum):
    """Orientation in which a bus traverses a route's ordered node list.

    ``FORWARD`` follows the route's declared node order; ``REVERSE`` walks it
    end-to-start. Modelling direction as an orientation over a single route
    keeps both travel directions sharing one physical topology (and therefore
    one set of charger resources), which is exactly how stations are shared in
    the real world.
    """

    FORWARD = "forward"
    REVERSE = "reverse"

    @property
    def opposite(self) -> "Direction":
        return Direction.REVERSE if self is Direction.FORWARD else Direction.FORWARD
