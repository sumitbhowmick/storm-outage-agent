"""The history of evals must warn about a drop, and never compare things that differ."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "checks"))
import evals  # noqa: E402
from storm.agents.model import ModelUnavailable, StandIn  # noqa: E402
from storm.settings import Settings  # noqa: E402


def entry(right, kind="real", cases="a", wrong=()):
    return {"kind": kind, "version": "1234567", "settings": "s", "scores": evals.result("reports", right, 30, wrong, cases)}


def test_a_lower_score_gives_a_warning_that_names_the_new_mistake():
    now = entry(26, wrong=["old one", "new one"])
    assert evals.drops(now, [entry(27, wrong=["old one"])]) == ["Customer reports read fully right: 27 before, now 26 of 30 (one case can be chance, so check the next run)\n  - newly wrong: new one"]
    assert "WARNING" in evals.report(now, [entry(27)]) and "WARNING" not in evals.report(now, [entry(26)])


def test_only_runs_with_the_same_cases_and_kind_of_model_are_compared():
    assert evals.drops(entry(10), [entry(27, cases="b"), entry(27, kind="simple rules")]) == []
    assert evals.drops(entry(10), [entry(5), entry(27), entry(9)]) == []  # with the run just before, not with the best one


def test_a_model_that_stops_never_gets_a_score(monkeypatch):
    class Gone(StandIn):
        log, answered = [], set()

        def ask(self, *_):
            raise ModelUnavailable("429")

    monkeypatch.setattr(evals.Gemini, "from_settings", lambda *_: Gone())
    run = evals.run("a key")
    assert run["scores"] == {} and "Stopped early" in run["note"]


def test_a_worse_reader_is_noticed():
    class Careless(StandIn):
        def ask(self, instructions, content, answer):
            found = super().ask(instructions, content, answer)
            return found.model_copy(update={"wire_down": False}) if "wire_down" in type(found).model_fields else found

    good, bad = ({"kind": "simple rules", "scores": evals.reports(model, Settings())} for model in (StandIn(), Careless()))
    assert len(evals.drops(bad, [good])) == 1


def test_the_published_history_is_complete():
    runs = evals.history()
    assert runs
    for run in runs:
        assert {"at", "version", "kind", "settings"} <= run.keys() and run["kind"] in ("real", "simple rules")
        for name, score in run.get("scores", {}).items():
            assert name in evals.NAMES and 0 <= score["right"] <= score["of"] and score["cases"]


@pytest.mark.parametrize("name", evals.NAMES)
def test_the_page_knows_every_measure(name):
    assert evals.NAMES[name] in (evals.ROOT / "web/evals.html").read_text(encoding="utf-8")
