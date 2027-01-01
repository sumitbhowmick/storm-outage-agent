# 11. Assume the model obeys the attacker

**Evidence:** Tested

## Decision

Customer text reaches only the report reader, which returns fixed fields. No agent has a tool that acts. Code checks plans and public updates, and limits the messages a model reads in one storm to 100.

## Why

Nobody can promise that a model always refuses an order hidden in a message.

## Evidence

Eight attacks with a model that obeys completely. 3 were stopped before the fixes and 8 after, though one of those, a dangerous safety step, is only made visible. See [attack tests](../security.md).

## Cost

Past 100 messages, simple rules read the rest, and they read fewer correctly.

## Also considered

- *A prompt that forbids it:* still used, but as a help and not as the protection.
- *Ignore reports that look false:* ignoring a real fallen wire could kill someone.

## Learned

One attack first passed as stopped by luck, because homes were sorted by name. Ask why a security test passes.

## Look again if

Attacks on a real model show a new way in, or the page gets users who sign in.
