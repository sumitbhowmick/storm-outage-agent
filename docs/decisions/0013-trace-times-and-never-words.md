# 13. Trace times, and never words

**Evidence:** Tested

## Decision

Record every step, tool call and model call with OpenTelemetry. Keep names, times and counts only. [Record 21](0021-tell-the-story-in-the-codes-own-words.md) later added a switch for made-up storms.

## Why

Customers write about their health and their homes. A trace is copied and shared more easily than a database.

## Evidence

A [test](../../tests/test_trace.py) puts an address in an error and checks that the trace doesn't contain it. The first recording showed that reading reports makes 66 of 73 model calls in a large storm.

## Cost

A trace can't explain why a model gave a wrong answer.

## Also considered

- *Record prompts and answers:* helpful for finding faults, and a privacy risk.

## Learned

Waiting for a person first showed up as a failure, because the workflow signals it with an error. Read the first trace critically.

## Look again if

Faults in the model's answers can't be found without the text. Then record made-up storms only.
