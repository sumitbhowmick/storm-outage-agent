"""Measure how often each method names the right device.

Run: uv run checks/measure_finder.py
"""
import statistics
import time
from pathlib import Path

from storm.finder import find_by_checking, find_by_counting
from storm.grid import load_grid
from storm.network import Network
from storm.simulator import make_storm

SUBSTATION = Path(__file__).parents[1] / "data/raw/rhs2_1247"
STORMS = 200
TUNING_SEEDS = range(10_000, 10_100)  # never used for the results


def visible_faults(network, storm):
    """Faults not hidden behind another open device. Nobody can see the hidden ones until the first is repaired."""
    opened = {fault.device for fault in storm.faults}
    return {device for device in opened if not opened & set(network.path_up(device)[1:])}


def score(network, storm, suspects):
    real = visible_faults(network, storm)
    right = sum(1 for suspect in suspects if real & set(suspect.devices))
    return right, len(real), len(suspects)


def confirmed_rate(network, storms, results):
    """How often a confirmed suspect is right, and the share of suspects that are confirmed."""
    checked = [(s, visible_faults(network, storm)) for storm, found in zip(storms, results) for s in found]
    confirmed = [bool(real & set(s.devices)) for s, real in checked if s.confirmed]
    return (sum(confirmed) / len(confirmed), len(confirmed) / len(checked)) if confirmed else None


def rates(scores):
    right, real, named = (sum(column) for column in zip(*scores))
    return right / real, right / named if named else 0


def main():
    grid = load_grid(SUBSTATION, *sorted(SUBSTATION.glob("*--*")))
    network = Network(grid)

    def f1(share, faults):
        storms = [make_storm(grid, network, faults, seed) for seed in TUNING_SEEDS]
        found, correct = rates([score(network, s, find_by_counting(network, [a.home for a in s.alerts], share)) for s in storms])
        return 2 * found * correct / (found + correct) if found + correct else 0

    print("| Faults | Method | Real faults found | Correct when it names one | Correct when confirmed | Checks sent | Milliseconds |")
    print("|---|---|---|---|---|---|---|")
    for faults in (1, 3, 10, 30):
        storms = [make_storm(grid, network, faults, seed) for seed in range(STORMS)]
        share = max((step / 10 for step in range(1, 11)), key=lambda value: f1(value, faults))
        for method in ("counting", "checking"):
            scores, checks, times, results = [], [], [], []
            for storm in storms:
                asked = []
                homes = [alert.home for alert in storm.alerts]
                started = time.perf_counter()
                if method == "counting":
                    suspects = find_by_counting(network, homes, share)
                else:
                    suspects = find_by_checking(network, homes, lambda home: asked.append(home) or storm.ping(home))
                times.append((time.perf_counter() - started) * 1000)
                checks.append(len(asked))
                results.append(suspects)
                scores.append(score(network, storm, suspects))
            found, correct = rates(scores)
            sure = confirmed_rate(network, storms, results)
            sure = f"{sure[0]:.0%} ({sure[1]:.0%} of them)" if sure else "not available"
            label = f"Counting alerts (threshold {share})" if method == "counting" else "Alerts, then checks"
            print(f"| {faults} | {label} | {found:.0%} | {correct:.0%} | {sure} | {statistics.mean(checks):.0f} | {statistics.mean(times):.1f} |")


if __name__ == "__main__":
    main()
