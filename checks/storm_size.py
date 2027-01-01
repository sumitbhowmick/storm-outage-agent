"""Trace storms of growing size with a stand-in that is as slow as the real model, and show what takes the time.

Run: uv run checks/storm_size.py   (less than a minute)
"""
import logging
import tempfile
import time
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from storm.agents.dispatch import DispatchLog
from storm.agents.model import StandIn
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import make_world
from storm.trace import report, span, start_recording

MODEL_SECONDS = 1.1  # the median of 90 calls to Gemini 3.5 Flash-Lite on 1 January 2027


class SlowStandIn(StandIn):
    def ask(self, instructions, content, answer):
        with span(f"model {answer.__name__}"):
            time.sleep(MODEL_SECONDS)
            return super().ask(instructions, content, answer)


def main():
    logging.disable(logging.WARNING)
    first, search = make_world(), KeywordSearch(load_passages())
    print("| Faults | Written reports | Jobs | Model calls | Seconds to a plan | At 12 calls a minute, at least |\n|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for faults in (2, 5, 10):
            world = make_world(faults, 2, first.grid, first.network)
            services = Services(world, SlowStandIn(), Tools(make_server(world, search)), DispatchLog(Path(folder) / f"{faults}.sqlite"))
            lines = start_recording()
            started = time.perf_counter()
            state = build_workflow(services, InMemorySaver()).invoke({"storm": "s"}, {"configurable": {"thread_id": "s"}})
            seconds = time.perf_counter() - started
            calls = sum(s["name"].startswith("model ") for s in lines.spans)
            written = sum(bool(r.text) for r in world.reports)
            print(f"| {faults} | {written} | {len(state['jobs'])} | {calls} | {seconds:.1f} | {calls * 5} s |", flush=True)
    print(f"\nThe largest storm in detail\n\n{report(lines.spans)}")


if __name__ == "__main__":
    main()
