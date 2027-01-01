# 12. Keep the live page on one computer

**Evidence:** Tested

## Decision

The live page answers only on the same computer and asks for news once a second. It shows texts from the model as plain text.

## Why

There is no sign-in, and anyone who reaches the page can approve a plan.

## Evidence

[Tests](../../tests/test_live.py) send requests with a foreign host name, from a plain web form, and in a broken format. All are refused and no crew is sent.

## Cost

Nobody can use it from another computer.

## Also considered

- *A constant connection to the page:* faster news, more code. One second is fast enough for a person. This was not measured.

## Learned

Using the page as a dispatcher showed what tests had missed: a crew that was held back could never return.

## Look again if

The page is hosted. Then it needs sign-in and a record of who did what.
