"""The charger reservation resource: queueing and multi-charger parallelism."""
from __future__ import annotations

import pytest

from src.scheduler.resources.charger_availability import StationAvailability


def test_single_charger_serves_immediately_when_free():
    station = StationAvailability("A", charger_count=1)
    start, charger = station.earliest_slot(ready_min=100, duration_min=25)
    assert start == 100
    assert charger == 0


def test_single_charger_queues_second_bus():
    station = StationAvailability("A", charger_count=1)
    start, _ = station.earliest_slot(100, 25)
    station.reserve(start, 25, charger_index=0)
    # A bus ready at 110 must wait until the charger frees at 125.
    next_start, _ = station.earliest_slot(110, 25)
    assert next_start == 125


def test_earliest_slot_is_pure_query():
    station = StationAvailability("A", charger_count=1)
    station.earliest_slot(100, 25)
    station.earliest_slot(100, 25)
    # Without an explicit reserve, the slot never moves.
    assert station.earliest_slot(100, 25)[0] == 100


def test_two_chargers_run_in_parallel():
    station = StationAvailability("A", charger_count=2)
    first_start, first_charger = station.earliest_slot(100, 25)
    station.reserve(first_start, 25, first_charger)
    # Second bus ready at 110 uses the *other* charger immediately, no wait.
    second_start, second_charger = station.earliest_slot(110, 25)
    assert second_start == 110
    assert second_charger != first_charger


def test_bus_slots_into_a_gap():
    station = StationAvailability("A", charger_count=1)
    station.reserve(100, 25, 0)   # busy 100-125
    station.reserve(200, 25, 0)   # busy 200-225
    # Ready at 130 with 25 min fits cleanly in the 125-200 gap at 130.
    assert station.earliest_slot(130, 25)[0] == 130
    # Ready at 190 cannot fit before 200, so it goes after 225.
    assert station.earliest_slot(190, 25)[0] == 225


def test_rejects_zero_chargers():
    with pytest.raises(ValueError):
        StationAvailability("A", charger_count=0)
