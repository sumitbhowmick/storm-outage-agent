"""Show a storm on the map with the workflow beside it, and approve the plan in the browser.

Run: uv run python -m storm.agents.live             (needs GEMINI_API_KEY in .env)
     uv run python -m storm.agents.live --stand-in  (no key, simple rules instead of AI)
Then open http://localhost:8000. Only this computer can reach it.

There is no sign-in. Use --host 0.0.0.0 only behind something that decides who may connect, and name the address in STORM_ALLOWED_HOSTS.
"""
import argparse
import logging
import os
import socket
import sys
import threading
from datetime import datetime

import uvicorn
from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from storm.agents.dispatch import DispatchLog
from storm.agents.field import work
from storm.agents.model import Gemini, StandIn
from storm.agents.procedures import ROOT, CombinedSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, _jobs, build_workflow, config_for
from storm.agents.world import World, make_world
from storm.replay import record
from storm.settings import load_settings
from storm.trace import SESSIONS, Lines, add_options, agents_in, start_from, tools_in

STEPS = (  # node, what a person calls it, who does it
    ("triage", "Sort the reports", "code"),
    ("read_report", "Read written reports", "AI"),
    ("find_faults", "Find the faults", "code"),
    ("find_procedure", "Find safety rules", "AI"),
    ("plan_crews", "Plan the crews", "AI"),
    ("approve", "Approve the plan", "person"),
    ("send_crews", "Send the crews", "code"),
    ("write_update", "Write the public update", "AI"),
    ("check_report", "Check finished repairs", "code"),
)


class LiveStorm:
    """Runs the workflow in the background and keeps what the page needs to show."""

    def __init__(self, services: Services, name: str = "live", lines: Lines | None = None):
        self.name = name
        self.lines = lines or Lines()
        self.config = config_for(name, services.settings)
        self.services = services
        self.world: World = services.world
        self.homes = sorted(self.world.grid.homes)
        self.first_dark = self.world.storm.dark_homes
        self.workflow = build_workflow(services, InMemorySaver())
        self.lock = threading.Lock()
        self.counts = {name: {"running": 0, "done": 0} for name, *_ in STEPS}
        self.busy = False
        self.problem = ""

    def go(self, command) -> bool:
        """Start or continue the workflow. Returns False if it is already working."""
        with self.lock:
            if self.busy:
                return False
            self.busy = True
        threading.Thread(target=self._run, args=(command,), daemon=True).start()
        return True

    def _run(self, command):
        self.problem = ""
        try:
            for event in self.workflow.stream(command, self.config, stream_mode="tasks"):
                if event["name"] not in self.counts:
                    continue
                count = self.counts[event["name"]]
                if "input" in event:
                    if event["name"] == "plan_crews":  # a new plan needs a new approval, so the later steps start again
                        for later in ("approve", "send_crews", "write_update"):
                            self.counts[later] = {"running": 0, "done": 0}
                    count["running"] += 1
                else:
                    count["running"] -= 1
                    count["done"] += not event["interrupts"]
        except Exception as error:
            self.problem = f"The workflow stopped: {error}"
            for count in self.counts.values():
                count["running"] = 0
        finally:
            self.busy = False

    def crew_reports(self, crew: str, succeeds: bool = True) -> bool:
        """Let a crew finish its job in the simulation. If it doesn't succeed, the crew still believes that it did."""
        with self.lock:
            sent = {c: job for job, c in self.services.log.active(self.name).items()}
            if self.busy or crew not in sent:
                return False
            job = next(job for job in _jobs(self.workflow.get_state(self.config).values) if job.id == sent[crew])
            found = work(self.world, job, succeeds)
        return self.go({"crew_report": {"job": job.id, "crew": crew, **found}})

    def waiting(self) -> bool:
        return not self.busy and bool(self.workflow.get_state(self.config).interrupts)

    def view(self) -> dict:
        busy = self.busy  # read this first, or a step that finishes meanwhile would be missed
        saved = self.workflow.get_state(self.config)
        state, waiting = saved.values, not busy and bool(saved.interrupts)
        plan = state.get("plan") or {"assignments": [], "waiting": []}
        planned = {a["job"]: a for a in plan["assignments"]}
        sent = self.services.log.active(self.name)
        rules = {item["kind"] for item in state.get("procedures", [])}
        jobs = []
        for job in state.get("jobs", []):
            if job["id"] in sent and (not waiting or sent[job["id"]] == planned.get(job["id"], {}).get("crew")):
                stage = "crew sent"
            elif job["id"] in planned:
                stage = "waiting for approval"
            elif job["id"] in plan["waiting"]:
                stage = "no crew free"
            else:
                stage = "safety rules found" if job["task"] in rules else "fault found"
            node = self.world.grid.nodes[job["place"]]
            crew = planned.get(job["id"], {})
            jobs.append({
                "task": job["task"], "homes": job["homes"], "critical": job["critical"], "stage": stage,
                "crew": crew.get("crew", ""), "reason": crew.get("reason", ""), "at": [round(node.lon, 6), round(node.lat, 6)],
            })  # fmt: skip
        return {
            "steps": [{"label": label, "by": by, **self.counts[name]} for name, label, by in STEPS],
            "jobs": jobs,
            "waiting": waiting,
            "busy": busy,
            "sent": sorted(sent.values()),
            "not_used": state.get("unavailable", []),
            "restored": [i for i, home in enumerate(self.homes) if home in self.first_dark and home not in self.world.storm.dark_homes],
            "closed": state.get("closed", []),
            "events": state.get("events", []),
            "agents": agents_in(self.lines.spans),
            "tools": tools_in(self.lines.spans),
            "settings": self.services.settings.version(),
            "procedures": state.get("procedures", []),
            "follow_ups": state.get("follow_ups", []),
            "notes": list(dict.fromkeys(state.get("fallbacks", []))),
            "update": state.get("update", ""),
            "problem": self.problem,
        }


