# 25. Keep every eval run in one public file

**Evidence:** Tested

## Decision

One command runs all evals and adds a line to [evals.jsonl](../../web/evals.jsonl): date, version, model that answered, settings, prompts, scores, wrong cases, time and tokens. A [public page](https://sumitbhowmick.github.io/storm-outage-agent/evals.html) shows each score over time. Real-model and simple-rule runs are never mixed. GitHub runs the free evals on every change and fails if a score is lower than in the last saved run.

## Why

The evals existed, but each result was a single table that the next one replaced. Nobody could see whether a change had made something worse.

## Evidence

The free evals were run again on ten earlier versions. All scores stayed the same while the test cases stayed the same. [Tests](../../tests/test_evals.py) check that a lower score gives a warning with the newly wrong case, that runs on different cases are not compared, and that a run which hits the daily limit saves no half-finished score.

## Cost

A score may only go down if someone saves the lower result on purpose. Real runs are started by hand, because of the daily limit. Yesterday's real runs came from saved logs, so their settings and the exact model are not known, and the page says so.

## Also considered

- *Phoenix experiments:* good for reading single answers, but they stay on one computer, and employers can't open them.
- *A paid eval service:* needs an account, and sends the data away.
- *Only tests with fixed limits:* they pass until a score falls below the limit, so a slow decline stays hidden.

## Learned

Changing the test cases breaks the comparison. Yesterday "bad sources caught" went from 5 of 10 to 5 of 13 only because three harder cases were added. So each score carries a fingerprint of its cases.

## Look again if

the sets grow so large that one run no longer fits in the free limit, or chance decides whether a real score goes up or down.
