# 23. Tune in one file, and record the settings with every run

**Evidence:** Measured with a stand-in

## Decision

Model, limits, retries, parallel steps, number of searches and passages, and prompts can be changed in `settings.toml` or the environment. Every set of values gets a short name, which changes if any value or prompt changes. `checks/compare_settings.py` runs the same storms with two sets.

## Why

Without a record of the settings, a better result can't be explained or repeated.

## Evidence

Three storms with 5 faults for each row. A stand-in as slow as the real model took its place, so this says nothing about the model's answers.

| Change | Right rule among the passages | Seconds to a plan | Prompt tokens, about |
|---|---|---|---|
| None | 21 of 26 | 6 to 7 | 17,300 |
| 2 passages for each search, not 4 | 20 of 26 | 6 | 16,200 |
| 8 passages | 22 of 26 | 6 | 18,400 |
| 4 steps at a time, not 32 | 21 of 26 | 14 | 17,300 |

None of these is a clear gain, so the values stay. [Tests](../../tests/test_settings.py) check that a misspelled or impossible setting stops the program.

## Cost

More combinations to test. A setting that works in three storms may fail in others.

## Also considered

- *A tool that stores prompts online:* helpful for a team, and needs an account or a server.
- *Tune automatically:* too early with 26 questions, because it would learn those questions by heart.

## Learned

Most prompt tokens come from reading reports, so more passages hardly cost anything. Look at where the cost is before tuning.

## Look again if

the real model has been compared in the same way.
