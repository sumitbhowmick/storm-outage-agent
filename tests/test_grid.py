from collections import Counter
from pathlib import Path

import pytest

from storm.grid import homes_without_power, load_grid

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
