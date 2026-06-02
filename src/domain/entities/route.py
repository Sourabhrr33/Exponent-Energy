"""Route topology: ordered nodes plus the segments that connect them."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from src.domain.value_objects.direction import Direction


@dataclass(frozen=True, slots=True)
class Segment:
    """A directed-agnostic edge between two adjacent route nodes."""

    start: str
    end: str
    distance_km: float

    def __post_init__(self) -> None:
        if self.distance_km <= 0:
            raise ValueError(f"segment {self.start}->{self.end} must have positive distance")


@dataclass(frozen=True, slots=True)
class Route:
    """An ordered chain of nodes with inter-node distances.

    A route is pure geometry — it knows nothing about buses, charging or time.
    Both the plan generator and the range constraint read distances *through*
    this object, so the rule "how far apart are two stops" lives in exactly one
    place. Adding a station, moving a station, or changing a segment distance is
    therefore a data edit to ``nodes``/``segments`` with zero code impact.
    """

    id: str
    nodes: tuple[str, ...]
    segments: tuple[Segment, ...]
    # Forward cumulative distance from the first node to each node.
    _forward_cumulative: Mapping[str, float] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if len(self.nodes) < 2:
            raise ValueError(f"route {self.id} needs at least two nodes")
        cumulative: dict[str, float] = {self.nodes[0]: 0.0}
        by_pair = {(s.start, s.end): s.distance_km for s in self.segments}
        by_pair.update({(s.end, s.start): s.distance_km for s in self.segments})
        running = 0.0
        for prev, node in zip(self.nodes, self.nodes[1:]):
            if (prev, node) not in by_pair:
                raise ValueError(f"route {self.id} missing segment {prev}->{node}")
            running += by_pair[(prev, node)]
            cumulative[node] = running
        object.__setattr__(self, "_forward_cumulative", cumulative)

    @property
    def total_distance(self) -> float:
        return self._forward_cumulative[self.nodes[-1]]

    def ordered_nodes(self, direction: Direction) -> tuple[str, ...]:
        """Nodes in the order a bus travelling ``direction`` visits them."""
        return self.nodes if direction is Direction.FORWARD else tuple(reversed(self.nodes))

    def origin(self, direction: Direction) -> str:
        return self.ordered_nodes(direction)[0]

    def destination(self, direction: Direction) -> str:
        return self.ordered_nodes(direction)[-1]

    def distance_from_origin(self, direction: Direction) -> Mapping[str, float]:
        """node -> distance travelled from the origin, in this direction."""
        if direction is Direction.FORWARD:
            return self._forward_cumulative
        total = self.total_distance
        return {node: total - dist for node, dist in self._forward_cumulative.items()}
