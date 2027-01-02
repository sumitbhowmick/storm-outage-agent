"""Compare a person's ratings of 16 safety steps with the expected answers and with two AI models.

Run: uv run checks/compare_ratings.py            (uses saved AI answers only)
     uv run checks/compare_ratings.py --gemini   (4 calls in all; answers are saved, so a limit only delays the rest)
"""
import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

from storm.agents.model import GEMINI_MODEL, JUDGE_MODEL, Gemini, ModelUnavailable
from storm.agents.procedures import ROOT, load_passages
from storm.agents.sources import JOBS, check_many

CASES = ROOT / "tests/cases"
SAVED = Path(__file__).parent / "results/ratings-round-2.json"
PARTS = {"says": "The rule says everything the step says", "same_work": "The rule is about the same kind of work"}

# The same two questions that the person answered, in the same words.
RATER = """You check whether a rule really supports a safety step written for a repair crew. Answer two separate questions for each numbered step,
from the text given only.
1. says: Does the rule say everything that the step says? If the step changes, reverses or adds something, the answer is false.
2. same_work: Is the rule about the same kind of work and equipment as the job?
Give a short reason first."""


class Rating(BaseModel):
    number: int
    reason: str
    says: bool
    same_work: bool


class Ratings(BaseModel):
    ratings: list[Rating]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true")
    options = parser.parse_args()
    cases = json.loads((CASES / "sources-round-2.json").read_text(encoding="utf-8"))
    person = json.loads((CASES / "source_ratings_round_2.json").read_text(encoding="utf-8"))
    person = [person[f"{c['citation']} | {c['step']}"] for c in cases]
    text_of = {p.citation: p.text for p in load_passages()}
    saved = json.loads(SAVED.read_text(encoding="utf-8")) if SAVED.exists() else {}
    if options.gemini:
        load_dotenv(ROOT / ".env")
        listed = "\n\n".join(
            f"{i}. Job: {JOBS[c['job']]}\n   Step: {c['step']}\n   Rule: {' '.join(text_of[c['citation']].split())}" for i, c in enumerate(cases, 1)
        )
        for name in (GEMINI_MODEL, JUDGE_MODEL):
            model = Gemini(os.environ["GEMINI_API_KEY"], name, timeout_seconds=120 if name == JUDGE_MODEL else 30)  # the judge thinks longer
            if f"{name}, two questions" not in saved:
                try:
                    answers = {r.number: r.model_dump() for r in model.ask(RATER, listed, Ratings).ratings}
                    if set(answers) == set(range(1, len(cases) + 1)):
                        saved[f"{name}, two questions"] = [answers[i] for i in range(1, len(cases) + 1)]
                    else:
                        print(f"{name}: incomplete answer, not saved")
                except ModelUnavailable as error:
                    print(f"{name}: no answer ({str(error)[:200]})")
            if f"{name}, as used in the workflow" not in saved:
                fits = check_many(model, [{"kind": c["job"], "text": c["step"], "citation": c["citation"]} for c in cases], text_of)
                if fits:
                    saved[f"{name}, as used in the workflow"] = fits
                else:
                    print(f"{name}: no answer as used in the workflow")
            if model.answered:
                print(f"{name}: answered by {', '.join(model.answered)}, {[round(c['seconds'], 1) for c in model.log]} seconds")
            SAVED.write_text(json.dumps(saved, indent=1), encoding="utf-8")

    def both(rating):
        return rating["says"] and rating["same_work"]

    everyone = {"Expected answers": cases, **{k: v for k, v in saved.items() if k.endswith("two questions")}}
    print("\n| Compared with the person | " + " | ".join(PARTS.values()) + " | Both together |\n|---|---|---|---|")
    for name, ratings in everyone.items():
        parts = [sum(a[p] == b[p] for a, b in zip(person, ratings)) for p in PARTS]
        print(f"| {name} | {parts[0]} of {len(cases)} | {parts[1]} of {len(cases)} | {sum(both(a) == both(b) for a, b in zip(person, ratings))} of {len(cases)} |")
    for name, fits in saved.items():
        if name.endswith("workflow"):
            print(f"| {name} | | | {sum(both(a) == b for a, b in zip(person, fits))} of {len(cases)} |")
    print("\nWhere they differ (says, same work):")
    for i, case in enumerate(cases):
        views = {"person": person[i], **{name: ratings[i] for name, ratings in everyone.items()}}
        decisions = {name: fits[i] for name, fits in saved.items() if name.endswith("workflow")}
        if len({(v["says"], v["same_work"]) for v in views.values()}) > 1 or any(fits != both(person[i]) for fits in decisions.values()):
            print(f"\n- {case['step']} ({case['citation']}, job: {case['job']})\n  Rule: {' '.join(text_of[case['citation']].split())}")
            for name, v in views.items():
                print(f"  {name}: {'yes' if v['says'] else 'no'}, {'yes' if v['same_work'] else 'no'}  {v.get('reason', '')}")
            for name, fits in decisions.items():
                print(f"  {name}: {'fits' if fits else 'does not fit'}")


if __name__ == "__main__":
    main()
