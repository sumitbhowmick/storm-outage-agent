"""Find the protective devices that opened, using smart meter alerts and checks. No AI."""
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from storm.network import Network
from storm.simulator import arrival_rate

SAMPLE = 5  # meters to check before deciding that a part of the grid is dark


@dataclass(frozen=True)
class Suspect:
    devices: tuple[str, ...]  # more than one when they feed the same homes, so meters can't tell them apart
    homes: frozenset[str]
    confirmed: bool  # two or more meters inside are silent, and one just outside answered


def find_by_checking(network: Network, homes: Iterable[str], ping: Callable[[str], bool]) -> list[Suspect]:
    """Start at each home that raised an alert and climb until a meter answers."""
    answers = {}

    def has_power(home):
        if home not in answers:
            answers[home] = ping(home)
        return answers[home]

    def any_power(device, excluded=frozenset()):
        return any(has_power(home) for home in _spread(network, device, excluded))

    found = {}
    for home in dict.fromkeys(homes):  # drops repeats, keeps order
        if has_power(home):
            continue  # a false alert, or power is already back
        device = network.device_of_home[home]
        if any(home in suspect.homes for suspect in found.values()) or any_power(device):
            continue
        confirmed = False
        group = [device]
        for parent in network.path_up(device)[1:]:
            if network.homes[parent] == network.homes[device]:
                group.append(parent)
            elif any_power(parent, network.homes[device]):
                confirmed = sum(not has_power(h) for h in _spread(network, device, frozenset())) >= 2
                break
            else:
                device, group = parent, [parent]
        found[device] = Suspect(tuple(group), network.homes[device], confirmed)
    return [s for s in found.values() if not any(s.homes < other.homes for other in found.values())]


def _spread(network: Network, device: str, excluded: frozenset[str]) -> list[str]:
    """Pick up to SAMPLE homes below a device, taking one from each branch in turn."""
    children = network.below[device]
    below = frozenset().union(*(network.homes[child] for child in children))
    branches = [sorted(network.homes[child] - excluded) for child in children]
    branches.append(sorted(network.homes[device] - below - excluded))
    picked = []
    for turn in range(SAMPLE):
        picked += [branch[turn] for branch in branches if turn < len(branch)]
        if len(picked) >= SAMPLE:
            break
    return picked[:SAMPLE]


def find_by_counting(network: Network, homes: Iterable[str], share: float) -> list[Suspect]:
    """Blame the highest device where enough of the expected alerts arrived. Used only for comparison."""
    alerted = set(homes)
    found = []
    stack = [network.root]
    while stack:
        device = stack.pop()
        below = network.homes[device]
        count = len(below & alerted)
        if not count:
            continue
        if count >= share * arrival_rate(len(below)) * len(below):
            group = [device]
            while len(network.below[group[-1]]) and (
                same := [d for d in network.below[group[-1]] if network.homes[d] == below]
            ):
                group.append(same[0])
            found.append(Suspect(tuple(group), below, False))
        else:
            stack += network.below[device]
    return found
