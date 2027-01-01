"""Compare homes_without_power with the OpenDSS power simulator.

Run: uv run --with opendssdirect.py checks/compare_with_opendss.py
"""
import random
import re
import tempfile
from pathlib import Path

import opendssdirect as dss

from storm.grid import homes_without_power, load_grid

FEEDER = Path(__file__).parents[1] / "data/raw/rhs2_1247/rhs2_1247--rdt1262"
MASTER = """Clear
New Circuit.feeder bus1={source} pu=1.03 basekV=12.47 R1=1e-05 X1=1e-05 R0=1e-05 X0=1e-05
Redirect LineCodes.dss
Redirect Lines.dss
Redirect Transformers.dss
Redirect Loads.dss
Set Voltagebases=[0.12, 0.208, 0.48, 7.2, 12.47]
Calcvoltagebases
Solve
"""


def start_opendss(grid, folder):
    for name in ("LineCodes.dss", "Lines.dss", "Transformers.dss", "Loads.dss"):
        text = (FEEDER / name).read_text()
        (folder / name).write_text(re.sub(r" yearly=\S+", "", text))  # one moment, not a whole year
    (folder / "Master.dss").write_text(MASTER.format(source=grid.source))
    dss.Text.Command(f'Redirect "{folder / "Master.dss"}"')
    assert dss.Solution.Converged()


def homes_without_voltage(grid):
    dark = set()
    for home in grid.homes:
        dss.Circuit.SetActiveBus(home)
        if max(dss.Bus.puVmagAngle()[::2]) < 0.5:
            dark.add(home)
    return dark


def main():
    grid = load_grid(FEEDER)
    lines = [edge.name for edge in grid.edges if edge.kind != "transformer"]
    fuses = [edge.name for edge in grid.edges if edge.kind == "fuse"]
    rng = random.Random(1)
    cases = [{name} for name in fuses + rng.sample(lines, 60)]
    cases += [set(rng.sample(lines, 5)) for _ in range(40)]

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        start_dir = Path.cwd()
        start_opendss(grid, Path(folder))
        different = 0
        for broken in cases:
            for name in broken:
                dss.Text.Command(f"open line.{name} 1")
            dss.Solution.Solve()
            different += homes_without_voltage(grid) != homes_without_power(grid, broken)
            for name in broken:
                dss.Text.Command(f"close line.{name} 1")
        dss.Basic.DataPath(str(start_dir))
    print(f"{len(cases)} cases, {different} different")
    return different


if __name__ == "__main__":
    raise SystemExit(main())
