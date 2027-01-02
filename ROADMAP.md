# Storm Outage Response Agent: roadmap

An AI system that helps an electricity company respond to a storm. It turns a flood of simulated smart meter alerts and customer reports into repair plans that a person approves.

**This is a simulation.** Storms, customers, crews and procedures are made up. It is not for real grid operations, and it never controls equipment.

## How it works

1. A simulator creates a storm on a synthetic power grid, with alerts that arrive late, repeat, or never arrive.
2. Ordinary code groups the alerts into likely faults.
3. AI agents, coordinated by a LangGraph workflow, read unclear reports, search safety procedures and propose crew assignments, citing their sources.
4. A human dispatcher approves, edits or rejects each plan.
5. A live map shows the grid, faults, crews, load and delay.

## The agents

| Agent | Job |
|---|---|
| Report reader | Turns unclear customer messages into usable facts |
| Procedure finder | Searches safety and repair documents and cites its sources |
| Crew planner | Proposes which crew goes where, with critical sites first |
| Update writer | Drafts the public message after approval |

The LangGraph workflow routes each event, handles several faults in parallel, pauses for human approval, resumes after a crash, and replans when a crew drops out. Fault finding is ordinary code, because it must be fast and exact.

A single-agent version will run on the same test cases, and the comparison of quality, speed and cost will be published whichever one wins.

## Milestones

- [x] **Grid and simulator:** load one SMART-DS area and generate a storm with lost, late and false alerts
- [x] **Fault finder:** locate faults without AI, and publish the accuracy, including failures
- [x] **Live map:** play a storm on a map
- [x] **Agents:** go from first alert to an approved plan, with human approval
- [ ] **Quality checks:** automatic tests and an AI judge checked against human ratings
- [ ] **One agent or several:** the same test cases on both designs, with quality, speed and cost
- [x] **Disruptions:** pass or explain each scenario below
- [x] **Live workflow view:** see which step each fault has reached, beside the map
- [x] **Security:** attack tests, with results before and after fixes
- [x] **Whole storm:** crews report back, meters confirm each repair, and hidden faults appear
- [x] **See and tune:** every call traced, settings in one file, and two settings compared
- [x] **Load benchmark:** quality, delay and cost as the storm grows, using k6
- [x] **Public replay:** [a recorded storm](https://sumitbhowmick.github.io/storm-outage-agent/) that anyone can play in a browser
- [x] **Reference architecture:** design, decision records and risk register
- [x] **Eval history:** [every eval run](https://sumitbhowmick.github.io/storm-outage-agent/evals.html), with a warning when a score drops
- [ ] **Improvement loop:** learn from failures, with a person in control (below)

## Disruption scenarios

- Most alerts never arrive
- A second fault hides behind the first
- Alerts are late, repeated or false
- A customer report is vague, wrong or hostile
- A crew becomes unavailable
- The AI model is slow or at its limit
- A service crashes while approval is pending

## Improvement loop

The system corrects itself within one storm. [This loop](docs/improvement-loop.md) lets it learn for the next one. It is built, and the first round on the real model comes next:

1. Collect failures: rejected plans, dispatcher corrections and wrong answers in evals.
2. An AI step suggests a better prompt for one agent.
3. Evals compare the old and the new prompt, including on cases the AI step has never seen.
4. A person approves or rejects the new version, and it can be rolled back.

Only prompts can change. Safety rules, fault finding and human approval stay fixed in code. It is done when one full round is published with both scores, even if the new prompt loses, and a rollback has been tested.

## Planned tools

Python, LangGraph, MCP, Qdrant, PostgreSQL, Kafka-compatible event streaming, MapLibre, OpenTelemetry, k6, Docker, GitHub Actions. Cloud deployment code is planned with Terraform.

## Data and credits

- Grid data: [SMART-DS](https://data.openei.org/submissions/2981), CC BY 4.0
- Map data: OpenStreetMap contributors, through [OpenFreeMap](https://openfreemap.org/)
- Meter alert behaviour: informed by PG&E's public EPIC 1.14 report
- Restoration order: US Department of Energy
- Safety reference: OSHA 1910.269
