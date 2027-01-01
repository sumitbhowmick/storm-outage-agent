"""Each crew rule, broken on purpose once."""
import pytest

from storm.agents.planning import Job, problems_in
from storm.agents.schemas import Assignment, Plan
from storm.agents.world import Crew

CREWS = [Crew("crew-1", "line", "a", 6), Crew("crew-2", "line", "a", 1), Crew("crew-3", "transformer", "a", 6), Crew("crew-4", "line", "a", 6)]
BIG = Job("big", "repair line", "a", 300, ())
HOSPITAL = Job("hospital", "repair line", "a", 5, ("hospital",))


def plan(waiting=(), **assigned):
    return Plan(assignments=[Assignment(job=job, crew=crew, reason="") for job, crew in assigned.items()], waiting=list(waiting))


def test_a_good_plan_has_no_problems():
    assert problems_in(plan(big="crew-1", hospital="crew-4"), [BIG, HOSPITAL], CREWS, set()) == []


@pytest.mark.parametrize(
    ("bad", "unavailable", "problem"),
    [
        (plan(big="crew-3", hospital="crew-1"), set(), "needs a line crew"),
        (plan(big="crew-2", hospital="crew-1"), set(), "less than 2 hours"),
        (plan(big="crew-4", hospital="crew-1"), {"crew-4"}, "not available"),
        (plan(big="crew-1", hospital="crew-1"), set(), "more than one job"),
        (plan(big="crew-1"), set(), "must appear exactly once"),
        (plan(big="crew-1", hospital="crew-9"), set(), "crew-9 is not a crew"),
        (plan(["hospital"], big="crew-1"), set(), "crew-4 could take it"),
        (plan(["hospital"], big="crew-1"), {"crew-4"}, "more urgent than big"),
    ],
)
def test_each_broken_rule_is_reported(bad, unavailable, problem):
    assert any(problem in text for text in problems_in(bad, [BIG, HOSPITAL], CREWS, unavailable))


def test_a_fallen_wire_with_a_silent_meter_must_not_wait_for_another():
    likely, unsure = Job("likely", "make safe", "a", 0, (), True), Job("unsure", "make safe", "a", 0, ())
    patrol = [Crew("crew-5", "patrol", "a", 6)]
    assert problems_in(plan(["unsure"], likely="crew-5"), [likely, unsure], patrol, set()) == []
    assert problems_in(plan(["likely"], unsure="crew-5"), [likely, unsure], patrol, set())


def test_waiting_written_as_a_crew_is_understood():
    written = plan(["hospital"], big="crew-1", hospital="waiting")
    assert written == plan(["hospital"], big="crew-1")
    assert plan(big="crew-1", hospital="none").waiting == ["hospital"]


def test_a_dispatcher_can_change_the_order_but_not_the_skills():
    assert problems_in(plan(["hospital"], big="crew-1"), [BIG, HOSPITAL], CREWS, set(), by_request=True) == []
    assert problems_in(plan(["hospital"], big="crew-3"), [BIG, HOSPITAL], CREWS, set(), by_request=True)
