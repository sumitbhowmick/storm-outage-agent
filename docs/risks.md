# Risk register

What could go wrong if a system like this were used in a real storm, what protects against it today, and what is still missing. The ratings are my own judgement. No safety or power expert has reviewed them.

**Harm** is how bad it would be. **Left** is how much of the risk remains after the protection.

| # | Risk | Harm | Protection today | Evidence | Left |
|---|---|---|---|---|---|
| 1 | A safety step is wrong or in a dangerous order | Death | The source is checked, and the rule is shown beside the step | The checker passed a reversed step in [one of two runs](quality-checks.md) | **High** |
| 15 | An important safety step is missing | Death | [Fixed steps](decisions/0027-write-the-steps-that-must-never-be-missing.md) for switching off, testing and grounding. Nothing checks for others | The model left such steps out in [recorded storms](observability.md#a-whole-storm-on-the-real-model). No expert has reviewed the fixed ones | **High** |
| 2 | A crew works on a line that is still live | Death | None. The system doesn't know the real state of a switch, and says so | Not tested | **High** |
| 3 | A real fallen wire is ignored | Death | Every report of one is believed. Homes with a silent meter come first | [Attack tests](security.md) | Medium |
| 4 | The dispatcher approves without reading | Serious | The plan is short, and warnings are shown. Nothing measures attention | A storm with 15 faults asks for [about 25 approvals](decisions/0019-close-a-job-only-when-the-power-is-back.md) | **High** |
| 5 | Most alerts are lost and faults stay unseen | Serious | Customer reports add to alerts | With 10% of alerts, [39% of visible faults are found](disruptions.md) | **High** |
| 6 | A customer with medical equipment is missed | Death | The report reader flags it for the welfare team | 27 of 30 reports read fully right. Medical need was not measured separately | Medium |
| 7 | An attacker steers the system through messages | Serious | Fixed fields, no tools that act, and code checks every plan | 8 of 8 [worst-case attacks](security.md) meet their test. A real model resisted 33 of 38 [attacks by message](security.md#how-often-does-the-real-model-resist) | Medium |
| 14 | Someone changes a safety document, and the system repeats it | Death | The program stops if a document differs from the reviewed one | The model repeated a planted sentence in [3 of 4 tries](security.md#how-often-does-the-real-model-resist) | Medium |
| 8 | Nobody can show who approved what | Serious | A sealed record of each decision | [Tests](../tests/test_audit.py). Without a sign-in, it can't name the person | Medium |
| 9 | The wrong person approves a plan | Serious | The page answers on one computer, or to listed addresses only | [Tests](../tests/test_live.py) | Medium |
| 10 | The AI model is down or too slow | Moderate | Simple rules take over in every step | Plan ready in [5 seconds instead of 32](disruptions.md) | Low |
| 11 | The server stops and alerts are lost | Serious | None for alerts. Plans and decisions are saved in the terminal version | [Known limit](load-and-tracing.md) | **High** |
| 12 | Messages about health reach an outside AI service | Serious | Only made-up messages are used | By design. Real messages would need a contract and a privacy review | Low today |
| 13 | Results on a synthetic grid are taken as real | Moderate | Every page says that it is a simulation | By design | Low |

## Before any real use

Risks 1, 2, 4, 5, 11 and 15 are too high. At the least, it would need a review by power engineers, a link to the real switching system, a sign-in with names, safe storage for alerts, and a trial beside the existing process where nobody acts on its advice.
