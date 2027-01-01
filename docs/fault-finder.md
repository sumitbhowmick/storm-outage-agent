# How well the fault finder works

The fault finder is ordinary code. It starts at each home that raised an alert and asks nearby meters whether they have power. It climbs towards the substation until a meter answers. The last device below that meter is the suspect.

## Results

200 simulated storms for each row, on a substation with 998 home connection points and 741 protective devices. Counting alerts is the comparison method, with its threshold tuned on 100 separate storms.

| Faults | Method | Real faults found | Correct when it names one | Correct when confirmed | Checks sent | Milliseconds |
|---|---|---|---|---|---|---|
| 1 | Counting alerts (threshold 0.7) | 72% | 17% | not available | 0 | 0.2 |
| 1 | Alerts, then checks | 93% | 93% | 100% (72% of them) | 34 | 0.4 |
| 3 | Counting alerts (threshold 0.8) | 71% | 35% | not available | 0 | 0.2 |
| 3 | Alerts, then checks | 92% | 95% | 99% (71% of them) | 77 | 1.1 |
| 10 | Counting alerts (threshold 0.9) | 40% | 39% | not available | 0 | 0.2 |
| 10 | Alerts, then checks | 86% | 93% | 100% (66% of them) | 182 | 2.1 |
| 30 | Counting alerts (threshold 0.1) | 0% | 2% | not available | 0 | 0.1 |
| 30 | Alerts, then checks | 59% | 75% | 100% (55% of them) | 297 | 2.1 |

"Real faults found" leaves out faults hidden behind another open device, because no meter can reveal those until the first repair.

## When it fails

- **No alert arrives.** An outage of one or two homes may send nothing. This caused most of the misses in storms with 3 faults. A customer report is the way to catch these, which is the job of the report reader agent.
- **Both feeders are down.** With no meter left to answer, one fault at the substation and two separate feeder faults look the same. This is why the result falls so far with 30 faults. Real utilities often monitor these larger devices directly.
- **One home, one silent meter.** A false alert from a meter that can't answer looks like a small outage. The finder names it but doesn't mark it as confirmed.

Confirmed suspects are right almost every time, so a crew can be sent on those. The others need a second source first.

## Limits

- The alert rates follow the range PG&E measured. Their shape between the two ends, and all other rates in `simulator.py`, are assumptions.
- Checks are instant and every device is where the map says. Neither is true in a real storm.
- A break is assumed to open the nearest device above it and to affect every wire.

Repeat the measurement with `uv run checks/measure_finder.py`.
