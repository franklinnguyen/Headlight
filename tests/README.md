# Tests

## test_predict.py

Tests for `project_bike_count`, which adds the net flows to the current bike
count and clamps the result to between 0 and the station's capacity.

- `test_normal_case`: flows are summed and applied (10 bikes, -2 and -1 → 7).
- `test_runs_empty`: the result never goes below 0 (3 bikes, -5 and -4 → 0).
- `test_overfills`: the result never goes above capacity (14 bikes, +3 and +2, capacity 15 → 15).
- `test_no_slots`: an empty list of flows leaves the count unchanged (8 → 8).
- `test_empties_then_refills`: clamping happens once, after summing (3 bikes, -5 and +4 → 2, not 4).
