"""Show how quality, delay and cost change as a storm grows. Uses a stand-in, so quality here is that of the code and rules.

Run: uv run checks/storm_growth.py   (about a minute)
"""
import logging
import tempfile
import time
from pathlib import Path
from statistics import mean

from langgraph.checkpoint.memory import InMemorySaver
from measure_finder import score

from storm.agents.dispatch import DispatchLog
from storm.agents.model import StandIn
from storm.agents.planning import Job, problems_in
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.schemas import Plan
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import make_world
from storm.finder import find_by_checking
from storm.settings import Settings

SEEDS = range(40)
CALLS_A_MINUTE = 12  # the free tier of Gemini 3.5 Flash-Lite
TOKENS_A_CALL = 430  # four real storms: 35,230 tokens in 82 calls
DOLLARS_A_MILLION = 2.50  # the price of output. Input costs less, so the real cost is lower


class Counting(StandIn):
    calls = 0

    def ask(self, *request):
        self.calls += 1
        return super().ask(*request)


def main():
    logging.disable(logging.WARNING)
    first, search = make_world(), KeywordSearch(load_passages())
    print("| Faults | Visible faults found | Plans that follow every rule | Dark homes with a crew on the way | Messages | Model calls | Seconds of our own code | Wait at 12 calls a minute | Cost at most |")
    print("|---|---|---|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for faults in (2, 5, 10, 20, 40):
            rows = []
            for seed in SEEDS:
                world, model = make_world(faults, seed, first.grid, first.network), Counting()
                services = Services(world, model, Tools(make_server(world, search)), DispatchLog(Path(folder) / f"{faults}-{seed}.sqlite"))
                started = time.perf_counter()
                state = build_workflow(services, InMemorySaver()).invoke({"storm": "s"}, {"configurable": {"thread_id": "s"}})
                seconds = time.perf_counter() - started
                jobs = [Job(**{**job, "critical": tuple(job["critical"])}) for job in state.get("jobs", [])]
                called = [f["home"] for f in state["facts"] if f["power_out"] == "yes"]
                suspects = find_by_checking(world.network, [a.home for a in world.storm.alerts] + called, world.storm.ping)
                found, real, _ = score(world.network, world.storm, suspects)
                served = {a["job"] for a in state["plan"]["assignments"]} if jobs else set()
                valid = not jobs or not problems_in(Plan.model_validate(state["plan"]), jobs, world.crews, set())
                written = sum(bool(r.text) for r in world.reports)
                rows.append((found, real, valid, sum(j.homes for j in jobs if j.id in served), sum(j.homes for j in jobs), written, model.calls, seconds))
            found, real, valid, served, dark, written, calls, seconds = zip(*rows)
            used = mean(calls)
            print(
                f"| {faults} | {sum(found) / sum(real):.0%} | {sum(valid)} of {len(rows)} | {sum(served) / max(1, sum(dark)):.0%} | {mean(written):.0f} | {used:.0f} "
                f"| {mean(seconds):.1f} | {used / CALLS_A_MINUTE:.0f} min | ${used * TOKENS_A_CALL * DOLLARS_A_MILLION / 1e6:.3f} |",
                flush=True,
            )
    print(f"\nAverages of {len(SEEDS)} storms for each size. The model reads at most {Settings.read_limit} messages in one storm.")


if __name__ == "__main__":
    main()
