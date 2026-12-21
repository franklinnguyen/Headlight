from headlight.predict import project_bike_count


def test_normal_case():
    result = project_bike_count(current_bikes=10, capacity=15, net_flows=[-2, -1])
    assert result == 7


def test_runs_empty():
    result = project_bike_count(current_bikes=3, capacity=15, net_flows=[-5, -4])
    assert result == 0


def test_overfills():
    result = project_bike_count(current_bikes=14, capacity=15, net_flows=[3, 2])
    assert result == 15


def test_no_slots():
    result = project_bike_count(current_bikes=8, capacity=15, net_flows=[])
    assert result == 8


def test_empties_then_refills():
    result = project_bike_count(current_bikes=3, capacity=15, net_flows=[-5, 4])
    assert result == 2
