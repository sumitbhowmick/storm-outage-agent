# Storm Outage Response Agent

An AI system that helps an electricity company respond to a storm, built on a synthetic power grid.

**This is a simulation.** It is not for real grid operations and never controls equipment. Early work in progress: see the [roadmap](ROADMAP.md).

![A simulated storm on the map, with dark homes and suspected faults](docs/map.png)

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```
uv run get_data.py
uv run pytest
uv run python -m http.server -d web
```

Then open http://localhost:8000 and press Play. To record a different storm, run `uv run python -m storm.replay --faults 6 --seed 5`.

## What works today

- **Grid:** loads a rural substation with 998 home connection points, and works out who loses power when something breaks. In 142 break tests on one feeder, the result matched the [OpenDSS](https://www.epri.com/pages/sa/opendss) power simulator every time.
- **Storms:** several faults at once, with alerts that are lost, late, repeated or false.
- **Fault finder:** in storms with 3 faults, it finds 92% of the faults that can be seen and is right 95% of the time when it names one. [Results and failures](docs/fault-finder.md).
- **Map:** plays a recorded storm, and stays smooth with 50,000 points.

The AI agents come next.

## Layout

- `src/storm/`: `grid` loads the data, `network` arranges it by protective device, `simulator` creates storms, `finder` locates faults, `replay` records a storm for the map
- `web/`: the map
- `tests/`: what each part must do
- `checks/`: accuracy measurement and the comparison with OpenDSS (`uv run --with opendssdirect.py checks/compare_with_opendss.py`)
- `docs/`: results, design decisions and the storm situations

## Data credit

Map data: OpenStreetMap contributors, through [OpenFreeMap](https://openfreemap.org/). Grid data: [SMART-DS](https://data.openei.org/submissions/2981), National Renewable Energy Laboratory, CC BY 4.0. The grid is synthetic.

## Licence

Code: [MIT](LICENSE). The grid data keeps its own licence, above.
