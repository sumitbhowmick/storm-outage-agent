import time

import pytest
from starlette.testclient import TestClient

from storm.finder import find_by_checking
from storm.intake import Intake, make_app
from storm.simulator import make_storm


@pytest.mark.parametrize("options", [{}, {"in_request": True}, {"remember": False, "workers": 1}])
def test_every_way_of_working_finds_the_same_faults(grid, network, options):
    storms = [make_storm(grid, network, 5, seed) for seed in range(3)]
    intake = Intake(network, storms, **options)
    with TestClient(make_app(intake)) as client:
        for area, storm in enumerate(storms):
            homes = [alert.home for alert in storm.alerts]
            for i in range(0, len(homes), 20):
                assert client.post("/alerts", json={"area": area, "homes": homes[i : i + 20]}).status_code == 202
        for _ in range(100):
            if not client.get("/stats").json()["areas_waiting"]:
                break
            time.sleep(0.05)
        time.sleep(0.3)  # the last search may still be running
        for area, storm in enumerate(storms):
            expected = find_by_checking(network, [a.home for a in storm.alerts], storm.ping)
            assert {tuple(f["devices"]) for f in client.get(f"/faults/{area}").json()} == {s.devices for s in expected}
        assert client.get("/stats").json()["received"] == sum(len(s.alerts) for s in storms)


def test_a_wrong_alert_is_refused(grid, network):
    home = min(grid.homes)
    with TestClient(make_app(Intake(network, [make_storm(grid, network, 2, 1)]))) as client:
        for bad in ({"area": 5, "homes": [home]}, {"area": 0, "homes": ["moon"]}, {"area": 0, "homes": home}, {"area": True, "homes": [home]}, [], {"area": 0, "homes": [[1]]}):
            assert client.post("/alerts", json=bad).status_code == 400, bad


def test_a_meter_is_not_asked_twice_in_a_minute(network, grid):
    storm = make_storm(grid, network, 5, 1)
    intake = Intake(network, [storm])
    homes = [alert.home for alert in storm.alerts]
    intake.receive(0, homes)
    intake.update(0)
    asked = intake.asked
    intake.update(0)
    assert intake.asked == asked > 0


def test_asking_meters_together_adds_no_checks(network, grid):
    storm = make_storm(grid, network, 5, 1)
    homes = [alert.home for alert in storm.alerts]
    asked = []
    for together in (1, 50):
        intake = Intake(network, [storm], together=together)
        intake.receive(0, homes)
        intake.update(0)
        asked.append((intake.asked, intake.faults[0]))
    assert asked[0] == asked[1]
