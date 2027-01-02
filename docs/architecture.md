# Reference architecture

How the system is built, why, and what would have to change before a utility could use something like it. Everything in the first half exists and is tested. The part about real use is a design, and is marked as such.

## The idea in one paragraph

**Code decides what can be checked, AI handles language, and a person approves what has consequences.** Finding faults, checking plans, sending crews and closing jobs are exact work, so ordinary code does them. Reading messy messages, finding the right rule and writing text are language work, so AI does them. Nothing is sent before a person agrees.

## The parts

```mermaid
flowchart TD
    M[Meters] --> F
    C[Customer messages] --> A1([Report reader])
    A1 --> F[Fault finder]
    F --> A2([Procedure finder])
    A2 --> A3([Crew planner])
    A3 --> P[Plan check]
    P --> D[/Dispatcher approves/]
    D --> S[Send crews]
    S --> A4([Update writer])
    S --> K[Repair check]
    K -- power is back --> J[Job closed]
    K -- still dark --> A3
    classDef ai fill:#e4deff,stroke:#6b5bb5,color:#1c2430
    classDef person fill:#f9dca4,stroke:#a8741a,color:#1c2430
    classDef code fill:#e8ebef,stroke:#5b6675,color:#1c2430
    class A1,A2,A3,A4 ai
    class D person
    class M,C,F,P,S,K,J code
```

Rounded and purple is AI, and simple rules take over when it fails. Grey is ordinary code or outside the system. Yellow is a person. The repair check asks the meters, and then the customers behind silent ones. Every decision goes into a sealed record, and every step into the trace.

| Part | Does | Built with | Why this way |
|---|---|---|---|
| Alert intake | Takes in alerts and keeps a list of suspected faults for each area | Starlette | [Background work keeps replies fast](decisions/0004-find-faults-in-the-background.md) |
| Fault finder | Climbs from a dark home until a meter answers | Python | [Exact, and measured in milliseconds](decisions/0001-check-meters-instead-of-counting-alerts.md) |
| Workflow | Order, parallel steps, waiting for approval, recovery | LangGraph | [Every step is saved](decisions/0006-run-the-work-in-langgraph-and-save-every-step.md) |
| Agents | Read, search, propose, write | Gemini 3.5 Flash-Lite | [Small, fast and replaceable](decisions/0007-use-a-small-model-and-a-stand-in.md) |
| Rule search | Finds safety rules by words and by meaning | Qdrant, BM25 | [A small gain over either alone](decisions/0008-search-by-words-and-by-meaning.md) |
| Tools | Let agents look things up, never act | MCP | [Assume that the model obeys an attacker](decisions/0011-assume-the-model-obeys-the-attacker.md) |
| Record | Who decided what, and what they saw | SQLite, each entry sealed with the one before | [Later changes are noticed](decisions/0015-keep-a-sealed-record-of-decisions.md) |
| Trace | Time, success, tokens for each agent and tool | OpenTelemetry | [An open standard, no account](decisions/0022-keep-the-trace-in-an-open-standard.md) |
| Page | Map, workflow, approval, timeline | MapLibre, no framework | [Smooth with 50,000 points](decisions/0002-draw-the-map-with-maplibre-alone.md) |

## Where trust changes

Each arrow from a less trusted place to a more trusted one has a check in code.

| From | To | Check |
|---|---|---|
| A customer's words | The workflow | Only the report reader sees them, and it returns fixed fields |
| The model's plan | The dispatcher | Every crew rule. After two bad plans, fixed rules take over |
| The model's safety step | The dispatcher | The source must exist and fit, and is shown beside the step |
| The model's public text | The public | No times, links, names or unexpected numbers |
| The crew's "it is repaired" | A closed job | Meters answer again, or customers confirm it |
| Another website | The approval button | Only listed addresses, and only requests from the page itself |

## When something fails

| What fails | What happens | Measured |
|---|---|---|
| The AI model | Simple rules take over in each step | A plan in 5 seconds with a model that never answers |
| The program, while it waits for approval | The terminal version continues from the saved step, and no crew is sent twice. **The live page starts a new storm** | Test with a killed program |
| A repair | The job stays open and a new plan is proposed | 219 of 219 noticed |
| Most alerts are lost | Quality drops | 39% of visible faults found with 10% of alerts |
| The intake server | **Alerts in memory are lost** | Known limit |

## Three trade-offs

**1. Code or AI for the faults?** AI could explain its reasoning in words. Code is exact, free and testable: with 3 faults it finds 92% of the visible ones in about a millisecond. The price is that someone had to write down how a grid behaves.

**2. Believe the crew or the meters?** Believing the crew needs no extra checks. Asking meters caught every failed repair, and causes more plans to approve: about 8 in a storm with 5 faults, and 25 with 15.

**3. Wait for the model or go on without it?** A strong model call is worth some waiting, but a storm isn't patient. So each step has a time limit and a simpler fallback, and the dispatcher is told when one was used. The price is that every step had to be built twice.

Four agents gave more usable results than one in five storms, at almost three times the calls ([decision 14](decisions/0014-compare-four-agents-with-one.md)).

## What real use would need

**This part is a design. Nothing in it has been built or tested.** The [risk register](risks.md) says why it matters.

| Today | For real use | Because |
|---|---|---|
| Alerts go straight into memory | A durable queue, such as Kafka, with one partition for each area | A restart must not lose alerts |
| One program, one storm, held in memory by the live page | One worker for each area, with state in PostgreSQL | Areas are independent, so they can share the load |
| SQLite record on one disk | Storage that nobody can overwrite, with the last seal kept elsewhere | The record must survive the machine and its owner |
| No sign-in | The company's own sign-in, with roles | An approval needs a name |
| No view of switches | A link to the switching system | Nobody may work on a line that could be live |
| The model is called over the internet | A contract about data, and removal of personal details first | Customers write about their health |
| Simple rules for the order of jobs | Rules reviewed by power engineers | [Valid plans can still be bad plans](decisions/0020-let-line-crews-inspect.md) |
| One dispatcher approves every plan | Small, similar jobs approved together | 25 careful approvals are too many |
| Trusted from the first day | A trial beside the existing process, where nobody acts on its advice | Trust must be measured |

## Size and cost

| | Measured or calculated |
|---|---|
| Alerts | 800 a second on one laptop, with 95% of fault lists updated within 0.8 seconds. Each meter took a made-up 20 ms |
| Model calls | About 32 in a storm with 5 faults, and 79 with 40 |
| Cost of the model | At most $0.09 for a storm with 40 faults, at January 2027 prices |
| Memory | 369 MB in a container |

[How this was measured](load-and-tracing.md). One area has 998 homes, and a large city has hundreds of such areas. Nothing here shows how the system behaves at that size.
