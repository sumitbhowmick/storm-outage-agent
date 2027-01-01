"""The made-up parts of a storm that the agents need: crews, critical sites and customer reports."""
import math
import random
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from storm.grid import Grid, Node, load_grid
from storm.network import Network
from storm.simulator import Storm, make_storm

SUBSTATION = Path(__file__).parents[3] / "data/raw/rhs2_1247"
ROAD_KM_PER_HOUR = 40
ROADS_ARE_LONGER = 1.4  # a road is usually longer than the straight line
REPORTING_SHARE = 0.15  # dark homes that contact the company


@dataclass(frozen=True)
class Crew:
    id: str
    skill: str  # "line", "transformer" or "patrol"
    at: str  # the grid node nearest to the crew
    hours_left: float


@dataclass(frozen=True)
class Report:
    id: str
    home: str  # known from the customer's account
    text: str  # empty when the customer pressed "no power" in the app


OUT_TEXTS = (
    "No electricity since a few minutes ago, whole house is dark.",
    "power gone here, neighbours too by the look of it",
    "Lights went out with a bang and the fridge is off.",
    "Our power is out again!! Third time this year.",
    "There is a wire down across our drive and we have no electricity.",
    "My father uses an oxygen machine and the power has just gone.",
    "Is something going on? The street lights look odd.",
)


@dataclass
class World:
    grid: Grid
    network: Network
    storm: Storm  # replaced when a crew repairs something
    crews: list[Crew]
    critical_sites: dict[str, str]  # home -> what it is
    reports: list[Report]

    @cached_property
    def edges(self):
        return {edge.name: edge for edge in self.grid.edges}

    def place_of(self, device: str) -> str:
        return self.edges[device].end if device in self.edges else device

    def travel_minutes(self, start: str, end: str) -> int:
        km = distance_km(self.grid.nodes[start], self.grid.nodes[end]) * ROADS_ARE_LONGER
        return math.ceil(km / ROAD_KM_PER_HOUR * 60)


def distance_km(a: Node, b: Node) -> float:
    x = math.radians(b.lon - a.lon) * math.cos(math.radians((a.lat + b.lat) / 2))
    return 6371 * math.hypot(x, math.radians(b.lat - a.lat))


def make_world(faults: int = 5, seed: int = 2, grid: Grid | None = None, network: Network | None = None) -> World:
    grid = grid or load_grid(SUBSTATION, *sorted(SUBSTATION.glob("*--*")))
    network = network or Network(grid)
    storm = make_storm(grid, network, faults, seed)
    rng = random.Random(f"world {seed}")
    homes = sorted(grid.homes)
    skills = [("line", 6), ("line", 5), ("line", 1.5), ("transformer", 6), ("patrol", 7), ("patrol", 4)]
    crews = [Crew(f"crew-{i}", skill, rng.choice(homes), hours) for i, (skill, hours) in enumerate(skills, 1)]
    critical = dict(zip(rng.sample(homes, 3), ("hospital", "water pumping station", "care home")))
    callers = [home for home in sorted(storm.dark_homes) if rng.random() < REPORTING_SHARE]
    reports = [
        Report(f"report-{i}", home, "" if rng.random() < 0.5 else rng.choice(OUT_TEXTS)) for i, home in enumerate(callers, 1)
    ]
    return World(grid, network, storm, crews, critical, reports)
