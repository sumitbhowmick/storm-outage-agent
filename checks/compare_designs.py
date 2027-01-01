"""Run four agents and one agent on the same storms, and compare quality, model calls, tokens and time.

Run: uv run checks/compare_designs.py            (stand-in: proves that the comparison works, says nothing about AI)
     uv run checks/compare_designs.py --gemini   (real model, uses GEMINI_API_KEY from .env)
"""
import argparse
import json
import os
import random
import tempfile
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver

from storm.agents.dispatch import DispatchLog
from storm.agents.model import JUDGE_MODEL, Gemini, StandIn
from storm.agents.planning import make_jobs
from storm.agents.procedures import CombinedSearch, KeywordSearch, load_passages
from storm.agents.schemas import Plan
from storm.agents.single import run_single_agent
from storm.agents.sources import check_sources
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import Report, make_world
from storm.finder import find_by_checking

ROOT = Path(__file__).parents[1]
CASES = json.loads((ROOT / "tests/cases/reports.json").read_text(encoding="utf-8"))
FIELDS = ("power_out", "wire_down", "medical_need", "gives_orders")
REPORTS = 10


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--storms", type=int, default=5)
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    model = Gemini(os.environ["GEMINI_API_KEY"]) if options.gemini else StandIn()
    judge = Gemini(os.environ["GEMINI_API_KEY"], JUDGE_MODEL, calls_per_minute=5) if options.gemini else StandIn()
    log = model.log if options.gemini else []
    passages = load_passages()
    text_of = {p.citation: p.text for p in passages}
    search = CombinedSearch(passages) if options.gemini else KeywordSearch(passages)
    first = make_world()
    names = ("reports", "right", "jobs", "first_plan", "fixed_rules", "steps", "fit", "calls", "tokens", "seconds")
    totals = {design: dict.fromkeys(names, 0) for design in ("Four agents", "One agent")}

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for seed in range(100, 100 + options.storms):
            world, truth = make_case(seed, first.grid, first.network)
            tools = Tools(make_server(world, search))
            for design, total in totals.items():
                counting, before = Counting(model), len(log)
                if design == "Four agents":
                    result = run_four(world, counting, tools, folder, seed)
                else:
                    result = run_single_agent(world, counting, tools)
                used = log[before:]
                read = {f["report"]: {field: f[field] for field in FIELDS} for f in result["facts"]}
                total["reports"] += len(truth)
                total["right"] += sum(read.get(id) == facts for id, facts in truth.items())
                total["jobs"] += {job["id"] for job in result["jobs"]} == right_jobs(world, truth)
                total["first_plan"] += result["first_plan_ok"]
                total["fixed_rules"] += "Crews were planned by fixed rules" in result["fallbacks"]
                total["calls"] += counting.calls
                total["tokens"] += sum(call["tokens_in"] + call["tokens_out"] for call in used)
                total["seconds"] += sum(call["seconds"] for call in used)
                for item in result["procedures"]:  # a separate judge looks at both, outside the count
                    if item["steps"]:
                        total["steps"] += len(item["steps"])
                        total["fit"] += sum(check_sources(judge, item["kind"], item["steps"], text_of) or [])

    n = options.storms
    print(f"{n} storms with {REPORTS} written reports each. Model: {model.model if options.gemini else 'stand-in, so quality figures mean nothing'}\n")
    print("| Measure | " + " | ".join(totals) + " |\n|---|---|---|")
    rows = {
        "Reports read fully right": lambda t: f"{t['right']} of {t['reports']}",
        "Storms with the right job list": lambda t: f"{t['jobs']} of {n}",
        "First plan followed every rule": lambda t: f"{t['first_plan']} of {n}",
        "Fixed rules had to take over": lambda t: f"{t['fixed_rules']} of {n}",
        "Safety steps whose source fits, by the AI judge": lambda t: f"{t['fit']} of {t['steps']}",
        "Model calls per storm": lambda t: f"{t['calls'] / n:.1f}",
        "Tokens per storm": lambda t: f"{t['tokens'] / n:,.0f}",
        "Model seconds per storm, added up": lambda t: f"{t['seconds'] / n:.1f}",
    }
    for name, value in rows.items():
        print(f"| {name} | " + " | ".join(value(total) for total in totals.values()) + " |")


if __name__ == "__main__":
    main()
