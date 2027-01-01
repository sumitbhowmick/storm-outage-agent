# 20. Let line crews inspect when no patrol is free

**Evidence:** Measured

## Decision

An inspection goes to a patrol first, and to a line crew if no patrol is free. Repairs still need the exact skill.

## Why

Fallen wires come first and keep both patrols busy. An outage of the whole area often starts as an inspection, because its cause isn't confirmed. So the largest outage waited while line crews stood idle.

## Evidence

The share of dark homes with a crew on the way, over 40 storms of each size. Every plan followed every rule before and after.

| Faults | Before | After |
|---|---|---|
| 2 | 65% | 100% |
| 5 | 76% | 99% |
| 10 | 43% | 97% |
| 20 | 27% | 96% |
| 40 | 9% | 98% |

Repeat it with `uv run checks/storm_growth.py`.

## Cost

A line crew on an inspection can't repair something else meanwhile.

## Also considered

- *More patrols:* hides the problem instead of solving it.
- *Put large outages before fallen wires:* a wire on the ground can kill.

## Learned

"Every plan follows the rules" was true and useless here, because the rules themselves were wrong. Measure what people need, which is homes with help on the way.

## Look again if

an expert says that line crews may not inspect alone.
