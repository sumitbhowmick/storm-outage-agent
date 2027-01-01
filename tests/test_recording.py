import json

from storm.agents.dispatch import DispatchLog
from storm.agents.live import LiveStorm
from storm.agents.model import StandIn
from storm.agents.procedures import ROOT, KeywordSearch, load_passages
from storm.agents.recording import changes, watch
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services
from storm.agents.world import make_world


def rebuilt(frames):
    views = []
    for frame in frames:
        views.append({**(views[-1] if views else {}), **frame})
    return views


def test_a_recording_waits_for_approval_before_any_crew_is_sent(grid, network, tmp_path):
    world = make_world(grid=grid, network=network)
    tools = Tools(make_server(world, KeywordSearch(load_passages())))
    views = watch(LiveStorm(Services(world, StandIn(), tools, DispatchLog(tmp_path / "sent.sqlite")), "r"), 60)
    assert rebuilt(changes(views)) == views
    waits = [view["waiting"] for view in views].index(True)
    assert all(not view["sent"] for view in views[: waits + 1])
    assert any(view["sent"] for view in views) and views[-1]["jobs"] == [] and len(views[-1]["restored"]) > 0


def test_the_published_recording_is_complete():
    run = json.loads((ROOT / "web/run.json").read_text(encoding="utf-8"))
    views = rebuilt(run["frames"])
    assert any(view["waiting"] for view in views) and views[-1]["jobs"] == [] and not views[-1]["busy"]
    assert any("still out" in event["text"] for event in views[-1]["events"]), "it should show a repair that failed"
    assert "ecorded on" in run["about"]
