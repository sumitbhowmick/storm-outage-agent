import argparse
import gzip
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphInterrupt
from opentelemetry import trace

from storm.agents.dispatch import DispatchLog
from storm.agents.model import StandIn
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import Services, build_workflow, config_for
from storm.agents.world import make_world
from storm.settings import Settings
from storm.trace import add_options, agents_in, calls, keep_all_words, open_phoenix, report, send_to, span, start_from, start_recording, tools_in


def test_a_recording_has_times_and_failures_but_no_error_text():
    lines = start_recording()
    with span("outer"):
        with span("step inner"):
            pass
        with pytest.raises(ValueError), span("broken"):
            raise ValueError("my name is Ann and I live at 4 Mill Lane")
        with pytest.raises(GraphInterrupt), span("approve"):
            raise GraphInterrupt()
    by_name = {s["name"]: s for s in lines.spans}
    assert by_name["step inner"]["parent"] == by_name["outer"]["id"]
    assert by_name["broken"]["failed"] and by_name["broken"]["error"] == "ValueError"
    assert not by_name["approve"]["failed"]
    assert "Mill Lane" not in str(lines.spans)
    assert "| inner | 1 |" in report(lines.spans)


def run_a_storm(grid, network, tmp_path, model):
    lines = start_recording()
    world = make_world(grid=grid, network=network)
    services = Services(world, model, Tools(make_server(world, KeywordSearch(load_passages()))), DispatchLog(tmp_path / "sent.sqlite"))
    state = build_workflow(services, InMemorySaver()).invoke({"storm": "traced"}, config_for("traced", services.settings))
    return world, state, lines.spans


def test_each_call_is_traced_to_the_agent_that_made_it(grid, network, tmp_path):
    world, state, spans = run_a_storm(grid, network, tmp_path, StandIn())
    agents = {row["agent"]: row for row in agents_in(spans)}
    written = sum(bool(r.text) for r in world.reports)
    assert agents["Report reader"]["calls"] == agents["Report reader"]["used"] == written
    kinds = len({job["task"] for job in state["jobs"]})
    assert agents["Procedure finder"]["calls"] == 2 * kinds and agents["Source checker"]["calls"] == kinds
    assert agents["Crew planner"]["used"] == 0  # the stand-in can't plan, so fixed rules did it
    tools = {(row["tool"], row["agent"]): row for row in tools_in(spans)}
    assert tools["search_procedures", "Procedure finder"]["calls"] == 2 * kinds
    assert tools["list_crews", "Crew planner"]["adds"] > 0
    assert next(s for s in spans if s["name"] == "settings")["settings"] == Settings().version()
    ours = [s for s in spans if s["name"].startswith(("step ", "agent ", "model ", "tool "))]
    assert {s.get("gen_ai.conversation.id") for s in ours} == {"traced"}  # parallel steps once had no name, so nothing could group them
    assert {s["settings"] for s in ours if s["name"].startswith("step ")} == {Settings().version()}


def test_words_are_kept_only_when_asked_and_stay_on_this_computer(grid, network, tmp_path):
    world, _, spans = run_a_storm(grid, network, tmp_path, StandIn())
    message = next(r.text for r in world.reports if r.text)
    assert message not in str(spans)
    keep_all_words()
    try:
        with pytest.raises(ValueError, match="this computer"):
            send_to("https://traces.example.com/v1/traces")
        _, _, spans = run_a_storm(grid, network, tmp_path, StandIn())
    finally:
        keep_all_words(False)
    assert "power_out" in calls(spans)
    asked = [json.loads(s["gen_ai.input.messages"])[0] for s in spans if s["name"] == "model ReportFacts"]
    assert any(message in m["parts"][0]["content"] for m in asked)  # the standard's own format, so other tools can show it
    assert "gen_ai.tool.call.result" in str(spans)


def test_a_refused_tool_call_is_a_failure(grid, network):
    lines = start_recording()
    tools = Tools(make_server(make_world(grid=grid, network=network), KeywordSearch(load_passages())))
    with pytest.raises(ValueError):
        tools.call("check_meter", home="nowhere")
    assert tools_in(lines.spans)[0]["worked"] == 0


def test_what_is_sent_to_another_tool_has_no_words(grid, network):
    got = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(gzip.decompress(body) if (body := self.rfile.read(int(self.headers["Content-Length"])))[:2] == b"\x1f\x8b" else body)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    send_to(f"http://127.0.0.1:{server.server_port}/v1/traces")
    tools = Tools(make_server(make_world(grid=grid, network=network), KeywordSearch(load_passages())))
    with pytest.raises(ValueError):
        tools.call("check_meter", home="Ann at Mill Lane")
    with pytest.raises(Exception):
        tools.call("list_crews", nowhere="Ann at Mill Lane")
    trace.get_tracer_provider().force_flush()
    server.shutdown()
    sent = b"".join(got)
    assert b"tool check_meter" in sent and b"gen_ai.tool.name" in sent
    assert b"Mill Lane" not in sent and b"tools/call" not in sent


def test_parallel_steps_never_lose_a_line(tmp_path):
    lines = start_recording(tmp_path / "trace.jsonl")

    def work(number):
        for i in range(50):
            with span(f"step {number}-{i}"):
                pass

    with ThreadPoolExecutor(16) as pool:
        list(pool.map(work, range(16)))
    saved = [json.loads(line) for line in (tmp_path / "trace.jsonl").read_text().splitlines()]
    assert len(saved) == len(lines.spans) == 800


def test_one_option_sends_a_storm_to_phoenix_and_says_so_if_it_cannot_start(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr("storm.trace.send_to", sent.append)
    monkeypatch.setattr("storm.trace.phoenix_answers", lambda: True)
    parser = argparse.ArgumentParser()
    add_options(parser)
    try:
        start_from(parser.parse_args([]))
        assert sent == []
        start_from(parser.parse_args(["--phoenix"]))
        assert sent == ["http://127.0.0.1:6006/v1/traces"]
    finally:
        keep_all_words(False)
    monkeypatch.setattr("storm.trace.phoenix_answers", lambda: False)
    monkeypatch.setattr("storm.trace.RECORDING", tmp_path / "trace.jsonl")
    monkeypatch.setattr("storm.trace.START_PHOENIX", "no-such-command")
    with pytest.raises(SystemExit, match="phoenix.log"):
        open_phoenix(5)
