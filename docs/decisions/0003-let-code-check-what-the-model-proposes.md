# 3. Let code check what the model proposes

**Decision:** AI may read, search, propose and write. Ordinary code finds faults, enforces crew rules and sends crews. A person approves in between.

**Why:** the model is good at unclear language. It read 18 of 20 varied reports correctly, and word rules managed 10. It is not reliable at obeying. In a real run it was asked to hold a crew back, said that it had, and assigned the crew anyway. A rule that matters has to live in code.

**Why LangGraph:** the work needs parallel steps, a loop back to the planner, a wait for a person that can last days, and a restart after a crash. LangGraph provides all four, with the state saved after each step.

**Cost:** every rule is written twice, once in the prompt so that the first plan is usually right, and once in code.

**Also considered**

- *One agent with all the tools:* simpler, and it may be good enough. It will be measured on the same cases.
- *Fixed rules only:* they make a valid plan, and serve as the fallback. They can't read a message or explain a choice.
