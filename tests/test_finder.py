import pytest

from storm.finder import find_by_checking
from storm.simulator import Fault, after_repair, arrival_rate, make_storm, storm_from


def device(network, kind, size):
    """A device of this kind that feeds at least this many homes."""
    return next(d for d in network.above if d.startswith(kind) and size <= len(network.homes[d]) < 50)


def named(suspects):
    return {d for suspect in suspects for d in suspect.devices}


def test_every_home_sits_below_the_root(grid, network):
    assert network.homes[network.root] == grid.homes


def test_most_faults_are_found_and_most_names_are_right(grid, network):
    found = faults = right = suspects_named = 0
    for seed in range(50):
        storm = make_storm(grid, network, faults=3, seed=seed)
        opened = {fault.device for fault in storm.faults}
        visible = {d for d in opened if not opened & set(network.path_up(d)[1:])}
        suspects = find_by_checking(network, [a.home for a in storm.alerts], storm.ping)
        found += len(visible & named(suspects))
        faults += len(visible)
        right += sum(bool(visible & set(s.devices)) for s in suspects)
        suspects_named += len(suspects)
    assert found / faults > 0.85
    assert right / suspects_named > 0.85


def test_one_blown_fuse_is_named_and_confirmed(network):
    fuse = device(network, "fuse", 5)
    storm = storm_from(network, [Fault("line", fuse, 0)], seed=1)
    [suspect] = [s for s in find_by_checking(network, [a.home for a in storm.alerts], storm.ping) if len(s.homes) > 1]
    assert fuse in suspect.devices
    assert suspect.homes == network.homes[fuse]
    assert suspect.confirmed


def test_a_false_alert_is_ignored(network):
    home = min(network.homes[network.root])
    assert find_by_checking(network, [home, home], ping=lambda home: True) == []


def test_a_hidden_fault_appears_after_the_first_repair(network):
    fuse = device(network, "fuse", 5)
    feeder = next(d for d in network.path_up(fuse)[1:] if len(network.homes[d]) > 100)
    storm = storm_from(network, [Fault("line", fuse, 0), Fault("main", feeder, 60)], seed=1)
    first = find_by_checking(network, [a.home for a in storm.alerts], storm.ping)
    assert feeder in named(first) and fuse not in named(first)

    repaired = after_repair(network, storm, {feeder})
    second = find_by_checking(network, sorted(network.homes[feeder]), repaired.ping)
    assert fuse in named(second)


def test_small_outages_report_better_than_large_ones():
    assert arrival_rate(5) == pytest.approx(0.82)
    assert arrival_rate(1000) == pytest.approx(0.15)
    assert arrival_rate(5) > arrival_rate(50) > arrival_rate(500)


def test_the_same_seed_gives_the_same_storm(grid, network):
    assert make_storm(grid, network, 5, seed=1) == make_storm(grid, network, 5, seed=1)
    assert make_storm(grid, network, 5, seed=1) != make_storm(grid, network, 5, seed=2)


def test_alerts_include_repeats_and_false_ones(grid, network):
    storms = [make_storm(grid, network, 5, seed) for seed in range(10)]
    sent = [[alert.home for alert in storm.alerts] for storm in storms]
    assert any(len(homes) > len(set(homes)) for homes in sent)
    assert any(set(homes) - storm.dark_homes for homes, storm in zip(sent, storms))
    assert all(a.seconds >= 0 for storm in storms for a in storm.alerts)
