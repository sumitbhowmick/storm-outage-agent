"""Run every eval, compare the scores with the run before, and keep them in web/evals.jsonl. The page web/evals.html shows them over time.

Run: uv run checks/evals.py             (simple rules: free, and the same result every time. Under a minute)
     uv run checks/evals.py --gemini    (real model: about 95 calls, so about 8 minutes on the free tier)
     uv run checks/evals.py --check     (save nothing, and fail if a score is lower than in the last saved run. GitHub does this on every change)
Commit your change first, so that the saved version is the one that was measured.
"""
import argparse
import hashlib
import json
import logging
import os
import statistics
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from measure_agents import check_fit, read_changes, read_reports, search_with_model
from measure_finder import score
from measure_search import QUESTIONS, first_right

from storm.agents.dispatch import DispatchLog
from storm.agents.model import Gemini, ModelUnavailable, StandIn
from storm.agents.planning import problems_in
from storm.agents.procedures import CombinedSearch, KeywordSearch, load_passages
from storm.agents.schemas import Plan
from storm.agents.sources import check_many
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, _jobs, build_workflow, config_for
from storm.agents.world import make_world
from storm.finder import find_by_checking
from storm.settings import load_settings
from storm.simulator import make_storm

ROOT = Path(__file__).parents[1]
HISTORY = ROOT / "web/evals.jsonl"
CASES = ROOT / "tests/cases"
FILES = {  # the test cases behind each score. A score is compared only with an earlier one on the same cases
    "reports": "reports.json", "good sources": "sources.json", "bad sources": "sources.json", "changes": "changes.json",
    "rules": "procedure_questions.json", "ai searches": "procedure_questions.json", "person": "source_ratings_round_2.json",
}  # fmt: skip
NAMES = {
    "reports": "Customer reports read fully right", "good sources": "Good sources kept", "bad sources": "Bad sources caught",
    "changes": "Dispatcher changes understood", "rules": "Right rule found, without AI", "ai searches": "Right rule found, with searches by the model",
    "person": "Source check agrees with a person", "plans": "Plans that follow every rule", "faults": "Visible faults found",
}  # fmt: skip


class Stopped(Exception):
    """The model didn't answer. This isn't a ModelUnavailable, which the evals would count as a wrong answer."""


class Strict:
    """A score is worth saving only if the model answered every case."""

    def __init__(self, model):
        self.model = model

    def ask(self, *question):
        try:
            return self.model.ask(*question)
        except ModelUnavailable as error:
            raise Stopped(str(error)) from error


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()[:8]


def result(name: str, right: int, of: int, wrong=(), cases: str = "") -> dict:
    return {name: {"right": right, "of": of, "cases": cases or fingerprint((CASES / FILES[name]).read_text(encoding="utf-8")), "wrong": list(wrong)}}


def case_of(mistake: str) -> str:
    return mistake.rsplit(": ", 1)[0]


def reports(model, settings):
    total, _, right, mistakes = read_reports(model, settings.prompt("reader"))
    return result("reports", right, total, map(case_of, mistakes))


def sources(model, settings):
    counts, mistakes = check_fit(model, settings.prompt("source_checker"))
    wrong = {end: [case_of(m) for m in mistakes if m.endswith(end)] for end in ("kept", "dropped")}
    return result("good sources", counts["good kept"], counts["good"], wrong["kept"]) | result("bad sources", counts["bad caught"], counts["bad"], wrong["dropped"])


def changes(model, settings):
    total, mistakes = read_changes(model, settings.prompt("change_reader"))
    return result("changes", total - len(mistakes), total, map(case_of, mistakes))


def ai_searches(model, settings):
    total, places, missed = search_with_model(model, settings.prompt("searcher"))
    return result("ai searches", total - len(missed), total, missed)


def person(model, settings):
    """One call for 16 steps that a person rated. Both must agree on whether the source fits."""
    cases = json.loads((CASES / "sources-round-2.json").read_text(encoding="utf-8"))
    rated = json.loads((CASES / FILES["person"]).read_text(encoding="utf-8"))
    steps = [{"kind": c["job"], "text": c["step"], "citation": c["citation"]} for c in cases]
    fits = check_many(model, steps, {p.citation: p.text for p in load_passages()}, settings.prompt("source_checker"))
    answers = [rated[f"{c['citation']} | {c['step']}"] for c in cases]
    wrong = [c["step"] for c, fit, a in zip(cases, fits, answers) if fit != (a["says"] and a["same_work"])]
    return result("person", len(cases) - len(wrong), len(cases), wrong)


def rules(model, settings):
    search = CombinedSearch(load_passages())
    places = [first_right(search.search(q["question"]), q["accept"]) for q in QUESTIONS]
    return result("rules", sum(map(bool, places)), len(places), [q["question"] for q, place in zip(QUESTIONS, places) if not place])


def plans_and_faults(model, settings):
    first, search, wrong = make_world(), KeywordSearch(load_passages()), []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for seed in range(10):
            world = make_world(5, seed, first.grid, first.network)
            services = Services(world, model, Tools(make_server(world, search)), DispatchLog(Path(folder) / f"{seed}.sqlite"), settings)
            state = build_workflow(services, InMemorySaver()).invoke({"storm": f"s{seed}"}, config_for(f"s{seed}", settings))
            if problems_in(Plan(**state["plan"]), _jobs(state), world.crews, set()):
                wrong.append(f"storm {seed}")
    storms = [make_storm(first.grid, first.network, 3, seed) for seed in range(200)]
    scores = [score(first.network, s, find_by_checking(first.network, [a.home for a in s.alerts], s.ping)) for s in storms]
    found, real, _ = (sum(column) for column in zip(*scores))
    return result("plans", 10 - len(wrong), 10, wrong, "storms 0 to 9") | result("faults", found, real, cases="200 storms")


