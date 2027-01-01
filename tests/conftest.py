from pathlib import Path

import pytest

from storm.grid import load_grid
from storm.network import Network

SUBSTATION = Path(__file__).parents[1] / "data/raw/rhs2_1247"


@pytest.fixture(scope="session")
def grid():
    assert SUBSTATION.exists(), "Run: uv run get_data.py"
    return load_grid(SUBSTATION, *sorted(SUBSTATION.glob("*--*")))


@pytest.fixture(scope="session")
def network(grid):
    return Network(grid)
