# 15. Keep a sealed record of decisions

**Evidence:** Tested

## Decision

Every decision of the dispatcher is saved with the plan and the safety steps they saw. Each entry carries a seal made from its content and the seal before it. Sending a crew and writing its entry happen together or not at all.

## Why

After an accident people ask who approved what, and what they knew at that moment. A list that anyone can edit afterwards can't answer that.

## Evidence

[Tests](../../tests/test_audit.py) change one entry, remove the first and remove a middle one. All are noticed. If the entry can't be written, the crew isn't sent.

## Cost

Removing the newest entries leaves no gap, and someone who can rewrite the whole file can make new seals. Both are noticed only if the last seal was also kept somewhere else. There is no sign-in, so every entry says "dispatcher" and not a name.

## Also considered

- *An ordinary log file:* simpler, and changes leave no trace.
- *A database that forbids changes, or a service run by someone else:* stronger, and the right choice for real use.

## Learned

The live page kept its records in a temporary folder and deleted them when it stopped. Nobody noticed until a record was needed.

## Look again if

more than one person can approve, or the page is used for anything real.
