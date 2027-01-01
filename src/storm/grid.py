"""Load a SMART-DS area and work out which homes lose power."""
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
    kind: str  # "line", "fuse", "switch", "recloser", "transformer" or "regulator"
    closed: bool  # False means no power flows through it
    exposed_km: float = 0.0  # overhead length, which wind can damage


@dataclass(frozen=True)
class Grid:
    source: str  # the node where power enters
    nodes: dict[str, Node]
    edges: list[Edge]
    homes: set[str]  # nodes with at least one load


def load_grid(folder: Path, *feeders: Path) -> Grid:
    """Read one feeder folder, or a substation folder followed by its feeder folders."""
    nodes, edges, homes = {}, [], set()
    for part in (folder, *feeders):
        for row in (part / "Buscoords.dss").read_text().splitlines():
            if row.strip():
                name, lon, lat = row.split()
                nodes[name] = Node(name, float(lon), float(lat))
        edges += [_line(name, row) for name, row in _elements(part / "Lines.dss", "Line")]
        edges += [_transformer(name, row) for name, row in _elements(part / "Transformers.dss", "Transformer")]
        if (part / "Loads.dss").exists():  # a substation has no homes of its own
            homes |= {bus for _, row in _elements(part / "Loads.dss", "Load") for bus in _buses(row)}

    for edge in edges:
        for node, other in ((edge.start, edge.end), (edge.end, edge.start)):
            if node not in nodes:
                if edge.closed or other not in nodes:
                    raise ValueError(f"No map position for: {node}")
                nodes[node] = Node(node, nodes[other].lon, nodes[other].lat)  # the far side of an open switch

    [(_, circuit)] = _elements(folder / "Master.dss", "Circuit")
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


def _line(name: str, row: str) -> Edge:
    """The line code names the equipment. The `switch=` flag does not: fuses and reclosers say `n`."""
    [code] = _values(row, "linecode")
    kind = next((kind for kind in ("fuse", "recloser", "switch") if kind in code.lower()), "line")
    km = float(_values(row, "length")[0]) if "_OH_" in code else 0.0
    return Edge(name, *_buses(row), kind, _values(row, "enabled") != ["n"], km)


def _transformer(name: str, row: str) -> Edge:
    buses = list(dict.fromkeys(_buses(row)))  # the two low-voltage windings share a node
    if len(buses) != 2:
        raise ValueError(f"Transformer {name}: expected two nodes, found {buses}")
    return Edge(name, *buses, "regulator" if name.startswith("trans_reg") else "transformer", True)


def _values(row: str, key: str) -> list[str]:
    return re.findall(rf"\s{key}=(\S+)", row, re.IGNORECASE)


def _buses(row: str) -> list[str]:
    """Return the nodes in a row, without the wire numbers: `rdt329lv.1.2` is node `rdt329lv`."""
    buses = [bus for group in re.findall(r"\sbuses=\((.*?)\)", row) for bus in group.split(",")]
    return [bus.split(".")[0] for bus in buses or _values(row, r"bus\d?")]
