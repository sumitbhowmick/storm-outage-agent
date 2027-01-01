"""Arrange the grid as a tree of protective devices.

When something breaks, the nearest protective device above it opens, and every home below that device goes dark.
"""
from collections import defaultdict, deque

from storm.grid import Edge, Grid

PROTECTIVE = {"fuse", "recloser", "transformer"}  # assumes each transformer has its own fuse


class Network:
    def __init__(self, grid: Grid):
        """`root` stands for the breaker where power enters."""
        self.root = grid.source
        self.above: dict[str, str] = {}  # device -> the next device towards the source
        self.below: dict[str, list[str]] = defaultdict(list)  # the reverse
        self.device_of_home: dict[str, str] = {}
        self.device_of_edge: dict[str, str] = {}  # the device that opens when this edge breaks

        neighbours = defaultdict(list)
        for edge in grid.edges:
            if edge.closed:
                neighbours[edge.start].append((edge.end, edge))
                neighbours[edge.end].append((edge.start, edge))

        device_at = {grid.source: self.root}
        used = set()
        queue = deque([grid.source])
        while queue:
            node = queue.popleft()
            if node in grid.homes:
                self.device_of_home[node] = device_at[node]
            for other, edge in neighbours[node]:
                if edge.name in used:
                    continue
                used.add(edge.name)
                if other in device_at:
                    raise ValueError(f"The grid has a loop at {edge.name}")
                device_at[other] = self._pass(edge, device_at[node])
                queue.append(other)

        self.homes: dict[str, frozenset[str]] = {}
        self._collect_homes()

    def _pass(self, edge: Edge, device: str) -> str:
        if edge.kind not in PROTECTIVE:
            self.device_of_edge[edge.name] = device
            return device
        self.above[edge.name] = device
        self.below[device].append(edge.name)
        self.device_of_edge[edge.name] = edge.name
        return edge.name

    def _collect_homes(self):
        direct = defaultdict(set)
        for home, device in self.device_of_home.items():
            direct[device].add(home)
        for device in reversed([self.root, *self.above]):  # children before parents
            self.homes[device] = frozenset(direct[device].union(*(self.homes[d] for d in self.below[device])))

    def path_up(self, device: str) -> list[str]:
        """The device itself, then every device between it and the source."""
        path = [device]
        while path[-1] != self.root:
            path.append(self.above[path[-1]])
        return path
