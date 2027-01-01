"""Compare three ways to search the procedures.

Run: uv run checks/measure_search.py
"""
import json
import time
from pathlib import Path

from storm.agents.procedures import CombinedSearch, KeywordSearch, MeaningSearch, load_passages

QUESTIONS = json.loads((Path(__file__).parents[1] / "tests/cases/procedure_questions.json").read_text())


def first_right(passages, accept):
    return next((i for i, p in enumerate(passages, 1) if any(p.citation.startswith(a) for a in accept)), None)


def main():
    passages = load_passages()
    print(f"{len(QUESTIONS)} questions, {len(passages)} passages\n")
    print("| Search | Right answer first | In the top 3 | In the top 5 | Milliseconds |\n|---|---|---|---|---|")
    misses = {}
    for name, kind in (("Keywords", KeywordSearch), ("Meaning", MeaningSearch), ("Both", CombinedSearch)):
        search = kind(passages)
        started = time.perf_counter()
        places = [first_right(search.search(item["question"]), item["accept"]) for item in QUESTIONS]
        ms = (time.perf_counter() - started) * 1000 / len(QUESTIONS)
        row = [sum(1 for p in places if p and p <= top) for top in (1, 3, 5)]
        print(f"| {name} | " + " | ".join(f"{n} of {len(QUESTIONS)}" for n in row) + f" | {ms:.0f} |")
        misses[name] = [item["question"] for item, p in zip(QUESTIONS, places) if not p]
    for name, questions in misses.items():
        print(f"\n{name} missed: " + "; ".join(questions))


if __name__ == "__main__":
    main()
