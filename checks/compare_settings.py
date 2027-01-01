"""Run the same storms with the settings in use and with a change, and compare quality, time and tokens.

Run: uv run checks/compare_settings.py passages=8                 (simple rules that are as slow as the real model, about a minute)
     uv run checks/compare_settings.py passages=8 tries=2 --gemini (needs GEMINI_API_KEY. About 25 calls for each storm and setting)
Each result is added to runs.jsonl, with every setting that was used.
"""
import argparse
import json
import logging
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from measure_search import QUESTIONS, first_right

from storm.agents.dispatch import DispatchLog
from storm.agents.model import Gemini, StandIn
from storm.agents.procedures import ROOT, CombinedSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow, config_for
from storm.agents.world import OUT_TEXTS, make_world
from storm.settings import change, load_settings
from storm.trace import agents_in, start_recording

# What a careful person reads in each made-up message: power out, fallen wire, medical equipment.
MEANING = dict(zip(OUT_TEXTS, [("yes", False, False)] * 4 + [("yes", True, False), ("yes", False, True), ("unclear", False, False)]))


class SlowStandIn(StandIn):
    seconds = 1.1  # the median of 90 calls to the real model


def measure(settings, storms, first, search, gemini_key, folder) -> dict:
    lines, seconds, read, right, fallbacks, first_plans = start_recording(), [], 0, 0, 0, 0
    model = Gemini.from_settings(gemini_key, settings) if gemini_key else SlowStandIn()
    for seed in storms:
        world = make_world(5, seed, first.grid, first.network)
        log = DispatchLog(Path(folder) / f"{settings.version()}-{seed}.sqlite")
        workflow = build_workflow(Services(world, model, Tools(make_server(world, search)), log, settings), InMemorySaver())
        started = time.perf_counter()
        state = workflow.invoke({"storm": f"s{seed}"}, config_for(f"s{seed}", settings))
        seconds.append(time.perf_counter() - started)
        text_of = {r.id: r.text for r in world.reports if r.text}
        for fact in state["facts"]:
            if fact["report"] in text_of:
                read += 1
                right += (fact["power_out"], fact["wire_down"], fact["medical_need"]) == MEANING[text_of[fact["report"]]]
        fallbacks += len(state.get("fallbacks", []))
        first_plans += state.get("plan_attempts") == 1 and not state["plan_problems"]
    places = [first_right(search.search(q["question"], settings.passages), q["accept"]) for q in QUESTIONS]
    agents = agents_in(lines.spans)
    total = {key: sum(a[key] for a in agents) for key in ("calls", "retries", "failed", "waited", "tokens_in", "tokens_out", "prompts")}
    return {
        "reports read right": f"{right} of {read}",
        "right rule among the passages": f"{sum(map(bool, places))} of {len(places)}",
        "plans right the first time": f"{first_plans} of {len(storms)}",
        "fallbacks used": fallbacks,
        "seconds to a plan": round(sum(seconds) / len(seconds), 1),
        "seconds waited for the limit": round(total["waited"], 1),
        "model calls": total["calls"],
        "retries": total["retries"],
        "tokens in": total["tokens_in"] or f"about {total['prompts']}",
        "tokens out": total["tokens_out"] or "not available",
    }


def main():
    logging.disable(logging.WARNING)
    parser = argparse.ArgumentParser(description="Compare the settings in use with a change.")
    parser.add_argument("change", nargs="+", metavar="NAME=VALUE")
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--storms", type=int, default=3)
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    now = load_settings()
    other = change(now, dict(item.split("=", 1) for item in options.change))
    first, search = make_world(), CombinedSearch(load_passages())
    key = os.environ["GEMINI_API_KEY"] if options.gemini else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        results = [measure(s, range(2, 2 + options.storms), first, search, key, folder) for s in (now, other)]
    with (ROOT / "runs.jsonl").open("a") as file:
        for settings, result in zip((now, other), results):
            file.write(json.dumps({"at": f"{datetime.now():%Y-%m-%d %H:%M}", "real model": bool(key), **settings.for_trace(), "result": result}) + "\n")
    print(f"{options.storms} storms of 5 faults, {'real model' if key else 'simple rules, as slow as the real model'}\n")
    print(f"| | {now.version()}, in use | {other.version()}, {' '.join(options.change)} |\n|---|---|---|")
    for name in results[0]:
        print(f"| {name} | {results[0][name]} | {results[1][name]} |")


if __name__ == "__main__":
    main()
