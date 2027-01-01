"""Create storms: what breaks, who goes dark, and the smart meter alerts a control room receives.

Storms are made up. The share of alerts that arrive follows the range PG&E measured (EPIC 1.14):
about 82% in small outages and 15% in large ones. The other numbers are assumptions.
"""
import math
import random
from dataclasses import dataclass

from storm.grid import Grid
from storm.network import Network

MEAN_DELAY_SECONDS = 30
STORM_SECONDS = 1800
TRANSFORMER_SHARE = 0.3  # faults that hit a transformer instead of an overhead line
REPEAT_SHARE = 0.1  # alerts sent twice
FALSE_SHARE = 0.01  # homes with power that still send an alert, such as after a brief dip
NO_REPLY_SHARE = 0.03  # meters that never answer a check, even with power


@dataclass(frozen=True)
class Alert:
    home: str
    seconds: float  # time since the storm began


@dataclass(frozen=True)
class Fault:
    damaged: str  # the edge that broke
    device: str  # the protective device that opened
    seconds: float


@dataclass(frozen=True)
class Storm:
    faults: list[Fault]
    dark_homes: frozenset[str]
    alerts: list[Alert]  # earliest first
    silent_meters: frozenset[str]

    def ping(self, home: str) -> bool:
        """Ask a meter whether it has power. No reply means no power, or a meter that can't answer."""
        return home not in self.dark_homes and home not in self.silent_meters


def arrival_rate(homes: int) -> float:
    """Share of last-gasp alerts that arrive, falling from 82% at 5 homes to 15% at 1,000."""
    size = min(max(homes, 5), 1000)
    return 0.82 - 0.67 * math.log(size / 5) / math.log(200)


def make_alerts(dark_homes, arrival_rate: float, seed: int, start: float = 0) -> list[Alert]:
    """Return the alerts that arrive, earliest first. The same seed gives the same alerts."""
    rng = random.Random(seed)
    alerts = [
        Alert(home, start + rng.expovariate(1 / MEAN_DELAY_SECONDS))
        for home in sorted(dark_homes)  # sets have no fixed order, so sort to stay repeatable
        if rng.random() < arrival_rate
    ]
    return sorted(alerts, key=lambda alert: alert.seconds)


def make_storm(grid: Grid, network: Network, faults: int, seed: int) -> Storm:
    rng = random.Random(seed)
    lines = [edge for edge in grid.edges if edge.closed and edge.exposed_km and network.homes[network.device_of_edge[edge.name]]]
    transformers = [edge for edge in grid.edges if edge.kind == "transformer" and network.homes[edge.name]]
    damage = {}
    while len(damage) < faults:
        if rng.random() < TRANSFORMER_SHARE:
            edge = rng.choice(transformers)
        else:
            [edge] = rng.choices(lines, [line.exposed_km for line in lines])
        device = network.device_of_edge[edge.name]
        damage.setdefault(device, Fault(edge.name, device, rng.uniform(0, STORM_SECONDS)))
    return storm_from(network, sorted(damage.values(), key=lambda fault: fault.seconds), seed)


def after_repair(network: Network, storm: Storm, repaired: set[str]) -> Storm:
    """Close the repaired devices. Homes behind another open device stay dark."""
    left = [fault for fault in storm.faults if fault.device not in repaired]
    dark = frozenset().union(*(network.homes[fault.device] for fault in left))
    return Storm(left, dark, [], storm.silent_meters)


def storm_from(network: Network, faults: list[Fault], seed: int) -> Storm:
    """Work out who goes dark and which alerts arrive. Faults must be in time order."""
    rng = random.Random(f"alerts {seed}")
    dark = set()
    alerts = []
    for fault in faults:
        newly_dark = network.homes[fault.device] - dark
        dark |= newly_dark
        alerts += make_alerts(newly_dark, arrival_rate(len(newly_dark)), rng.randrange(2**32), fault.seconds)
    alerts += [Alert(a.home, a.seconds + rng.expovariate(1 / 60)) for a in alerts if rng.random() < REPEAT_SHARE]

    everyone = sorted(network.homes[network.root])
    alerts += [
        Alert(home, rng.uniform(0, STORM_SECONDS)) for home in everyone if home not in dark and rng.random() < FALSE_SHARE
    ]
    silent = frozenset(home for home in everyone if rng.random() < NO_REPLY_SHARE)
    return Storm(faults, frozenset(dark), sorted(alerts, key=lambda alert: alert.seconds), silent)
