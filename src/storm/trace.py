"""Record every step, agent, tool call and model call with OpenTelemetry: who called what, how it ended, and what it cost.

Names, times and counts are always recorded. What customers and models wrote is recorded only when you ask for it, and never leaves
this computer. Use that only for made-up storms.

Record: uv run python -m storm.agents.run --trace            (add --words to keep prompts and answers)
Read:   uv run python -m storm.trace                         (tables for agents, tools and steps)
        uv run python -m storm.trace --calls                 (every call in order, with its words if they were kept)
Attribute names follow OpenTelemetry's conventions for generative AI, so other tools understand the recording.
"""
import argparse
import json
import shutil
import subprocess
import sys
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit
from urllib.request import urlopen

from langgraph.errors import GraphInterrupt
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import Status, StatusCode

RECORDING = Path(__file__).parents[2] / "trace.jsonl"
AGENT, TOOL = "gen_ai.agent.name", "gen_ai.tool.name"
TOKENS_IN, TOKENS_OUT = "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens"
STORM = "gen_ai.conversation.id"  # groups all steps of one storm, also those before and after a person's approval
CHARACTERS_A_TOKEN = 4  # a common estimate for English
WORDS = {  # the standard names for what was asked and answered
    "system": "gen_ai.system_instructions",
    "input": "gen_ai.input.messages",
    "output": "gen_ai.output.messages",
    "arguments": "gen_ai.tool.call.arguments",
    "result": "gen_ai.tool.call.result",
}
current_storm: ContextVar[str] = ContextVar("current_storm", default="")
PHOENIX = "http://127.0.0.1:6006"
SESSIONS = "http://localhost:6006/projects/UHJvamVjdDox/sessions"  # the list of storms in its first project
START_PHOENIX = "run --no-project --python 3.11 --env-file phoenix.env --with arize-phoenix==23.3.0 phoenix serve"
words_are_kept = False


class Lines(SpanExporter):
    """Keep finished spans as one JSON object on each line, or in a list."""

    def __init__(self, path: Path | None = None):
        self.path, self.spans, self.lock = path, [], threading.Lock()
        if path:
            path.write_text("")

    def export(self, spans):
        rows = [
            {
                "name": s.name,
                "id": s.context.span_id,
                "parent": s.parent.span_id if s.parent else None,
                "start": s.start_time / 1e9,
                "seconds": (s.end_time - s.start_time) / 1e9,
                "failed": s.status.status_code is StatusCode.ERROR,
                **s.attributes,
            }
            for s in spans
        ]
        with self.lock:  # parallel steps end at the same moment, and without this some lines were lost
            self.spans += rows
            if self.path:
                with self.path.open("a") as file:
                    file.writelines(json.dumps(row) + "\n" for row in rows)
        return SpanExportResult.SUCCESS


def _provider() -> TracerProvider:
    if not isinstance(trace.get_tracer_provider(), TracerProvider):  # OpenTelemetry allows this only once
        trace.set_tracer_provider(TracerProvider(resource=Resource.create({"service.name": "storm-outage-agent"})))
    return trace.get_tracer_provider()


def start_recording(path: Path | None = None) -> Lines:
    """Begin to record. Without this call, spans cost almost nothing and go nowhere."""
    lines = Lines(path)
    _provider().add_span_processor(SimpleSpanProcessor(lines))
    return lines


def send_to(address: str):
    """Also send the recording to a tool that understands OpenTelemetry, such as http://localhost:6006/v1/traces."""
    if words_are_kept and urlsplit(address).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Words may only go to this computer")
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    except ImportError:
        sys.exit("First run: uv sync --extra observe")

    class OnlyOurs(OTLPSpanExporter):
        """Libraries add spans of their own, and some of those quote the text of an error. So they stay here."""

        def export(self, spans):
            ours = [s for s in spans if s.instrumentation_scope.name == "storm"]
            return super().export(ours) if ours else SpanExportResult.SUCCESS

    _provider().add_span_processor(BatchSpanProcessor(OnlyOurs(address, timeout=5)))  # in the background, so it can't slow a storm


def phoenix_answers() -> bool:
    try:
        with urlopen(PHOENIX, timeout=2) as reply:
            return b"phoenix" in reply.read().lower()
    except OSError:
        return False


