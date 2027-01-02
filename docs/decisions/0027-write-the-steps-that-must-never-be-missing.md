# 27. Write the steps that must never be missing by hand

**Evidence:** Tested. Not reviewed by a safety expert

## Decision

Every line repair and transformer replacement starts with three fixed steps: open every switch that could feed the line, test that there is no voltage, and fit grounds. Each one names its OSHA rule. The model's steps follow. The page marks the fixed ones.

## Why

In a storm recorded with the real model, the three steps for a line repair all had fitting sources, but none was about grounding. The source check judges what was written. It can't notice what is missing.

## Evidence

- A [test](../../tests/test_workflow.py) gives a model that forgets grounding, and one that writes nothing. All three steps are shown in both cases, in the right order.
- The storm was recorded twice more. Each time, the model left out at least one of the three steps for both kinds of job. In the last one, a failed call had left it only 4 passages for the line repair.
- The comparison of designs still scores only what the model wrote, so these steps can't improve its result.

## Cost

Someone has to write and review these steps for each kind of job. The crew reads three more lines, even when it works on a live line with other rules.

## Also considered

- *Ask the model to check for missing steps:* it would need to know what is missing, which is where it failed.
- *A better prompt only:* it may help, but it can't promise anything.

## Learned

My first version put testing and grounding first, and the model's step about opening switches came after them. Each step was right, and the order was wrong. I saw it only by reading the recording. All tests had passed.

## Look again if

an expert reviews the steps, or a new kind of job is added.
