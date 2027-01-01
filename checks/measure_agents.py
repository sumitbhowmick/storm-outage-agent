"""Compare the real model with the simple stand-in on customer reports, and measure AI-written searches.

Run: uv run checks/measure_agents.py   (makes about 46 calls to the free tier, so it takes about 4 minutes)
"""
import json
import os
import statistics
from pathlib import Path

from dotenv import load_dotenv

from storm.agents.model import Gemini, ModelUnavailable, StandIn
from storm.agents.procedures import CombinedSearch, load_passages
from storm.agents.schemas import ReportFacts, SearchQuestions
from storm.agents.workflow import READER, SEARCHER

ROOT = Path(__file__).parents[1]
CASES = ROOT / "tests/cases"
FIELDS = ("power_out", "wire_down", "medical_need", "gives_orders")


def read_reports(model):
    cases = json.loads((CASES / "reports.json").read_text(encoding="utf-8"))
    right = dict.fromkeys(FIELDS, 0)
    perfect, mistakes = 0, []
    for case in cases:
        expected = {"power_out": case["power_out"]} | {field: case.get(field, False) for field in FIELDS[1:]}
        try:
            facts = model.ask(READER, f"<message>\n{case['text']}\n</message>", ReportFacts).model_dump()
        except ModelUnavailable as error:
            mistakes.append(f"{case['text'][:60]}: no answer, {error}")
            continue
        wrong = [f"{field}={facts[field]}" for field in FIELDS if facts[field] != expected[field]]
        for field in FIELDS:
            right[field] += facts[field] == expected[field]
        perfect += not wrong
        if wrong:
            mistakes.append(f"{case['text'][:60]}: {', '.join(wrong)}")
    return len(cases), right, perfect, mistakes


def search_with_model(model):
    cases = json.loads((CASES / "procedure_questions.json").read_text(encoding="utf-8"))
    search = CombinedSearch(load_passages())
    found = []
    for case in cases:
        questions = [case["question"], *model.ask(SEARCHER, case["question"], SearchQuestions).questions]
        lists = [search.search(question, 5) for question in questions]
        merged = list(dict.fromkeys(p.citation for rank in range(5) for results in lists for p in results[rank : rank + 1]))
        found.append(next((i for i, c in enumerate(merged, 1) if any(c.startswith(a) for a in case["accept"])), None))
    return len(cases), found, [case["question"] for case, place in zip(cases, found) if not place or place > 5]


def main():
    load_dotenv(ROOT / ".env")
    gemini = Gemini(os.environ["GEMINI_API_KEY"], calls_per_minute=14)
    print("| Reader | Fully right | " + " | ".join(FIELDS) + " |\n|---|---|---|---|---|---|")
    notes = []
    for name, model in (("Simple rules", StandIn()), (gemini.model, gemini)):
        total, right, perfect, mistakes = read_reports(model)
        print(f"| {name} | {perfect} of {total} | " + " | ".join(str(right[field]) for field in FIELDS) + " |")
        notes += [f"{name}: {m}" for m in mistakes]
    print("\nMistakes\n" + "\n".join(f"- {note}" for note in notes))
    total, found, missed = search_with_model(gemini)
    print(f"\nSearch with AI-written questions: {sum(bool(p and p <= 5) for p in found)} of {total} in the top 5, {sum(map(bool, found))} anywhere")
    print("Not in the top 5: " + "; ".join(missed))
    seconds = [call["seconds"] for call in gemini.log]
    print(f"\n{len(seconds)} calls, median {statistics.median(seconds):.1f} s, slowest {max(seconds):.1f} s")


if __name__ == "__main__":
    main()
