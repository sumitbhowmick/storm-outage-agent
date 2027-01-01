import pytest
from langgraph.errors import GraphInterrupt

from storm.trace import report, span, start_recording


def test_a_recording_has_times_and_failures_but_no_error_text():
    lines = start_recording()
    with span("outer"):
        with span("inner", tokens_in=5):
            pass
        with pytest.raises(ValueError), span("broken"):
            raise ValueError("my name is Ann and I live at 4 Mill Lane")
        with pytest.raises(GraphInterrupt), span("approve"):
            raise GraphInterrupt()
    by_name = {s["name"]: s for s in lines.spans}
    assert by_name["inner"]["parent"] == by_name["outer"]["id"]
    assert by_name["broken"]["failed"] and by_name["broken"]["error"] == "ValueError"
    assert not by_name["approve"]["failed"]
    assert "Mill Lane" not in str(lines.spans)
    assert "| inner | 1 |" in report(lines.spans)
