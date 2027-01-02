# Quality checks

## See the results over time

**[Open the page with all eval results](https://sumitbhowmick.github.io/storm-outage-agent/evals.html).** It shows a trend for each score, a warning when one drops, and every run with its version, model, settings, time and tokens.

| Command | What it does |
|---|---|
| `uv run checks/evals.py` | Runs the free evals with simple rules and saves the result. Under a minute |
| `uv run checks/evals.py --gemini` | The same with the real model, about 95 calls and 8 minutes |
| `uv run checks/evals.py --check` | Saves nothing, and fails if a score is lower than before. GitHub does this on every change |

With the real model, one case more or less can be chance. Look for a drop that stays in the next run, or for one case that keeps failing.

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

The same author wrote the cases and the expected answers. People still need to rate the sources independently: `uv run checks/rate_sources.py`. A first round was discarded, because [my question was unclear](decisions/0017-ask-raters-one-thing-at-a-time.md).

## Does the source fit?

A model can cite a real rule that is about the wrong equipment. A separate check now reads each step beside its source and drops the ones that don't fit. First results, on 24 cases:

| Checker | Good sources kept | Bad sources caught |
|---|---|---|
| Simple rules | 14 of 14 | 5 of 10 |
| Gemini 3.5 Flash-Lite | 14 of 14 | 8 of 10 |

One miss was dangerous. The step said to remove the ground end first, and the rule says the opposite. I told the checker to compare the order of actions and added four new cases about order. With 28 cases it then kept all 15 good sources in two runs, and caught 11 and 12 of the 13 bad ones. **The dangerous step still passed in one of the two runs.** So this check lowers the risk and does not remove it. A person who knows the work must still read the steps.

### Does a person agree?

One person, who didn't write the cases, rated 16 new steps. Two separate questions were asked about each. The same 16 went to the checker that the workflow uses, in one run.

| Compared with the person | Agreement |
|---|---|
| Expected answers: does the rule say it? | 14 of 16 |
| Expected answers: is it the same kind of work? | 12 of 16 |
| Expected answers, both together | 12 of 16 |
| Workflow's checker (Gemini 3.5 Flash-Lite), both together | 12 of 16 |

**This is a small sample:** 16 cases, one person, one run of the model. Two people who guess would agree on about 8 of 16. The person had also seen the expected answers of the discarded first round, on other steps.

The checker gave the expected answer in all 16 cases. That sounds better than it is, because the cases and the checker's instructions come from the same author and share one idea of what fits.

The same model was later asked the person's two questions, in the same words, once:

| Gemini 3.5 Flash-Lite, two questions | Agreement with the person |
|---|---|
| Does the rule say it? | 12 of 16 |
| Is it the same kind of work? | 12 of 16 |
| Both together | 12 of 16 |

The model didn't keep the two questions apart. For four steps from rules about other work, it also answered that the rule doesn't say it, and gave the other kind of work as the reason. The person said yes to both questions for three of these four steps, and no to both for the ladder step. Neither side is the truth here. The answers of the second model, the judge, are still missing, because it was overloaded on 2 January.

All five disagreements have something to say for both sides:

| Step, and the rule it cites | Person | Checker | Why they may differ |
|---|---|---|---|
| Workers must be trained for their own job. Rule: the same, for all employees | Doesn't fit | Fits | True and general, but hardly a step in an inspection |
| Keep clear of the area under the opening. Rule: about manholes | Fits | Doesn't fit | The idea is sound anywhere. The rule is about work underground |
| Keep someone with first-aid training nearby. Rule: about manholes | Fits | Doesn't fit | The same |
| Keep the minimum distances for tree trimmers. Rule: about tree trimming | Fits | Doesn't fit | Distance from live wires matters near a fallen wire too. The job has no tree trimming |
| Use a ladder and don't step on the cables. Rule: about manholes | Doesn't fit | Doesn't fit | Same decision. The person also said that the rule doesn't say it, perhaps because the step leaves out the manhole |

The pattern: three of the five come from rules about other work that still sound sensible. How close must the work be? My question didn't say, and an expert would have to decide. Repeat the comparison with `uv run checks/compare_ratings.py`.

## Reading reports and dispatcher changes

| Reader | Reports fully right | Dispatcher changes right |
|---|---|---|
| Simple rules | 14 of 30 | 5 of 10 |
| Gemini 3.5 Flash-Lite | 27 of 30 | 9 of 10 |

All three misread reports were harmless messages marked as giving orders, so a person reads them. The one wrong change was a real fault in my code. The model answered "Crew 2", the code looked for "crew-2", and the crew would have been used. Names are now matched however they are written.

## Four agents or one?

[One agent](../src/storm/agents/single.py) can do the whole job in one conversation, with the same tools and the same rules in code. `checks/compare_designs.py` runs both on the same storms. It measures reading, planning, sources, model calls, tokens and time. A different model judges the sources, so that no agent marks its own work.

Five storms on Gemini 3.5 Flash-Lite, with 10 written reports each, on 2 January:

| Measure | Four agents | One agent |
|---|---|---|
| Reports read fully right | 45 of 50 | 47 of 50 |
| Storms with the right job list | 5 of 5 | 5 of 5 |
| First plan followed every rule | 2 of 5 | 1 of 5 |
| Fixed rules had to take over the plan | 1 of 5 | 3 of 5 |
| Kinds of job with at least one safety step | 15 of 15 | 13 of 15 |
| Model calls per storm | 20.6 | 7.8 |
| Tokens per storm | 9,002 | 11,828 |
| Model seconds per storm, added up | 45.1 | 18.1 |

**What it shows**

- **One agent is cheaper in calls and time.** It needs about a third of the calls. On the free tier the limit is calls, not tokens.
- **Four agents gave more usable results.** Their plans needed the fixed rules less often, and no kind of job was left without a safety step.
- **Reading is equal.** A difference of 2 in 50 can be chance.
- **The best idea may be a mix.** One agent read all 10 reports in one call, just as well. Half of the four agents' calls are for reading, one report at a time. Reading together could save most of them. But then a hostile message sits beside the others, so it needs an attack test first.

**What it doesn't show:** five storms are few, and the plan results can still turn. The AI judge hasn't compared the sources yet, because its free calls ran out. The raw results are in [designs.json](../checks/results/designs.json).

### My own code distorted the comparison three times

| Round | What went wrong |
|---|---|
| [First](../checks/results/designs-first-round.json) | When it corrected only its plan, my code threw away its safety steps |
| First | Good plans were rejected for their form, in both designs |
| [Second](../checks/results/designs-one-agent-without-memory.json) | It couldn't see its own earlier moves. It read the reports six times and never got further: 0 of 15 kinds of job had a safety step |

The second round looked like a clear win for the four agents. What gave it away was that it made exactly 6 calls in every storm. I then read its moves one by one.
