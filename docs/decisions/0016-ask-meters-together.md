# 16. Ask meters together

**Evidence:** Measured

## Decision

Ask all homes of an area that raised an alert at the same time, up to 200 meters at once over all areas. The rest of the fault search stays as it was.

## Why

The fault finder asks each of those homes anyway, one after another. Asking them together saves the waiting without adding checks.

## Evidence

At 800 alerts a second and 20 ms for each answer, 95% of fault lists updated within 0.77 seconds, against 7.54 in the same test just before. A [test](../../tests/test_intake.py) confirms that it asks the same number of meters and finds the same faults. The [results](../../load/results/meters-together.md) include a prediction of 1.5 seconds, written before the run.

## Cost

More work at the same moment: 95% of replies took 85 ms instead of 2, and 67 of about 8,000 requests were not sent or failed. A real meter network may not allow 200 questions at once.

## Also considered

- *More areas at once:* 50 instead of 16 gave 7.09 seconds, almost no gain.
- *Ask all sampled meters together too:* saves more waiting, but asks meters that the search would have skipped.

## Learned

An hour apart, the same setting gave 10.24 and then 7.54 seconds. So measure before and after in one session, and don't compare with an old number.

## Look again if

the real limit of a meter network is known.
