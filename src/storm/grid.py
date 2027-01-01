"""Load a SMART-DS feeder and work out which homes lose power."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Node:
    name: str
    lon: float
    lat: float


@dataclass(frozen=True)
class Edge:
    name: str
    start: str
    end: str
    kind: str  # "line", "fuse", "switch", "recloser" or "transformer"
    closed: bool  # False means no power flows through it


@dataclass(frozen=True)
class Grid:
    source: str  # the node where power enters
    nodes: dict[str, Node]
    edges: list[Edge]
    homes: set[str]  # nodes with at least one load


def load_grid(folder: Path) -> Grid:
    """Read Buscoords, Lines, Transformers, Loads and Master from one feeder folder."""
    raise NotImplementedError


def homes_without_power(grid: Grid, broken: set[str]) -> set[str]:
    """Return the homes that the source can no longer reach when the named edges are broken."""
    raise NotImplementedError
