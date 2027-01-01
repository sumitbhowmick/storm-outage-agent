"""Rate safety steps against the rules they cite, without seeing the expected answers.

This is the second round. In the first, one question asked two things at once, so a "no" could mean either.

Run: uv run checks/rate_sources.py             (16 steps, two questions each; you can stop and continue later)
     uv run checks/rate_sources.py --results   (only after you finish: how often you agree with the expected answers)
"""
import argparse
import json
import random
from pathlib import Path

from storm.agents.procedures import load_passages
from storm.agents.sources import JOBS

CASES = Path(__file__).parents[1] / "tests/cases"
RATINGS = CASES / "source_ratings_round_2.json"
QUESTIONS = {
    "says": "1. Does the rule say everything that the step says?",
    "same_work": "2. Is the rule about the same kind of work and equipment as the job?",
}
HELP = """An AI wrote steps like these for repair crews and named a rule as the source of each.
You check whether the rule really supports the step. Your answers show whether the automatic checker can be trusted.

Answer two separate questions, from the text on the screen only. You don't need to know the rules.

Example. Job: repair a broken overhead line.
  Step: "Wear gloves before touching the wire."   Rule: "Workers in a laboratory shall wear gloves before touching a wire."
  1. Does the rule say everything that the step says?  y   (it says to wear gloves first)
  2. Is it about the same kind of work?                n   (a laboratory is not an overhead line)
If the step changes, reverses or adds something, the first answer is n."""


def key(case):
    return f"{case['citation']} | {case['step']}"


def ask(question):
    answer = ""
    while answer not in ("y", "n", "q"):
        answer = input(f"{question}  y / n / q to stop: ").strip().lower()
    return answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", action="store_true")
    options = parser.parse_args()
    cases = json.loads((CASES / "sources-round-2.json").read_text(encoding="utf-8"))
    ratings = json.loads(RATINGS.read_text(encoding="utf-8")) if RATINGS.exists() else {}
    left = [case for case in cases if key(case) not in ratings]
    if options.results:
        if left:
            print(f"Rate the other {len(left)} steps first, so that the answers stay hidden.")
            return
        for part, question in QUESTIONS.items():
            print(f"{question} You agree on {sum(ratings[key(c)][part] == c[part] for c in cases)} of {len(cases)}")
        return
    print(HELP)
    text_of = {p.citation: p.text for p in load_passages()}
    random.Random(11).shuffle(left)
    for case in left:
        place = len(ratings) + 1
        print(f"\n--- {place} of {len(cases)} ---\nJob:  {JOBS[case['job']]}\nStep: {case['step']}\nRule: {text_of[case['citation']]}  ({case['citation']})\n")
        given = {}
        for part, question in QUESTIONS.items():
            answer = ask(question)
            if answer == "q":
                return
            given[part] = answer == "y"
        ratings[key(case)] = given
        RATINGS.write_text(json.dumps(ratings, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\nDone, thank you. Your answers are saved.")


if __name__ == "__main__":
    main()
