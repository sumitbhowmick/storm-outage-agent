# Design decisions

Each record gives the decision, the reason, the evidence, the cost, what else was considered, and what it taught me. The [build journal](../journal.md) tells the same story in order of time.

**How strong is the evidence?** *Measured* means that alternatives were compared with numbers. *Tested* means that tests show it works, without a comparison. Anything weaker says so.

| # | Decision | Phase | Evidence |
|---|---|---|---|
| 1 | [Check meters instead of counting alerts](0001-check-meters-instead-of-counting-alerts.md) | Grid and faults | Measured |
| 2 | [Draw the map with MapLibre alone](0002-draw-the-map-with-maplibre-alone.md) | Map | Measured |
| 3 | [Let code check what the model proposes](0003-let-code-check-what-the-model-proposes.md) | Agents | Measured |
| 4 | [Find faults in the background](0004-find-faults-in-the-background.md) | Load | Measured |
| 5 | [Use a synthetic grid and check it with OpenDSS](0005-use-a-synthetic-grid-and-check-it-with-opendss.md) | Grid and faults | Measured |
| 6 | [Run the work in LangGraph and save every step](0006-run-the-work-in-langgraph-and-save-every-step.md) | Agents | Tested |
| 7 | [Use a small, fast model, and a stand-in for tests](0007-use-a-small-model-and-a-stand-in.md) | Agents | Partly measured |
| 8 | [Search by words and by meaning](0008-search-by-words-and-by-meaning.md) | Agents | Measured, small gain |
| 9 | [Check that each source fits, and show it](0009-check-that-each-source-fits-and-show-it.md) | Agents | Measured, risk remains |
| 10 | [Stop calling a failing model](0010-stop-calling-a-failing-model.md) | Disruptions | Measured |
| 11 | [Assume the model obeys the attacker](0011-assume-the-model-obeys-the-attacker.md) | Security | Tested |
| 12 | [Keep the live page on one computer](0012-keep-the-live-page-on-one-computer.md) | Disruptions | Tested |
| 13 | [Trace times, and never words](0013-trace-times-and-never-words.md) | Load | Tested |
| 14 | [Keep four agents, for now](0014-compare-four-agents-with-one.md) | Quality | Measured |
| 15 | [Keep a sealed record of decisions](0015-keep-a-sealed-record-of-decisions.md) | Security | Tested |
| 16 | [Ask meters together](0016-ask-meters-together.md) | Load | Measured |
| 17 | [Ask raters one thing at a time](0017-ask-raters-one-thing-at-a-time.md) | Quality | Tested with one person |
| 18 | [Run in Codespaces first, and Azure only as code](0018-run-in-codespaces-first-and-azure-only-as-code.md) | Running elsewhere | Tested, not deployed |
| 19 | [Close a job only when the power is back](0019-close-a-job-only-when-the-power-is-back.md) | Whole storm | Measured in simulation |
| 20 | [Let line crews inspect when no patrol is free](0020-let-line-crews-inspect.md) | Whole storm | Measured |
| 21 | [Tell the story in the code's own words](0021-tell-the-story-in-the-codes-own-words.md) | Seeing and tuning | Tested |
| 22 | [Keep the trace in an open standard](0022-keep-the-trace-in-an-open-standard.md) | Seeing and tuning | Tested |
| 23 | [Tune in one file, and record the settings](0023-tune-in-one-file-and-record-the-settings.md) | Seeing and tuning | Measured with a stand-in |
| 24 | [Publish a recording, and not the program](0024-publish-a-recording-and-not-the-program.md) | Whole storm | Tested |
| 25 | [Keep every eval run in one public file](0025-keep-every-eval-run.md) | Quality | Tested |
| 26 | [Let a model suggest prompts, and a person decide](0026-let-a-model-suggest-and-a-person-decide.md) | Quality | Tested with a scripted model |
| 27 | [Write the steps that must never be missing by hand](0027-write-the-steps-that-must-never-be-missing.md) | Safety | Tested |