def allowed_hosts() -> list[str]:
    """The addresses this page answers to. Any other name could be a website that points its own address at this computer."""
    hosts = ["localhost", "127.0.0.1", *filter(None, os.environ.get("STORM_ALLOWED_HOSTS", "").split(","))]
    if name := os.environ.get("CODESPACE_NAME"):  # GitHub asks for a sign-in before it forwards a private port
        hosts.append(f"{name}-8000.{os.environ.get('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN', 'app.github.dev')}")
    return hosts


def make_app(live: LiveStorm) -> Starlette:
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")  # kept from the start, so a later update can't mix a new page with this older program

    async def index(_):
        return HTMLResponse(page)

    async def state(_):
        return JSONResponse(live.view())

    async def storm(_):
        return JSONResponse(replay)

    async def decide(request):
        # Another website can't send this type without asking first, so it can't approve a plan behind your back.
        if request.headers.get("content-type") != "application/json":
            return JSONResponse({"error": "Send JSON"}, 415)
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return JSONResponse({"error": "Send a JSON object"}, 400)
        action, text = body.get("action"), str(body.get("text", ""))[:500].strip()
        if action == "crew lost":
            if text not in live.services.log.active(live.name).values() or live.waiting():
                return JSONResponse({"error": "That crew is not out on a job"}, 409)
            live.services.log.record(live.name, "dispatcher", "crew lost", {"crew": text})
            command = {"unavailable": sorted({*live.view()["not_used"], text}), "plan_attempts": 0, "note": ""}
        elif action in ("crew done", "repair failed"):
            if live.waiting() or not live.crew_reports(text, action == "crew done"):
                return JSONResponse({"error": "That crew is not out on a job"}, 409)
            return JSONResponse({"ok": True})
        elif action == "crew back":
            if text not in live.view()["not_used"] or not live.waiting():
                return JSONResponse({"error": "That crew can't be added now"}, 409)
            command = Command(resume={"action": "change", "by": "dispatcher", "available": [text]})
        elif action in ("approve", "stop") or (action == "change" and text):
            if not live.waiting():
                return JSONResponse({"error": "No plan is waiting"}, 409)
            command = Command(resume={"action": action, "by": "dispatcher", "note": text})
        else:
            return JSONResponse({"error": "Unknown action"}, 400)
        return JSONResponse({"ok": live.go(command)})

    replay = record(live.world.grid, live.world.network, live.world.storm)
    routes = [
        Route("/", index),
        Route("/state", state),
        Route("/storm.json", storm),
        Route("/decide", decide, methods=["POST"]),
        Mount("/", StaticFiles(directory=ROOT / "web", html=True)),
    ]
    return Starlette(routes=routes, middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts())])


def check_free(host: str, port: int):
    """Stop before any work starts, or the storm would use up model calls with no page to show it."""
    try:
        socket.create_server((host, port)).close()
    except OSError:
        sys.exit(f"Port {port} is in use, perhaps by another storm. Stop that one, or add --port {port + 1}.")


def main():
    logging.disable(logging.WARNING)
    parser = argparse.ArgumentParser(description="Show a storm and its workflow in the browser.")
    parser.add_argument("--stand-in", action="store_true", help="use simple rules instead of an AI model")
    parser.add_argument("--faults", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2)
    add_options(parser)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    check_free(options.host, options.port)
    lines = start_from(options)
    load_dotenv(ROOT / ".env")
    settings = load_settings()
    key = os.environ.get("GEMINI_API_KEY")
    if not options.stand_in and not key:
        sys.exit("Put GEMINI_API_KEY in .env, or add --stand-in to run without a model.")
    world = make_world(options.faults, options.seed)
    tools = Tools(make_server(world, CombinedSearch(load_passages())))
    model = StandIn() if options.stand_in else Gemini.from_settings(key, settings)
    live = LiveStorm(Services(world, model, tools, DispatchLog(ROOT / "sent.sqlite"), settings), f"live-{datetime.now():%Y%m%d-%H%M%S}", lines)
    live.go({"storm": live.name})
    print(f"Open http://localhost:{options.port}   (Ctrl+C to stop)", flush=True)
    if options.phoenix:
        print(f"Every step is in Phoenix, a few seconds later: {SESSIONS}   (this storm is {live.name})", flush=True)
    uvicorn.run(make_app(live), host=options.host, port=options.port, log_level="error")


if __name__ == "__main__":
    main()
