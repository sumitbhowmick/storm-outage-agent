# 1. Check meters instead of counting alerts

**Evidence:** Measured

## Decision

Use alerts only to know where to look. Then ask nearby meters before naming a fault.

## Why

In large outages most alerts never arrive, so a low count can mean a small outage or a huge one.

## Evidence

200 simulated storms for each size. With 3 faults, counting alone was right 35% of the time when it named a device, and checking meters was right 95% of the time. See [fault finder results](../fault-finder.md).

## Cost

About 77 meter checks for a storm with 3 faults. A real meter network has limited capacity in a storm.

## Also considered

- *An AI model:* slower, costs money for each call, and can't show that an answer is exact. The question has a definite answer that code finds in about a millisecond.
- *More checks for each decision:* going from 2 meters to 20 changed accuracy by less than one percentage point. The limit stays at 5.

## Learned

The weak point is silence. With only 10% of the usual alerts, it finds 39% of visible faults ([disruption results](../disruptions.md)).

## Look again if

Checks are slow or limited, or real outage data shows a different pattern.
