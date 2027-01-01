# What slows down first

Two parts can slow down in a storm: taking in alerts, and the agents' work. Both were measured, with no real AI model.

**In short:** asking meters is the slowest part of the intake. For the agents it is the number of model calls allowed per minute, not the code.

## Taking in alerts

`storm.intake` receives alerts over HTTP and keeps a list of suspected faults for each area. k6 sends the alerts of 50 storms at a fixed speed, whether or not the server keeps up. An area has 998 homes, so 50 areas stand for about 50,000.

**When meters answer at once**, one process took 800 alerts a second with 95% of replies within 11 ms. At 1,600 a second it still answered within 32 ms, and the fault lists were right in all 50 areas. At 3,200 it no longer kept up. With 50 alerts in each request and 500 areas, it handled about 20,000 alerts a second.

**Real meters take time to answer.** With 20 ms for each answer, which is a made-up and friendly number, the picture changes:

| Way of working | Alerts a second | 95% of replies within | 95% of fault lists updated within |
|---|---|---|---|
| Look for faults inside each request | 100 | 10 s, and many fail | Falls behind |
| In the background, one area at a time | 800 | 1 ms | 35 s, and 40 of 50 areas not updated after 30 more seconds |
| In the background, 16 areas together, answers remembered for a minute | 800 | 1 ms | 10 s |
| The same, 50 areas together | 800 | 1 ms | 6 s |

- **Fast replies can hide a problem.** The second row answers in 1 ms while its fault lists are badly out of date. So the age of the fault list is the number to watch.
- **The next step is to ask several meters of one area at once.** Within an area they are still asked one after another.
- **Remembering answers has a price.** For up to a minute, the system may miss that a home's power changed.

All results are in [load/results/laptop.md](../load/results/laptop.md). Repeat them with `uv run load/run.py`. It needs [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/), takes about 7 minutes and keeps the computer busy.

## The agents' work

A stand-in that waits 1.1 seconds for each answer took the model's place. That is the usual time measured with Gemini 3.5 Flash-Lite.

| Faults | Written reports | Model calls | Time to a plan, no limit | Shortest time at 12 calls a minute |
|---|---|---|---|---|
| 2 | 1 | 11 | 6 s | 55 s |
| 5 | 28 | 38 | 7 s | 3 min 10 s |
| 10 | 66 | 73 | 10 s | 6 min 5 s |

Reading reports makes 66 of the 73 calls in the largest storm. Reading several reports in one call would save most of that time. It could also make reading less accurate, or let one hostile message affect how others are read, so it has to be measured first.

The ordinary code is not the problem: finding the faults took about a millisecond.

## Tracing

Every step, tool call and model call is recorded with [OpenTelemetry](https://opentelemetry.io/). Only names, times and counts are kept, never the words of a customer or a model.

```
uv run python -m storm.agents.run --stand-in --trace
uv run python -m storm.trace
```
