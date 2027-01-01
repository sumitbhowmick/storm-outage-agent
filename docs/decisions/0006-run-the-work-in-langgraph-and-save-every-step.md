# 6. Run the work in LangGraph and save every step

**Evidence:** Tested

## Decision

Use LangGraph for the workflow, with its state saved in SQLite. Keep a separate record of sent crews that refuses a repeated order.

## Why

The work needs parallel steps, a loop back to the planner, a wait for a person that can last days, and a restart after a crash.

## Evidence

[Tests](../../tests/test_workflow.py) kill the program while it waits, and again just after it sends the crews but before the workflow saves that. In both cases it continues and no crew is sent twice. In 31 of 31 cases a lost crew led to a valid new plan.

## Cost

Another library to learn. SQLite suits one computer, not several.

## Also considered

- *Plain Python:* fine for the steps, but saving and resuming would have to be written and tested by hand. I did not build it to compare.

## Learned

Saved steps alone don't prevent a repeated order. The crash can come between the action and the save, so the action itself must be safe to repeat.

## Look again if

Several servers must share the work. Then PostgreSQL replaces SQLite.
