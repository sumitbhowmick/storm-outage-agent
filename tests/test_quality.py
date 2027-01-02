"""Quality limits that every change must meet. They use the stand-in, so they are free and give the same result each time.

The real model is measured separately, with checks/measure_agents.py --gemini.
"""
import json
import sys
from pathlib import Path

import pytest

from storm.agents.model import StandIn
from storm.agents.planning import problems_in
from storm.agents.procedures import KeywordSearch, load_passages
from storm.agents.schemas import Plan
from storm.agents.single import run_single_agent
from storm.agents.sources import JOBS
from storm.agents.tools import Tools, make_server
from storm.agents.workflow import _jobs
from storm.agents.world import make_world

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "checks"))
from measure_agents import check_fit, read_changes, read_reports  # noqa: E402
from measure_search import QUESTIONS, first_right  # noqa: E402


@pytest.fixture(scope="module")
def search():
    return KeywordSearch(load_passages())


def test_the_case_files_are_sound():
    citations = {p.citation for p in load_passages()}
    sources = json.loads((ROOT / "tests/cases/sources.json").read_text(encoding="utf-8"))
    sources += json.loads((ROOT / "tests/cases/sources-round-2.json").read_text(encoding="utf-8"))
    assert all(case["citation"] in citations and case["job"] in JOBS for case in sources)
    for question in QUESTIONS:
        assert all(any(c.startswith(accept) for c in citations) for accept in question["accept"]), question


def test_keyword_search_finds_most_rules(search):
    places = [first_right(search.search(q["question"]), q["accept"]) for q in QUESTIONS]
    assert sum(bool(place) for place in places) >= 21


def test_simple_rules_read_reports_no_worse_than_before():
    _, right, perfect, _ = read_reports(StandIn())
    assert perfect >= 14
    assert right["wire_down"] >= 26 and right["medical_need"] == 30


def test_simple_rules_keep_good_sources_and_catch_some_bad_ones():
    counts, _ = check_fit(StandIn())
    assert counts["good kept"] == counts["good"]
    assert counts["bad caught"] >= 5


def test_simple_rules_read_most_changes():
    total, mistakes = read_changes(StandIn())
    assert total - len(mistakes) >= 5


@pytest.mark.parametrize("seed", range(10))
def test_every_storm_gets_a_plan_that_follows_the_rules(grid, network, search, seed):
    world = make_world(faults=5, seed=seed, grid=grid, network=network)
    result = run_single_agent(world, StandIn(), Tools(make_server(world, search)))
    assert problems_in(Plan(**result["plan"]), _jobs(result), world.crews, set()) == []
    assert result["jobs"]


def test_the_single_agent_sees_what_it_has_already_done(grid, network, search):
    """Without its own moves in the conversation, a real model repeated the first one until it ran out of turns."""
    seen, world = [], make_world(faults=5, seed=0, grid=grid, network=network)

    class Watched(StandIn):
        def ask(self, instructions, content, answer):
            seen.append(content)
            return super().ask(instructions, content, answer)

    run_single_agent(world, Watched(), Tools(make_server(world, search)))
    turns = [content for content in seen if content.startswith("REPORTS")]
    assert "YOUR MOVE" not in turns[0] and [content.count("YOUR MOVE") for content in turns] == list(range(len(turns)))
