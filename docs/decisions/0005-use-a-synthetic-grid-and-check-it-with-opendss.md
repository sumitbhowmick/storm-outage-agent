# 5. Use a synthetic grid and check it with OpenDSS

**Evidence:** Measured

## Decision

Use one rural substation from SMART-DS, with made-up storms. Work out who loses power with simple code, and compare it with the OpenDSS simulator.

## Why

Real outage data is private. SMART-DS is realistic, public and free to share with credit. Simple code is fast enough to run thousands of storms.

## Evidence

142 break tests on one feeder gave the same homes as OpenDSS every time. Repeat with `checks/compare_with_opendss.py`.

## Cost

Results on a synthetic grid don't prove anything about a real one. The comparison covers one of the two feeders.

## Also considered

- *OpenDSS for everything:* the trusted tool, but it computes voltages that this project doesn't use.
- *A small invented grid:* easier, and too simple to be convincing.

## Learned

The second feeder first seemed to have 112 of 641 homes cut off. One transformer was written in a different style, and the loader skipped it in silence. It now stops on anything it can't read.

## Look again if

Real outage data becomes available.
