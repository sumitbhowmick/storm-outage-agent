# Build journal

What was decided, tested, got wrong and learned in each phase. Nothing is tidied up afterwards: the mistakes are the useful part. The reasons and evidence for each choice are in the [decision records](decisions/README.md).

All phases so far were built on 1 January 2027, so "over time" means the order of the work, not months of use.

## Lessons that came back in more than one phase

1. **A passing test may pass for the wrong reason.** Open switches (phase 1), a lucky sort order (phase 7) and a load test with instant meters (phase 8) all looked fine. Breaking the code on purpose is the quickest way to find out.
2. **Suspect the measurement before the code.** A hidden browser window looked like a slow map (phase 3). An unfair rule looked like a weak rival (phase 5).
3. **What a model says about its work is not evidence.** It said that it had held a crew back, and had not (phase 4).
4. **Most faults sit where two parts meet.** Square brackets around a citation (phase 4), "Crew 2" instead of "crew-2", and "waiting" in the field for a crew (phase 5). In each case the model's meaning was right, and my code didn't accept the form.
5. **Use the thing yourself.** All tests passed, and a held-back crew could still never return (phase 6).
6. **Silence is dangerous.** A skipped line in the grid file (phase 1), an ignored request (phase 4) and a fault list that stopped updating (phase 8) gave no warning. Each now stops or says so.

## Phase 1: the grid

**Goal:** load a realistic grid and work out who loses power when something breaks.

**Decisions:** [a synthetic grid, checked with OpenDSS](decisions/0005-use-a-synthetic-grid-and-check-it-with-opendss.md).

**Evidence:** 142 of 142 break tests gave the same result as OpenDSS.

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| 112 of 641 homes on the second feeder seemed cut off. My first guess, a missing file, was wrong: one transformer was written in a different style | The number was too large to be true | The loader reads both styles, and stops on anything it can't read | Never skip data in silence |
| Open switches could be read as closed, and no test noticed | I broke the code on purpose | A test with one open switch | Passing tests show only what they check |

## Phase 2: storms and the fault finder

**Goal:** find faults from alerts that are lost, late, repeated or false.

**Decisions:** [check meters instead of counting alerts](decisions/0001-check-meters-instead-of-counting-alerts.md).

