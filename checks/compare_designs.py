"""Run four agents and one agent on the same storms, and compare quality, model calls, tokens and time.

Run: uv run checks/compare_designs.py            (stand-in: proves that the comparison works, says nothing about AI)
     uv run checks/compare_designs.py --gemini   (real model, uses GEMINI_API_KEY from .env)

Real results are saved after each storm in checks/results/designs.json. If a daily limit stops the run, run it again later:
it continues with the storms and judgements that are missing, and never counts a run that hit the limit.
"""
import argparse
import json
import os
import random
import random
import tempfile
from datetime import UTC, datetime
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv
from evals import compared_designs, history, save, version
from langgraph.checkpoint.memory import InMemorySaver

from storm.agents.dispatch import DispatchLog
from storm.agents.model import JUDGE_MODEL, Gemini, StandIn
from storm.agents.planning import make_jobs
from storm.agents.procedures import CombinedSearch, KeywordSearch, load_passages
from storm.agents.schemas import Plan
from storm.agents.single import run_single_agent
from storm.agents.sources import check_many
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import Report, make_world
from storm.finder import find_by_checking
from storm.settings import load_settings

ROOT = Path(__file__).parents[1]
CASES = json.loads((ROOT / "tests/cases/reports.json").read_text(encoding="utf-8"))
FIELDS = ("power_out", "wire_down", "medical_need", "gives_orders")
REPORTS = 10
DESIGNS = ("Four agents", "One agent")
RESULTS = ROOT / "checks/results/designs.json"


class Counting:
    """Pass questions on to the model and count them."""

    def __init__(self, model):
        self.model, self.calls, self.plans = model, 0, 0

    def ask(self, instructions, content, answer):
        self.calls += 1
        self.plans += answer is Plan
        return self.model.ask(instructions, content, answer)


def make_case(seed, grid, network):
    """A storm with ten test reports from fitting homes: a report of no power comes from a dark home."""
    world = make_world(faults=4, seed=seed, grid=grid, network=network)
    rng = random.Random(seed)
    dark = sorted(world.storm.dark_homes)
    lit = sorted(grid.homes - world.storm.dark_homes) or dark
    chosen = rng.sample(CASES, REPORTS)
    reports = [Report(f"report-{i}", rng.choice(dark if c["power_out"] == "yes" else lit), c["text"]) for i, c in enumerate(chosen, 1)]
    truth = {f"report-{i}": {field: c.get(field, False) for field in FIELDS} for i, c in enumerate(chosen, 1)}
    return replace(world, reports=reports), truth


def right_jobs(world, truth):
    homes = {r.id: r.home for r in world.reports}
    called = [homes[id] for id, facts in truth.items() if facts["power_out"] == "yes"]
    suspects = find_by_checking(world.network, [a.home for a in world.storm.alerts] + called, world.storm.ping)
    return {job.id for job in make_jobs(world, suspects, {homes[id] for id, facts in truth.items() if facts["wire_down"]})}


def run_four(world, model, tools, folder, seed):
    services = Services(world, model, tools, DispatchLog(Path(folder) / f"{seed}.sqlite"))
    state = build_workflow(services, InMemorySaver()).invoke({"storm": str(seed)}, {"configurable": {"thread_id": str(seed)}})
    by_rules = "Crews were planned by fixed rules" in state.get("fallbacks", [])
    return state | {"first_plan_ok": model.plans == 1 and not by_rules}


def run_one(design, world, truth, model, tools, folder, seed):
    """Run one design on one storm and return what is needed for the table."""
    counting = Counting(model)
    calls_before, failures_before = len(getattr(model, "log", [])), len(getattr(model, "failures", []))
    if design == "Four agents":
        result = run_four(world, counting, tools, folder, seed)
    else:
        result = run_single_agent(world, counting, tools)
    used = getattr(model, "log", [])[calls_before:]
    read = {f["report"]: {field: f[field] for field in FIELDS} for f in result["facts"]}
    return {
        "seed": seed,
        "design": design,
        "reports": len(truth),
        "right": sum(read.get(id) == facts for id, facts in truth.items()),
        "misread": {id: read.get(id) for id, facts in truth.items() if read.get(id) != facts},
        "right_jobs": {job["id"] for job in result["jobs"]} == right_jobs(world, truth),
        "first_plan_ok": result["first_plan_ok"],
        "plan_problems": result.get("all_plan_problems", []),
        "kinds": sorted({job["task"] for job in result["jobs"]}),
        "fallbacks": list(result.get("fallbacks", [])),
        "procedures": [{"kind": item["kind"], "steps": [s for s in item["steps"] if not s.get("always")]} for item in result["procedures"]],  # only what the model wrote
        "calls": counting.calls,
        "tokens": sum(call["tokens_in"] + call["tokens_out"] for call in used),
        "seconds": round(sum(call["seconds"] for call in used), 1),
        "failures": [text[:120] for text in getattr(model, "failures", [])[failures_before:]],
    }


