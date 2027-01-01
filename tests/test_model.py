"""The model client, against a made-up service on this computer. No key and no real model."""
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from storm.agents import model as model_file
from storm.agents.model import FAILURES_BEFORE_PAUSE, Gemini, ModelUnavailable
from storm.agents.schemas import PublicUpdate


@pytest.fixture
def service(monkeypatch):
    """A service that fails until it is told to work."""
    state = {"calls": 0, "works": False}

    class Service(BaseHTTPRequestHandler):
        def do_POST(self):
            state["calls"] += 1
            self.rfile.read(int(self.headers["Content-Length"]))
            reply = b'{"candidates":[{"content":{"parts":[{"text":"{\\"text\\":\\"hello\\"}"}]}}],"usageMetadata":{"promptTokenCount":3}}'
            self.send_response(200 if state["works"] else 503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(reply if state["works"] else b'{"error":{"code":503,"message":"busy"}}')

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
    Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(model_file.time, "sleep", lambda _: None)
    state["model"] = Gemini("not-a-key", calls_per_minute=100_000, address=f"http://127.0.0.1:{server.server_port}")
    yield state
    server.shutdown()


def ask(service):
    return service["model"].ask("", "", PublicUpdate).text


def test_a_good_answer_is_returned(service):
    service["works"] = True
    assert ask(service) == "hello"


def test_a_failing_model_is_left_alone_for_a_while(service):
    for _ in range(4):
        with pytest.raises(ModelUnavailable):
            ask(service)
    assert service["calls"] == FAILURES_BEFORE_PAUSE

    service["works"] = True
    with pytest.raises(ModelUnavailable, match="Paused"):
        ask(service)
    service["model"].paused_until = time.monotonic()  # the pause is over
    assert ask(service) == "hello"
