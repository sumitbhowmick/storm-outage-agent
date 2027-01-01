"""Load a SMART-DS feeder and work out which homes lose power."""
import re
from collections import defaultdict, deque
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
    nodes = {}
    for row in (folder / "Buscoords.dss").read_text().splitlines():
        if row.strip():
            name, lon, lat = row.split()
            nodes[name] = Node(name, float(lon), float(lat))

    edges = [
        Edge(name, *_buses(row), _kind(row), closed=_values(row, "enabled") != ["n"])
        for name, row in _elements(folder / "Lines.dss", "Line")
    ]
    for name, row in _elements(folder / "Transformers.dss", "Transformer"):
        buses = list(dict.fromkeys(_buses(row)))  # the two low-voltage windings share a node
        if len(buses) != 2:
            raise ValueError(f"Transformer {name}: expected two nodes, found {buses}")
        edges.append(Edge(name, *buses, "transformer", closed=True))

    missing = {end for edge in edges for end in (edge.start, edge.end)} - nodes.keys()
    if missing:
        raise ValueError(f"No map position for: {sorted(missing)}")

    [(_, circuit)] = _elements(folder / "Master.dss", "Circuit")
    homes = {bus for _, row in _elements(folder / "Loads.dss", "Load") for bus in _buses(row)}
    return Grid(_buses(circuit)[0], nodes, edges, homes)


def homes_without_power(grid: Grid, broken: set[str]) -> set[str]:
    """Return the homes that the source can no longer reach when the named edges are broken."""
    neighbours = defaultdict(list)
    for edge in grid.edges:
        if edge.closed and edge.name not in broken:
            neighbours[edge.start].append(edge.end)
            neighbours[edge.end].append(edge.start)

    powered = {grid.source}
    queue = deque([grid.source])
    while queue:
        for node in neighbours[queue.popleft()]:
            if node not in powered:
                powered.add(node)
                queue.append(node)
    return grid.homes - powered


def _elements(path: Path, element: str):
    """Yield the name and full text of each `New <element>.<name> ...` row."""
    for row in path.read_text().splitlines():
        match = re.match(rf"New {element}\.(\S+)", row, re.IGNORECASE)
        if match:
            yield match[1], row


def _values(row: str, key: str) -> list[str]:
    return re.findall(rf"\s{key}=(\S+)", row, re.IGNORECASE)


def _buses(row: str) -> list[str]:
    """Return the nodes in a row, without the wire numbers: `rdt329lv.1.2` is node `rdt329lv`."""
    return [bus.split(".")[0] for bus in _values(row, r"bus\d?")]


def _kind(row: str) -> str:
    """The line code names the equipment. The `switch=` flag does not: fuses and reclosers say `n`."""
    [code] = _values(row, "linecode")
    return next((kind for kind in ("fuse", "recloser", "switch") if kind in code.lower()), "line")
