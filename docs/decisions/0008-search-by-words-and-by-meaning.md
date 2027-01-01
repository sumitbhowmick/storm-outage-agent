# 8. Search by words and by meaning

**Evidence:** Measured, small gain

## Decision

Combine keyword search with search by meaning to find safety rules.

## Why

Workers and regulations use different words for the same thing, and exact terms still matter.

## Evidence

26 questions in 591 passages. Keywords put the right rule in the top 5 for 21, meaning for 21, and both together for 22. Repeat with `checks/measure_search.py`.

## Cost

A vector database and a language model on the computer, for a gain of one question.

## Also considered

- *Keywords alone:* almost as good, and much simpler. Tests use it.

## Learned

I expected a clear win and got one question. That is too little to claim that the combination is better.

## Look again if

More questions confirm that the gain is real. If they don't, remove the search by meaning.
