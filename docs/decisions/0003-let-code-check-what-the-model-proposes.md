# 3. Let code check what the model proposes

**Evidence:** Measured

## Decision

AI may read, search, propose and write. Ordinary code finds faults, enforces crew rules and sends crews. A person approves in between.

## Why

The model is good at unclear language and not reliable at obeying.

## Evidence

It read 27 of 30 varied reports fully right, and word rules managed 14. But when asked to hold a crew back, it wrote that the crew was held back and assigned it anyway. [Tests](../../tests/test_planning.py) now break each crew rule on purpose.

## Cost

Every rule is written twice, once in the prompt so that the first plan is usually right, and once in code.

## Also considered

- *Fixed rules only:* they make a valid plan and serve as the fallback. They can't read a message or explain a choice.
- *Trust the model's plan:* ruled out by the held-back crew.

## Learned

A checker can be wrong too. Mine once rejected the dispatcher's own wish, because it didn't know who may break which rule.

## Look again if

A model can prove that it follows rules, not only say so.
