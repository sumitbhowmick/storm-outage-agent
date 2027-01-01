# 21. Tell the story in the code's own words, and keep other words only on request

**Evidence:** Tested

## Decision

The page shows a timeline of what each agent did and where code said no. Code writes every line. Prompts and answers are recorded only with `--words`, for made-up storms, and can only go to a tool on the same computer. This extends [record 13](0013-trace-times-and-never-words.md).

## Why

People want to see how the agents work together, and tuning needs the exact words. But customers write about their health and homes, and a model can repeat those words.

## Evidence

[Tests](../../tests/test_trace.py) check that no customer message appears in the timeline or in a normal recording, that `--words` refuses an address on another computer, and that what is really sent over the network has no words.

## Cost

The timeline says what was decided, not why the model decided it. For that, run the storm again with `--words`.

## Also considered

- *Always record everything:* easiest for tuning, and a privacy risk as soon as real customers are involved.
- *Hide names and addresses automatically:* never complete, so it gives false comfort.

## Learned

The MCP library adds its own entries to the recording, and some of them quote the text of an error. So only our own entries are sent to other tools. Check what your libraries record, not only what you record.

## Look again if

real customers are ever involved. Then the switch must go.
