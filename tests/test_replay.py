from storm.replay import record
from storm.simulator import make_storm


def test_a_recorded_storm_matches_the_storm(grid, network):
    storm = make_storm(grid, network, faults=6, seed=2)
    replay = record(grid, network, storm)
    assert len(replay["homes"]) == 998
    assert {home for home, _ in replay["dark"]} == {i for i, home in enumerate(sorted(grid.homes)) if home in storm.dark_homes}
    assert replay["steps"][-1]["alerts"] == len(storm.alerts)
    assert replay["steps"][-1]["suspects"]