def judge_all(runs, judge, text_of) -> bool:
    """Let a separate model judge every source, in one mixed list, so that it can't see which design wrote a step.

    One or two calls for everything, because the judge's free limit is 20 calls a day and failed tries count too.
    """
    listed = [(run, step | {"kind": item["kind"]}) for run in runs for item in run["procedures"] for step in item["steps"]]
    random.Random(1).shuffle(listed)
    judged = []
    for start in range(0, len(listed), 60):
        fits = check_many(judge, [step for _, step in listed[start : start + 60]], text_of)
        if fits is None:
            return False
        judged += fits
    for run in runs:
        run["judged"] = [fit for (owner, _), fit in zip(listed, judged) if owner is run]
    return True


def table(runs, name):
    print(f"Model: {name}. {REPORTS} written reports in each storm.\n")
    print("| Measure | " + " | ".join(DESIGNS) + " |\n|---|---|---|")
    rows = {
        "Storms": lambda r: len(r),
        "Reports read fully right": lambda r: f"{sum(x['right'] for x in r)} of {sum(x['reports'] for x in r)}",
        "Storms with the right job list": lambda r: f"{sum(x['right_jobs'] for x in r)} of {len(r)}",
        "First plan followed every rule": lambda r: f"{sum(x['first_plan_ok'] for x in r)} of {len(r)}",
        "Fixed rules had to take over": lambda r: f"{sum('Crews were planned by fixed rules' in x['fallbacks'] for x in r)} of {len(r)}",
        "Kinds of job with at least one safety step": lambda r: f"{sum(sum(bool(p['steps']) for p in x['procedures'] if p['kind'] in x['kinds']) for x in r)} of {sum(len(x['kinds']) for x in r)}",
        "Safety steps whose source fits, by the AI judge": lambda r: f"{sum(sum(x['judged']) for x in r if 'judged' in x)} of {sum(len(x['judged']) for x in r if 'judged' in x)} ({sum('judged' in x for x in r)} storms judged)",
        "Model calls per storm": lambda r: f"{sum(x['calls'] for x in r) / len(r):.1f}",
        "Tokens per storm": lambda r: f"{sum(x['tokens'] for x in r) / len(r):,.0f}",
        "Model seconds per storm, added up": lambda r: f"{sum(x['seconds'] for x in r) / len(r):.1f}",
    }
    for label, value in rows.items():
        print(f"| {label} | " + " | ".join(str(value([x for x in runs if x["design"] == d])) for d in DESIGNS) + " |")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--storms", type=int, default=5)
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    if options.gemini:
        model = Gemini(os.environ["GEMINI_API_KEY"])
        judge = Gemini(os.environ["GEMINI_API_KEY"], JUDGE_MODEL, calls_per_minute=5, timeout_seconds=240, tries=1)
        runs = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else []
    else:
        model, judge, runs = StandIn(), StandIn(), []
    passages = load_passages()
    text_of = {p.citation: p.text for p in passages}
    search = CombinedSearch(passages) if options.gemini else KeywordSearch(passages)
    first = make_world()

    def keep():
        if options.gemini:
            RESULTS.parent.mkdir(exist_ok=True)
            RESULTS.write_text(json.dumps(runs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    stopped = False
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for seed in range(100, 100 + options.storms):
            world, truth = make_case(seed, first.grid, first.network)
            tools = Tools(make_server(world, search))
            for design in DESIGNS:
                if stopped or any(r["seed"] == seed and r["design"] == design for r in runs):
                    continue
                before = len(getattr(model, "failures", []))
                run = run_one(design, world, truth, model, tools, folder, seed)
                if any("PerDay" in text for text in getattr(model, "failures", [])[before:]):
                    print(f"The daily limit was reached during storm {seed}. That run is not counted.", flush=True)
                    stopped = True
                    continue
                runs.append(run)
                keep()
                print(f"storm {seed}, {design}: {run['right']} of {run['reports']} reports right, {run['calls']} calls", flush=True)
    if any("judged" not in run for run in runs):
        if judge_all(runs, judge, text_of):
            keep()
        else:
            print(f"The judge was not available: {getattr(judge, 'failures', ['?'])[-1][:700]}", flush=True)
    print()
    table(runs, model.model if options.gemini else "stand-in, so quality figures mean nothing")
    designs = compared_designs(runs)
    if options.gemini and not stopped and all("judged" in r for r in runs) and all(e.get("designs") != designs for e in history()):
        save({
            "at": f"{datetime.now(UTC):%Y-%m-%dT%H:%MZ}", "version": version(), "kind": "real", "asked": model.model, "answered": ", ".join(sorted(model.answered)),
            "judge": ", ".join(sorted(judge.answered)) or judge.model, "settings": load_settings().version(), "designs": designs,
        })  # fmt: skip
        print("\nSaved in web/evals.jsonl")


if __name__ == "__main__":
    main()
