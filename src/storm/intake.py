"""Receive meter alerts over HTTP and keep the list of suspected faults up to date. Used for the load test.

Each area is a copy of the same grid with its own storm, so 50 areas stand for about 50,000 homes.

Run: uv run python -m storm.intake --areas 50
"""
import argparse
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.routing import Route

from storm.finder import Suspect, find_by_checking
from storm.grid import load_grid
from storm.network import Network
from storm.replay import SUBSTATION
from storm.simulator import Storm, make_storm

FAULTS = 10
PAUSE_SECONDS = 0.2
REMEMBER_SECONDS = 60  # a meter's answer stays good for this long


class Intake:
    """Look for faults inside each request, or note the alert and let workers look for faults.

    `check_seconds` is how long one meter takes to answer. `remember` keeps answers, so that a meter isn't asked again at once.
    `together` is the most meters to ask at the same moment, over all areas.
    """

    def __init__(self, network: Network, storms: list[Storm], in_request=False, check_seconds=0.0, remember=True, workers=16, together=200):
        self.network, self.storms, self.in_request = network, storms, in_request
        self.check_seconds, self.remember, self.workers = check_seconds, remember, workers
        self.answers: dict[tuple[int, str], tuple[float, bool]] = {}
        self.asked = 0
        self.askers = ThreadPoolExecutor(together) if together > 1 else None
        self.alerts: dict[int, dict[str, None]] = defaultdict(dict)  # area -> homes, in order of arrival
        self.faults: dict[int, list[Suspect]] = {}
        self.changed: dict[int, float] = {}  # area -> when its oldest unhandled alert arrived
        self.received = 0
        self.delays: list[float] = []  # seconds from an alert's arrival until the fault list includes it
        self.lock = threading.Lock()
        self.stopping = threading.Event()

    def receive(self, area: int, homes: list[str]):
        now = time.perf_counter()
        with self.lock:
            self.received += len(homes)
            new = [home for home in homes if home not in self.alerts[area]]
            self.alerts[area].update(dict.fromkeys(new))
            if new:
                self.changed.setdefault(area, now)
        if self.in_request:
            self.update(area)

    def update(self, area: int):
        with self.lock:
            since = self.changed.pop(area, None)
            homes = list(self.alerts[area])
        if self.askers and self.remember:
            # The finder asks every home with an alert anyway, one by one. Asking them together adds no extra checks.
            list(self.askers.map(lambda home: self.check(area, home), homes))
        faults = find_by_checking(self.network, homes, lambda home: self.check(area, home))
        with self.lock:
            self.faults[area] = faults
            if since is not None:
                self.delays.append(time.perf_counter() - since)

    def check(self, area: int, home: str) -> bool:
        at, answer = self.answers.get((area, home), (None, False))
        if at is None or not self.remember or time.perf_counter() - at > REMEMBER_SECONDS:
            if self.check_seconds:
                time.sleep(self.check_seconds)
            answer = self.storms[area].ping(home)
            self.answers[area, home] = (time.perf_counter(), answer)
            with self.lock:
                self.asked += 1
        return answer

    def work(self):
        """Look at every area with new alerts, several at a time. Alerts that arrive meanwhile are handled together."""
        with ThreadPoolExecutor(self.workers) as pool:
            while not self.stopping.is_set():
                list(pool.map(self.update, list(self.changed)))
                self.stopping.wait(PAUSE_SECONDS)

    def stats(self) -> dict:
        with self.lock:
            delays = sorted(self.delays)
            return {
                "received": self.received,
                "areas_waiting": len(self.changed),
                "searches": len(delays),
                "meters_asked": self.asked,
                "delay_p95": delays[int(0.95 * (len(delays) - 1))] if delays else 0,
                "delay_max": delays[-1] if delays else 0,
            }


def make_app(intake: Intake) -> Starlette:
    homes_known = intake.network.homes[intake.network.root]

    async def alerts(request):
        try:
            body = await request.json()
            area, homes = body["area"], body["homes"]
            right = type(area) is int and 0 <= area < len(intake.storms) and isinstance(homes, list) and homes_known.issuperset(homes)
        except (ValueError, KeyError, TypeError):
            right = False
        if not right:
            return JSONResponse({"error": "Send a known area and a list of known homes"}, 400)
        if intake.in_request:
            await run_in_threadpool(intake.receive, area, homes)  # this can wait for meters, so don't hold up other requests
        else:
            intake.receive(area, homes)
        return JSONResponse({"ok": True}, 202)

    async def faults(request):
        area = request.path_params["area"]
        return JSONResponse([{"devices": s.devices, "homes": len(s.homes), "confirmed": s.confirmed} for s in intake.faults.get(area, [])])

    async def stats(_):
        return JSONResponse(intake.stats())

    @asynccontextmanager
    async def lifespan(_):
        if not intake.in_request:
            threading.Thread(target=intake.work, daemon=True).start()
        yield
        intake.stopping.set()

    routes = [Route("/alerts", alerts, methods=["POST"]), Route("/faults/{area:int}", faults), Route("/stats", stats)]
    return Starlette(routes=routes, lifespan=lifespan)


def make_intake(areas: int, **options) -> Intake:
    grid = load_grid(SUBSTATION, *sorted(SUBSTATION.glob("*--*")))
    network = Network(grid)
    return Intake(network, [make_storm(grid, network, FAULTS, seed) for seed in range(areas)], **options)


def main():
    parser = argparse.ArgumentParser(description="Receive meter alerts and find faults.")
    parser.add_argument("--areas", type=int, default=50)
    parser.add_argument("--in-request", action="store_true", help="look for faults inside each request, for comparison")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--check-ms", type=int, default=0, help="how long one meter takes to answer")
    parser.add_argument("--forget", action="store_true", help="ask every meter again each time, for comparison")
    parser.add_argument("--workers", type=int, default=16, help="areas to look at together")
    parser.add_argument("--together", type=int, default=200, help="most meters to ask at the same moment")
    options = parser.parse_args()
    intake = make_intake(
        options.areas,
        in_request=options.in_request,
        check_seconds=options.check_ms / 1000,
        remember=not options.forget,
        workers=options.workers,
        together=options.together,
    )
    uvicorn.run(make_app(intake), host="127.0.0.1", port=options.port, log_level="error", access_log=False)


if __name__ == "__main__":
    main()
