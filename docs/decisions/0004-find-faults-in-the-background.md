# 4. Find faults in the background

**Evidence:** Measured

## Decision

A request with alerts only notes them. Workers look for faults, several areas at a time, and remember each meter's answer for a minute.

## Why

Looking for faults means asking meters, and each answer takes time. The sender shouldn't have to wait for that.

## Evidence

With a made-up 20 ms for each answer, doing the work inside the request failed at 100 alerts a second. In the background the server accepted 800 a second with replies in 1 ms, and 95% of fault lists were updated within 10 seconds, or 6 with 50 areas together. See [load results](../load-and-tracing.md).

## Cost

The fault list is always slightly behind, and a remembered answer can be a minute old. Alerts are only in memory, so a crash loses them.

## Also considered

- *A message queue such as Kafka:* keeps alerts safe if the server stops. It waits until that matters more than simplicity.
- *More alerts in each request:* helps the server most, when the sender can do it.

## Learned

The version that replied fastest had the worst fault lists. Measure what the user needs, not only the reply time.

## Look again if

Alerts must survive a crash, or one process is too small.
