from collections import Counter
from pathlib import Path

import pytest

from storm.grid import Edge, Grid, homes_without_power, load_grid

FEEDER = Path(__file__).parents[1] / "data/raw/rhs2_1247/rhs2_1247--rdt1262"


@pytest.fixture(scope="module")
def grid():
    assert FEEDER.exists(), "Run: uv run get_data.py"
    return load_grid(FEEDER)


def test_every_node_has_a_position(grid):
    assert len(grid.nodes) == 1010
    assert all(-80 < n.lon < -79 and 36 < n.lat < 37 for n in grid.nodes.values())
    assert all(e.start in grid.nodes and e.end in grid.nodes for e in grid.edges)


def test_equipment_counts(grid):
    assert Counter(e.kind for e in grid.edges) == {"line": 683, "transformer": 208, "switch": 76, "fuse": 42}


def test_homes(grid):
    assert len(grid.homes) == 357


def test_everyone_has_power_when_nothing_is_broken(grid):
    assert homes_without_power(grid, set()) == set()


def test_a_blown_fuse_cuts_only_the_homes_behind_it(grid):
    assert len(homes_without_power(grid, {"fuse(r:rdt2033-rdt2035)r_9657"})) == 15


def test_losing_the_first_line_cuts_everyone(grid):
    first = next(e.name for e in grid.edges if grid.source in (e.start, e.end))
    assert homes_without_power(grid, {first}) == grid.homes


def test_an_open_switch_carries_no_power():
    def small_grid(closed):
        edges = [Edge("main", "source", "a", "line", True), Edge("tie", "a", "b", "switch", closed)]
        return Grid("source", {}, edges, {"a", "b"})

    assert homes_without_power(small_grid(closed=True), set()) == set()
    assert homes_without_power(small_grid(closed=False), set()) == {"b"}


def test_a_second_path_keeps_the_power_on():
    edges = [Edge("1", "source", "a", "line", True), Edge("2", "a", "b", "line", True), Edge("3", "source", "b", "line", True)]
    grid = Grid("source", {}, edges, {"a", "b"})
    assert homes_without_power(grid, {"1"}) == set()
    assert homes_without_power(grid, {"1", "3"}) == {"a", "b"}


def test_a_node_without_a_position_is_reported(tmp_path):
    (tmp_path / "Buscoords.dss").write_text("a -79.5 36.2\n")
    (tmp_path / "Lines.dss").write_text("New Line.l1 Length=1 bus1=a.1 bus2=b.1 enabled=y Linecode=x\n")
    (tmp_path / "Transformers.dss").write_text("")
    with pytest.raises(ValueError, match="No map position for: b"):
        load_grid(tmp_path)


def test_equipment_is_read_from_the_files(tmp_path):
    (tmp_path / "Buscoords.dss").write_text("a -79.5 36.2\nb -79.5 36.3\nc -79.5 36.4\n")
    (tmp_path / "Lines.dss").write_text(
        "New Line.f1 bus1=a.1.2 bus2=b.1.2 switch=n enabled=y Linecode=FUSE_1\n"
        "New Fuse.Fuse_f1 monitoredobj=Line.f1 enabled=y\n"
        "New Line.s1 bus1=b.1.2 bus2=c.1.2 switch=y enabled=n Linecode=padswitch_3\n"
    )
    (tmp_path / "Transformers.dss").write_text("")
    (tmp_path / "Loads.dss").write_text("New Load.h1 bus1=c.1\nNew Load.h2 bus1=c.2\n")
    (tmp_path / "Master.dss").write_text("New Circuit.test bus1=a pu=1.0\n")
    grid = load_grid(tmp_path)
    assert grid.edges == [Edge("f1", "a", "b", "fuse", True), Edge("s1", "b", "c", "switch", False)]
    assert grid.homes == {"c"}
    assert homes_without_power(grid, set()) == {"c"}


def test_the_whole_substation_has_power():
    substation = FEEDER.parent
    grid = load_grid(substation, *sorted(substation.glob("*--*")))
    assert len(grid.homes) == 357 + 641
    assert Counter(e.kind for e in grid.edges)["recloser"] == 4
    assert homes_without_power(grid, set()) == set()