def version() -> str:
    def git(*words):
        return subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

    return git("rev-parse", "--short=7", "HEAD") + (" with changes" if git("status", "--porcelain", "--untracked-files=no", "--", "src", "checks", "tests", "settings.toml", ":!checks/results") else "")


def run(key: str | None) -> dict:
    settings = load_settings()
    model = Gemini.from_settings(key, settings) if key else StandIn()
    about = settings.for_trace()
    entry = {
        "at": f"{datetime.now(UTC):%Y-%m-%dT%H:%MZ}", "version": version(), "kind": "real" if key else "simple rules",
        "asked": settings.model if key else "", "settings": about["settings"],
        "prompts": fingerprint(json.dumps({k: v for k, v in about.items() if k.startswith("prompt.")}, sort_keys=True)), "scores": {},
    }  # fmt: skip
    parts = (reports, sources, changes, person, ai_searches) if key else (reports, sources, changes, rules, plans_and_faults)
    for part in parts:
        try:
            entry["scores"] |= part(Strict(model) if key else model, settings)
            print(f"{part.__name__.replace('_', ' ')}: done", flush=True)
        except Stopped as problem:
            entry["note"] = "Stopped early, because the model didn't answer. Scores that were not finished are left out."
            print(f"{part.__name__}: stopped. {problem}", flush=True)
            break
    if key:
        entry["answered"] = ", ".join(sorted(model.answered))
        entry |= used(model.log)
    return entry


def used(log: list[dict]) -> dict:
    seconds = [call["seconds"] for call in log]
    return {
        "calls": len(log), "seconds": round(sum(seconds), 1), "usual seconds": round(statistics.median(seconds), 2) if seconds else None,
        "tokens in": sum(c["tokens_in"] for c in log), "tokens out": sum(c["tokens_out"] for c in log),
    }  # fmt: skip


def compared_designs(runs: list[dict]) -> dict:
    """Four agents against one, from the raw results of compare_designs.py."""
    found = {}
    for design in dict.fromkeys(r["design"] for r in runs):
        mine = [r for r in runs if r["design"] == design]
        judged = [fits for r in mine for part in r.get("judged", []) for fits in (part["fits"] if isinstance(part, dict) else [part])]  # older results are grouped by job
        steps = {(r["seed"], p["kind"]) for r in mine for p in r["procedures"] if p["steps"] and p["kind"] in r["kinds"]}
        found[design] = {
            "storms": len(mine), "reports": [sum(r["right"] for r in mine), sum(r["reports"] for r in mine)],
            "jobs": [sum(r["right_jobs"] for r in mine), len(mine)], "first plan": [sum(r["first_plan_ok"] for r in mine), len(mine)],
            "kinds": [len(steps), sum(len(r["kinds"]) for r in mine)], "sources": [sum(judged), len(judged)],
            **{name: round(sum(r[name] for r in mine) / len(mine), 1) for name in ("calls", "tokens", "seconds")},
        }  # fmt: skip
    return found


def history() -> list[dict]:
    return [json.loads(line) for line in HISTORY.read_text(encoding="utf-8").splitlines()] if HISTORY.exists() else []


def before(entry: dict, name: str, earlier: list[dict]) -> dict | None:
    """The last score of the same measure, on the same cases, with the same kind of model."""
    cases = entry["scores"][name]["cases"]
    same = [e["scores"][name] for e in earlier if e["kind"] == entry["kind"] and e.get("scores", {}).get(name, {}).get("cases") == cases]
    return same[-1] if same else None


def drops(entry: dict, earlier: list[dict]) -> list[str]:
    found = []
    for name, now in entry["scores"].items():
        old = before(entry, name, earlier)
        if old and now["right"] < old["right"]:
            new = [case for case in now["wrong"] if case not in old["wrong"]] if old["wrong"] else []
            found.append(f"{NAMES[name]}: {old['right']} before, now {now['right']} of {now['of']}" + (" (one case can be chance, so check the next run)" if entry["kind"] == "real" and old["right"] - now["right"] == 1 else "") + "".join(f"\n  - newly wrong: {case}" for case in new))
    return found


def report(entry: dict, earlier: list[dict]) -> str:
    rows = []
    for name, now in entry["scores"].items():
        old = before(entry, name, earlier)
        rows.append(f"| {NAMES[name]} | {now['right']} of {now['of']} | {old['right'] if old else 'no earlier run on these cases'} |")
    lower = drops(entry, earlier)
    return "\n".join([
        f"Evals of version {entry['version']}, {entry.get('answered') or entry['kind']}, settings {entry['settings']}\n",
        "| Measure | Now | Before |\n|---|---|---|", *rows, "",
        *([f"WARNING: {len(lower)} lower than before"] + [f"- {line}" for line in lower] if lower else ["No score is lower than before."]),
    ])  # fmt: skip


def save(entry: dict):
    with HISTORY.open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    logging.disable(logging.WARNING)
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run every eval and compare it with the run before.")
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    entry, earlier = run(os.environ["GEMINI_API_KEY"] if options.gemini else None), history()
    text = report(entry, earlier)
    print("\n" + text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):  # GitHub shows this on the page of the run
        Path(summary).write_text(text + "\n", encoding="utf-8")
    if options.check:
        sys.exit(1 if drops(entry, earlier) else 0)
    if entry["scores"]:
        save(entry)
        print(f"\nSaved in {HISTORY.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
