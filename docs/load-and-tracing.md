# What slows down first

Two parts can slow down in a storm: taking in alerts, and the agents' work. Both were measured, with no real AI model.

**In short:** asking meters was the slowest part of the intake, and asking them together made fault lists update ten times faster. For the agents it is the number of model calls allowed per minute, not the code.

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
- **Then the meters of one area were asked together.** The fault finder asks every home with an alert anyway, so this adds no checks. Measured again on the same evening at 800 alerts a second, 95% of fault lists updated within **0.8 seconds instead of 7.5**. The price: 95% of replies took 85 ms instead of 2, and 67 of about 8,000 requests failed or were not sent. [Results and the prediction made before](../load/results/meters-together.md).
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

## Quality, delay and cost together

Averages of 40 storms for each size, with simple rules in place of the AI model. So the quality is that of the code, and the delay and cost are calculated for the real model.

| Faults | Visible faults found | Dark homes with a crew on the way | Model calls | Wait at 12 calls a minute | Cost at most |
|---|---|---|---|---|---|
| 2 | 93% | 100% | 17 | 1 min | $0.02 |
| 5 | 90% | 99% | 32 | 3 min | $0.03 |
| 10 | 81% | 97% | 54 | 4 min | $0.06 |
| 20 | 72% | 96% | 71 | 6 min | $0.08 |
| 40 | 49% | 98% | 79 | 7 min | $0.09 |

- **Quality falls first.** In large storms fewer alerts arrive, so small faults stay unseen until someone reports them or a repair reveals them.
- **Cost is small.** It takes 430 tokens for each call, measured in four storms with the real model, all at the price of output. That was $2.50 for a million tokens in January 2027 according to price lists of other companies. This project uses the free tier.
- **Calls stop growing at about 100 messages,** the most that the model reads in one storm. Simple rules read the rest.

Repeat it with `uv run checks/storm_growth.py`.

## Tracing

See [how to see and tune the agents](observability.md).
