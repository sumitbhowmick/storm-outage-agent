# The agents and their workflow

Ordinary code finds the faults, checks every plan and sends the crews. AI reads, searches, proposes and writes. A person approves.

```mermaid
flowchart TD
    A[Alerts and reports] --> B{Written in words?}
    B -- "no, app button" --> D[Find faults: code]
    B -- yes --> C[Report reader: AI, one per report]
    C --> D
    D --> E[Procedure finder: AI, one per kind of job]
    E --> F[Crew planner: AI]
    F --> G{Rules followed? code}
    G -- no, try again --> F
    G -- yes --> H[/Dispatcher approves, changes or stops/]
    H -- change --> F
    H -- approve --> I[Send crews: code]
    I --> J[Update writer: AI]
    I -. a crew drops out .-> F
    I -. a crew reports back .-> K[Check meters, then customers: code]
    K -- still dark, or a new fault --> F
    K -- power is back --> L[Close the job]
```

## What keeps it safe

- **Nothing is sent before approval.** The workflow stops and saves its state. It can wait for days and survive a crash.
- **A crew is never sent twice.** The dispatch log refuses a repeated order. A test kills the program just after sending, before the workflow saves that step, and then restarts it.
- **A job closes only when the power is back.** Code asks the meters, and the customers behind silent meters. [Results](decisions/0019-close-a-job-only-when-the-power-is-back.md).
- **The model can't break a crew rule.** Code checks skills, hours and double bookings. After two bad plans, fixed rules take over.
- **The model can't invent a source.** A safety step is dropped if its citation wasn't in the search results.
- **The model has no tool that acts.** Its MCP tools can only read.
- **The code assumes the model can be fooled.** [Attack tests](security.md) use a model that obeys the attacker.
- **Work goes on without the model.** Every AI step has a simpler fallback, and the dispatcher is told when one was used.

## Results on a real model

Measured with Gemini 3.5 Flash-Lite on its free tier, on 1 January 2027.

**Reading the first 20 varied customer reports**, including Spanish, slang, fallen wires, medical needs and attempts to give orders:

| Reader | Fully right |
|---|---|
| Simple word rules | 10 of 20 |
| Gemini 3.5 Flash-Lite | 18 of 20 |

Both of the model's mistakes marked a harmless message as trying to give orders. That only asks a person to read it. The same author wrote the messages and the expected answers, so treat this as a first check.

**Finding the right rule** for 26 questions in 591 passages:

| Search | Right rule in the top 5 |
|---|---|
| Keywords | 21 of 26 |
| Meaning | 21 of 26 |
| Both, as used here | 22 of 26 |

When the model also writes its own searches, the results vary. In two runs the right rule was in the top 5 for 22 and 23 questions, and somewhere in the results for 26 and 24. The agent reads the whole list, so it can still pick the rule.

**One full storm** with 5 faults and 47 customer reports took about 4 minutes and 38 model calls. Most of that time is deliberate waiting, to stay within a limit of 12 calls a minute.

## Known problems

- **A real citation can still be the wrong one.** For a pole transformer, the model cited a true rule about current transformers, which are different equipment. Checking that a source exists isn't enough. A second check on [whether it fits](quality-checks.md) has been added since, and catches most such cases, but not all.
- **The safety steps and the storm plan are illustrative.** No power engineer has reviewed them.
- **The first planner ignored a dispatcher.** Asked to hold a crew back, it wrote that the crew was held back and assigned it anyway. Code now turns such a request into a rule, and a test covers it.

Repeat the measurements with `uv run checks/measure_agents.py --gemini` and `uv run checks/measure_search.py`.
