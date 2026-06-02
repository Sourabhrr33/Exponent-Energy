"""Route geometry: cumulative distances forward and reversed."""
from __future__ import annotations

import pytest

from src.domain.entities.route import Route, Segment
from src.domain.value_objects.direction import Direction
from tests.conftest import BRIEF_ROUTE


def test_total_distance():
    assert BRIEF_ROUTE.total_distance == pytest.approx(540)


def test_forward_distance_from_origin():
    forward = BRIEF_ROUTE.distance_from_origin(Direction.FORWARD)
    assert forward["Bengaluru"] == 0
    assert forward["A"] == 100
    assert forward["B"] == 220
    assert forward["C"] == 320
    assert forward["D"] == 440
    assert forward["Kochi"] == 540


def test_reverse_distance_from_origin_mirrors_forward():
    reverse = BRIEF_ROUTE.distance_from_origin(Direction.REVERSE)
    assert reverse["Kochi"] == 0
    assert reverse["D"] == 100
    assert reverse["C"] == 220
    assert reverse["B"] == 320
    assert reverse["A"] == 440
    assert reverse["Bengaluru"] == 540


def test_origin_and_destination_flip_with_direction():
    assert BRIEF_ROUTE.origin(Direction.FORWARD) == "Bengaluru"
    assert BRIEF_ROUTE.destination(Direction.FORWARD) == "Kochi"
    assert BRIEF_ROUTE.origin(Direction.REVERSE) == "Kochi"
    assert BRIEF_ROUTE.destination(Direction.REVERSE) == "Bengaluru"


def test_route_rejects_missing_segment():
    with pytest.raises(ValueError):
        Route(id="bad", nodes=("X", "Y", "Z"), segments=(Segment("X", "Y", 10),))
