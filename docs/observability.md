# See and tune the agents

Every step, agent, tool call and model call is recorded with [OpenTelemetry](https://opentelemetry.io/): who called what, how it ended, how long it took and what it cost.

## See it

```
uv run python -m storm.agents.live --stand-in --trace
uv run python -m storm.trace
uv run python -m storm.trace --calls
```

The live page shows a timeline of what each agent did, and a table for each agent and tool. The second command prints the tables for the last recording, and the third lists every call in order.

| Question | Where to look |
|---|---|
| Which agent used which tool, and how often? | Tools table: *Called by*, *Calls* |
| How often did it work? | *Answer used* for agents, *Worked* for tools |
| How long does it take? | Usual time, and the time that 95% stay under |
| Is the model slow, or are we waiting for its limit? | *Waited for the limit* is counted apart |
| What does it cost? | Tokens in and out, and retries |
| Which tool makes prompts longer? | Tools use no tokens themselves. The table estimates how many their results can add to the next prompt |
| What exactly was asked and answered? | Record with `--words`, then use `--calls`. Only for made-up storms |

"Answer used" is stricter than "no error". If an agent answers but code rejects the plan, or a fallback takes over, it doesn't count.

### With graphs and history

[Phoenix](https://github.com/Arize-ai/phoenix) is a free viewer that runs on your computer, without an account. Add `--phoenix` to send a storm to it:

```
uv run python -m storm.agents.live --stand-in --phoenix
```

This starts Phoenix if it isn't running yet, which takes up to two minutes, and longer the first time. **Without `--phoenix`, nothing is sent to it.** Then open [the list of storms](http://localhost:6006/projects/UHJvamVjdDox/sessions) and click yours. New steps appear after about 5 seconds. To find one agent's work, go to *Spans* and filter with `name == 'step find_procedure'`. Tokens and cost stay at 0 with `--stand-in`, because no AI model is used.

Phoenix keeps running after the storm ends, so that you can read it. Its storms, prompts and answers are kept in the folder `.phoenix`. [phoenix.env](../phoenix.env) keeps it on your computer, and turns off its usage reports and its own requests to the internet. To start it yourself, without a storm:

```
uv run --no-project --python 3.11 --env-file phoenix.env --with arize-phoenix==23.3.0 phoenix serve
```

To send a trace without prompts and answers, or to another tool, use `--send-to http://localhost:6006/v1/traces`.

| Question | Our tables | Phoenix |
|---|---|---|
| What exactly did one agent ask and get? | A long list in the terminal | **Better:** a tree of calls, with every word |
| How do storms of different days compare? | The last recording only | **Better:** it keeps them all, with charts |
| How often was an agent's answer used? | **Better:** it knows when code refused an answer | It shows only errors. The result is there as the field `outcome` |
| How long did we wait for the model's limit? | **Better:** counted apart | Only a field on each call |
| What does it need? | Nothing | 439 MB of memory and about 20 seconds to start |

So use the tables for a quick look, and Phoenix to find out why something went wrong.

## Tune it

Change a value in [settings.toml](../settings.toml), or set it for one run, such as `STORM_PASSAGES=8`. See what is in use with `uv run python -m storm.settings`. To change prompts, save them with `--save-prompts my-prompts`, edit the files, and name the folder in the settings. Or let [the improvement loop](improvement-loop.md) suggest a change.

Each set of values has a short name, such as `63a2d223`. Any change gives another name, and every recording contains it with all values.

Then compare the change with what is in use, on the same storms:

```
uv run checks/compare_settings.py passages=8
```

It shows how many reports were read right, whether the right rule was found, fallbacks, time, waiting, retries and tokens. Add `--gemini` for the real model. Each result is also added to `runs.jsonl`.

## What it showed so far

- **Parallel steps matter most for time.** With 4 at a time instead of 32, a plan took 14 seconds instead of 6.
- **More passages hardly cost anything,** because most prompt tokens come from reading reports.
- **A tool call costs more than the tool's work.** Listing crews takes 1 ms inside the tool and 9 ms in all, because each call opens a new MCP connection. Next to about a second for each model call, this isn't worth changing yet.
- **Recording is cheap:** about 0.16 seconds for a storm with 10 faults.

These runs used a stand-in for the AI model.

### A whole storm on the real model

Recorded on 2 January with Gemini 3.5 Flash-Lite: 5 faults, 28 written reports, 8 jobs, and one repair that failed on purpose. It ran from the first alert until every job was closed. [Play it](https://sumitbhowmick.github.io/storm-outage-agent/).

| Agent | Calls | Tokens in | Tokens out |
|---|---|---|---|
| Report reader | 28 | 2,722 | 1,309 |
| Procedure finder | 8 | 4,207 | 576 |
| Source checker | 4 | 1,279 | 361 |
| Crew planner | 4 | 1,631 | 668 |
| Update writer | 4 | 367 | 217 |
| **Together** | **48** | **10,206** | **3,131** |

- **The limit on calls decides the speed.** 48 calls at 12 a minute take at least 4 minutes. A call itself takes about a second.
- **Reading makes 58% of the calls,** one for each message. Reading several together is the first thing to try.
- **All 8 jobs were closed, although one call failed for good.** Four calls were tried again. The failed one belonged to the procedure finder. The public update ended as a standard text, because the model's own texts were not usable. With 500 free calls a day, that is about 10 such storms.
- **The model's safety steps are true, but not complete.** In an earlier recording of the same storm, the model wrote three steps for the line repair, and none about grounding. In this one it wrote a single step, about pulling lines: its searches had failed, so it saw 4 passages instead of about 16. So [fixed steps](decisions/0027-write-the-steps-that-must-never-be-missing.md) for switching off, testing and grounding now come first. The page marks them.
