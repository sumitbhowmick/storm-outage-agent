"""Run one storm from the first alert to your approval, in the terminal.

Run: uv run python -m storm.agents.run           (needs GEMINI_API_KEY in .env)
     uv run python -m storm.agents.run --stand-in (no key, simple rules instead of AI)
"""
import argparse
import logging
import os
import sqlite3
import sys

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from storm.agents.dispatch import DispatchLog
from storm.agents.model import GEMINI_MODEL, Gemini, StandIn
from storm.agents.procedures import ROOT, CombinedSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import make_world
from storm.trace import RECORDING, start_recording


def show(state):
    jobs = {job["id"]: job for job in state["jobs"]}
    print("\nPROPOSED PLAN")
    for a in state["plan"]["assignments"]:
        job = jobs[a["job"]]
        critical = f" [{', '.join(job['critical'])}]" if job["critical"] else ""
        print(f"  {a['crew']}: {job['task']}, {job['homes']} homes{critical}. {a['reason']}")
    for name in state["plan"]["waiting"]:
        print(f"  waiting: {jobs[name]['task']}, {jobs[name]['homes']} homes")
    if state.get("unavailable"):
        print(f"  not used: {', '.join(state['unavailable'])}")
    print("\nSAFETY STEPS")
    for item in state["procedures"]:
        print(f"  {item['kind']}")
        for step in item["steps"]:
            print(f"    - {step['text']} ({step['citation']})")
    print("\nFOR A PERSON TO FOLLOW UP")
    for item in state["follow_ups"] or ["nothing"]:
        print(f"  {item}")
    for note in state.get("fallbacks", []):
        print(f"  Note: {note}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    logging.disable(logging.WARNING)
    parser = argparse.ArgumentParser(description="Run one storm up to your approval.")
    parser.add_argument("--stand-in", action="store_true", help="use simple rules instead of an AI model")
    parser.add_argument("--trace", action="store_true", help="record how long each step takes")
    parser.add_argument("--faults", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2)
    options = parser.parse_args()

    if options.trace:
        start_recording(RECORDING)
    load_dotenv(ROOT / ".env")
    key = os.environ.get("GEMINI_API_KEY")
    if not options.stand_in and not key:
        sys.exit("Put GEMINI_API_KEY in .env, or add --stand-in to run without a model.")
    model = StandIn() if options.stand_in else Gemini(key, os.environ.get("GEMINI_MODEL", GEMINI_MODEL))

    world = make_world(options.faults, options.seed)
    saver = SqliteSaver(sqlite3.connect(ROOT / "state.sqlite", check_same_thread=False))
    tools = Tools(make_server(world, CombinedSearch(load_passages())))
    workflow = build_workflow(Services(world, model, tools, DispatchLog(ROOT / "sent.sqlite")), saver)
    storm = f"faults-{options.faults}-seed-{options.seed}-{'stand-in' if options.stand_in else 'gemini'}"
    config = {"configurable": {"thread_id": storm}}

    waiting = workflow.get_state(config)
    state = waiting.values if waiting.interrupts else workflow.invoke({"storm": storm}, config)
    while workflow.get_state(config).interrupts:
        show(state)
        answer = input("\nApprove? yes / stop / or say what to change: ").strip()
        action = {"yes": "approve", "stop": "stop"}.get(answer.lower(), "change")
        state = workflow.invoke(Command(resume={"action": action, "by": "dispatcher", "note": answer}), config)
    print("\nPUBLIC UPDATE (draft)\n ", state.get("update", "none"))
    if isinstance(model, Gemini):
        tokens = [sum(call[k] for call in model.log) for k in ("tokens_in", "tokens_out")]
        print(f"\n{len(model.log)} model calls, {tokens[0]:,} tokens in, {tokens[1]:,} out")


if __name__ == "__main__":
    main()
