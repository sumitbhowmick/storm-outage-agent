# 26. Let a model suggest prompts, and a person decide

**Evidence:** Tested with a scripted model. Not yet measured on a real one

## Decision

A model reads the failures of one agent and suggests a better prompt. Evals compare it with the prompt in use. A person approves, rejects or rolls back. See [the improvement loop](../improvement-loop.md).

## Why

The system corrected itself within a storm, but learned nothing for the next one. People had to find the reason for each failure and rewrite prompts by hand.

## Evidence

[Ten tests](../../tests/test_improve.py) check that the suggesting model never sees the cases that judge it, that unsafe suggestions are refused, that nobody can approve a prompt that misses a danger, and that a rollback restores the old prompt. Whether suggestions help in practice is open.

## Cost

About 141 model calls for each round, more than a quarter of the free daily limit. A person has to read each change.

## Also considered

- *Change prompts automatically when a score rises:* faster, but with 30 cases a rise can be chance, and a wrong prompt can hide a fallen wire.
- *Train a model on the failures:* needs far more cases and costs money.
- *Let it change rules and code too:* then the guard and the thing it guards could change together.

## Learned

The failures are the most dangerous input here, because attackers wrote some of them. A system that learns from its failures can be taught by an attacker. So code checks each suggestion before anything else happens.

## Look again if

several rounds have used the same unseen cases, or a suggestion passes every check and still does harm.
