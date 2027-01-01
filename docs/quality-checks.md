# Quality checks

## On every change

GitHub runs all tests on each push. They use a stand-in that follows simple rules instead of an AI model, so they are free and give the same result each time. They fail if search, report reading, the source check or any crew rule gets worse.

To see whether the tests notice real damage, I broke the code in eight ways. They caught six. One miss was a real gap: nothing tested that a crew's skill matches its job, so [tests for every crew rule](../tests/test_planning.py) were added. The other change made no difference to the result, because a later step does the same check.

## The test cases

| Cases | Number | What they check |
|---|---|---|
| [Customer reports](../tests/cases/reports.json) | 30 | Reading slang, Spanish, danger, medical needs and attempts to give orders |
| [Procedure questions](../tests/cases/procedure_questions.json) | 26 | Finding the right rule |
| [Sources](../tests/cases/sources.json) | 24 | Noticing when a real rule doesn't support the step or is about other equipment |
| [Dispatcher changes](../tests/cases/changes.json) | 10 | Understanding which crews must not be used |
| Simulated storms | 10 | Every plan follows every rule |

The same author wrote the cases and the expected answers. People still need to rate the sources independently: `uv run checks/rate_sources.py`.

## Does the source fit?

A model can cite a real rule that is about the wrong equipment. A separate check now reads each step beside its source and drops the ones that don't fit. Simple rules keep all 14 good sources but catch only 5 of the 10 bad ones. They notice other equipment, but not a source that says the opposite of the step. The real model's result will be added here.

## Four agents or one?

[One agent](../src/storm/agents/single.py) can do the whole job in one conversation, with the same tools and the same rules in code. `checks/compare_designs.py` runs both on the same storms. It measures reading, planning, sources, model calls, tokens and time. A different model judges the sources, so that no agent marks its own work.

Only the stand-in has run so far. That proves the comparison works and says nothing about which design is better. Results from the real model come next.
