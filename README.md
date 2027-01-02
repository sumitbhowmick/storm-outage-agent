# Storm Outage Response Agent

[![tests](https://github.com/sumitbhowmick/storm-outage-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/sumitbhowmick/storm-outage-agent/actions/workflows/tests.yml)

An AI system that helps an electricity company respond to a storm, built on a synthetic power grid.

**This is a simulation.** It is not for real grid operations and never controls equipment. Early work in progress: see the [roadmap](ROADMAP.md).

![A simulated storm on the map, with dark homes and suspected faults](docs/map.png)

**[Play a storm in your browser](https://sumitbhowmick.github.io/storm-outage-agent/)**, from the first alert until every home has power. You approve the crews. Nothing to install.

## Run it

To run the program without installing anything: [open it in GitHub Codespaces](https://codespaces.new/sumitbhowmick/storm-outage-agent), wait for the setup, and run `uv run python -m storm.agents.live --stand-in`. It uses your own free Codespaces hours.

On your computer: Needs [uv](https://docs.astral.sh/uv/).

```
uv run get_data.py
uv run pytest
uv run python -m http.server -d web
```

Then open http://localhost:8000 and press Play. It plays a whole recorded storm, and you approve the plans. To record another one, run `uv run python -m storm.agents.recording --faults 6 --seed 5`.

To run a storm through the agents, get a free [Gemini API key](https://aistudio.google.com/apikey), put `GEMINI_API_KEY=...` in a file named `.env`, and run `uv run python -m storm.agents.run`. Use `storm.agents.live` instead of `storm.agents.run` to see it in the browser at http://localhost:8000. Add `--stand-in` to either to try it without a key.

## What works today

- **Grid:** loads a rural substation with 998 home connection points, and works out who loses power when something breaks. In 142 break tests on one feeder, the result matched the [OpenDSS](https://www.epri.com/pages/sa/opendss) power simulator every time.
- **Storms:** several faults at once, with alerts that are lost, late, repeated or false.
- **Fault finder:** in storms with 3 faults, it finds 92% of the faults that can be seen and is right 95% of the time when it names one. [Results and failures](docs/fault-finder.md).
- **Map:** plays a recorded storm, and stays smooth with 50,000 points.

- **Agents:** four AI agents in a LangGraph workflow read customer reports, find safety rules with their sources, propose a crew plan and draft a public update. A person approves before anything is sent. [How it works, results and known problems](docs/agents.md).

- **Quality checks:** every change runs the full test set on GitHub. [What is checked](docs/quality-checks.md), and [all eval results over time](https://sumitbhowmick.github.io/storm-outage-agent/evals.html).
- **Disruptions:** lost alerts, hostile reports, lost crews, crashes and a model that never answers. [What survives and what doesn't](docs/disruptions.md).
- **Attack tests:** eight attacks that assume the AI model has been taken over. [Results before and after the fixes](docs/security.md).
- **Load and tracing:** what slows down first as a storm grows, measured with k6 and OpenTelemetry. [Results](docs/load-and-tracing.md).
- **Record of decisions and risks:** who approved what and what they saw, in a record that shows later changes. The [risk register](docs/risks.md) lists what is still too dangerous for real use.
- **Runs elsewhere:** in GitHub Codespaces, in a container, and as [tested but undeployed code for Azure](docs/running-elsewhere.md).
- **Whole storm:** crews report back, and a job closes only when meters or customers confirm that the power is back. All 219 failed repairs in 80 storms were noticed.
- **See and tune the agents:** every agent, tool and model call is traced with its result, time, waiting and tokens, and settings can be changed and compared without editing code. The trace also opens in Phoenix, a free viewer. [How it works](docs/observability.md).
- **Live view:** watch each step of the workflow beside the map, and approve the plan in the browser.

![The live view: the storm map, the workflow steps and the jobs](docs/live.png)

**Start here:** the [case study](docs/case-study.md) is a 3-minute read, and the [reference architecture](docs/architecture.md) shows the parts, the trade-offs and what real use would need.

**How it was built:** the [build journal](docs/journal.md) tells what was decided, tested, got wrong and learned in each phase. Each [design decision](docs/decisions/README.md) has its reason, evidence and cost.

Four agents and a single agent were [compared on a real model](docs/quality-checks.md#four-agents-or-one). A [loop that learns from failures](docs/improvement-loop.md), with a person in control, is built and waits for its first real round.

## Layout

- `src/storm/`: `grid` loads the data, `network` arranges it by protective device, `simulator` creates storms, `finder` locates faults, `replay` records a storm for the map
- `src/storm/agents/`: the workflow, the model, the tools and the crew rules
- `web/`: the map
- `tests/`: what each part must do
- `checks/`: accuracy measurement and the comparison with OpenDSS (`uv run --with opendssdirect.py checks/compare_with_opendss.py`)
- `docs/`: results, design decisions and the storm situations

## Data credit

Map data: OpenStreetMap contributors, through [OpenFreeMap](https://openfreemap.org/). Grid data: [SMART-DS](https://data.openei.org/submissions/2981), National Renewable Energy Laboratory, CC BY 4.0. The grid is synthetic. Safety rule: OSHA 1910.269, from the US [eCFR](https://www.ecfr.gov/current/title-29/section-1910.269). The storm plan in `data/procedures/company.json` is made up.

## Licence

Code: [MIT](LICENSE). The grid data keeps its own licence, above.
