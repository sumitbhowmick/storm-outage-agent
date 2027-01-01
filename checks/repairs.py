"""Play storms until every job is closed. One repair in five fails, although the crew believes that it worked.

Run: uv run checks/repairs.py   (about a minute, uses 4 processes)
"""
import logging
import random
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from storm.agents.dispatch import DispatchLog
from storm.agents.field import work
from storm.agents.model import StandIn
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, _jobs, build_workflow
from storm.agents.world import make_world

STORMS = 40
FAIL_SHARE = 0.2
APPROVE = Command(resume={"action": "approve", "by": "test"})


def play(case) -> dict:
    faults, seed = case
    logging.disable(logging.WARNING)
    world, chance = make_world(faults, seed), random.Random(seed)
    result = {"dark": len(world.storm.dark_homes), "reports": 0, "failed": 0, "noticed": 0, "too early": 0, "no damage": 0, "approvals": 0}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        log = DispatchLog(Path(folder) / "sent.sqlite")
        workflow = build_workflow(Services(world, StandIn(), Tools(make_server(world, KeywordSearch(load_passages()))), log), InMemorySaver())
        config = {"configurable": {"thread_id": "s"}}
        state = workflow.invoke({"storm": "s"}, config)
        while True:
            if workflow.get_state(config).interrupts:
                result["approvals"] += 1
                state = workflow.invoke(APPROVE, config)
                continue
            sent = log.active("s")
            if not sent:
                break
            job = next(job for job in _jobs(state) if job.id in sent)
            fails = chance.random() < FAIL_SHARE
            found = work(world, job, succeeds=not fails)
            failed = found["result"] == "repaired" and fails
            state = workflow.invoke({"crew_report": {"job": job.id, "crew": sent[job.id], **found}}, config)
            still_open = job.id in [j["id"] for j in state["jobs"]]
            result["reports"] += 1
            result["failed"] += failed
            result["noticed"] += failed and still_open
            result["too early"] += found["result"] == "repaired" and not still_open and job.device in {f.device for f in world.storm.faults}
            result["no damage"] += found["result"] == "nothing found"
    return result | {"left": len(world.storm.dark_homes)}


def main():
    print("| Faults | Dark homes | Dark after the last job | Failed repairs | Noticed | Jobs closed too early | Trips that found no damage | Approvals for each storm |")
    print("|---|---|---|---|---|---|---|---|")
    with ProcessPoolExecutor(4) as pool:
        for faults in (5, 15):
            rows = list(pool.map(play, [(faults, seed) for seed in range(STORMS)]))
            total = {key: sum(row[key] for row in rows) for key in rows[0]}
            print(
                f"| {faults} | {total['dark']} | {total['left']} ({total['left'] / total['dark']:.1%}) | {total['failed']} of {total['reports']} visits | {total['noticed']} "
                f"| {total['too early']} | {total['no damage']} | {total['approvals'] / STORMS:.1f} |",
                flush=True,
            )


if __name__ == "__main__":
    main()