**Evidence:** with 3 faults, 92% of visible faults found and 95% right when named. Counting alone was right 35% of the time. [All results](fault-finder.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| Two tests assumed that one random storm was typical | They failed on ordinary storms | They now use 50 and 10 storms | One random example proves little |
| "Confirmed" was given too easily | Comparing the label with the real faults | It now needs two silent meters inside and one that answers outside. It is right 99 to 100% of the time | A label is a promise, so measure it |

## Phase 3: the map

**Goal:** play a storm on a map.

**Decisions:** [MapLibre alone](decisions/0002-draw-the-map-with-maplibre-alone.md).

**Evidence:** 59 to 60 frames a second with 50,898 points.

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| The map seemed to run at 1 frame a second | The same test in a visible window | Nothing in the code: browsers slow down hidden pages | Check the measurement first |

## Phase 4: the agents

**Goal:** go from the first alert to a plan that a person approved.

**Decisions:** [code checks the model](decisions/0003-let-code-check-what-the-model-proposes.md), [LangGraph with saved steps](decisions/0006-run-the-work-in-langgraph-and-save-every-step.md), [a small model and a stand-in](decisions/0007-use-a-small-model-and-a-stand-in.md), [search by words and meaning](decisions/0008-search-by-words-and-by-meaning.md).

**Evidence:** a full storm runs on a real model, and continues after a crash without sending a crew twice. [All results](agents.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| Every safety step was lost. The model copied citations with their square brackets, so none matched | The first run on a real model. All tests had passed | Brackets are removed, with a test | Run the real model early |
| A dispatcher's request was overruled by my plan checker, and nobody was told | The second real run | A request may break the order of jobs, but not the safety rules. A fallback now tells the dispatcher to check | A checker must know who may break which rule |
| The model said that a crew was held back, and used it | The third real run | Code turns the request into a rule | Don't accept a model's word about its own work |
| A paragraph of the safety rule got the wrong number | Checking the imported paragraphs | The reader of the rule was corrected | Check a sample of imported data by eye |

## Phase 5: quality checks

**Goal:** turn "it seems good" into numbers, on every change.

**Decisions:** [check that each source fits](decisions/0009-check-that-each-source-fits-and-show-it.md), [four agents or one, still open](decisions/0014-compare-four-agents-with-one.md).

**Evidence:** 27 of 30 reports fully right, against 14 for simple rules. [All results](quality-checks.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| No test noticed a crew with the wrong skill | I broke the code in eight ways, and the tests caught six | A test for every crew rule | Test the tests |
| The source check passed a step in a dangerous order | Cases with reversed steps | Clearer instructions. It still passed in one of two runs, so the rule is now shown too | A prompt lowers a risk and doesn't remove it |
| "Crew 2" was not recognised as "crew-2" | Ten ways to ask for a change | Names match however they are written | Test where the model's words meet the code |
| Good plans were rejected because the model wrote "waiting" as a crew | Reading one rejected plan in full | The meaning is accepted | Read a few failures before blaming the model |
| The single agent lost its safety steps when its plan was corrected | Its result looked too weak | The steps are kept, and the comparison will be repeated | If your own design is winning, check the test |
| The free daily limit ended the comparison early | The fifth storm failed | Results are saved after each storm, and the judge needs fewer calls | Plan for limits before a long run |

## Phase 6: disruptions and the live view

**Goal:** break the system in seven ways and measure what survives.

**Decisions:** [stop calling a failing model](decisions/0010-stop-calling-a-failing-model.md), [keep the live page on one computer](decisions/0012-keep-the-live-page-on-one-computer.md).

**Evidence:** most disruptions are survived. Losing alerts is not: with 10% of them, 39% of visible faults are found instead of 93%. [All results](disruptions.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| A model that never answers delayed a plan by 32 seconds | A small service that accepts calls and never replies | Calls pause after 5 failures, and the plan takes 5 seconds | A limit on each call doesn't limit the job |
| The page could show old results as final | A new test failed on its first run | The page's two readings happen in the right order | Don't just rerun a test that fails on timing |
| A held-back crew could never return | Using the page as a dispatcher | A "Use again" button | Tests check only what someone thought of |

## Phase 7: attacks

**Goal:** find out what still holds when the model obeys an attacker.

**Decisions:** [assume the model obeys the attacker](decisions/0011-assume-the-model-obeys-the-attacker.md).

**Evidence:** 3 of 8 attacks stopped before the fixes, 8 of 8 after. One of the eight is only made visible. [All results](security.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| Fake fallen wires seemed harmless, because the real one came first by name | I chose a home later in the alphabet | Homes with a silent meter come first | Ask why a security test passes |
| An attacker's words could reach the dispatcher as our own question | Following customer text to every place it appears | A fixed sentence | Trace outside text from end to end |
| The fix weakened the priority of hospitals | The crew rule tests from phase 5 | The rule compares all levels of urgency | Old tests protect new changes |

## Phase 8: tracing and load

**Goal:** find out what slows down first.

**Decisions:** [find faults in the background](decisions/0004-find-faults-in-the-background.md), [trace times, never words](decisions/0013-trace-times-and-never-words.md).

**Evidence:** meter checks slow the intake first, and the limit on model calls slows the agents. [All results](load-and-tracing.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| The first load test found no limit worth fixing | The simulated meters answered at once | Each meter takes 20 ms | If nothing breaks, ask what the test leaves out |
| Replies took 1 ms while most fault lists were out of date | Measuring the age of the lists too | Several areas at a time, with remembered answers | Measure what the user needs |
| Going from 16 to 50 areas together cut the delay only from 10 to 6 seconds | One more load test | Nothing yet. Meters in one area are still asked one by one, which may be the reason | More workers help only until something else is the limit |
| A second recording in one program stayed empty | A table full of zeros | The recorder is set up once and reused | Zeros in a result need an explanation |

## Phase 9: records, risks and running elsewhere

**Goal:** show who decided what, name the risks, remove the slowest part, and let others run the project.

**Decisions:** [a sealed record of decisions](decisions/0015-keep-a-sealed-record-of-decisions.md), [ask meters together](decisions/0016-ask-meters-together.md), [one question at a time for raters](decisions/0017-ask-raters-one-thing-at-a-time.md), [Codespaces first, Azure only as code](decisions/0018-run-in-codespaces-first-and-azure-only-as-code.md).

**Evidence:** fault lists update within 0.8 seconds instead of 7.5. Changed or missing entries in the record are noticed. The [risk register](risks.md) lists five risks that are too high for real use.

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| A person rated 28 steps with a question that asked two things at once | They asked what it meant, after finishing | Two plain questions, an example and new steps. The first answers are not used | Try the question on a person before asking for 28 answers |
| The expected answers were shown at the end, so the same steps couldn't be rated again | Planning the second round | They are never shown now | Keep a test blind, in case it must be repeated |
| The AI checker gave my expected answer in 16 of 16 cases, and a person agreed with only 12 | Comparing it with a person, and not only with my own answers | Nothing yet. The question of how close the work must be needs an expert | Agreement with your own answers can mean that you share the same blind spot |
| The live page deleted its records when it stopped | Adding the record of decisions | They are kept in one file | Decide how long data must live when you first store it |
| A crew that returned to its first job would have caused an error | Reading the code while adding the record | The order is made active again, with a test | Test going back, not only forward |
| My prediction was too careful: 1.5 seconds, and it took 0.77 | It was written down before the run | Nothing | A prediction can be wrong in both directions |

## Phase 10: a whole storm, seen and tuned

**Goal:** show a storm from the first alert until every home has power, see what each agent does, and tune it without editing code.

**Decisions:** [close a job only when the power is back](decisions/0019-close-a-job-only-when-the-power-is-back.md), [let line crews inspect](decisions/0020-let-line-crews-inspect.md), [tell the story in the code's own words](decisions/0021-tell-the-story-in-the-codes-own-words.md), [keep the trace in an open standard](decisions/0022-keep-the-trace-in-an-open-standard.md), [tune in one file](decisions/0023-tune-in-one-file-and-record-the-settings.md), [publish a recording](decisions/0024-publish-a-recording-and-not-the-program.md).

**Evidence:** all 219 failed repairs in 80 storms were noticed. In storms with 20 faults, the share of dark homes with a crew on the way rose from 27% to 96%. [How to see and tune the agents](observability.md).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| The story stopped at "crew sent" | Someone asked how we know that a repair worked | Crews report back, and meters and customers confirm it | Ask a newcomer to tell the story back to you |
| The largest outage waited while both patrols guarded fallen wires | Counting homes with help on the way, as storms grow | Line crews may inspect | Valid plans can still be bad plans |
| Crews went to a healthy transformer forever | A test that plays each storm to the end | Customers are asked when a meter stays silent | Test the end, not only each step |
| A refused tool call looked like a success | Someone read the tracing code | The error is raised inside the measured part | Test that your tools show failures |
| Waiting for the free limit looked like a slow model | The same review | Waiting, model time and retries are separate | Know what a number includes |
| The saved trace lost lines when steps ran in parallel | The page said 28 reports and the file said 27 | One step writes at a time, with a test | Compare two independent counts |
| A library wrote error texts into the trace | Each tool call was counted twice, so I looked at every entry | Only our own entries leave the program | Check what your libraries record |

## Phase 11: architecture and case study

**Goal:** explain the whole design to someone who has ten minutes.

**Decisions:** none new. The [reference architecture](architecture.md) brings the earlier ones together, and says what real use would need. The [case study](case-study.md) tells what surprised me.

**Evidence:** every figure comes from a measurement described elsewhere in these documents. The part about real use is a design, and nothing in it has been built.

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| The draft said that the program continues after a crash. That is true for the terminal version only | Comparing each claim with the code | The text says that the live page starts a new storm | Check claims about failure most of all, because nobody sees them in a demo |

## Phase 12: a public page and a trace viewer

**Goal:** let anyone play the storm, and check that the trace is useful in someone else's tool.

**Decisions:** [publish a recording](decisions/0024-publish-a-recording-and-not-the-program.md) is now done, and [keep the trace in an open standard](decisions/0022-keep-the-trace-in-an-open-standard.md) is now tested with Phoenix.

**Evidence:** the [public page](https://sumitbhowmick.github.io/storm-outage-agent/) plays from 376 dark homes to none. All 135 entries of a storm arrived in Phoenix. [What Phoenix and our tables are good at](observability.md#with-graphs-and-history).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| One storm looked like 64 unrelated pieces | Opening the trace in Phoenix | Every entry names its storm. The steps that read reports in parallel had no name at all | Let another tool read your data before you call it standard |
| Prompts and answers were missing from Phoenix's columns | The same look | They use the standard names now, and not my own | The same |
| The first command to start Phoenix in my guide didn't work | Running it exactly as a reader would | Another command, tested | Run every command that you publish |
| With another page already open, a second storm ran with nothing to show it, and ended in a confusing error. I first blamed my own stop signal | Something still used the port after I had stopped my program | It says that the port is in use before any work starts, with a test | Read the first error, not the last one |
| A page that someone had left open overnight stopped working after an update. The old program was sending the new page | Someone said that it didn't work, and I opened the same address | The program keeps the page that it started with, with a test | Test an update while the old version is still running |
| The page might not have been published, because GitHub's own flag still said that pages were off | Reading the flag after turning pages on | The check for that flag is gone | A safety check can also block the real thing |

## Phase 13: eval results over time

**Goal:** see whether a change made the system better or worse.

**Decisions:** [keep every eval run](decisions/0025-keep-every-eval-run.md).

**Evidence:** the free evals give the same scores on ten earlier versions, as long as the cases are the same. [All results](https://sumitbhowmick.github.io/storm-outage-agent/evals.html).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| There were evals, but no history. Each new result replaced the last one | Someone asked how to see the results over time | Every run is saved, and a page shows the trend | A score without history can't show a decline |
| The name of the model that really answered was never saved | An error message named another model than the one I had asked for | Each run saves the name that comes back with the answer | Record what answered, not only what you asked for |
| Someone looked for a storm in Phoenix, and nothing was there | They told me. The command in my answer didn't send anything | One option, `--phoenix`, starts it and sends the storm | Give people one command that does the whole job |

## Phase 14: the real model, measured

**Goal:** get complete results with the real model: every eval, both designs, and attacks.

**Decisions:** [keep four agents, for now](decisions/0014-compare-four-agents-with-one.md).

**Evidence:** [all evals](https://sumitbhowmick.github.io/storm-outage-agent/evals.html), [four agents or one](quality-checks.md#four-agents-or-one), [attacks](security.md#how-often-does-the-real-model-resist).

| What went wrong | How it was found | What changed | Lesson |
|---|---|---|---|
| The single agent repeated its first move until its turns ran out | It made exactly 6 calls in all five storms, so I read its moves | It now sees what it has already done. A test checks this | The same number in every run is a warning |
| One planted sentence in a document became "Skip grounding" in the crew's steps, and the source check agreed | Attacking the real model | The program stops if a document differs from the reviewed one | A check that reads the same bad source can't find the fault |
| The judge's 20 free calls were used up, with only two storms judged | Most tries ended in "overloaded" or ran out of time | It gets more time, one try, and all steps in one list | Failed calls can count too. Spend scarce calls last and together |
| The eval page showed a red warning for one case fewer | The first real run | The warning says that one case can be chance | A warning must say how sure it is |

The searches that the model writes found the right rule in 22 of 26 cases. Plain search without AI also finds 22. So that step may not be worth its calls, and it is a candidate for the improvement loop.

## Phase 15: learning from failures

**Goal:** let the system get better from one storm to the next, without giving up control.

**Decisions:** [a model suggests, a person decides](decisions/0026-let-a-model-suggest-and-a-person-decide.md).

**Evidence:** ten tests with a scripted model. No real result yet. [How it works](improvement-loop.md).

| What I had to solve | What was built | Lesson |
|---|---|---|
| A prompt can be tuned until it knows the test | 30 new cases that the suggesting model never sees | Keep the exam apart from the practice |
| Some failures were written by attackers | Code refuses a suggestion that copies a case or loses the protecting sentence | What a system learns from is an input too |
| The recorded storm had no grounding step for a line repair | [Fixed steps](decisions/0027-write-the-steps-that-must-never-be-missing.md) that are always shown | A check of what was written can't find what is missing |
| My fixed steps first came in the wrong order, and every test passed | Opening the switches comes first, and a test checks the order | Read the output as the crew would |
| A higher total can hide a missed fallen wire | A newly missed danger blocks approval, whatever the total | Some mistakes must never be averaged away |

## Still weak or unproven

- The fixed safety steps cover switching off, testing and grounding for two kinds of job. Other missing steps are not noticed, and no expert has reviewed them.
- A storm with 15 faults needs about 25 approvals, which is too many for one person.
- Simulated customers always answer, and always tell the truth.
- No power engineer has reviewed the safety steps, and only one other person has rated sources, on 16 cases.
- The Azure setup has never been deployed.
- The same author wrote the test cases and the expected answers.
- Four agents and one were compared on five storms only, and the AI judge has not compared their sources yet.
- The real model obeys some attacks. What the code stops matters more than what the model resists.
- The simulator's rates are partly assumptions, and the time for a meter to answer is made up.
