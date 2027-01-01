# Storm Outage Response Agent

An AI system that helps an electricity company respond to a storm, built on a synthetic power grid.

**This is a simulation.** It is not for real grid operations and never controls equipment. Early work in progress: see the [roadmap](ROADMAP.md).

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```
uv run get_data.py
uv run pytest
```

## What works today

- Loads a rural feeder with 1,010 nodes, 357 home connection points, 42 fuses and 76 switches, all with map positions.
- Works out which homes lose power when any line, fuse or switch breaks. In 142 break tests, the result matched the [OpenDSS](https://www.epri.com/pages/sa/opendss) power simulator every time. To repeat the comparison, run `uv run --with opendssdirect.py checks/compare_with_opendss.py`.
- Creates smart meter alerts that can be lost or delayed.

## Layout

- `get_data.py`: downloads one small grid area into `data/raw/`
- `src/storm/grid.py`: loads the grid and works out who loses power
- `src/storm/simulator.py`: turns an outage into smart meter alerts
- `tests/`: what each part must do
- `checks/`: comparison with OpenDSS
- `docs/storm-situations.md`: the storms the simulator must create

## Data credit

Grid data: [SMART-DS](https://data.openei.org/submissions/2981), National Renewable Energy Laboratory, CC BY 4.0. The grid is synthetic.

## Licence

Code: [MIT](LICENSE). The grid data keeps its own licence, above.