def open_phoenix(seconds: float = 300):
    """Use the Phoenix that runs on this computer, or start one. It keeps running afterwards, so that the storms can be read."""
    if not phoenix_answers():
        print("Starting Phoenix. The first time it is downloaded, which can take a few minutes.", flush=True)
        root = RECORDING.parent
        (root / ".phoenix").mkdir(exist_ok=True)
        apart = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {"start_new_session": True}
        with (root / ".phoenix/phoenix.log").open("w") as log:
            started = subprocess.Popen([shutil.which("uv") or "uv", *START_PHOENIX.split()], cwd=root, stdout=log, stderr=log, stdin=subprocess.DEVNULL, **apart)
        end = time.monotonic() + seconds
        while not phoenix_answers():
            if started.poll() is not None or time.monotonic() > end:
                sys.exit("Phoenix didn't start. The reason is in .phoenix/phoenix.log")
            time.sleep(1)
    send_to(f"{PHOENIX}/v1/traces")


def keep_all_words(on: bool = True):
    global words_are_kept
    words_are_kept = on


def add_options(parser: argparse.ArgumentParser):
    parser.add_argument("--trace", action="store_true", help="save every step and call in trace.jsonl")
    parser.add_argument("--words", action="store_true", help="also keep prompts and answers. Only for made-up storms")
    parser.add_argument("--phoenix", action="store_true", help="show every step in Phoenix, with prompts and answers. Starts it if needed")
    parser.add_argument("--send-to", metavar="URL", help="also send the trace to a tool such as http://localhost:6006/v1/traces")


def start_from(options) -> Lines:
    keep_all_words(options.words or options.phoenix)
    if options.phoenix:
        open_phoenix()
    if options.send_to:
        send_to(options.send_to)
    return start_recording(RECORDING if options.trace else None)


def keep_words(current, **words):
    """Add what was asked or answered, if the recording keeps words."""
    if words_are_kept:
        current.set_attributes({WORDS[name]: packed(name, text) for name, text in words.items()})


def packed(name: str, text: str) -> str:
    """The standard keeps a model's words as messages with parts, and a tool's words as they are."""
    part = [{"type": "text", "content": text}]
    if name == "input":
        part = [{"role": "user", "parts": part}]
    elif name == "output":
        part = [{"role": "assistant", "parts": part, "finish_reason": "stop"}]
    elif name != "system":
        return text
    return json.dumps(part, ensure_ascii=False)


def unpacked(name: str, text: str) -> str:
    if name in ("arguments", "result"):
        return text
    first = json.loads(text)[0]
    return first["content"] if name == "system" else first["parts"][0]["content"]


@contextmanager
def span(name: str, words: dict | None = None, **attributes):
    # Record that a step failed, but not the error text, which may quote a customer.
    if storm := current_storm.get():
        attributes[STORM] = storm
    with trace.get_tracer("storm").start_as_current_span(
        name, attributes=attributes, record_exception=False, set_status_on_exception=False
    ) as current:
        keep_words(current, **(words or {}))
        try:
            yield current
        except Exception as error:
            if isinstance(error, GraphInterrupt):  # not a failure: the workflow stopped to wait for a person
                current.set_attribute("waiting", True)
            else:
                current.set_status(Status(StatusCode.ERROR))
                current.set_attribute("error", type(error).__name__)
            raise


def slow(values: list[float]) -> float:
    """19 of 20 were at least this fast."""
    return sorted(values)[min(len(values) - 1, int(len(values) * 0.95))]


def with_agent(spans: list[dict]) -> list[dict]:
    """Add who made each call: the nearest agent above it."""
    by_id = {s["id"]: s for s in spans}

    def agent(s):
        while s and AGENT not in s:
            s = by_id.get(s["parent"])
        return s[AGENT] if s else "code"

    return [s | {"agent": agent(s)} for s in spans]


def is_tool(s: dict) -> bool:
    """Our own span for a tool call. The MCP library adds one inside it, which would count each call twice."""
    return s["name"].startswith("tool ")


def agents_in(spans: list[dict]) -> list[dict]:
    """For each agent: how often it ran, how often its answer was used, and what it cost."""
    spans = with_agent(spans)
    rows = []
    for name in dict.fromkeys(s[AGENT] for s in spans if AGENT in s):
        runs = [s for s in spans if s.get(AGENT) == name]
        calls = [s for s in spans if s["agent"] == name and s["name"].startswith("model ")]
        rows.append({
            "agent": name,
            "runs": len(runs),
            "used": sum(s.get("outcome") == "used" for s in runs),
            "usual": median(s["seconds"] for s in runs),
            "slow": slow([s["seconds"] for s in runs]),
            "waited": sum(s.get("wait_seconds", 0) for s in calls),
            "calls": len(calls),
            "retries": sum(max(0, s.get("tries", 1) - 1) for s in calls),
            "failed": sum(s["failed"] for s in calls),
            "tokens_in": sum(s.get(TOKENS_IN, 0) for s in calls),
            "tokens_out": sum(s.get(TOKENS_OUT, 0) for s in calls),
            "prompts": sum(s.get("characters", 0) for s in calls) // CHARACTERS_A_TOKEN,
            "tools": sum(s["agent"] == name and is_tool(s) for s in spans),
        })  # fmt: skip
    return rows


