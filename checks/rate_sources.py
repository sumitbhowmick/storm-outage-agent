"""Rate the sources yourself, without seeing the expected answers. Then see how often you agree with them.

Run: uv run checks/rate_sources.py   (24 questions, about 15 minutes; you can stop and continue later)
"""
import json
import random
from pathlib import Path

from storm.agents.procedures import load_passages
from storm.agents.sources import JOBS

CASES = Path(__file__).parents[1] / "tests/cases"
RATINGS = CASES / "source_ratings.json"


def main():
    cases = json.loads((CASES / "sources.json").read_text(encoding="utf-8"))
    ratings = json.loads(RATINGS.read_text(encoding="utf-8")) if RATINGS.exists() else {}
    text_of = {p.citation: p.text for p in load_passages()}
    order = list(range(len(cases)))
    random.Random(7).shuffle(order)  # the file lists good ones first, which would give the answers away
    for place, i in enumerate(order, 1):
        case = cases[i]
        key = f"{case['citation']} | {case['step']}"
        if key in ratings:
            continue
        print(f"\n{place} of {len(cases)}\nJob:    {JOBS[case['job']]}\nStep:   {case['step']}\nSource: {case['citation']}: {text_of[case['citation']]}")
        answer = ""
        while answer not in ("y", "n", "q"):
            answer = input("Does the source say this, and is it about this kind of work? y / n / q to stop: ").strip().lower()
        if answer == "q":
            return
        ratings[key] = answer == "y"
        RATINGS.write_text(json.dumps(ratings, indent=1, ensure_ascii=False), encoding="utf-8")
    different = [c for c in cases if ratings[f"{c['citation']} | {c['step']}"] != c["fits"]]
    print(f"\nYou agree with {len(cases) - len(different)} of {len(cases)} expected answers.")
    for case in different:
        print(f"- {case['step']} ({case['citation']}): expected {'yes' if case['fits'] else 'no'}")


if __name__ == "__main__":
    main()
