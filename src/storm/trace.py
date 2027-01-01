"""Record how long each step, tool call and model call takes, with OpenTelemetry.

Only names, times and counts are recorded, never what a customer or a model wrote.

Record: uv run python -m storm.agents.run --trace
Read:   uv run python -m storm.trace          (the last recording)
"""
import json
import sys
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from statistics import median

from langgraph.errors import GraphInterrupt
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import Status, StatusCode

RECORDING = Path(__file__).parents[2] / "trace.jsonl"


class Lines(SpanExporter):
    """Keep finished spans as one JSON object on each line, or in a list."""

    def __init__(self, path: Path | None = None):
        self.path, self.spans = path, []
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
        self.spans += rows
        if self.path:
            with self.path.open("a") as file:
                file.writelines(json.dumps(row) + "\n" for row in rows)
        return SpanExportResult.SUCCESS


def start_recording(path: Path | None = None) -> Lines:
    """Begin to record. Without this call, spans cost almost nothing and go nowhere."""
    lines = Lines(path)
    if not isinstance(trace.get_tracer_provider(), TracerProvider):  # OpenTelemetry allows this only once
        trace.set_tracer_provider(TracerProvider())
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(lines))
    return lines


@contextmanager
def span(name: str, **attributes):
    # Record that a step failed, but not the error text, which may quote a customer.
    with trace.get_tracer("storm").start_as_current_span(
        name, attributes=attributes, record_exception=False, set_status_on_exception=False
    ) as current:
        try:
            yield current
        except Exception as error:
            if isinstance(error, GraphInterrupt):  # not a failure: the workflow stopped to wait for a person
                current.set_attribute("waiting", True)
            else:
                current.set_status(Status(StatusCode.ERROR))
                current.set_attribute("error", type(error).__name__)
            raise


def report(spans: list[dict]) -> str:
    """One row for each kind of span, slowest in total first. Parallel work adds up to more than the clock shows."""
    groups = defaultdict(list)
    for s in spans:
        groups[s["name"]].append(s)
    rows = ["| What | Times | Seconds, added up | Usual (median) | Slowest | Failed | Tokens |", "|---|---|---|---|---|---|---|"]
    for name, group in sorted(groups.items(), key=lambda item: -sum(s["seconds"] for s in item[1])):
        seconds = [s["seconds"] for s in group]
        tokens = sum(s.get("tokens_in", 0) + s.get("tokens_out", 0) for s in group)
        failed = sum(s["failed"] for s in group)
        rows.append(f"| {name} | {len(group)} | {sum(seconds):.2f} | {median(seconds):.3f} | {max(seconds):.3f} | {failed} | {tokens:,} |")
    return "\n".join(rows)


if __name__ == "__main__":
    if not RECORDING.exists():
        sys.exit("Nothing recorded yet. Run: uv run python -m storm.agents.run --trace")
    print(report([json.loads(line) for line in RECORDING.read_text().splitlines()]))
