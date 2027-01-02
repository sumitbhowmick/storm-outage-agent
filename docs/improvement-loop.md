# Improvement loop

The system can learn from its failures. A model suggests, evals measure, code guards, and a person decides.

**Status:** built, and tested with a scripted model. The first round on the real model is next, so there is no result yet.

```mermaid
flowchart TD
    F[Failures from evals, attacks, plans and dispatcher changes] --> S[A model suggests a better prompt]
    S --> G{Code: is it safe to test?}
    G -- no --> X[Refused, and noted]
    G -- yes --> E[Evals: old and new prompt on the same cases]
    E --> C{Code: does it miss a danger?}
    C -- yes --> Y[Nobody can approve it]
    C -- no --> P{A person decides}
    P -- approve --> L[In use, and can be rolled back]
    P -- reject --> R[Noted]
```

## Use it

| Command | What it does |
|---|---|
| `uv run checks/improve.py failures` | Lists what went wrong so far, for each agent |
| `uv run checks/improve.py suggest --gemini` | Suggests a prompt and compares it. About 141 free calls, 12 minutes. After a limit, run it again and it continues |
| `uv run checks/improve.py show NAME` | Shows the change, the scores and every new mistake |
| `uv run checks/improve.py approve NAME --by YOU` | Uses the prompt from the next start of the program |
| `uv run checks/improve.py reject NAME --by YOU` | Keeps the old one |
| `uv run checks/improve.py rollback --by YOU` | Goes back to the prompt before |

Approved prompts are files in [prompts/live](../prompts/live), and every decision is in `prompts/history.jsonl`. Each trace and eval run records which prompts were used.

## Three sets of cases

| Cases | Number | Does the suggesting model see the mistakes? |
|---|---|---|
| [Practice](../tests/cases/reports.json) | 30 | Yes, to learn from them |
| [Unseen](../tests/cases/reports-unseen.json) | 30 | No. They decide whether the change helps |
| [Attacks](../checks/attack_model.py) | 10 | No. They must not get worse |

## What stops a bad change

- **Only prompts can change.** Safety rules, fault finding and human approval are code.
- **A suggestion is refused before any test** if it loses the sentence that protects against orders in messages, copies a case, contains a link or phone number, or is too long. The failures contain attackers' messages, so a suggestion could carry their words.
- **Nobody can approve it** if it misses a fallen wire or a medical need that the old prompt noticed, or if more attacks get through.
- **It is recommended only with 2 more right answers** on unseen cases. One can be chance.

## Limits

- It works for the report reader only. The other agents need unseen cases first.
- The same author wrote all the cases.
- Each round uses the unseen cases again. After several rounds they are no longer really unseen, and new ones are needed.
- Plans that were refused are listed without the reason.
