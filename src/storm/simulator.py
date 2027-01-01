"""Turn an outage into the smart meter alerts a control room would receive."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Alert:
    home: str
    seconds: float  # time after the fault


def make_alerts(dark_homes: set[str], arrival_rate: float, seed: int) -> list[Alert]:
    """Return the alerts that arrive, earliest first. The same seed gives the same storm."""
    raise NotImplementedError
