# Prompts that the improvement loop changed

- `live/`: prompts in use instead of the ones in [prompts.py](../src/storm/agents/prompts.py). If it has no `.txt` file, nothing was changed.
- `proposed/`: suggested prompts, each with the answers and scores that decide about it.
- `history.jsonl`: who approved, rejected or rolled back what, and when.

See [the improvement loop](../docs/improvement-loop.md).
