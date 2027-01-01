# 7. Use a small, fast model, and a stand-in for tests

**Evidence:** Partly measured

## Decision

Use Gemini 3.5 Flash-Lite behind a small interface. Tests use a stand-in that follows simple rules.

## Why

One storm needs dozens of calls, so speed matters. Tests must be free and give the same result each time.

## Evidence

The median of 90 calls was 1.1 seconds. In the later comparison of designs, 108 calls took 2.4 seconds on average, so the speed varies. In one call each, a larger model took 144 seconds and this one 1.1. That single call is weak evidence. The stand-in is also the baseline: it read 14 of 30 reports fully right, and the model 27.

## Cost

The free tier allows few calls. At 12 calls a minute, a storm with 10 faults needs at least 6 minutes.

## Also considered

- *A larger model:* may be more accurate. Not compared yet.
- *A model on this computer:* no limits and more private. Not tried yet.

## Learned

All tests passed with the stand-in while every safety step was being lost with the real model. A stand-in proves the workflow, not the model.

## Look again if

Quality is too low, or the limit on calls blocks real use.
