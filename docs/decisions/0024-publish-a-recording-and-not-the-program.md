# 24. Publish a recording, and not the running program

**Evidence:** Tested

## Decision

The public page plays a recorded storm from the first alert until every job is closed. The visitor approves the first two plans, and the second one follows a repair that failed. It is two data files and one page, so GitHub can host it for free.

## Why

A running program would need a server, a sign-in and a model key, and strangers could use up the free calls.

## Evidence

Played in Chrome at desktop and phone size: 376 dark homes at the start and none at the end, with no errors. The [public page](https://sumitbhowmick.github.io/storm-outage-agent/) was then played from start to end at its own address. A [test](../../tests/test_recording.py) checks that no crew is sent before the first approval and that the published recording is complete.

## Cost

A visitor can't ask for a change or lose a crew. For that, they run it themselves. The current recording uses simple rules instead of an AI model, and says so.

## Also considered

- *A video:* nobody can click in it or read the details.
- *A hosted program:* see above.

## Learned

The page already drew everything from one description of the state. So a recording is only a list of those descriptions, and needed little new code.

## Look again if

people ask to try their own storms without installing anything.
