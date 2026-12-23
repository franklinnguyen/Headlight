from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from headlight.predict import get_slots_between, project_availability

BOSTON = ZoneInfo("America/New_York")


def test_normal_case():
    result = project_availability(current_count=10, max_count=15, net_flows=[-2, -1])
    assert result == 7


def test_runs_empty():
    result = project_availability(current_count=3, max_count=15, net_flows=[-5, -4])
    assert result == 0


def test_overfills():
    result = project_availability(current_count=14, max_count=15, net_flows=[3, 2])
    assert result == 15


def test_no_flows():
    result = project_availability(current_count=8, max_count=15, net_flows=[])
    assert result == 8


def test_empties_then_refills():
    result = project_availability(current_count=3, max_count=15, net_flows=[-5, 4])
    assert result == 2


def labels(slots):
    return [(day_type, timeslot) for day_type, timeslot, _ in slots]


def fractions(slots):
    return [fraction for _, _, fraction in slots]


def test_slots_partial_start_and_end():
    start = datetime(2026, 12, 22, 8, 37, tzinfo=BOSTON)
    end = datetime(2026, 12, 22, 9, 5, tzinfo=BOSTON)
    slots = get_slots_between(start, end)
    assert labels(slots) == [("weekday", 34), ("weekday", 35), ("weekday", 36)]
    assert fractions(slots) == pytest.approx([8 / 15, 1.0, 5 / 15])


def test_slots_end_on_boundary():
    start = datetime(2026, 12, 22, 8, 37, tzinfo=BOSTON)
    end = datetime(2026, 12, 22, 9, 0, tzinfo=BOSTON)
    slots = get_slots_between(start, end)
    assert labels(slots) == [("weekday", 34), ("weekday", 35)]
    assert fractions(slots) == pytest.approx([8 / 15, 1.0])


def test_slots_within_one_slot():
    start = datetime(2026, 12, 22, 8, 37, tzinfo=BOSTON)
    end = datetime(2026, 12, 22, 8, 40, tzinfo=BOSTON)
    slots = get_slots_between(start, end)
    assert labels(slots) == [("weekday", 34)]
    assert fractions(slots) == pytest.approx([3 / 15])


def test_slots_cross_midnight_into_weekend():
    start = datetime(2026, 12, 25, 23, 50, tzinfo=BOSTON)
    end = datetime(2026, 12, 26, 0, 10, tzinfo=BOSTON)
    slots = get_slots_between(start, end)
    assert labels(slots) == [("weekday", 95), ("weekend", 0)]
    assert fractions(slots) == pytest.approx([10 / 15, 10 / 15])


def test_slots_same_start_and_end():
    start = datetime(2026, 12, 22, 8, 37, tzinfo=BOSTON)
    assert get_slots_between(start, start) == []


def test_slots_utc_input_labeled_in_boston_time():
    start = datetime(2026, 12, 22, 13, 37, tzinfo=timezone.utc)
    end = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)
    slots = get_slots_between(start, end)
    assert labels(slots) == [("weekday", 34), ("weekday", 35)]
    assert fractions(slots) == pytest.approx([8 / 15, 1.0])
