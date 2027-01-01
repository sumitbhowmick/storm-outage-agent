# 10. Stop calling a failing model

**Evidence:** Measured

## Decision

After 5 failures in a row, don't call the model for 60 seconds. Every step has a simpler fallback, and the dispatcher is told when it was used.

## Why

Each call waits for its time limit and then tries again. Over a whole storm those waits add up.

## Evidence

With a service that never answers and a limit of 2 seconds, a plan took 32 seconds before and 5 after. [Tests](../../tests/test_model.py) cover the pause and the return.

## Cost

For up to a minute, simple rules do the work even if the model is back.

## Also considered

- *Shorter time limits:* would also cut off slow but good answers.

## Learned

A sensible limit on each call doesn't limit the whole job. The numbers 5 and 60 are my judgement and weren't compared with others.

## Look again if

The pause starts too often or too late in real use.
