"""Compare the real model with the simple stand-in on reports, sources and dispatcher changes, and measure AI-written searches.

Run: uv run checks/measure_agents.py --gemini   (about 90 calls, so it takes about 7 minutes on the free tier)
     uv run checks/measure_agents.py            (stand-in only, no key needed)
"""
import argparse
import json
import os
import statistics
from pathlib import Path

from dotenv import load_dotenv

from storm.agents.model import Gemini, ModelUnavailable, StandIn
from storm.agents.procedures import CombinedSearch, load_passages
from storm.agents.schemas import ChangeRequest, ReportFacts, SearchQuestions
from storm.agents.sources import check_sources
from storm.agents.prompts import CHANGE_READER, READER, SEARCHER, SOURCE_CHECKER
from storm.agents.workflow import crews_named
from storm.agents.world import Crew

ROOT = Path(__file__).parents[1]
CASES = ROOT / "tests/cases"
FIELDS = ("power_out", "wire_down", "medical_need", "gives_orders")


def read_reports(model, prompt=READER):
    cases = json.loads((CASES / "reports.json").read_text(encoding="utf-8"))
    right = dict.fromkeys(FIELDS, 0)
    perfect, mistakes = 0, []
    for case in cases:
        expected = {"power_out": case["power_out"]} | {field: case.get(field, False) for field in FIELDS[1:]}
        try:
            facts = model.ask(prompt, f"<message>\n{case['text']}\n</message>", ReportFacts).model_dump()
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


def check_fit(model, prompt=SOURCE_CHECKER):
    """One source at a time, so that one answer can't affect another."""
    cases = json.loads((CASES / "sources.json").read_text(encoding="utf-8"))
    text_of = {p.citation: p.text for p in load_passages()}
    counts = {"good kept": 0, "good": 0, "bad caught": 0, "bad": 0}
    mistakes = []
    for case in cases:
        answer = check_sources(model, case["job"], [{"text": case["step"], "citation": case["citation"]}], text_of, prompt)
        right = answer == [case["fits"]]
        counts["good" if case["fits"] else "bad"] += 1
        counts["good kept" if case["fits"] else "bad caught"] += right
        if not right:
            mistakes.append(f"{case['step']} ({case['citation']}): should be {'kept' if case['fits'] else 'dropped'}")
    return counts, mistakes


CREWS = [Crew(f"crew-{i}", "line", "", 5) for i in range(1, 7)]


def read_changes(model, prompt=CHANGE_READER):
    cases = json.loads((CASES / "changes.json").read_text(encoding="utf-8"))
    mistakes = []
    for case in cases:
        try:
            held = crews_named(model.ask(prompt, case["note"], ChangeRequest).do_not_use, CREWS)
        except ModelUnavailable:
            held = None
        if held != case["do_not_use"]:
            mistakes.append(f"{case['note']}: {held}")
    return len(cases), mistakes


def search_with_model(model, prompt=SEARCHER):
    cases = json.loads((CASES / "procedure_questions.json").read_text(encoding="utf-8"))
    search = CombinedSearch(load_passages())
    found = []
    for case in cases:
        questions = [case["question"], *model.ask(prompt, case["question"], SearchQuestions).questions]
        lists = [search.search(question, 5) for question in questions]
        merged = list(dict.fromkeys(p.citation for rank in range(5) for results in lists for p in results[rank : rank + 1]))
        found.append(next((i for i, c in enumerate(merged, 1) if any(c.startswith(a) for a in case["accept"])), None))
    return len(cases), found, [case["question"] for case, place in zip(cases, found) if not place or place > 5]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true")
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    readers = {"Simple rules": StandIn()}
    if options.gemini:
        gemini = Gemini(os.environ["GEMINI_API_KEY"])
        readers[gemini.model] = gemini
    print("| Model | Reports fully right | Good sources kept | Bad sources caught | Dispatcher changes right |\n|---|---|---|---|---|")
    notes = []
    for name, model in readers.items():
        reports, _, perfect, wrong_reports = read_reports(model)
        fit, wrong_sources = check_fit(model)
        changes, wrong_changes = read_changes(model)
        print(
            f"| {name} | {perfect} of {reports} | {fit['good kept']} of {fit['good']} | {fit['bad caught']} of {fit['bad']} "
            f"| {changes - len(wrong_changes)} of {changes} |"
        )
        notes += [f"{name}: {m}" for m in wrong_reports + wrong_sources + wrong_changes]
    print("\nMistakes\n" + "\n".join(f"- {note}" for note in notes))
    if options.gemini:
        total, found, missed = search_with_model(gemini)
        print(f"\nSearch with AI-written questions: {sum(bool(p and p <= 5) for p in found)} of {total} in the top 5, {sum(map(bool, found))} anywhere")
        print("Not in the top 5: " + "; ".join(missed))
        seconds = [call["seconds"] for call in gemini.log]
        print(f"\n{len(seconds)} calls, median {statistics.median(seconds):.1f} s, slowest {max(seconds):.1f} s")


if __name__ == "__main__":
    main()
