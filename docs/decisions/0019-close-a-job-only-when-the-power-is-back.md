# 19. Close a job only when the power is back

**Evidence:** Measured in simulation

## Decision

When a crew says a repair is done, code asks the meters behind it. If meters stay silent, it asks those customers. The job closes only if the power is back. Otherwise it opens again, and a person approves the next plan.

## Why

A crew can believe that a repair worked when it didn't. A second fault can also hide behind the first, so some homes stay dark after a good repair.

## Evidence

In 80 storms, one repair in five was made to fail while the crew reported success. All 219 failed repairs were noticed and no job closed too early. Of 41,781 dark homes, 30 were still dark after the last job, because nobody had reported them. Repeat it with `uv run checks/repairs.py`.

## Cost

About 8 approvals in a storm with 5 faults and 25 in one with 15, because each finished job can lead to a new plan. That is a lot for one person.

## Also considered

- *Believe the crew:* simpler, but all 219 failed repairs would have been closed.
- *Ask only the meters:* tried first. Two homes with power had meters that never answer, so crews were sent to the same healthy transformer again and again.

## Learned

Play a storm to its end. Every single step had passed its tests, and only a test that ran until all jobs were closed found the endless loop.

## Look again if

a dispatcher finds the approvals too many. Approving several small jobs together would help. In real life, not every customer answers, and the simulation assumes that they do.
