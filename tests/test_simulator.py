from storm.simulator import make_alerts

HOMES = {f"home{i}" for i in range(1000)}


def test_same_seed_gives_the_same_storm():
    assert make_alerts(HOMES, 0.8, seed=1) == make_alerts(HOMES, 0.8, seed=1)
    assert make_alerts(HOMES, 0.8, seed=1) != make_alerts(HOMES, 0.8, seed=2)


def test_some_alerts_never_arrive():
    assert 150 <= len(make_alerts(HOMES, 0.2, seed=1)) <= 250
    assert make_alerts(HOMES, 0.0, seed=1) == []


def test_alerts_come_from_dark_homes_in_time_order():
    alerts = make_alerts(HOMES, 0.8, seed=1)
    assert {a.home for a in alerts} <= HOMES
    assert all(a.seconds >= 0 for a in alerts)
    assert alerts == sorted(alerts, key=lambda a: a.seconds)
