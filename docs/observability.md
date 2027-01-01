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

**To see graphs,** the same trace can go to a tool such as [Phoenix](https://github.com/Arize-ai/phoenix), which runs on your computer and is free. This has not been tried with this project yet:

```
uv sync --extra observe
uv run python -m storm.agents.live --stand-in --send-to http://localhost:6006/v1/traces
```

## Tune it

Change a value in [settings.toml](../settings.toml), or set it for one run, such as `STORM_PASSAGES=8`. See what is in use with `uv run python -m storm.settings`. To change prompts, save them with `--save-prompts my-prompts`, edit the files, and name the folder in the settings.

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

These runs used a stand-in for the AI model. The real model comes next.
