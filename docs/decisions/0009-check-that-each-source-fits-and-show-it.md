# 9. Check that each source fits, and show it

**Evidence:** Measured, risk remains

## Decision

A second model call compares each safety step with the rule it cites. The dispatcher sees the text of the rule beside the step.

## Why

A model can cite a real rule that is about different equipment, or that says the opposite.

## Evidence

On 24 cases, simple rules caught 5 of 10 bad sources and the model 8 of 10. After clearer instructions and 4 new cases it caught 11 and 12 of 13 in two runs. Both kept every good source. See [quality checks](../quality-checks.md).

## Cost

One more call for each kind of job.

## Also considered

- *Only check that the source exists:* this was the first version, and it let a rule about current transformers through for a pole transformer.
- *Block every uncertain step:* not tried.

## Learned

A step in a dangerous order still passed in one of two runs. A better prompt lowers a risk and doesn't remove it, which is why the rule is shown.

## Look again if

People have rated the same cases, or an expert reviews the steps.
