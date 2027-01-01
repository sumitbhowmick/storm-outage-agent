"""Start the alert intake, send it storms at rising speed with k6, and print what slows down.

Needs k6: https://grafana.com/docs/k6/latest/set-up/install-k6/
Run: uv run load/run.py            (about 3 minutes, and it keeps the processor busy)
     uv run load/run.py --quick    (one short step for each way of working)
"""
import argparse
import json
import random
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from storm.finder import find_by_checking
from storm.intake import make_intake

URL = "http://127.0.0.1:8010"
SLOW = ["--check-ms", "20"]  # a made-up time for one meter to answer. Real meters often need longer
WAYS = (  # name, server options, areas, alerts in each request, requests a second
    ("Meters answer at once. Faults are found inside each request", ["--in-request", "--forget"], 50, 1, (400, 800, 1600, 3200)),
    ("Meters answer at once. Faults are found in the background", [], 50, 1, (400, 800, 1600, 3200)),
    ("The same, 500 areas and 50 alerts in each request", [], 500, 50, (100, 400, 1600)),
    ("A meter takes 20 ms. Inside each request", ["--in-request", "--forget", *SLOW], 50, 1, (100, 400, 800)),
    ("A meter takes 20 ms. In the background, one area at a time", ["--forget", "--workers", "1", *SLOW], 50, 1, (100, 400, 800)),
    ("A meter takes 20 ms. In the background, 16 areas together, answers remembered", [*SLOW, "--together", "1"], 50, 1, (100, 400, 800)),
    ("The same, 50 areas together", [*SLOW, "--workers", "50", "--together", "1"], 50, 1, (100, 400, 800)),
    ("16 areas together, and up to 200 meters asked at once", SLOW, 50, 1, (100, 400, 800)),
)


def get(path):
    with urllib.request.urlopen(URL + path, timeout=30) as reply:
        return json.load(reply)


def batches_of(intake, size):
    """Every area's alerts in time order, mixed across areas as they would arrive."""
    alerts = [(a.seconds, area, a.home) for area, storm in enumerate(intake.storms) for a in storm.alerts]
    if size == 1:
        return [{"area": area, "homes": [home]} for _, area, home in sorted(alerts)]
    batches = []
    for area in range(len(intake.storms)):
        homes = [home for _, a, home in sorted(alerts) if a == area]
        batches += [{"area": area, "homes": homes[i : i + size]} for i in range(0, len(homes), size)]
    random.Random(1).shuffle(batches)
    return batches


def step(intake, options, batches, rate, seconds, folder):
    """Run one speed on a fresh server, until every alert was sent or the time is up."""
    seconds = min(seconds, round(len(batches) / rate + 0.1, 1))
    (folder / "batches.json").write_text(json.dumps(batches))
    command = [sys.executable, "-m", "storm.intake", "--areas", str(len(intake.storms)), *options]
    server = subprocess.Popen(command)
    try:
        for _ in range(300):
            try:
                get("/stats")
                break
            except OSError:
                time.sleep(0.2)
        k6 = ["k6", "run", "--quiet", "--no-usage-report", "--summary-export", str(folder / "summary.json"), str(Path(__file__).with_name("surge.js"))]
        for name, value in {"BATCHES": folder / "batches.json", "RATE": rate, "SECONDS": seconds, "URL": URL}.items():
            k6 += ["-e", f"{name}={value}"]
        subprocess.run(k6, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        ended = time.perf_counter()
        while (stats := get("/stats"))["areas_waiting"] and time.perf_counter() - ended < 30:
            time.sleep(0.1)
        metrics = json.loads((folder / "summary.json").read_text())["metrics"]
        sent = metrics["iterations"]["count"]
        right = None
        if sent >= len(batches):  # every alert was sent, so the fault lists can be compared with a calm calculation
            right = 0
            for area, storm in enumerate(intake.storms):
                expected = find_by_checking(intake.network, [a.home for a in storm.alerts], storm.ping)
                found = {tuple(f["devices"]) for f in get(f"/faults/{area}")}
                right += found == {s.devices for s in expected}
        accepted = metrics.get("accepted", {"count": 0})["count"]
        return {
            "asked": rate,
            "reached": round(sent / seconds),
            "p95_ms": round(metrics["http_req_duration"]["p(95)"]),
            "failed": metrics["http_req_failed"]["passes"],
            "not_started": metrics.get("dropped_iterations", {"count": 0})["count"],
            "fault_delay_p95": round(stats["delay_p95"], 2),
            "meters_asked": stats["meters_asked"],
            "still_waiting": stats["areas_waiting"],
            "lost": accepted - stats["received"],
            "right_areas": right,
        }
    finally:
        server.terminate()
        server.wait()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--only", type=int, help="run one table, counted from 1")
    parser.add_argument("--rate", type=int, help="run one speed only")
    options = parser.parse_args()
    ways = [WAYS[options.only - 1]] if options.only else WAYS
    with tempfile.TemporaryDirectory() as folder:
        for name, server_options, areas, size, rates in ways:
            intake = make_intake(areas)
            batches = batches_of(intake, size)
            homes = len(intake.network.homes[intake.network.root]) * areas
            print(f"**{name}** ({homes:,} homes, {sum(len(s.alerts) for s in intake.storms):,} alerts)\n")
            print("| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |\n|---|---|---|---|---|---|---|")
            for rate in [options.rate] if options.rate else rates[:1] if options.quick else rates:
                r = step(intake, server_options, batches, rate, 3 if options.quick else options.seconds, Path(folder))
                right = "not all sent" if r["right_areas"] is None else f"{r['right_areas']} of {areas}"
                late = f"{r['fault_delay_p95']} s" + (f", {r['still_waiting']} areas never" if r["still_waiting"] else "")
                print(f"| {r['asked'] * size:,} | {r['reached'] * size:,} | {r['p95_ms']:,} ms | {r['failed'] + r['not_started']:,} | {late} | {r['meters_asked']:,} | {right} |", flush=True)
                if r["lost"] > 0:
                    print(f"LOST: {r['lost']} accepted alerts are missing")
            print(flush=True)


if __name__ == "__main__":
    main()
