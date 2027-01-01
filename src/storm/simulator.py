"""Turn an outage into the smart meter alerts a control room would receive."""
import random
from dataclasses import dataclass

MEAN_DELAY_SECONDS = 30  # assumed, not measured


@dataclass(frozen=True)
class Alert:
    home: str
    seconds: float  # time after the fault


def make_alerts(dark_homes: set[str], arrival_rate: float, seed: int) -> list[Alert]:
    """Return the alerts that arrive, earliest first. The same seed gives the same storm."""
    rng = random.Random(seed)
    alerts = [
        Alert(home, rng.expovariate(1 / MEAN_DELAY_SECONDS))
        for home in sorted(dark_homes)  # sets have no fixed order, so sort to stay repeatable
        if rng.random() < arrival_rate
    ]
    return sorted(alerts, key=lambda alert: alert.seconds)
