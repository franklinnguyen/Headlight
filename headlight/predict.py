

def project_bike_count(
    current_bikes: int,
    capacity: int,
    net_flows: list[float]
) -> float:
    """
    Projects the number of bikes at a station after a certain time period based on current bikes, capacity, and net flow.

    Args:
        current_bikes (int): The current number of bikes at the station.
        capacity (int): The maximum capacity of the station.
        net_flows (list[float]): A list of net flows of bikes (positive for incoming, negative for outgoing).

    Returns:
        float: The projected number of bikes at the station after applying the net flow, constrained by capacity.
    """
    projected_bikes = current_bikes + sum(net_flows)
    # Ensure the projected number of bikes does not exceed capacity or drop below zero
    projected_bikes = max(0.0, min(projected_bikes, float(capacity)))
    return float(projected_bikes)