# Storm Outage Response Agent

An AI system that helps an electricity company respond to a storm, built on a synthetic power grid.

**This is a simulation.** It is not for real grid operations and never controls equipment. Early work in progress: see the [roadmap](ROADMAP.md).

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```
uv run get_data.py
uv run pytest
```

## Layout

- `get_data.py`: downloads one small grid area into `data/raw/`
- `src/storm/grid.py`: loads the grid and works out who loses power
- `src/storm/simulator.py`: turns an outage into smart meter alerts
- `tests/`: what each part must do

## Data credit

Grid data: [SMART-DS](https://data.openei.org/submissions/2981), National Renewable Energy Laboratory, CC BY 4.0. The grid is synthetic.

## Licence

Code: [MIT](LICENSE). The grid data keeps its own licence, above.
