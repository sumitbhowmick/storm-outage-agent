# 14. Four agents or one: still open

**Evidence:** Not decided

## Decision

Keep the four agents for now. Compare them with one agent that has the same model, tools and checks.

## Why

Each of the four has a narrow job and its own test. That is an argument, not proof that four are better.

## Evidence

In a first round of 4 storms, the single agent read 39 of 40 reports fully right with 6.5 calls for each storm. The four read 36 of 40 with 20.5. Two faults in my code distorted that round, so a second one follows. See [the results](../quality-checks.md#four-agents-or-one).

## Cost

Three times as many model calls, which matters with a limit on calls.

## Also considered

- *One agent:* simpler, and it may win.

## Learned

My own code treated the rival unfairly: it threw away the single agent's safety steps when its plan was corrected. If your own design is winning, check the test first.

## Look again if

The second round is done. The result will be published, whichever design wins.
