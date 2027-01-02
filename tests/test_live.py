import json
import socket
import sqlite3
import time

import pytest
from starlette.testclient import TestClient

from storm.agents.audit import problems_in_record
from storm.agents.dispatch import DispatchLog
from storm.agents.live import LiveStorm, allowed_hosts, main, make_app
from storm.agents.model import StandIn
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services
from storm.agents.world import make_world


@pytest.fixture
def page(grid, network, tmp_path):
    world = make_world(grid=grid, network=network)
    tools = Tools(make_server(world, KeywordSearch(load_passages())))
    live = LiveStorm(Services(world, StandIn(), tools, DispatchLog(tmp_path / "sent.sqlite")))
    live.go({"storm": "live"})
    client = TestClient(make_app(live), base_url="http://localhost")
    settle(client)
    return client


def settle(client):
    for _ in range(200):
        state = client.get("/state").json()
        if not state["busy"]:
            return state
        time.sleep(0.05)
    raise AssertionError("The workflow didn't finish")


def test_a_person_approves_in_the_browser(page):
    state = settle(page)
    assert state["waiting"] and state["sent"] == [] and not state["problem"]
    assert {job["stage"] for job in state["jobs"]} <= {"waiting for approval", "no crew free"}

    assert page.post("/decide", json={"action": "approve"}).json() == {"ok": True}
    state = settle(page)
    assert state["sent"] and state["update"]
    assert "crew sent" in {job["stage"] for job in state["jobs"]}
    assert all(step["done"] and not step["running"] for step in state["steps"][:-1])
    assert state["steps"][-1]["label"] == "Check finished repairs" and not state["steps"][-1]["done"]


def test_a_lost_crew_leads_to_a_new_plan_and_a_new_approval(page):
    page.post("/decide", json={"action": "approve"})
    lost = settle(page)["sent"][0]
    page.post("/decide", json={"action": "crew lost", "text": lost})
    state = settle(page)
    assert state["waiting"]
    assert [step["done"] for step in state["steps"][-3:]] == [0, 0, 0]
    assert lost not in [job["crew"] for job in state["jobs"]]


def test_homes_come_back_only_after_a_real_repair(page):
    settle(page)
    page.post("/decide", json={"action": "approve"})
    state = settle(page)
    crew = next(job["crew"] for job in state["jobs"] if job["stage"] == "crew sent" and job["task"] == "repair line")

    page.post("/decide", json={"action": "repair failed", "text": crew})
    state = settle(page)
    assert state["restored"] == [] and state["closed"] == [] and state["waiting"]

    page.post("/decide", json={"action": "approve"})
    state = settle(page)
    crew = next(job["crew"] for job in state["jobs"] if job["stage"] == "crew sent" and job["task"] == "repair line")
    page.post("/decide", json={"action": "crew done", "text": crew})
    state = settle(page)
    assert state["restored"] and "answer again" in state["closed"][0]["how"]
    assert page.post("/decide", json={"action": "crew done", "text": "crew-99"}).status_code == 409


def test_a_change_keeps_a_crew_back(page):
    page.post("/decide", json={"action": "change", "text": "Keep crew-1 back"})
    state = settle(page)
    assert state["waiting"] and "crew-1" not in [job["crew"] for job in state["jobs"]]

    page.post("/decide", json={"action": "crew back", "text": "crew-1"})
    state = settle(page)
    assert state["not_used"] == [] and "crew-1" in [job["crew"] for job in state["jobs"]]


@pytest.mark.parametrize(
    ("sent", "status"),
    [
        ({"json": {"action": "crew lost", "text": "crew-1"}}, 409),
        ({"json": {"action": "launch"}}, 400),
        ({"json": ["approve"]}, 400),
        ({"content": "{", "headers": {"content-type": "application/json"}}, 400),
        ({"json": {"action": "change", "text": " "}}, 400),
        ({"content": '{"action": "approve"}', "headers": {"content-type": "text/plain"}}, 415),
        ({"json": {"action": "approve"}, "headers": {"host": "evil.example"}}, 400),
    ],
)
def test_a_wrong_request_changes_nothing(page, sent, status):
    assert page.post("/decide", **sent).status_code == status
    assert page.get("/state").json()["sent"] == []


def test_every_decision_in_the_browser_is_recorded(page, tmp_path):
    page.post("/decide", json={"action": "change", "text": "Keep crew-1 back"})
    settle(page)
    page.post("/decide", json={"action": "approve"})
    sent = settle(page)["sent"]
    page.post("/decide", json={"action": "crew lost", "text": sent[0]})
    settle(page)
    db = sqlite3.connect(tmp_path / "sent.sqlite")
    entries = db.execute("select * from audit order by id").fetchall()
    db.close()
    actions = [entry[4] for entry in entries]
    assert actions == ["change asked", "plan approved", *["crew sent"] * len(sent), "crew lost"]
    assert json.loads(entries[0][5])["note"] == "Keep crew-1 back" and json.loads(entries[1][5])["steps"]
    assert problems_in_record(entries) == []


def test_only_named_addresses_are_answered(monkeypatch):
    monkeypatch.delenv("CODESPACE_NAME", raising=False)
    monkeypatch.delenv("STORM_ALLOWED_HOSTS", raising=False)
    assert allowed_hosts() == ["localhost", "127.0.0.1"]
    monkeypatch.setenv("CODESPACE_NAME", "blue-river")
    monkeypatch.setenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    monkeypatch.setenv("STORM_ALLOWED_HOSTS", "storm.example")
    assert allowed_hosts()[2:] == ["storm.example", "blue-river-8000.app.github.dev"]


def test_a_second_page_on_the_same_port_stops_before_it_starts_a_storm(monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as busy:
        monkeypatch.setattr("sys.argv", ["live", "--stand-in", "--port", str(busy.getsockname()[1])])
        monkeypatch.setattr("storm.agents.live.make_world", lambda *_: pytest.fail("it started a storm"))
        with pytest.raises(SystemExit, match="in use"):
            main()


def test_an_update_on_disk_does_not_change_the_page_of_a_running_program(page, monkeypatch, tmp_path):
    client = page
    before = client.get("/").text
    (tmp_path / "web").mkdir()
    (tmp_path / "web/index.html").write_text("a newer page")
    monkeypatch.setattr("storm.agents.live.ROOT", tmp_path)
    assert client.get("/").text == before and "Storm Outage" in before