def tools_in(spans: list[dict]) -> list[dict]:
    """For each tool and each agent that used it. Tools use no tokens, but what they return makes the next prompt longer."""
    groups = defaultdict(list)
    for s in with_agent(spans):
        if is_tool(s):
            groups[s[TOOL], s["agent"]].append(s)
    return [
        {
            "tool": tool, "agent": agent, "calls": len(group), "worked": sum(not s["failed"] for s in group),
            "usual": median(s["seconds"] for s in group), "slow": slow([s["seconds"] for s in group]),
            "adds": sum(s.get("characters", 0) for s in group) // CHARACTERS_A_TOKEN,
        }
        for (tool, agent), group in groups.items()
    ]  # fmt: skip


def table(heads: str, rows: list[list]) -> str:
    return "\n".join([f"| {heads} |", "|" + "---|" * (heads.count("|") + 1), *("| " + " | ".join(map(str, row)) + " |" for row in rows)])


def report(spans: list[dict]) -> str:
    """Tables for agents, tools and steps. Parallel work adds up to more than the clock shows."""
    agents = [
        [a["agent"], a["runs"], f"{a['used'] / a['runs']:.0%}", f"{a['usual']:.2f}", f"{a['slow']:.2f}", f"{a['waited']:.1f}",
         a["calls"], a["retries"], a["failed"], a["tools"], f"{a['tokens_in']:,}", f"{a['tokens_out']:,}"]
        for a in agents_in(spans)
    ]  # fmt: skip
    tools = [
        [t["tool"], t["agent"], t["calls"], f"{t['worked'] / t['calls']:.0%}", f"{t['usual'] * 1000:.0f}", f"{t['slow'] * 1000:.0f}", f"{t['adds']:,}"]
        for t in tools_in(spans)
    ]
    groups = defaultdict(list)
    for s in spans:
        if s["name"].startswith("step ") and not s.get("waiting"):
            groups[s["name"].removeprefix("step ")].append(s["seconds"])
    steps = [[name, len(v), f"{median(v):.3f}", f"{max(v):.3f}", f"{sum(v):.2f}"] for name, v in sorted(groups.items(), key=lambda g: -sum(g[1]))]
    used = next((s for s in reversed(spans) if s["name"] == "settings"), None)
    return "\n\n".join([
        *([f"Settings {used['settings']}"] if used else []),
        table("Agent | Runs | Answer used | Usual seconds | Slow seconds (95%) | Waited for the limit, added up | Model calls | Retries | Failed calls | Tool calls | Tokens in | Tokens out", agents),
        table("Tool | Called by | Calls | Worked | Usual ms | Slow ms (95%) | Tokens it can add to prompts, about", tools),
        table("Step | Runs | Usual seconds | Slowest | Added up", steps),
    ])  # fmt: skip


def calls(spans: list[dict]) -> str:
    """Every model and tool call in the order they began."""
    lines = []
    chosen = sorted((s for s in with_agent(spans) if s["name"].startswith(("model ", "tool "))), key=lambda s: s["start"])
    for s in chosen:
        facts = [f"{s['seconds']:.2f} s"]
        facts += [f"waited {s['wait_seconds']:.1f} s"] if s.get("wait_seconds") else []
        facts += [f"{s['tries']} tries"] if s.get("tries", 1) > 1 else []
        facts += [f"{s[TOKENS_IN]:,} tokens in, {s[TOKENS_OUT]:,} out"] if s.get(TOKENS_IN) else []
        facts += [f"failed: {s.get('error', '')}"] if s["failed"] else []
        lines.append(f"{s['start'] - chosen[0]['start']:7.2f}  {s['agent']}: {s['name']} ({', '.join(facts)})")
        lines += [f"           {name}: {unpacked(name, s[key])}" for name, key in WORDS.items() if key in s]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Show what the last recorded storm did.")
    parser.add_argument("--calls", action="store_true", help="list every call in order")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not RECORDING.exists():
        sys.exit("Nothing recorded yet. Run: uv run python -m storm.agents.run --trace")
    spans = [json.loads(line) for line in RECORDING.read_text().splitlines()]
    print(calls(spans) if options.calls else report(spans))


if __name__ == "__main__":
    main()
