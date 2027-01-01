"""Record a whole storm, from the first alert until every job is closed, so that the page can play it without a server.

The recorder approves every plan and lets each crew report. The first line repair fails on purpose. On the page, the visitor presses
Approve for the first two plans.

Run: uv run python -m storm.agents.recording             (simple rules instead of AI)
     uv run python -m storm.agents.recording --gemini     (needs GEMINI_API_KEY in .env)
"""
import argparse
import json
import logging
import os
import tempfile
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from langgraph.types import Command

from storm.agents.dispatch import DispatchLog
from storm.agents.live import LiveStorm
from storm.agents.model import Gemini, StandIn
from storm.agents.procedures import ROOT, CombinedSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services
from storm.agents.world import make_world
from storm.replay import record
from storm.settings import load_settings
from storm.trace import start_recording


class Unhurried(StandIn):
    """Simple rules with a short pause, so that each step can be seen."""

    seconds = 0.3


def changes(views: list[dict]) -> list[dict]:
    """Keep only what differs from the view before."""
    frames, before = [], {}
    for view in views:
        frame = {key: value for key, value in view.items() if key not in before or before[key] != value}
        if frame:
            frames.append(frame)
        before = view
    return frames


def watch(live: LiveStorm, seconds: float = 600) -> list[dict]:
    """Run the storm to its end and return every view that the page would have shown."""
    live.go({"storm": live.name})
    views, failed, stop = [], False, time.monotonic() + seconds
    while time.monotonic() < stop:
        view = live.view()
        if not views or view != views[-1]:
            views.append(view)
        if view["problem"]:
            raise RuntimeError(view["problem"])
        if view["waiting"]:
            live.go(Command(resume={"action": "approve", "by": "recorder", "note": ""}))
        elif view["sent"] and not view["busy"]:
            job = next(job for job in view["jobs"] if job["stage"] == "crew sent")
            fails = not failed and job["task"] == "repair line"
            failed |= fails
            live.crew_reports(job["crew"], succeeds=not fails)
        elif view["events"] and not view["busy"]:
            return views
        time.sleep(0.05)
    raise TimeoutError("The storm didn't finish")


def main():
    logging.disable(logging.WARNING)
    parser = argparse.ArgumentParser(description="Record a storm for the public page.")
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--faults", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2)
    options = parser.parse_args()
    load_dotenv(ROOT / ".env")
    settings = load_settings()
    model = Gemini.from_settings(os.environ["GEMINI_API_KEY"], settings) if options.gemini else Unhurried()
    world = make_world(options.faults, options.seed)
    storm = record(world.grid, world.network, world.storm)  # before any repair changes it
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        tools = Tools(make_server(world, CombinedSearch(load_passages())))
        views = watch(LiveStorm(Services(world, model, tools, DispatchLog(Path(folder) / "sent.sqlite"), settings), "recording", start_recording()))
    by = f"{model.model}, a real AI model" if options.gemini else "simple rules in place of the AI model"
    run = {"about": f"Recorded on {date.today():%d %B %Y} with {by}.".replace(" 0", " "), "frames": changes(views)}
    for name, content in (("storm.json", storm), ("run.json", run)):
        target = ROOT / "web" / name
        target.write_text(json.dumps(content, separators=(",", ":")), encoding="utf-8")
        print(f"Saved {name}: {target.stat().st_size:,} bytes")
    print(f"{len(run['frames'])} frames")


if __name__ == "__main__":
    main()
