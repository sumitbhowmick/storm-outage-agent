"""Record one storm as a file that the map can play.

Run: uv run python -m storm.replay
"""
import argparse
import json
from pathlib import Path

from storm.finder import find_by_checking
from storm.grid import Grid, load_grid
from storm.network import Network
from storm.simulator import Storm, make_storm

ROOT = Path(__file__).parents[2]
SUBSTATION = ROOT / "data/raw/rhs2_1247"
STEP_SECONDS = 30


def record(grid: Grid, network: Network, storm: Storm) -> dict:
    """Describe the grid once, then only what changes: when homes go dark, and what the finder says."""
    homes = sorted(grid.homes)
    number = {home: i for i, home in enumerate(homes)}

    def position(name):
        node = grid.nodes[name]
        return [round(node.lon, 6), round(node.lat, 6)]

    device_end = {edge.name: edge.end for edge in grid.edges}
    device_end[network.root] = network.root

    dark_at = {}
    for fault in storm.faults:
        for home in network.homes[fault.device]:
            dark_at.setdefault(home, fault.seconds)

    last = max([alert.seconds for alert in storm.alerts] + [fault.seconds for fault in storm.faults])
    steps = []
    for second in range(STEP_SECONDS, int(last) + 2 * STEP_SECONDS, STEP_SECONDS):
        heard = [alert.home for alert in storm.alerts if alert.seconds <= second]
        suspects = find_by_checking(
            network, heard, lambda home: dark_at.get(home, second + 1) > second and home not in storm.silent_meters
        )
        steps.append({
            "second": second,
            "alerts": len(heard),
            "suspects": [
                {"at": position(device_end[s.devices[0]]), "homes": len(s.homes), "confirmed": s.confirmed} for s in suspects
            ],
        })
    return {
        "lines": [[position(edge.start), position(edge.end)] for edge in grid.edges if edge.closed],
        "homes": [position(home) for home in homes],
        "dark": [[number[home], round(second)] for home, second in sorted(dark_at.items())],
        "faults": [{"at": position(device_end[f.device]), "second": round(f.seconds)} for f in storm.faults],
        "steps": steps,
    }


def main():
    parser = argparse.ArgumentParser(description="Record one storm for the map.")
    parser.add_argument("--faults", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2)
    options = parser.parse_args()
    grid = load_grid(SUBSTATION, *sorted(SUBSTATION.glob("*--*")))
    network = Network(grid)
    replay = record(grid, network, make_storm(grid, network, options.faults, options.seed))
    target = ROOT / "web/storm.json"
    target.write_text(json.dumps(replay, separators=(",", ":")))
    print(f"Saved {target.name}: {len(replay['homes'])} homes, {len(replay['steps'])} steps, {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
