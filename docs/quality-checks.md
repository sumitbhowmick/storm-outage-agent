# Quality checks

## On every change

GitHub runs all tests on each push. They use a stand-in that follows simple rules instead of an AI model, so they are free and give the same result each time. They fail if search, report reading, the source check or any crew rule gets worse.

To see whether the tests notice real damage, I broke the code in eight ways. They caught six. One miss was a real gap: nothing tested that a crew's skill matches its job, so [tests for every crew rule](../tests/test_planning.py) were added. The other change made no difference to the result, because a later step does the same check.

## The test cases

| Cases | Number | What they check |
|---|---|---|
| [Customer reports](../tests/cases/reports.json) | 30 | Reading slang, Spanish, danger, medical needs and attempts to give orders |
| [Procedure questions](../tests/cases/procedure_questions.json) | 26 | Finding the right rule |
| [Sources](../tests/cases/sources.json) | 28 | Noticing when a real rule doesn't support the step or is about other equipment |
| [Dispatcher changes](../tests/cases/changes.json) | 10 | Understanding which crews must not be used |
| Simulated storms | 10 | Every plan follows every rule |

The same author wrote the cases and the expected answers. People still need to rate the sources independently: `uv run checks/rate_sources.py`.

## Does the source fit?

A model can cite a real rule that is about the wrong equipment. A separate check now reads each step beside its source and drops the ones that don't fit. First results, on 24 cases:

| Checker | Good sources kept | Bad sources caught |
|---|---|---|
| Simple rules | 14 of 14 | 5 of 10 |
| Gemini 3.5 Flash-Lite | 14 of 14 | 8 of 10 |

One miss was dangerous. The step said to remove the ground end first, and the rule says the opposite. I told the checker to compare the order of actions and added four new cases about order. With 28 cases it then kept all 15 good sources in two runs, and caught 11 and 12 of the 13 bad ones. **The dangerous step still passed in one of the two runs.** So this check lowers the risk and does not remove it. A person who knows the work must still read the steps.

## Reading reports and dispatcher changes

| Reader | Reports fully right | Dispatcher changes right |
|---|---|---|
| Simple rules | 14 of 30 | 5 of 10 |
| Gemini 3.5 Flash-Lite | 27 of 30 | 9 of 10 |

All three misread reports were harmless messages marked as giving orders, so a person reads them. The one wrong change was a real fault in my code. The model answered "Crew 2", the code looked for "crew-2", and the crew would have been used. Names are now matched however they are written.

## Four agents or one?

[One agent](../src/storm/agents/single.py) can do the whole job in one conversation, with the same tools and the same rules in code. `checks/compare_designs.py` runs both on the same storms. It measures reading, planning, sources, model calls, tokens and time. A different model judges the sources, so that no agent marks its own work.

Only the stand-in has run so far. That proves the comparison works and says nothing about which design is better. Results from the real model come next.
