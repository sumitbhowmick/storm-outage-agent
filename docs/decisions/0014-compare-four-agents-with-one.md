# 14. Keep four agents, for now

**Evidence:** Measured, on five storms

## Decision

Keep the four agents for now. Compare them with one agent that has the same model, tools and checks.

## Why

Their results need a repair less often, and that matters more here than speed. But the lead is small.

## Evidence

Over 5 storms, fixed rules had to take over the plan in 1 storm with four agents, and in 3 with one. Every kind of job had a safety step, against 13 of 15. Reading was equal: 45 and 47 of 50. See [the results](../quality-checks.md#four-agents-or-one).

## Cost

Three times as many model calls, which matters with a limit on calls.

## Also considered

- *One agent:* simpler, and it may win.

## Learned

My own code treated the rival unfairly twice. First it threw away the safety steps. Then the single agent couldn't see its own earlier moves, and I nearly published "0 of 15". If your own design is winning, check the test first. A number that is the same in every run, here 6 calls, is a warning.

## Look again if

- The AI judge finds a difference in the sources. That part is still missing.
- Reading many reports in one call passes the attack tests. It would remove most of the extra cost.
