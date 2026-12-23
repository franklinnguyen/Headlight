# Tests

## test_predict.py

Tests for `project_bike_count`, which adds the net flows to the current bike
count and clamps the result to between 0 and the station's capacity.

- `test_normal_case`: flows are summed and applied (10 bikes, -2 and -1 → 7).
- `test_runs_empty`: the result never goes below 0 (3 bikes, -5 and -4 → 0).
- `test_overfills`: the result never goes above capacity (14 bikes, +3 and +2, capacity 15 → 15).
- `test_no_slots`: an empty list of flows leaves the count unchanged (8 → 8).
- `test_empties_then_refills`: clamping happens once, after summing (3 bikes, -5 and +4 → 2, not 4).

Tests for `get_slots_between`, which lists each 15-minute slot between two times
as (day type, slot, fraction), labeled in Boston local time. The fraction is the
share of the slot that falls between the two times.

- `test_slots_partial_start_and_end`: partial slots at both ends get partial fractions (8:37 → 9:05 gives slot 34 at 8/15, 35 at 1, 36 at 5/15).
- `test_slots_end_on_boundary`: a slot starting exactly at the end time is left out (8:37 → 9:00 gives 34 at 8/15, 35 at 1).
- `test_slots_within_one_slot`: both times inside one slot give that slot at a small fraction (8:37 → 8:40 gives 34 at 3/15).
- `test_slots_cross_midnight_into_weekend`: slot numbers wrap at midnight and the day type switches (Fri 23:50 → Sat 00:10 gives weekday 95, weekend 0, each at 10/15).
- `test_slots_same_start_and_end`: no time between the two means no slots.
- `test_slots_utc_input_labeled_in_boston_time`: UTC inputs are converted to Boston time before labeling (13:37 UTC is 8:37 in Boston).
