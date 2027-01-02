# Case study: what a storm taught me about AI agents

**The problem.** A storm cuts power in several places at once. Hundreds of smart meters send a last message and go silent, many messages get lost, and customers write things like "gone here too". Someone must decide where to send a few crews, quickly, and a mistake can kill.

**The question.** Which parts of that should an AI do?

**The answer I reached.** Less than I expected. AI reads messages, finds safety rules and writes text. Ordinary code finds the faults, checks every plan and decides when a job is done. A person approves.

Everything runs on a synthetic grid with made-up storms. It has never been used by a utility.

## What works

| Result | How it was measured |
|---|---|
| 92% of visible faults found, and right 95% of the time | 200 storms with 3 faults |
| 27 of 30 customer messages read fully right, against 14 for simple rules | Real model, 30 test messages |
| 8 of 8 attacks stopped or made visible, against 3 before the fixes | A stand-in model that obeys the attacker |
| Fault lists updated in 0.8 seconds instead of 7.5 | 800 alerts a second, simulated meters |
| 219 of 219 failed repairs noticed | 80 storms, one repair in five failing |

## Four things that surprised me

**1. Every plan followed the rules, and the plans were still bad.** The checks said 40 of 40 plans were valid. Then I counted how many dark homes had a crew on the way: in large storms, 27%. Both patrols were guarding fallen wires while a blackout of the whole area waited to be inspected. The rule was wrong, not the plan. Letting line crews inspect raised it to 96%.

**2. The model said one thing and did another.** Asked to hold a crew back, the planner wrote that the crew was held back, and sent it anyway. Since then, code turns such a request into a rule.

**3. Agreement can hide a shared blind spot.** The AI checker matched my expected answers in 16 of 16 cases. Another person agreed with only 12. I had written both the cases and the checker's instructions.

**4. The measuring tools were wrong too.** My trace counted a refused tool call as a success and lost lines when steps ran in parallel. I noticed the lost lines because one place said 28 and another said 27.

## What I would tell someone starting

- Decide what can be checked, and let code do that part.
- Play the whole story to its end. An endless loop was hidden behind tests that all passed.
- Measure what people need, such as homes with help on the way, and not only whether rules were kept.
- Build the version without AI first. It is the fallback, the test double and the baseline, all in one.

## What is not proven

- No power engineer has reviewed the safety steps.
- Four agents gave more usable plans than one in five storms, at almost three times the calls. That is a small sample.
- A real model still obeys some attacks: 5 of 38 by message. A sentence planted in a safety document worked in 3 of 4 tries, so changed documents now stop the program.
- A storm with 15 faults needs about 25 approvals, which is too many for one person.

More: [architecture](architecture.md), [decisions](decisions/README.md), [journal](journal.md), [risks](risks.md).
