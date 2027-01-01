"""Run one part of the workflow in its own process, so that a test can kill it. Used by test_workflow.py."""
import json
import os
import sqlite3
import sys
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from storm.agents.dispatch import DispatchLog
from storm.agents.model import StandIn
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow
from storm.agents.world import make_world

folder, step, *crash = sys.argv[1:]
CONFIG = {"configurable": {"thread_id": "storm-1"}}


class CrashingLog(DispatchLog):
    """Dies after the last crew is sent, before the workflow can save that it finished."""

    def send(self, storm, job, crew, approved_by):
        super().send(storm, job, crew, approved_by)
        if len(self.active(storm)) == len(workflow.get_state(CONFIG).values["plan"]["assignments"]):
            os._exit(9)


world = make_world()
log = (CrashingLog if crash else DispatchLog)(Path(folder) / "sent.sqlite")
saver = SqliteSaver(sqlite3.connect(Path(folder) / "state.sqlite", check_same_thread=False))
tools = Tools(make_server(world, KeywordSearch(load_passages())))
workflow = build_workflow(Services(world, StandIn(), tools, log), saver)

if step == "start":
    workflow.invoke({"storm": "storm-1"}, CONFIG)
else:
    decision = Command(resume={"action": "approve", "by": "dispatcher"}) if step == "approve" else None
    state = workflow.invoke(decision, CONFIG)
    print(json.dumps({"update": state["update"], "planned": {a["job"]: a["crew"] for a in state["plan"]["assignments"]}}))
